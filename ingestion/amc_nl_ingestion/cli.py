"""CLI entry for Phase 4.5 scrape pipeline (also invoked from GitHub Actions)."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

from amc_nl_ingestion.logging_setup import configure_ingestion_logging, default_scheduler_log_path
from amc_nl_ingestion.pipeline import exit_code_from_summary, run_scrape_pipeline


def _load_env_files() -> None:
    """Load repo-root `.env` then cwd `.env` (later overrides earlier). Uses utf-8-sig for BOM-safe Windows saves."""
    repo_root = Path(__file__).resolve().parents[2]
    enc = "utf-8-sig"
    load_dotenv(repo_root / ".env", encoding=enc)
    load_dotenv(Path.cwd() / ".env", encoding=enc, override=True)


def main() -> None:
    _load_env_files()
    parser = argparse.ArgumentParser(
        description="Corpus scrape (§4.5): fetch Groww scheme pages, normalize, snapshot store.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(__file__).resolve().parents[2] / "data" / "snapshots",
        help="Snapshot root (default: ingestion/data/snapshots)",
    )
    parser.add_argument(
        "--offline-dir",
        type=Path,
        default=None,
        help="§4.1 offline mode: directory with <scheme_id>.md snapshots (no HTTP).",
    )
    parser.add_argument(
        "--skip-robots-check",
        action="store_true",
        help="Do not fetch robots.txt (faster CI / tests).",
    )
    parser.add_argument(
        "--skip-embed",
        action="store_true",
        help="§4.3: do not run BGE encoding (only update metadata placeholder).",
    )
    parser.add_argument(
        "--force-embed",
        action="store_true",
        help="§4.3: re-embed even when content_hash is unchanged (ignore cache).",
    )
    parser.add_argument(
        "--skip-chroma-sync",
        action="store_true",
        help="§4.4: do not upsert to Chroma Cloud (Try Chroma).",
    )
    parser.add_argument(
        "--force-chroma-sync",
        action="store_true",
        help="§4.4: upsert to Cloud even when §4.3 skipped embed (unchanged hash republish).",
    )
    parser.add_argument(
        "--json-summary",
        action="store_true",
        help="Print run_summary JSON to stdout (for CI logs).",
    )
    parser.add_argument(
        "--log-file",
        type=Path,
        default=None,
        help="Append detailed ingestion logs to this file (console still prints).",
    )
    parser.add_argument(
        "--log-dir",
        type=Path,
        default=None,
        help="Write logs to <dir>/scheduler-YYYYMMDD-HHMMSS.log (exclusive with --log-file).",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="DEBUG level for amc_nl_ingestion loggers.",
    )
    parser.add_argument(
        "--cleanup-before",
        action="store_true",
        help=(
            "Before fetching: remove snapshot folders not in the current corpus; "
            "keep only the newest scheduler-*.log files under the inferred or explicit log dir."
        ),
    )
    parser.add_argument(
        "--scheduler-log-dir",
        type=Path,
        default=None,
        help="Directory containing scheduler-*.log for rotation when --cleanup-before is set.",
    )
    parser.add_argument(
        "--scheduler-log-keep",
        type=int,
        default=int(os.environ.get("AMC_NL_SCHEDULER_LOG_KEEP", "10")),
        help="Number of recent scheduler-*.log files to keep (env AMC_NL_SCHEDULER_LOG_KEEP).",
    )
    args = parser.parse_args()

    if args.log_file is not None and args.log_dir is not None:
        parser.error("Use only one of --log-file or --log-dir")

    log_path: Path | None = args.log_file
    if args.log_dir is not None:
        log_path = default_scheduler_log_path(args.log_dir)

    resolved_log = configure_ingestion_logging(log_file=log_path, verbose=args.verbose)
    if resolved_log:
        print(f"Ingestion log file: {resolved_log}", file=sys.stderr)

    summary = run_scrape_pipeline(
        output_dir=args.output_dir,
        offline_dir=args.offline_dir,
        check_robots=not args.skip_robots_check,
        skip_embed=args.skip_embed,
        force_embed=args.force_embed,
        skip_chroma_sync=args.skip_chroma_sync,
        force_chroma_sync=args.force_chroma_sync,
        cleanup_before=args.cleanup_before,
        scheduler_log_keep=max(1, args.scheduler_log_keep),
        scheduler_log_dir=args.scheduler_log_dir,
    )
    if args.json_summary:
        print(json.dumps(summary, indent=2))
    code = exit_code_from_summary(summary)
    sys.exit(code)


if __name__ == "__main__":
    main()

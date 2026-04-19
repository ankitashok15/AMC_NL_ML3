"""Smoke-test CLI for Phase 5 orchestrator."""

from __future__ import annotations

import argparse
import json
import sys
import uuid
from pathlib import Path

from dotenv import load_dotenv

from amc_nl_runtime.orchestrator import Orchestrator


def _load_dotenv() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    load_dotenv(repo_root / ".env", encoding="utf-8-sig")
    load_dotenv(Path.cwd() / ".env", encoding="utf-8-sig", override=True)


def main() -> None:
    _load_dotenv()
    p = argparse.ArgumentParser(description="Phase 5 — one-shot chat turn (orchestrator smoke test).")
    p.add_argument("--message", "-m", required=True, help="User message")
    p.add_argument("--thread-id", default=None, help="Opaque thread id (default: random UUID)")
    p.add_argument("--json", action="store_true", help="Print OrchestratorResult fields as JSON")
    args = p.parse_args()

    tid = args.thread_id or str(uuid.uuid4())
    orch = Orchestrator()
    result = orch.handle_turn(tid, args.message)

    if args.json:
        out = {
            "thread_id": tid,
            "route": result.route.value,
            "reply_text": result.reply_text,
            "citation_url": result.citation_url,
            "scheme_id_filtered": result.scheme_id_filtered,
            "last_updated_footer": result.last_updated_footer,
            "evidence_status": result.evidence_status,
            "guardrail_warnings": result.guardrail_warnings,
            "retrieved_chunk_ids": [c.chunk_id for c in result.retrieved_chunks],
        }
        print(json.dumps(out, indent=2, ensure_ascii=False))
    else:
        print(result.reply_text)
        if result.guardrail_warnings:
            print("\n-- warnings:", ", ".join(result.guardrail_warnings), file=sys.stderr)

    sys.exit(0)


if __name__ == "__main__":
    main()

"""§4.5 orchestration: fetch corpus → snapshots; chunk → embed (§4.2–§4.3)."""

from __future__ import annotations

import hashlib
import json
import logging
from pathlib import Path
from typing import Any

import httpx

logger = logging.getLogger(__name__)

from amc_nl_ingestion.chunking import chunks_from_document
from amc_nl_ingestion.cleanup import (
    prune_old_scheduler_logs,
    prune_orphan_scheme_snapshots,
    resolve_scheduler_log_dir_for_cleanup,
)
from amc_nl_ingestion.corpus import CORPUS
from amc_nl_ingestion.chroma_sync import sync_scheme_chroma
from amc_nl_ingestion.embeddings import embed_scheme_snapshot
from amc_nl_ingestion.fetch_normalize import (
    DEFAULT_HEADERS,
    DEFAULT_TIMEOUT,
    FetchResult,
    fetch_and_normalize,
    load_from_markdown_snapshot,
    sleep_between_requests,
)
from amc_nl_ingestion.snapshot_store import (
    load_state,
    save_state,
    scheme_snapshot_dir,
    write_snapshot,
)


def run_scrape_pipeline(
    *,
    output_dir: Path,
    offline_dir: Path | None = None,
    check_robots: bool = True,
    skip_embed: bool = False,
    force_embed: bool = False,
    skip_chroma_sync: bool = False,
    force_chroma_sync: bool = False,
    cleanup_before: bool = False,
    scheduler_log_keep: int = 10,
    scheduler_log_dir: Path | None = None,
) -> dict[str, Any]:
    """
    Fetch each §3.1 URL (or load offline markdown), normalize §4.1, chunk §4.2, embed §4.3, Chroma §4.4.
    Compares content_hash to previous state; embeddings skipped when hash unchanged (unless force_embed).
    """
    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    cleanup_report: dict[str, Any] | None = None
    if cleanup_before:
        allowed_ids = frozenset(d.scheme_id for d in CORPUS)
        removed_schemes = prune_orphan_scheme_snapshots(output_dir, allowed_ids)
        log_dir = resolve_scheduler_log_dir_for_cleanup(output_dir, scheduler_log_dir)
        removed_log_paths: list[str] = []
        if log_dir is not None:
            log_dir.mkdir(parents=True, exist_ok=True)
            removed_log_paths = [str(p) for p in prune_old_scheduler_logs(log_dir, keep=scheduler_log_keep)]
        cleanup_report = {
            "orphan_scheme_dirs_removed": removed_schemes,
            "scheduler_logs_removed_count": len(removed_log_paths),
            "scheduler_logs_removed": removed_log_paths,
            "scheduler_log_dir": str(log_dir) if log_dir is not None else None,
        }
        logger.info(
            "Cleanup before run: removed orphan dirs=%s pruned scheduler logs=%s log_dir=%s",
            removed_schemes,
            len(removed_log_paths),
            log_dir,
        )

    logger.info(
        "Starting scrape pipeline: output_dir=%s offline=%s skip_embed=%s skip_chroma=%s",
        output_dir,
        offline_dir is not None,
        skip_embed,
        skip_chroma_sync,
    )

    previous = load_state(output_dir)
    new_state: dict[str, str] = dict(previous)
    results: list[dict[str, Any]] = []

    offline_dir = offline_dir.resolve() if offline_dir else None

    def process_one(r: Any, doc: Any) -> None:
        nonlocal new_state
        prev_hash = previous.get(doc.source_url)
        changed = None if prev_hash is None else (r.content_hash != prev_hash)

        logger.info(
            "Scheme %s: status=%s hash_changed=%s err=%s",
            doc.scheme_id,
            r.status_code,
            changed,
            r.error or "",
        )

        chunk_records = None
        if r.status_code == 200:
            chunk_records = chunks_from_document(
                list(r.blocks),
                doc,
                parent_content_hash=r.content_hash,
                fetched_at=r.fetched_at_iso,
            )

        write_snapshot(
            output_dir,
            doc,
            raw_html=r.raw_html,
            normalized_text=r.normalized_text,
            content_hash=r.content_hash,
            fetched_at_iso=r.fetched_at_iso,
            status_code=r.status_code,
            error=r.error,
            content_changed_vs_previous=changed,
            blocks=r.blocks,
            robots_warning=r.robots_warning,
            chunk_records=chunk_records,
        )

        emb_info: dict[str, Any] | None = None
        chroma_info: dict[str, Any] | None = None
        if r.status_code == 200:
            es = scheme_snapshot_dir(output_dir, doc.scheme_id)
            er = embed_scheme_snapshot(
                es,
                chunk_records or [],
                parent_content_hash=r.content_hash,
                content_changed_vs_previous=changed,
                force_embed=force_embed,
                skip_embed=skip_embed,
            )
            emb_info = {
                "embedding_skipped": er.skipped,
                "embedding_skip_reason": er.reason,
                "chunks_embedded": er.chunks_embedded,
                "embedding_model_id": er.model_id,
            }
            chr_res = sync_scheme_chroma(
                es,
                scheme_id=doc.scheme_id,
                parent_content_hash=r.content_hash,
                embed_result=er,
                skip_chroma_sync=skip_chroma_sync,
                force_chroma_sync=force_chroma_sync,
            )
            chroma_info = {
                "chroma_skipped": chr_res.skipped,
                "chroma_skip_reason": chr_res.reason,
                "chroma_upserted": chr_res.upserted,
                "chroma_collection": chr_res.collection,
                "chroma_error": chr_res.error,
            }
            logger.info(
                "Scheme %s: embed skipped=%s chunks=%s chroma skipped=%s upserted=%s",
                doc.scheme_id,
                er.skipped,
                er.chunks_embedded,
                chr_res.skipped,
                chr_res.upserted,
            )

        if r.status_code == 200 and not r.error:
            new_state[doc.source_url] = r.content_hash

        row: dict[str, Any] = {
            "scheme_id": doc.scheme_id,
            "source_url": doc.source_url,
            "status_code": r.status_code,
            "content_hash": r.content_hash,
            "fetch_error": r.error,
            "content_changed_vs_previous": changed,
            "blocks_count": len(r.blocks),
            "chunks_count": len(chunk_records) if chunk_records is not None else None,
            "robots_warning": r.robots_warning,
        }
        if emb_info:
            row.update(emb_info)
        if chroma_info:
            row.update(chroma_info)
        results.append(row)

    if offline_dir is not None:
        for doc in CORPUS:
            md_path = offline_dir / f"{doc.scheme_id}.md"
            if not md_path.is_file():
                from datetime import datetime, timezone

                r = FetchResult(
                    source_url=doc.source_url,
                    status_code=0,
                    raw_html="",
                    normalized_text="",
                    content_hash=hashlib.sha256(b"").hexdigest(),
                    fetched_at_iso=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                    blocks=[],
                    error=f"offline file missing: {md_path}",
                )
                process_one(r, doc)
                continue
            r = load_from_markdown_snapshot(doc.source_url, md_path)
            process_one(r, doc)
    else:
        with httpx.Client(headers=DEFAULT_HEADERS, timeout=DEFAULT_TIMEOUT) as client:
            for i, doc in enumerate(CORPUS):
                if i > 0:
                    sleep_between_requests()
                r = fetch_and_normalize(client, doc.source_url, check_robots=check_robots)
                process_one(r, doc)

    save_state(output_dir, new_state)

    summary = {
        "output_dir": str(output_dir),
        "documents_total": len(CORPUS),
        "successful_fetches": sum(
            1 for x in results if x["status_code"] == 200 and not x["fetch_error"]
        ),
        "offline_mode": offline_dir is not None,
        "skip_embed": skip_embed,
        "force_embed": force_embed,
        "skip_chroma_sync": skip_chroma_sync,
        "force_chroma_sync": force_chroma_sync,
        "results": results,
    }
    if cleanup_report is not None:
        summary["cleanup_before"] = cleanup_report
    (output_dir / "run_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    logger.info(
        "Pipeline finished: successful_fetches=%s/%s summary=%s",
        summary["successful_fetches"],
        summary["documents_total"],
        output_dir / "run_summary.json",
    )

    return summary


def exit_code_from_summary(summary: dict[str, Any]) -> int:
    """Non-zero if any URL failed — signals GitHub Actions without wiping successful snapshots."""
    ok = summary.get("successful_fetches", 0)
    total = summary.get("documents_total", 0)
    return 0 if ok == total else 1

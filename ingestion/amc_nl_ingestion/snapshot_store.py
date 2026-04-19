"""URL snapshot store: raw HTML, normalized text, document metadata JSON per corpus URL."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from amc_nl_ingestion.blocks import ContentBlock
from amc_nl_ingestion.chunking import ChunkConfig, ChunkRecord, chunks_to_json
from amc_nl_ingestion.corpus import SchemeDocument
from amc_nl_ingestion.embedding_store import remove_embedding_artifacts


STATE_FILENAME = ".ingestion_state.json"


def scheme_snapshot_dir(base: Path, scheme_id: str) -> Path:
    return base / scheme_id


def write_snapshot(
    base_dir: Path,
    doc: SchemeDocument,
    *,
    raw_html: str,
    normalized_text: str,
    content_hash: str,
    fetched_at_iso: str,
    status_code: int,
    error: str | None,
    content_changed_vs_previous: bool | None,
    blocks: list[ContentBlock] | None = None,  # None = skip blocks.json (legacy callers)
    robots_warning: str | None = None,
    chunk_records: list[ChunkRecord] | None = None,
) -> Path:
    """Write page.html, normalized.txt, blocks.json, chunks.json (§4.2), metadata.json."""
    out = scheme_snapshot_dir(base_dir, doc.scheme_id)
    out.mkdir(parents=True, exist_ok=True)

    (out / "page.html").write_text(raw_html or "", encoding="utf-8")
    (out / "normalized.txt").write_text(normalized_text or "", encoding="utf-8")

    if blocks is not None:
        payload = [b.to_json_dict() for b in blocks]
        (out / "blocks.json").write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    meta: dict[str, Any] = {
        "source_url": doc.source_url,
        "scheme_id": doc.scheme_id,
        "scheme_name": doc.scheme_name,
        "amc_name": doc.amc_name,
        "document_type": doc.document_type,
        "content_hash": content_hash,
        "fetched_at": fetched_at_iso,
        "http_status": status_code,
        "fetch_error": error,
        "content_changed_vs_previous": content_changed_vs_previous,
        "phase_4_1": {
            "blocks_count": len(blocks) if blocks is not None else 0,
            "robots_txt_warning": robots_warning,
        },
    }
    chunks_path = out / "chunks.json"
    if chunk_records is not None:
        chunks_path.write_text(chunks_to_json(chunk_records), encoding="utf-8")
        _cfg = ChunkConfig()
        meta["phase_4_2"] = {
            "chunks_count": len(chunk_records),
            "chunk_tokens": _cfg.chunk_tokens,
            "overlap_tokens": _cfg.overlap_tokens,
            "max_tokens_per_chunk": _cfg.max_tokens_per_chunk,
            "min_chars": _cfg.min_chars,
        }
    else:
        if chunks_path.exists():
            chunks_path.unlink()
        remove_embedding_artifacts(out)

    (out / "metadata.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return out


def load_state(base_dir: Path) -> dict[str, str]:
    """Previous run's content_hash per source_url — for idempotent skip signaling."""
    path = base_dir / STATE_FILENAME
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
    if not isinstance(data, dict):
        return {}
    out: dict[str, str] = {}
    for k, v in data.items():
        if isinstance(k, str) and isinstance(v, str):
            out[k] = v
    return out


def save_state(base_dir: Path, url_to_hash: dict[str, str]) -> None:
    path = base_dir / STATE_FILENAME
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(url_to_hash, indent=2, sort_keys=True) + "\n", encoding="utf-8")

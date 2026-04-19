"""§4.2 Chunking — two-phase splitter per chunking-embeddings-architecture §2.4–§2.7."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable

from amc_nl_ingestion.blocks import ContentBlock, blocks_to_normalized_text
from amc_nl_ingestion.corpus import SchemeDocument
from amc_nl_ingestion.embedding_config import EMBEDDING_MAX_SEQ_LENGTH
from amc_nl_ingestion.token_counter import token_counter


@dataclass(frozen=True)
class ChunkConfig:
    """§2.6 defaults — aligned with BGE tokenizer max (~512) so chunks are embeddable without truncation."""

    chunk_tokens: int = EMBEDDING_MAX_SEQ_LENGTH
    overlap_tokens: int = 96
    max_tokens_per_chunk: int = EMBEDDING_MAX_SEQ_LENGTH
    min_chars: int = 100


@dataclass
class ChunkRecord:
    """§2.7 chunk record passed to embeddings (Phase 4.3)."""

    chunk_id: str
    chunk_index: int
    text: str
    source_url: str
    scheme_id: str
    scheme_name: str
    document_type: str
    amc_name: str
    parent_content_hash: str
    fetched_at: str

    def to_json_dict(self) -> dict[str, Any]:
        return asdict(self)


def stable_chunk_id(source_url: str, parent_content_hash: str, chunk_index: int) -> str:
    payload = f"{source_url}\n{parent_content_hash}\n{chunk_index}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _join_blocks(blks: list[ContentBlock]) -> str:
    return blocks_to_normalized_text(blks)


def split_oversized_table(
    markdown_table: str,
    max_tokens: int,
    count_tokens: Callable[[str], int],
) -> list[str]:
    """§2.5 — duplicate header (+ separator) on each slice when splitting tall tables."""
    lines = [ln.rstrip() for ln in markdown_table.strip().split("\n") if ln.strip()]
    if len(lines) < 2:
        return [markdown_table.strip()]

    sep_idx = None
    for i, ln in enumerate(lines):
        if "|" in ln and "---" in ln:
            sep_idx = i
            break

    if sep_idx is None:
        header_lines = lines[:1]
        body_lines = lines[1:]
    else:
        header_lines = lines[: sep_idx + 1]
        body_lines = lines[sep_idx + 1 :]

    header_block = "\n".join(header_lines)

    def piece_text(rows: list[str]) -> str:
        return header_block + "\n" + "\n".join(rows)

    if not body_lines:
        return [markdown_table.strip()]

    slices: list[str] = []
    cur_rows: list[str] = []
    for row in body_lines:
        trial = cur_rows + [row]
        cand = piece_text(trial)
        if count_tokens(cand) > max_tokens and cur_rows:
            slices.append(piece_text(cur_rows).strip())
            cur_rows = [row]
        else:
            cur_rows = trial

    if cur_rows:
        slices.append(piece_text(cur_rows).strip())

    out = [s for s in slices if s]
    return out if out else [markdown_table.strip()]


def phase_a_segments(
    blocks: list[ContentBlock],
    config: ChunkConfig,
    count_tokens: Callable[[str], int],
) -> list[str]:
    """Structure-aware segmentation (§2.4 Phase A)."""
    segments: list[str] = []
    current: list[ContentBlock] = []

    def flush() -> None:
        nonlocal current
        if current:
            segments.append(_join_blocks(current))
            current = []

    for block in blocks:
        if (
            block.kind == "heading"
            and block.heading_level is not None
            and block.heading_level <= 2
        ):
            flush()
            current.append(block)
            continue

        tentative_blocks = current + [block]
        tentative_text = _join_blocks(tentative_blocks)

        if count_tokens(tentative_text) <= config.max_tokens_per_chunk:
            current.append(block)
            continue

        flush()

        solo_text = _join_blocks([block])
        if count_tokens(solo_text) <= config.max_tokens_per_chunk:
            current.append(block)
            continue

        if block.kind == "table":
            for piece in split_oversized_table(
                block.text,
                config.max_tokens_per_chunk,
                count_tokens,
            ):
                segments.append(piece)
            continue

        segments.append(solo_text.strip())

    flush()

    out = [s.strip() for s in segments if s.strip()]
    return out if out else ([] if not blocks else [_join_blocks(blocks)])


def phase_b_window(
    segment_text: str,
    config: ChunkConfig,
    encode: Callable[[str], list[int]],
    decode: Callable[[list[int]], str],
) -> list[str]:
    """Token sliding windows (§2.4 Phase B)."""
    ids = encode(segment_text)
    if len(ids) <= config.chunk_tokens:
        t = segment_text.strip()
        return [t] if t else []

    stride = config.chunk_tokens - config.overlap_tokens
    if stride < 1:
        stride = 1

    windows: list[str] = []
    i = 0
    while i < len(ids):
        slice_ids = ids[i : i + config.chunk_tokens]
        piece = decode(slice_ids).strip()
        if piece:
            windows.append(piece)
        i += stride
        if len(slice_ids) < config.chunk_tokens:
            break

    return windows


def apply_min_chars_policy(chunks: list[str], min_chars: int) -> list[str]:
    """§2.4 minimum chunk policy."""
    if not chunks:
        return []
    stripped = [c.strip() for c in chunks if c.strip()]
    if len(stripped) <= 1:
        return stripped
    kept = [c for c in stripped if len(c) >= min_chars]
    return kept if kept else stripped


def chunks_from_document(
    blocks: list[ContentBlock],
    doc: SchemeDocument,
    *,
    parent_content_hash: str,
    fetched_at: str,
    config: ChunkConfig | None = None,
) -> list[ChunkRecord]:
    """
    Full Phase 4.2 pipeline: Phase A segments → Phase B windows → min_chars → ChunkRecords.
    """
    if not blocks:
        return []

    cfg = config or ChunkConfig()
    count, encode, decode = token_counter()

    segments = phase_a_segments(blocks, cfg, count)
    windowed: list[str] = []
    for seg in segments:
        windowed.extend(phase_b_window(seg, cfg, encode, decode))

    windowed = apply_min_chars_policy(windowed, cfg.min_chars)

    records: list[ChunkRecord] = []
    for idx, text in enumerate(windowed):
        records.append(
            ChunkRecord(
                chunk_id=stable_chunk_id(doc.source_url, parent_content_hash, idx),
                chunk_index=idx,
                text=text,
                source_url=doc.source_url,
                scheme_id=doc.scheme_id,
                scheme_name=doc.scheme_name,
                document_type=doc.document_type,
                amc_name=doc.amc_name,
                parent_content_hash=parent_content_hash,
                fetched_at=fetched_at,
            )
        )
    return records


def chunks_to_json(records: list[ChunkRecord]) -> str:
    payload = [r.to_json_dict() for r in records]
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"


def chunk_record_from_dict(d: dict[str, Any]) -> ChunkRecord:
    """Deserialize one §2.7 record from `chunks.json` (Phase 4.4 staging reload)."""
    return ChunkRecord(
        chunk_id=str(d["chunk_id"]),
        chunk_index=int(d["chunk_index"]),
        text=str(d["text"]),
        source_url=str(d["source_url"]),
        scheme_id=str(d["scheme_id"]),
        scheme_name=str(d["scheme_name"]),
        document_type=str(d["document_type"]),
        amc_name=str(d["amc_name"]),
        parent_content_hash=str(d["parent_content_hash"]),
        fetched_at=str(d["fetched_at"]),
    )


def chunk_records_from_chunks_json(path: Path) -> list[ChunkRecord]:
    """Load chunk records written by Phase 4.2 (`chunks.json`)."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError(f"chunks.json must be a list, got {type(raw)}")
    return [chunk_record_from_dict(x) for x in raw]

"""Tests for §4.2 chunking (two-phase splitter + chunk_id)."""

from __future__ import annotations

from amc_nl_ingestion.blocks import ContentBlock
from amc_nl_ingestion.chunking import (
    ChunkConfig,
    apply_min_chars_policy,
    chunks_from_document,
    phase_a_segments,
    phase_b_window,
    split_oversized_table,
    stable_chunk_id,
)
from amc_nl_ingestion.corpus import CORPUS
from amc_nl_ingestion.token_counter import token_counter


def test_stable_chunk_id_deterministic():
    a = stable_chunk_id("https://x.test/a", "hash1", 0)
    b = stable_chunk_id("https://x.test/a", "hash1", 0)
    assert a == b
    assert a != stable_chunk_id("https://x.test/a", "hash1", 1)


def test_phase_a_splits_on_h2():
    blocks = [
        ContentBlock(kind="heading", text="Intro", heading_level=1),
        ContentBlock(kind="paragraph", text="p1 " * 50),
        ContentBlock(kind="heading", text="Section B", heading_level=2),
        ContentBlock(kind="paragraph", text="p2 " * 50),
    ]
    count, _, _ = token_counter()
    cfg = ChunkConfig(max_tokens_per_chunk=1000, chunk_tokens=1000, overlap_tokens=96)
    segs = phase_a_segments(blocks, cfg, count)
    assert len(segs) >= 2
    assert any("Section B" in s for s in segs)


def test_phase_b_window_overlap():
    count, encode, decode = token_counter()
    cfg = ChunkConfig(chunk_tokens=80, overlap_tokens=16, max_tokens_per_chunk=600)
    long_text = "word " * 500
    wins = phase_b_window(long_text, cfg, encode, decode)
    assert len(wins) >= 2


def test_split_table_preserves_header():
    md = """| Col A | Col B |
| ----- | ----- |
| 1 | 2 |
| 3 | 4 |
| 5 | 6 |
"""
    count, _, _ = token_counter()
    pieces = split_oversized_table(md, max_tokens=30, count_tokens=count)
    assert len(pieces) >= 1
    for p in pieces:
        assert "Col A" in p


def test_chunks_from_document_schema():
    doc = CORPUS[0]
    blocks = [
        ContentBlock(kind="heading", text="HDFC Test", heading_level=1),
        ContentBlock(kind="paragraph", text="Minimum SIP ₹100. Expense ratio 0.77%."),
    ]
    recs = chunks_from_document(
        blocks,
        doc,
        parent_content_hash="abc123",
        fetched_at="2026-01-01T00:00:00Z",
    )
    assert recs
    r0 = recs[0]
    assert r0.chunk_id == stable_chunk_id(doc.source_url, "abc123", 0)
    assert r0.source_url == doc.source_url
    assert r0.scheme_id == doc.scheme_id
    assert r0.parent_content_hash == "abc123"


def test_min_chars_filters_noise():
    multi = ["x" * 120, "yy"]
    assert len(apply_min_chars_policy(multi, min_chars=100)) == 1

"""§6.2 — context assembly for the generator (top 3–5 chunks)."""

from __future__ import annotations

import os

from amc_nl_runtime.models import RetrievedChunk


def context_chunk_limit() -> int:
    raw = os.environ.get("AMC_NL_CONTEXT_CHUNKS", "5").strip()
    try:
        n = int(raw)
        return max(1, min(n, 8))
    except ValueError:
        return 5


def pack_context(chunks: list[RetrievedChunk]) -> list[RetrievedChunk]:
    """Pass only the top `AMC_NL_CONTEXT_CHUNKS` slices into the LLM context."""
    k = context_chunk_limit()
    return chunks[:k]

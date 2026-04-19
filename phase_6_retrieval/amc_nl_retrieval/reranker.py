"""§6.2 optional re-ranking (cross-encoder)."""

from __future__ import annotations

import os
from functools import lru_cache

from amc_nl_runtime.models import RetrievedChunk


def rerank_enabled() -> bool:
    return os.environ.get("AMC_NL_RERANK", "0").strip().lower() in ("1", "true", "yes")


def rerank_model_id() -> str:
    return os.environ.get(
        "AMC_NL_RERANK_MODEL",
        "cross-encoder/ms-marco-MiniLM-L-6-v2",
    ).strip()


@lru_cache(maxsize=1)
def _cross_encoder():
    from sentence_transformers import CrossEncoder

    return CrossEncoder(rerank_model_id())


def rerank_chunks(
    query: str,
    chunks: list[RetrievedChunk],
    *,
    top_n: int,
) -> list[RetrievedChunk]:
    """Re-score chunks with a cross-encoder; keep top_n by relevance."""
    if not chunks or not rerank_enabled():
        return chunks[:top_n]

    ce = _cross_encoder()
    pairs = [[query, c.text] for c in chunks]
    scores = ce.predict(pairs, show_progress_bar=False)
    indexed = sorted(range(len(chunks)), key=lambda i: float(scores[i]), reverse=True)
    return [chunks[i] for i in indexed[:top_n]]

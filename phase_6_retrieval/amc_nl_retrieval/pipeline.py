"""§6 end-to-end retrieval for one user turn."""

from __future__ import annotations

import os

from amc_nl_retrieval.context_pack import pack_context
from amc_nl_retrieval.evidence import EvidenceStatus, assess_evidence, sort_chunks_by_recency
from amc_nl_retrieval.query_preprocess import preprocess_for_dense_retrieval
from amc_nl_retrieval.reranker import rerank_chunks
from amc_nl_runtime.models import RetrievedChunk
from amc_nl_runtime.retriever import retrieve_chunks


def dense_top_k() -> int:
    raw = os.environ.get("AMC_NL_DENSE_TOP_K", "12").strip()
    try:
        return max(4, min(int(raw), 50))
    except ValueError:
        return 12


def rerank_pool_size() -> int:
    raw = os.environ.get("AMC_NL_RERANK_POOL", "10").strip()
    try:
        return max(4, min(int(raw), 30))
    except ValueError:
        return 10


def retrieve_for_turn(
    user_message: str,
    scheme_id: str | None,
) -> tuple[list[RetrievedChunk], EvidenceStatus]:
    """
    §6.1–§6.3: preprocess query → dense retrieve → optional rerank → recency order →
    pack context → assess evidence.

    Returns chunks prepared for the generator (already capped) and an evidence label.
    """
    q_embed = preprocess_for_dense_retrieval(user_message)
    initial_k = dense_top_k()
    raw_chunks = retrieve_chunks(q_embed, scheme_id=scheme_id, top_k=initial_k)

    if not raw_chunks:
        return [], EvidenceStatus.EMPTY

    pool_n = rerank_pool_size()
    pool = raw_chunks[:pool_n]

    reranked = rerank_chunks(user_message, pool, top_n=min(pool_n, len(pool)))

    ordered = sort_chunks_by_recency(reranked)
    packed = pack_context(ordered)

    status = assess_evidence(packed)
    return packed, status

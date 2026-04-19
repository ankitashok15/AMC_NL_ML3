"""§6.3 — evidence strength, recency handling, abstention."""

from __future__ import annotations

import os
from datetime import datetime
from enum import Enum

from amc_nl_runtime.models import RetrievedChunk


class EvidenceStatus(str, Enum):
    STRONG = "strong"
    WEAK = "weak"
    EMPTY = "empty"


def _parse_iso_date(s: str) -> datetime | None:
    s = (s or "").strip()
    if not s:
        return None
    if len(s) >= 10:
        try:
            return datetime.strptime(s[:10], "%Y-%m-%d")
        except ValueError:
            pass
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None


def sort_chunks_by_recency(chunks: list[RetrievedChunk]) -> list[RetrievedChunk]:
    """
    §6.3 — when multiple chunks may disagree, prefer newer scrape metadata (`fetched_at`)
    for ordering (generator sees freshest context first).
    """

    def key(c: RetrievedChunk) -> tuple:
        dt = _parse_iso_date(c.fetched_at)
        return (dt or datetime.min, c.chunk_id)

    return sorted(chunks, key=key, reverse=True)


def max_distance_threshold() -> float:
    raw = os.environ.get("AMC_NL_RETRIEVAL_MAX_DIST", "0.55").strip()
    try:
        return float(raw)
    except ValueError:
        return 0.55


def assess_evidence(chunks: list[RetrievedChunk]) -> EvidenceStatus:
    """Label retrieval outcome for orchestration (§6.3)."""
    if not chunks:
        return EvidenceStatus.EMPTY

    distances = [c.distance for c in chunks if c.distance is not None]
    if not distances:
        return EvidenceStatus.STRONG

    best = min(distances)
    if best > max_distance_threshold():
        return EvidenceStatus.WEAK

    return EvidenceStatus.STRONG


ABSTAIN_WEAK_EVIDENCE = (
    "The curated HDFC Groww pages do not contain a sufficiently specific or confident match "
    "for this question in our index. Refer to the official scheme page below rather than guessing."
)

ABSTAIN_EMPTY = (
    "The curated HDFC Groww corpus does not return relevant passages for this query. "
    "Try naming the scheme (e.g. Mid-Cap, Small Cap) or ask about fees, loads, or minimums."
)

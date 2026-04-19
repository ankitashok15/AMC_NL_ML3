"""Phase 6 — retrieval layer (rag-architecture.md §6)."""

from amc_nl_retrieval.evidence import ABSTAIN_EMPTY, ABSTAIN_WEAK_EVIDENCE, EvidenceStatus
from amc_nl_retrieval.pipeline import retrieve_for_turn

__all__ = [
    "ABSTAIN_EMPTY",
    "ABSTAIN_WEAK_EVIDENCE",
    "EvidenceStatus",
    "retrieve_for_turn",
]
__version__ = "0.1.0"

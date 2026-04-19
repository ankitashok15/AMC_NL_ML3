"""Runtime data models."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class RouteKind(Enum):
    """§5.2 routing classes (simplified)."""

    ADVISORY = "advisory"
    PERFORMANCE_QUERY = "performance"
    FACTUAL = "factual"
    OUT_OF_CORPUS = "out_of_corpus"


@dataclass
class ChatTurn:
    role: str  # "user" | "assistant"
    content: str


@dataclass
class RetrievedChunk:
    chunk_id: str
    text: str
    source_url: str
    scheme_id: str
    scheme_name: str
    fetched_at: str
    distance: float | None


@dataclass
class OrchestratorResult:
    """One assistant turn (§5 sequence diagram output)."""

    reply_text: str
    citation_url: str | None
    route: RouteKind
    scheme_id_filtered: str | None
    retrieved_chunks: list[RetrievedChunk] = field(default_factory=list)
    last_updated_footer: str | None = None  # "YYYY-MM-DD" from cited chunk metadata
    guardrail_warnings: list[str] = field(default_factory=list)
    evidence_status: str | None = None  # Phase 6 — strong / weak / empty when `amc_nl_retrieval` is used

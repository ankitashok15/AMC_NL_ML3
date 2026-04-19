from amc_nl_retrieval.evidence import EvidenceStatus, assess_evidence, sort_chunks_by_recency
from amc_nl_runtime.models import RetrievedChunk


def _ch(fetched_at: str, dist: float | None) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id="x",
        text="t",
        source_url="https://groww.in/mutual-funds/hdfc-mid-cap-fund-direct-growth",
        scheme_id="hdfc-mid-cap-direct-growth",
        scheme_name="HDFC Mid-Cap Fund – Direct – Growth",
        fetched_at=fetched_at,
        distance=dist,
    )


def test_sort_recency_newest_first():
    a = _ch("2026-01-01T00:00:00Z", 0.1)
    b = _ch("2026-06-01T12:00:00Z", 0.2)
    out = sort_chunks_by_recency([a, b])
    assert out[0].fetched_at.startswith("2026-06")


def test_assess_weak_by_distance(monkeypatch):
    monkeypatch.setenv("AMC_NL_RETRIEVAL_MAX_DIST", "0.3")
    strong = assess_evidence([_ch("2026-01-01", 0.1)])
    weak = assess_evidence([_ch("2026-01-01", 0.99)])
    assert strong == EvidenceStatus.STRONG
    assert weak == EvidenceStatus.WEAK


def test_assess_empty():
    assert assess_evidence([]) == EvidenceStatus.EMPTY

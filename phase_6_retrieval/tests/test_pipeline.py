"""Pipeline unit tests with mocked Chroma."""

from __future__ import annotations

from unittest.mock import patch

from amc_nl_retrieval.evidence import EvidenceStatus
from amc_nl_retrieval.pipeline import retrieve_for_turn
from amc_nl_runtime.models import RetrievedChunk


def _fake_chunks():
    return [
        RetrievedChunk(
            chunk_id="c1",
            text="Expense ratio details here " * 5,
            source_url="https://groww.in/mutual-funds/hdfc-mid-cap-fund-direct-growth",
            scheme_id="hdfc-mid-cap-direct-growth",
            scheme_name="HDFC Mid-Cap Fund – Direct – Growth",
            fetched_at="2026-04-01T10:00:00Z",
            distance=0.15,
        ),
        RetrievedChunk(
            chunk_id="c2",
            text="Other chunk",
            source_url="https://groww.in/mutual-funds/hdfc-mid-cap-fund-direct-growth",
            scheme_id="hdfc-mid-cap-direct-growth",
            scheme_name="HDFC Mid-Cap Fund – Direct – Growth",
            fetched_at="2026-03-01T10:00:00Z",
            distance=0.25,
        ),
    ]


@patch("amc_nl_retrieval.pipeline.retrieve_chunks")
def test_pipeline_returns_packed(mock_rc, monkeypatch):
    monkeypatch.setenv("AMC_NL_RERANK", "0")
    mock_rc.return_value = _fake_chunks()

    chunks, status = retrieve_for_turn("expense ratio for mid-cap", "hdfc-mid-cap-direct-growth")

    assert status == EvidenceStatus.STRONG
    assert len(chunks) <= 5
    mock_rc.assert_called_once()

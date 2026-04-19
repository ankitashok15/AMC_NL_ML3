"""Orchestrator with mocked retrieval + generation."""

from __future__ import annotations

from unittest.mock import patch

from amc_nl_runtime.models import RetrievedChunk, RouteKind
from amc_nl_runtime.orchestrator import Orchestrator, _PHASE9_PRIVACY
from amc_nl_runtime.session import SessionStore

import pytest


def _chunk() -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id="abc",
        text="Expense ratio is 0.54% as per factsheet.",
        source_url="https://groww.in/mutual-funds/hdfc-mid-cap-fund-direct-growth",
        scheme_id="hdfc-mid-cap-direct-growth",
        scheme_name="HDFC Mid-Cap Fund – Direct – Growth",
        fetched_at="2026-04-01T12:00:00Z",
        distance=0.1,
    )


@patch("amc_nl_runtime.orchestrator.generate_json_answer")
@patch("amc_nl_runtime.retriever.retrieve_chunks")
def test_factual_with_llm(mock_retrieve, mock_gen):
    mock_retrieve.return_value = [_chunk()]
    mock_gen.return_value = {
        "answer_sentences": ["The expense ratio is published on the scheme page."],
        "citation_url": "https://groww.in/mutual-funds/hdfc-mid-cap-fund-direct-growth",
    }

    o = Orchestrator(SessionStore())
    r = o.handle_turn("t1", "expense ratio for HDFC Mid-Cap")

    assert r.route == RouteKind.FACTUAL
    assert r.citation_url and "groww.in" in r.citation_url
    assert "Last updated from sources" in r.reply_text


def test_advisory_no_retrieval():
    o = Orchestrator(SessionStore())
    r = o.handle_turn("t2", "Should I invest all savings in mid-cap funds?")

    assert r.route == RouteKind.ADVISORY
    assert r.retrieved_chunks == []


@pytest.mark.skipif(not _PHASE9_PRIVACY, reason="phase_9_privacy package not installed")
def test_privacy_strict_blocks_pan_before_pipeline():
    o = Orchestrator(SessionStore())
    r = o.handle_turn("t-privacy", "My PAN is ABCDE1234F — what is the expense ratio?")

    assert "ABCDE1234F" not in r.reply_text
    assert ("privacy" in r.reply_text.lower() or "should not share" in r.reply_text.lower())

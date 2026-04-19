"""Guardrails."""

from __future__ import annotations

from amc_nl_runtime.guardrails import validate_reply


def test_three_sentence_cap():
    body = "One. Two. Three."
    w = validate_reply(
        body,
        "https://groww.in/mutual-funds/hdfc-mid-cap-fund-direct-growth",
        footer_line="Last updated from sources: 2026-01-01",
    )
    assert "body_exceeds_three_sentences" not in w


def test_too_many_sentences():
    body = "One. Two. Three. Four."
    w = validate_reply(
        body,
        "https://groww.in/mutual-funds/hdfc-mid-cap-fund-direct-growth",
        footer_line="Last updated from sources: 2026-01-01",
    )
    assert "body_exceeds_three_sentences" in w


def test_advisory_language_flag():
    w = validate_reply(
        "I recommend you invest now.",
        "https://groww.in/mutual-funds/hdfc-mid-cap-fund-direct-growth",
        footer_line="Last updated from sources: 2026-01-01",
    )
    assert "forbidden_advisory_language" in w

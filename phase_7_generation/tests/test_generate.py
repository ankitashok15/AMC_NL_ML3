"""Generation provider dispatch (mocked HTTP)."""

from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import httpx

from amc_nl_generation.generate import generate_json_answer
from amc_nl_runtime.models import RetrievedChunk


def _chunk():
    return RetrievedChunk(
        chunk_id="id1",
        text="Minimum SIP is Rs. 500.",
        source_url="https://groww.in/mutual-funds/hdfc-mid-cap-fund-direct-growth",
        scheme_id="hdfc-mid-cap-direct-growth",
        scheme_name="HDFC Mid-Cap",
        fetched_at="2026-04-01T12:00:00Z",
        distance=0.2,
    )


def _fake_response(content_obj: dict) -> MagicMock:
    r = MagicMock(spec=httpx.Response)
    r.status_code = 200
    r.raise_for_status = MagicMock()
    r.json.return_value = {
        "choices": [{"message": {"content": json.dumps(content_obj)}}],
    }
    return r


@patch.dict("os.environ", {"AMC_NL_LLM_PROVIDER": "groq", "GROQ_API_KEY": "gk-test"}, clear=False)
@patch("amc_nl_generation.generate.httpx.Client")
def test_groq_path(mock_client_cls, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    mock_client = MagicMock()
    mock_client_cls.return_value.__enter__.return_value = mock_client
    mock_client.post.return_value = _fake_response(
        {
            "answer_sentences": ["Minimum SIP amount is stated on the scheme page."],
            "citation_url": "https://groww.in/mutual-funds/hdfc-mid-cap-fund-direct-growth",
        },
    )

    out = generate_json_answer("sip minimum", [_chunk()])
    assert out["citation_url"].startswith("https://groww.in/")
    mock_client.post.assert_called_once()
    args, kwargs = mock_client.post.call_args
    assert "groq.com" in args[0]


@patch.dict("os.environ", {"AMC_NL_LLM_PROVIDER": "openai", "OPENAI_API_KEY": "sk-test"}, clear=False)
@patch("amc_nl_generation.generate.httpx.Client")
def test_openai_path(mock_client_cls, monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)

    mock_client = MagicMock()
    mock_client_cls.return_value.__enter__.return_value = mock_client
    mock_client.post.return_value = _fake_response(
        {"answer_sentences": ["Answer."], "citation_url": "https://groww.in/mutual-funds/hdfc-mid-cap-fund-direct-growth"},
    )

    out = generate_json_answer("test", [_chunk()])
    assert out["answer_sentences"][0] == "Answer."
    mock_client.post.assert_called_once()
    args, kwargs = mock_client.post.call_args
    assert "api.openai.com" in args[0]


def test_missing_keys_returns_none(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("AMC_NL_LLM_PROVIDER", "groq")

    assert generate_json_answer("x", []) is None

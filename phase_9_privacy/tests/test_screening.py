import os

import pytest

from amc_nl_privacy.screening import privacy_strict, screen_incoming_message


def test_strict_blocks_pii(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AMC_NL_PRIVACY_STRICT", "1")
    allowed, reason, text = screen_incoming_message("My PAN is ABCDE1234F")
    assert allowed is False
    assert reason == "privacy_sensitive_input"
    assert text == ""


def test_non_strict_redacts(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AMC_NL_PRIVACY_STRICT", "0")
    allowed, reason, text = screen_incoming_message("My PAN is ABCDE1234F")
    assert allowed is True
    assert reason is None
    assert "PAN redacted" in text or "[PAN redacted]" in text


def test_privacy_strict_helper(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("AMC_NL_PRIVACY_STRICT", raising=False)
    assert privacy_strict() is True
    monkeypatch.setenv("AMC_NL_PRIVACY_STRICT", "0")
    assert privacy_strict() is False

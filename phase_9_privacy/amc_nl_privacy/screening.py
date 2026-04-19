"""API / orchestrator boundary: reject or redact sensitive user input."""

from __future__ import annotations

import os

from .messages import PRIVACY_BLOCKED_MESSAGE, privacy_redacted_notice
from .patterns import detect_sensitive_codes
from .redaction import redact_all


def privacy_strict() -> bool:
    return os.environ.get("AMC_NL_PRIVACY_STRICT", "1").strip().lower() not in (
        "0",
        "false",
        "no",
        "off",
    )


def screen_incoming_message(text: str) -> tuple[bool, str | None, str]:
    """
    Returns ``(allowed, block_reason_or_none, text_for_pipeline)``.

    - **Strict** (default): if sensitive patterns found → not allowed, empty text, reason ``privacy_sensitive_input``.
    - **Non-strict**: redact patterns and optionally prepend a short notice if anything was removed.
    """
    raw = text or ""
    codes = detect_sensitive_codes(raw)

    if not codes:
        return True, None, raw

    if privacy_strict():
        return False, "privacy_sensitive_input", ""

    redacted = redact_all(raw)
    notice = privacy_redacted_notice() if redacted != raw else ""
    use = f"{notice}\n{redacted}".strip() if notice else redacted
    return True, None, use


def refusal_payload_for_privacy() -> tuple[str, str]:
    """Body line and a single safe citation (AMFI education) for hard block."""
    from amc_nl_runtime.config import EDUCATIONAL_URLS

    return PRIVACY_BLOCKED_MESSAGE, EDUCATIONAL_URLS[0]

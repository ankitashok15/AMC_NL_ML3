"""§9-aligned lightweight pattern hints (reject/strip at API boundary).

When Phase 9 ``amc_nl_privacy`` is installed, delegates to canonical patterns/redaction there.
"""

from __future__ import annotations

import re

try:
    from amc_nl_privacy.patterns import detect_sensitive_codes
    from amc_nl_privacy.redaction import redact_all as _redact_all
except ImportError:
    detect_sensitive_codes = None
    _redact_all = None

# Fallback when Phase 9 is not installed (standalone Phase 8 tests / minimal installs).
_PAN_LIKE = re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b", re.I)
_PHONE_LIKE = re.compile(r"\+91[\s\-]?[6-9]\d{9}(?!\d)|(?<!\d)[6-9]\d{9}(?!\d)")
_AADHAAR_LIKE = re.compile(r"\b\d{4}[\s\-]?\d{4}[\s\-]?\d{4}\b")

# Legacy code names expected by callers (e.g. tests).
_P9_TO_LEGACY = {
    "pan_like": "possible_pan_like",
    "aadhaar_like": "possible_aadhaar_like",
    "phone_like": "possible_phone_like",
    "email_like": "possible_email_like",
    "otp_like": "possible_otp_like",
    "long_digit_run": "possible_long_digit_run",
}


def scan_for_pii_patterns(text: str) -> list[str]:
    """Returns warning codes only — does not modify ``text``."""
    if detect_sensitive_codes is not None:
        return [_P9_TO_LEGACY.get(c, c) for c in detect_sensitive_codes(text)]
    out: list[str] = []
    if not text:
        return out
    if _PAN_LIKE.search(text):
        out.append("possible_pan_like")
    if _AADHAAR_LIKE.search(text):
        out.append("possible_aadhaar_like")
    if _PHONE_LIKE.search(text):
        out.append("possible_phone_like")
    return out


def strip_sensitive_patterns(text: str) -> str:
    """Best-effort redaction for logs or safe refusal paths."""
    if _redact_all is not None:
        return _redact_all(text)
    if not text:
        return text
    t = _PAN_LIKE.sub("[PAN redacted]", text)
    t = _AADHAAR_LIKE.sub("[ID redacted]", t)
    t = _PHONE_LIKE.sub("[phone redacted]", t)
    return t

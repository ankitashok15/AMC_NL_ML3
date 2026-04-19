"""Sensitive pattern detectors (reject / redact before model or logs)."""

from __future__ import annotations

import re

# PAN (simplified Indian format)
PAN_LIKE = re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b", re.I)
# Aadhaar 12 digits often grouped — exclude runs immediately after +91 (would false-match Indian mobiles).
AADHAAR_LIKE = re.compile(
    r"(?<![+\d])(?<!\+\d\d)\d{4}[\s\-]?\d{4}[\s\-]?\d{4}\b"
)
# Indian mobile (+91 optional). ``\b`` cannot sit between ``91`` and the local first digit — use two branches.
PHONE_LIKE = re.compile(r"\+91[\s\-]?[6-9]\d{9}(?!\d)|(?<!\d)[6-9]\d{9}(?!\d)")
# Email
EMAIL_LIKE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
# 6-digit OTP commonly quoted alone
OTP_LIKE = re.compile(r"\b(?:OTP|otp|code)[\s:]*[:\-]?\s*(\d{4,8})\b|[\s:]\s*(\d{6})\s*$")
# Generic 16–19 digit card/account run (spacing allowed)
CARD_OR_ACCOUNT_RUN = re.compile(r"\b(?:\d[\s\-]?){15,18}\d\b")

SENSITIVE_CODES = frozenset(
    {
        "pan_like",
        "aadhaar_like",
        "phone_like",
        "email_like",
        "otp_like",
        "long_digit_run",
    },
)


def detect_sensitive_codes(text: str) -> list[str]:
    """Ordered list of codes (stable set for tests)."""
    if not text:
        return []
    found: set[str] = set()
    if PAN_LIKE.search(text):
        found.add("pan_like")
    if AADHAAR_LIKE.search(text):
        found.add("aadhaar_like")
    if PHONE_LIKE.search(text):
        found.add("phone_like")
    if EMAIL_LIKE.search(text):
        found.add("email_like")
    if OTP_LIKE.search(text):
        found.add("otp_like")
    if CARD_OR_ACCOUNT_RUN.search(text):
        found.add("long_digit_run")
    return sorted(found)

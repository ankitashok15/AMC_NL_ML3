"""Strip or mask patterns for storage and logs."""

from __future__ import annotations

from . import patterns as _patterns


def redact_all(text: str) -> str:
    """Apply all masks sequentially (best-effort). Placeholders align with Phase 8 ``pii.strip`` naming."""
    if not text:
        return text
    t = _patterns.PAN_LIKE.sub("[PAN redacted]", text)
    t = _patterns.AADHAAR_LIKE.sub("[ID redacted]", t)
    t = _patterns.PHONE_LIKE.sub("[phone redacted]", t)
    t = _patterns.EMAIL_LIKE.sub("[email redacted]", t)
    t = _patterns.CARD_OR_ACCOUNT_RUN.sub("[account digits redacted]", t)
    return t


def redact_for_logging(text: str | None, *, log_user_content_allowed: bool) -> str | None:
    """If logging user content is disallowed (default §9), redact aggressively."""
    if text is None:
        return None
    if log_user_content_allowed:
        return text
    return redact_all(text)

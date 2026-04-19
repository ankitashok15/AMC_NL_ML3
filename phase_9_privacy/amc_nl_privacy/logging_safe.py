"""Structured metadata logging without user/assistant message bodies (§9)."""

from __future__ import annotations

import logging
import os
from typing import Any

logger = logging.getLogger("amc_nl.privacy")


def log_user_content_allowed() -> bool:
    return os.environ.get("AMC_NL_LOG_USER_CONTENT", "0").strip().lower() in (
        "1",
        "true",
        "yes",
        "on",
    )


def log_turn_metadata(
    *,
    route: str,
    latency_ms: float | None = None,
    error: str | None = None,
    thread_id: str | None = None,
    evidence_status: str | None = None,
    guardrail_warnings_count: int | None = None,
    extra: dict[str, Any] | None = None,
) -> None:
    """
    Emit one log line with **no** chat content. Suitable for production §9 compliance.
    """
    payload: dict[str, Any] = {
        "event": "turn_complete",
        "route": route,
    }
    if latency_ms is not None:
        payload["latency_ms"] = round(latency_ms, 2)
    if error:
        payload["error"] = error[:500]
    if thread_id:
        payload["thread_id"] = thread_id[:36]
    if evidence_status:
        payload["evidence_status"] = evidence_status
    if guardrail_warnings_count is not None:
        payload["guardrail_warnings_count"] = guardrail_warnings_count
    if extra:
        for k, v in extra.items():
            if k in ("user_message", "assistant_message", "message", "content"):
                continue
            payload[k] = v
    logger.info("%s", payload)

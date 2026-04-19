"""Optional one-shot repair generation (§8 \"On failure\")."""

from __future__ import annotations

import logging
import os

logger = logging.getLogger(__name__)


def repair_enabled() -> bool:
    return os.environ.get("AMC_NL_GUARDRAIL_REPAIR", "0").strip().lower() in (
        "1",
        "true",
        "yes",
    )


def maybe_repair_generation(
    user_message: str,
    chunks,
    *,
    history_snippet: str,
    validation_warnings: list[str],
):
    """
    Calls Phase 7 generation once with validation hints baked into the user message.
    Returns the same shape as ``generate_json_answer`` (dict or None).
    """
    if not repair_enabled() or not validation_warnings:
        return None
    try:
        from amc_nl_generation.generate import generate_json_answer
    except ImportError:
        logger.info("Guardrail repair skipped: amc_nl_generation not installed")
        return None

    hint = (
        "\n\n[Regenerate: previous draft failed checks: "
        + "; ".join(validation_warnings)
        + ". Output strict JSON with answer_sentences (max 3) and citation_url from context only.]"
    )
    return generate_json_answer(
        user_message + hint,
        chunks,
        history_snippet=history_snippet,
    )

"""Orchestrator hook: validate → optional repair → safe fallback."""

from __future__ import annotations

from amc_nl_guardrails.fallback import assemble_reply, safe_fallback_bundle
from amc_nl_guardrails.repair import maybe_repair_generation
from amc_nl_guardrails.validation import validate_reply
from amc_nl_runtime.generation import format_footer
from amc_nl_runtime.models import RetrievedChunk
from amc_nl_runtime.routing import default_scheme_page_url


def post_process_factual_answer(
    *,
    body: str,
    citation_url: str,
    footer_line: str,
    user_message: str,
    chunks: list[RetrievedChunk],
    history_snippet: str,
    initial_warnings: list[str],
    scheme_id_hint: str | None,
) -> tuple[str, str, str, str, list[str]]:
    """
    Returns ``(body, citation_url, footer_line, full_reply_text, warnings)``.

    If ``initial_warnings`` is empty, returns assembled reply unchanged.
    Otherwise tries one repair generation (when enabled), re-validates, then falls back safely.
    """
    warns = list(initial_warnings)

    def pack(b: str, cite: str, foot: str) -> str:
        return assemble_reply(b, cite, foot)

    if not warns:
        return body, citation_url, footer_line, pack(body, citation_url, footer_line), warns

    gen2 = maybe_repair_generation(
        user_message,
        chunks,
        history_snippet=history_snippet,
        validation_warnings=warns,
    )

    if gen2:
        sentences = gen2.get("answer_sentences") or []
        cite2 = (gen2.get("citation_url") or "").strip()
        body2 = " ".join(sentences[:3]).strip()
        cited_chunk = None
        for ch in chunks:
            if ch.source_url == cite2:
                cited_chunk = ch
                break
        if cited_chunk is None and chunks:
            cited_chunk = chunks[0]
            cite2 = cited_chunk.source_url
        foot2 = format_footer(cited_chunk.fetched_at if cited_chunk else None)
        warns2 = validate_reply(body2, cite2 or None, footer_line=foot2)
        if not warns2:
            return body2, cite2, foot2, pack(body2, cite2, foot2), warns2

    fb_body, fb_cite, fb_foot = safe_fallback_bundle(
        citation_url=default_scheme_page_url(scheme_id_hint),
    )
    full = pack(fb_body, fb_cite, fb_foot)
    merged = warns + ["guardrail_safe_fallback"]
    return fb_body, fb_cite, fb_foot, full, merged

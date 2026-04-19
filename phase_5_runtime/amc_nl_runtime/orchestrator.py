"""§5 pipeline — router → retrieval → generation → guardrails."""

from __future__ import annotations

from amc_nl_runtime.config import (
    REFUSAL_ADVISORY,
    REFUSAL_GENERATION_UNAVAILABLE,
    REFUSAL_PERFORMANCE,
)
from amc_nl_runtime.generation import format_footer, generate_json_answer
from amc_nl_runtime.guardrails import validate_reply
from amc_nl_runtime.models import OrchestratorResult, RouteKind
from amc_nl_runtime.retriever import retrieve_chunks
from amc_nl_runtime.routing import (
    classify_route,
    default_scheme_page_url,
    resolve_scheme_hint,
)
from amc_nl_runtime.session import SessionStore

try:
    from amc_nl_privacy.screening import refusal_payload_for_privacy, screen_incoming_message

    _PHASE9_PRIVACY = True
except ImportError:
    _PHASE9_PRIVACY = False
    screen_incoming_message = None  # type: ignore[misc, assignment]
    refusal_payload_for_privacy = None  # type: ignore[misc, assignment]

try:
    from amc_nl_retrieval.evidence import ABSTAIN_EMPTY, ABSTAIN_WEAK_EVIDENCE, EvidenceStatus as EvidenceStatusP6
    from amc_nl_retrieval.pipeline import retrieve_for_turn

    _PHASE6_RETRIEVAL = True
except ImportError:
    _PHASE6_RETRIEVAL = False
    retrieve_for_turn = None  # type: ignore[misc, assignment]
    EvidenceStatusP6 = None  # type: ignore[misc, assignment]
    ABSTAIN_WEAK_EVIDENCE = (
        "The curated HDFC Groww pages do not contain a sufficiently specific or confident match "
        "for this question in our index. Refer to the official scheme page below rather than guessing."
    )
    ABSTAIN_EMPTY = (
        "I could not find matching passages in the curated HDFC Groww corpus for this query. "
        "Try rephrasing with a scheme name or check the official scheme page."
    )


def _history_snippet(store: SessionStore, thread_id: str) -> str:
    turns = store.history(thread_id)[:-1]  # exclude latest user line already appended?
    lines = []
    for t in turns[-6:]:
        lines.append(f"{t.role}: {t.content[:500]}")
    return "\n".join(lines)


class Orchestrator:
    def __init__(self, sessions: SessionStore | None = None) -> None:
        self.sessions = sessions or SessionStore()

    def handle_turn(self, thread_id: str, user_message: str) -> OrchestratorResult:
        effective_user_message = user_message
        if _PHASE9_PRIVACY and screen_incoming_message is not None:
            allowed, _reason, screened = screen_incoming_message(user_message)
            if not allowed and refusal_payload_for_privacy is not None:
                body, cite = refusal_payload_for_privacy()
                foot = format_footer(None)
                text = f"{body}\n\n{cite}\n\n{foot}"
                self.sessions.append(thread_id, "assistant", text)
                return OrchestratorResult(
                    reply_text=text,
                    citation_url=cite,
                    route=classify_route(screened or ""),
                    scheme_id_filtered=resolve_scheme_hint(screened or ""),
                    guardrail_warnings=validate_reply(
                        body,
                        cite,
                        footer_line=foot,
                        allow_educational=True,
                        skip_sentence_cap=True,
                    ),
                )
            effective_user_message = screened

        route = classify_route(effective_user_message)

        hint_scheme = resolve_scheme_hint(effective_user_message)

        self.sessions.append(thread_id, "user", effective_user_message)

        if route == RouteKind.ADVISORY:
            cite = default_scheme_page_url(hint_scheme)
            foot = format_footer(None)
            text = f"{REFUSAL_ADVISORY}\n\n{cite}\n\n{foot}"
            self.sessions.append(thread_id, "assistant", text)
            return OrchestratorResult(
                reply_text=text,
                citation_url=cite,
                route=route,
                scheme_id_filtered=hint_scheme,
                last_updated_footer=foot.split(":")[-1].strip(),
                guardrail_warnings=validate_reply(
                    REFUSAL_ADVISORY,
                    cite,
                    footer_line=foot,
                    allow_educational=True,
                    skip_sentence_cap=True,
                ),
            )

        if route == RouteKind.PERFORMANCE_QUERY:
            cite = default_scheme_page_url(hint_scheme)
            foot = format_footer(None)
            body = f"{REFUSAL_PERFORMANCE}"
            text = f"{body}\n\n{cite}\n\n{foot}"
            self.sessions.append(thread_id, "assistant", text)
            return OrchestratorResult(
                reply_text=text,
                citation_url=cite,
                route=route,
                scheme_id_filtered=hint_scheme,
                last_updated_footer=foot.split(":")[-1].strip(),
                guardrail_warnings=validate_reply(
                    body,
                    cite,
                    footer_line=foot,
                    allow_educational=True,
                    skip_sentence_cap=True,
                ),
            )

        # FACTUAL → Phase 6 pipeline (§6) when `amc_nl_retrieval` is installed, else legacy retrieve
        ev_status = None
        try:
            if _PHASE6_RETRIEVAL and retrieve_for_turn is not None:
                chunks, ev_status = retrieve_for_turn(effective_user_message, hint_scheme)
            else:
                chunks = retrieve_chunks(effective_user_message, scheme_id=hint_scheme, top_k=8)
        except Exception:
            cite = default_scheme_page_url(hint_scheme)
            foot = format_footer(None)
            body = (
                "Vector retrieval is unavailable. Verify CHROMA_API_KEY, CHROMA_TENANT, "
                "CHROMA_DATABASE, and that the collection exists on Try Chroma."
            )
            text = f"{body}\n\n{cite}\n\n{foot}"
            self.sessions.append(thread_id, "assistant", text)
            return OrchestratorResult(
                reply_text=text,
                citation_url=cite,
                route=route,
                scheme_id_filtered=hint_scheme,
                guardrail_warnings=validate_reply(
                    body,
                    cite,
                    footer_line=foot,
                    skip_sentence_cap=True,
                ),
            )

        if (
            _PHASE6_RETRIEVAL
            and EvidenceStatusP6 is not None
            and ev_status == EvidenceStatusP6.WEAK
        ):
            cite = default_scheme_page_url(hint_scheme)
            foot = format_footer(None)
            text = f"{ABSTAIN_WEAK_EVIDENCE}\n\n{cite}\n\n{foot}"
            self.sessions.append(thread_id, "assistant", text)
            return OrchestratorResult(
                reply_text=text,
                citation_url=cite,
                route=route,
                scheme_id_filtered=hint_scheme,
                retrieved_chunks=chunks,
                evidence_status="weak",
                last_updated_footer=foot.split(":")[-1].strip(),
                guardrail_warnings=validate_reply(
                    ABSTAIN_WEAK_EVIDENCE,
                    cite,
                    footer_line=foot,
                    skip_sentence_cap=True,
                ),
            )

        chunk_ids = [c.chunk_id for c in chunks]
        self.sessions.set_last_chunk_ids(thread_id, chunk_ids)

        hist = _history_snippet(self.sessions, thread_id)
        gen = generate_json_answer(effective_user_message, chunks, history_snippet=hist)

        ev_label = ev_status.value if ev_status is not None else None

        if gen is None:
            if not chunks:
                cite = default_scheme_page_url(hint_scheme)
                foot = format_footer(None)
                body = ABSTAIN_EMPTY
                text = f"{body}\n\n{cite}\n\n{foot}"
                self.sessions.append(thread_id, "assistant", text)
                return OrchestratorResult(
                    reply_text=text,
                    citation_url=cite,
                    route=route,
                    scheme_id_filtered=hint_scheme,
                    evidence_status=ev_label or "empty",
                    guardrail_warnings=validate_reply(body, cite, footer_line=foot),
                )

            cite = chunks[0].source_url
            fetched = chunks[0].fetched_at
            foot = format_footer(fetched)
            body = REFUSAL_GENERATION_UNAVAILABLE
            text = f"{body}\n\n{cite}\n\n{foot}"
            self.sessions.append(thread_id, "assistant", text)
            return OrchestratorResult(
                reply_text=text,
                citation_url=cite,
                route=route,
                scheme_id_filtered=hint_scheme,
                retrieved_chunks=chunks,
                last_updated_footer=foot.split(":")[-1].strip(),
                evidence_status=ev_label,
                guardrail_warnings=validate_reply(body, cite, footer_line=foot),
            )

        sentences = gen.get("answer_sentences") or []
        cite = gen.get("citation_url") or ""
        body = " ".join(sentences[:3]).strip()
        if not body and chunks:
            body = chunks[0].text[:400].strip()
            if len(chunks[0].text) > 400:
                body += "…"

        cited_chunk = None
        for ch in chunks:
            if ch.source_url == cite:
                cited_chunk = ch
                break
        if cited_chunk is None and chunks:
            cited_chunk = chunks[0]
            cite = cited_chunk.source_url

        foot = format_footer(cited_chunk.fetched_at if cited_chunk else None)
        warns = validate_reply(body, cite, footer_line=foot)

        try:
            from amc_nl_guardrails.pipeline import post_process_factual_answer

            body, cite, foot, text, warns = post_process_factual_answer(
                body=body,
                citation_url=cite,
                footer_line=foot,
                user_message=effective_user_message,
                chunks=chunks,
                history_snippet=hist,
                initial_warnings=warns,
                scheme_id_hint=hint_scheme,
            )
        except ImportError:
            text = f"{body}\n\n{cite}\n\n{foot}"

        self.sessions.append(thread_id, "assistant", text)

        return OrchestratorResult(
            reply_text=text,
            citation_url=cite or None,
            route=route,
            scheme_id_filtered=hint_scheme,
            retrieved_chunks=chunks,
            last_updated_footer=foot.split(":")[-1].strip(),
            evidence_status=ev_label or ("strong" if _PHASE6_RETRIEVAL else None),
            guardrail_warnings=warns,
        )

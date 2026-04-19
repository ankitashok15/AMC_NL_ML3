"""Map orchestrator results to API-safe JSON (no heavy chunk payloads by default)."""

from __future__ import annotations

from amc_nl_runtime.models import ChatTurn, OrchestratorResult, RetrievedChunk


def orchestrator_to_json(r: OrchestratorResult, *, include_chunk_previews: bool = False) -> dict:
    out: dict = {
        "reply_text": r.reply_text,
        "citation_url": r.citation_url,
        "route": r.route.value,
        "scheme_id_filtered": r.scheme_id_filtered,
        "guardrail_warnings": list(r.guardrail_warnings),
        "evidence_status": r.evidence_status,
        "last_updated_footer": r.last_updated_footer,
        "retrieved_chunk_count": len(r.retrieved_chunks),
    }
    if include_chunk_previews and r.retrieved_chunks:
        out["retrieved_chunks"] = [_chunk_preview(c) for c in r.retrieved_chunks[:12]]
    return out


def _chunk_preview(c: RetrievedChunk) -> dict:
    return {
        "chunk_id": c.chunk_id,
        "source_url": c.source_url,
        "scheme_id": c.scheme_id,
        "distance": c.distance,
    }


def turns_to_json(turns: list[ChatTurn]) -> list[dict]:
    return [{"role": t.role, "content": t.content} for t in turns]

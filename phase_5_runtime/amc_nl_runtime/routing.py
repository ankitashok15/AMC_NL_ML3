"""§5.2 — query routing (rules + keywords; swap for LLM classifier later)."""

from __future__ import annotations

import re

from amc_nl_runtime.config import SCHEME_ALIASES
from amc_nl_runtime.corpus import CORPUS, SchemeDocument
from amc_nl_runtime.models import RouteKind


_ADVISORY_PATTERNS = re.compile(
    r"\b(should i|must i|which (fund|scheme) is best|better than|recommend|invest in|buy or sell"
    r"|allocate|sip in which|your (pick|opinion))\b",
    re.I,
)

_PERFORMANCE_PATTERNS = re.compile(
    r"\b(returns?\b|cagr|performance|beat the market|past (returns?|performance)|how much .* (earn|gain|return)"
    r"|will it (double|grow))\b",
    re.I,
)


def classify_route(message: str) -> RouteKind:
    """§5.2 — classify before retrieval."""
    text = message.strip()
    if not text:
        return RouteKind.OUT_OF_CORPUS

    if _ADVISORY_PATTERNS.search(text):
        return RouteKind.ADVISORY

    if _PERFORMANCE_PATTERNS.search(text):
        return RouteKind.PERFORMANCE_QUERY

    return RouteKind.FACTUAL


def resolve_scheme_hint(message: str) -> str | None:
    """
    §6.1 — map user text to scheme_id using aliases and scheme names.
    Returns None if ambiguous / unknown (caller may still run unfiltered retrieval).
    """
    lower = message.lower()

    # Aliases table
    for phrase, sid in sorted(SCHEME_ALIASES.items(), key=lambda x: -len(x[0])):
        if phrase in lower:
            return sid

    # Scheme name / url substring match
    for doc in CORPUS:
        slug = doc.scheme_id.replace("-", " ")
        if slug in lower or doc.scheme_name.lower()[:40] in lower:
            return doc.scheme_id
        if "groww.in" in lower and doc.scheme_id.split("-")[1] in lower:
            return doc.scheme_id

    return None


def default_scheme_page_url(scheme_id: str | None) -> str | None:
    if not scheme_id:
        return CORPUS[0].source_url if CORPUS else None
    by_id = {d.scheme_id: d for d in CORPUS}
    return by_id.get(scheme_id, CORPUS[0]).source_url if CORPUS else None


def scheme_document(scheme_id: str) -> SchemeDocument | None:
    for d in CORPUS:
        if d.scheme_id == scheme_id:
            return d
    return None

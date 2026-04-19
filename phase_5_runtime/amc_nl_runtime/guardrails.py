"""§8 — post-generation validation (delegates to Phase 8 when installed)."""

from __future__ import annotations

import re

from amc_nl_runtime.config import EDUCATIONAL_URLS
from amc_nl_runtime.corpus import corpus_urls_allowlist


def _legacy_validate_reply(
    body: str,
    citation_url: str | None,
    *,
    footer_line: str | None,
    allow_educational: bool = False,
    skip_sentence_cap: bool = False,
) -> list[str]:
    warnings: list[str] = []

    def _sentence_count(s: str) -> int:
        text = s.strip()
        if not text:
            return 0
        parts = re.split(r"(?<=[.!?])\s+", text)
        return len([p for p in parts if p.strip()])

    if not skip_sentence_cap and _sentence_count(body) > 3:
        warnings.append("body_exceeds_three_sentences")

    allow = corpus_urls_allowlist()
    if allow_educational:
        allow = allow | set(EDUCATIONAL_URLS)

    if citation_url:
        if citation_url not in allow and not allow_educational:
            if not citation_url.startswith("https://groww.in/mutual-funds/"):
                warnings.append("citation_not_allowlisted")
    else:
        warnings.append("missing_citation")

    if footer_line:
        if "Last updated from sources:" not in footer_line:
            warnings.append("footer_missing_marker")
    else:
        warnings.append("missing_footer")

    advisory_pat = re.compile(
        r"\b(i recommend|you should invest|best fund|better than (any|other)|allocate (?:your|more))\b",
        re.I,
    )
    if advisory_pat.search(body):
        warnings.append("forbidden_advisory_language")

    return warnings


try:
    from amc_nl_guardrails.validation import validate_reply
except ImportError:
    validate_reply = _legacy_validate_reply

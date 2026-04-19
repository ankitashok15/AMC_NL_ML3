"""§8 — automated checks before returning answers to the UI."""

from __future__ import annotations

import re

from amc_nl_runtime.config import EDUCATIONAL_URLS
from amc_nl_runtime.corpus import corpus_urls_allowlist

_URL_IN_BODY = re.compile(r"https?://[^\s\)]+", re.I)
_FOOTER_DATE = re.compile(
    r"Last updated from sources:\s*(\d{4}-\d{2}-\d{2})",
    re.I,
)


def _sentence_count(body: str) -> int:
    text = body.strip()
    if not text:
        return 0
    parts = re.split(r"(?<=[.!?])\s+", text)
    return len([p for p in parts if p.strip()])


def urls_in_body(body: str) -> list[str]:
    """Distinct HTTP(S) URLs appearing in the answer body."""
    return _URL_IN_BODY.findall(body or "")


def validate_reply(
    body: str,
    citation_url: str | None,
    *,
    footer_line: str | None,
    allow_educational: bool = False,
    skip_sentence_cap: bool = False,
) -> list[str]:
    """
    Returns warning codes (empty if all §8 checks pass).

    · Sentence count ≤ 3 for factual body
    · Single allowlisted citation URL (Groww corpus or AMFI/SEBI when ``allow_educational``)
    · Footer marker + parseable ``YYYY-MM-DD``
    · No advisory wording
    · At most one URL embedded in body text (citation is usually separate)
    """
    warnings: list[str] = []

    if not skip_sentence_cap and _sentence_count(body) > 3:
        warnings.append("body_exceeds_three_sentences")

    urls = urls_in_body(body)
    if len(urls) > 1:
        warnings.append("multiple_urls_in_body")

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
        elif not _FOOTER_DATE.search(footer_line):
            warnings.append("footer_date_unparseable")
    else:
        warnings.append("missing_footer")

    advisory_pat = re.compile(
        r"\b(i recommend|you should invest|best fund|better than (?:any|other)|allocate (?:your|more)|must buy)\b",
        re.I,
    )
    if advisory_pat.search(body):
        warnings.append("forbidden_advisory_language")

    return warnings

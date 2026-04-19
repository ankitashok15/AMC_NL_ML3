"""Safe refusal when §8 checks still fail after optional repair."""

from __future__ import annotations

from amc_nl_runtime.config import EDUCATIONAL_URLS
from amc_nl_runtime.generation import format_footer


def safe_fallback_bundle(*, citation_url: str | None) -> tuple[str, str, str]:
    """Short body + one allowlisted link + footer (§8 failure path)."""
    body = (
        "This response could not be verified against our facts-only checks. "
        "Use the linked official page or investor education resources—do not rely on unverified numbers here."
    )
    cite = citation_url or EDUCATIONAL_URLS[0]
    foot = format_footer(None)
    return body, cite, foot


def assemble_reply(body: str, citation_url: str, footer_line: str) -> str:
    return f"{body}\n\n{citation_url}\n\n{footer_line}"

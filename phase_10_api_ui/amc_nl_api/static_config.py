"""Static UX copy and corpus-derived config for the Phase 10 UI (`docs/rag-architecture.md` §10)."""

from __future__ import annotations

from amc_nl_runtime.config import EDUCATIONAL_URLS
from amc_nl_runtime.corpus import CORPUS
from amc_nl_runtime.corpus import corpus_urls_allowlist as _urls

DISCLAIMER_SHORT = "Facts-only. No investment advice."

WELCOME_MARKDOWN = (
    "Ask factual questions about the **HDFC schemes** in our curated Groww corpus "
    "(expense ratio, loads, minimums). This assistant does **not** give investment advice."
)


def example_questions() -> list[str]:
    """Three suggested prompts aligned with corpus scheme pages."""
    return [
        "What is the expense ratio for HDFC Mid-Cap Fund Direct Growth?",
        "What exit load applies to HDFC Small Cap Fund Direct Growth?",
        "What is the minimum SIP for HDFC Multi Cap Fund Direct Growth?",
    ]


def build_ui_config() -> dict:
    """Payload for `GET /api/config` and for bootstrapping the static UI."""
    schemes = [
        {
            "scheme_id": d.scheme_id,
            "scheme_name": d.scheme_name,
            "source_url": d.source_url,
            "amc_name": d.amc_name,
        }
        for d in CORPUS
    ]
    amc_name = schemes[0]["amc_name"] if schemes else "HDFC Mutual Fund"
    allowed_hosts = sorted({u.split("//")[-1].split("/")[0] for u in _urls()})
    return {
        "amc_name": amc_name,
        "welcome_markdown": WELCOME_MARKDOWN,
        "disclaimer": DISCLAIMER_SHORT,
        "example_questions": example_questions(),
        "schemes": schemes,
        "educational_urls": list(EDUCATIONAL_URLS),
        "allowlisted_domains": allowed_hosts,
    }

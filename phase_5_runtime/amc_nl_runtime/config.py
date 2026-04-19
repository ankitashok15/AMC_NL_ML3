"""Static config — allowlists, aliases, refusal templates (rag-architecture §6–§8)."""

from __future__ import annotations

# §7.3 / §8 — educational links (refusal path); extend as needed.
EDUCATIONAL_URLS = (
    "https://www.amfiindia.in/investor-knowledge/investor-education",
    "https://www.sebi.gov.in/sebiweb/other/OtherAction.do?doRecognisedFpi=yes&intmId=10",
)

# Normalized substring → scheme_id (§6.1 fund name mapping)
SCHEME_ALIASES: dict[str, str] = {
    "mid-cap": "hdfc-mid-cap-direct-growth",
    "mid cap": "hdfc-mid-cap-direct-growth",
    "small-cap": "hdfc-small-cap-direct-growth",
    "small cap": "hdfc-small-cap-direct-growth",
    "multi-cap": "hdfc-multi-cap-direct-growth",
    "multi cap": "hdfc-multi-cap-direct-growth",
    "large-cap": "hdfc-large-cap-direct-growth",
    "large cap": "hdfc-large-cap-direct-growth",
    "large and mid": "hdfc-large-and-mid-cap-direct-growth",
    "large & mid": "hdfc-large-and-mid-cap-direct-growth",
    "hdfc mid": "hdfc-mid-cap-direct-growth",
    "hdfc small": "hdfc-small-cap-direct-growth",
    "hdfc multi": "hdfc-multi-cap-direct-growth",
    "hdfc large": "hdfc-large-cap-direct-growth",
}

REFUSAL_ADVISORY = (
    "I cannot provide investment advice or recommendations. "
    "For factual scheme details, ask about expense ratio, loads, or minimums on a specific HDFC scheme page. "
    f"Investor education: {EDUCATIONAL_URLS[0]}"
)

REFUSAL_PERFORMANCE = (
    "I cannot calculate or compare investment returns. "
    "For official scheme information, open the scheme's Groww page from our curated corpus. "
    f"General guidance: {EDUCATIONAL_URLS[0]}"
)

REFUSAL_GENERATION_UNAVAILABLE = (
    "Retrieval is available, but text generation is not configured "
    "(set GROQ_API_KEY for default Groq, or AMC_NL_LLM_PROVIDER=openai with OPENAI_API_KEY). "
    "Use the cited Groww scheme page for authoritative numbers."
)

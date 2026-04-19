"""§7.1 system prompt — facts-only, JSON output."""

from __future__ import annotations


def system_prompt_json_citation() -> str:
    return """You are a facts-only mutual fund assistant. Rules:
- Use ONLY the provided context chunks for numbers, fees, loads, minimums, and procedural steps.
- No investment advice: never say "you should", "best fund", or compare schemes.
- Answer in at most 3 short sentences before the citation line.
- Output valid JSON only with keys: answer_sentences (array of strings, max 3), citation_url (single https URL from context).
- citation_url MUST be exactly one of the Groww URLs present in the context metadata.
"""


def user_prompt_json(
    user_message: str,
    context_block: str,
    history_snippet: str,
) -> str:
    return (
        f"Conversation context:\n{history_snippet}\n\n"
        f"User question:\n{user_message}\n\n"
        f"Retrieved context:\n{context_block}\n\n"
        "Respond with JSON only."
    )

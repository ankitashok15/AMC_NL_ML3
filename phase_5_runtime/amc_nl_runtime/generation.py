"""§7 — grounded LLM generation (delegates to Phase 7 when `amc_nl_generation` is installed)."""

from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone

import httpx

from amc_nl_runtime.embedding_config import llm_model_id
from amc_nl_runtime.models import RetrievedChunk

_OPENAI_URL = "https://api.openai.com/v1/chat/completions"


def _legacy_system_prompt() -> str:
    return """You are a facts-only mutual fund assistant. Rules:
- Use ONLY the provided context chunks for numbers, fees, loads, minimums, and procedural steps.
- No investment advice: never say "you should", "best fund", or compare schemes.
- Answer in at most 3 short sentences before the citation line.
- Output valid JSON only with keys: answer_sentences (array of strings, max 3), citation_url (single https URL from context).
- citation_url MUST be exactly one of the Groww URLs present in the context metadata.
"""


def _legacy_generate_json_answer(
    user_message: str,
    context_chunks: list[RetrievedChunk],
    *,
    history_snippet: str = "",
) -> dict | None:
    """OpenAI-only fallback when Phase 7 package is not installed."""
    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not api_key:
        return None

    blocks = []
    for c in context_chunks[:5]:
        blocks.append(
            f"chunk_id={c.chunk_id}\nscheme={c.scheme_name}\nurl={c.source_url}\nfetched_at={c.fetched_at}\n{c.text}"
        )
    ctx = "\n---\n".join(blocks) if blocks else "(no chunks retrieved)"

    messages = [
        {"role": "system", "content": _legacy_system_prompt()},
        {
            "role": "user",
            "content": (
                f"Conversation context:\n{history_snippet}\n\nUser question:\n{user_message}\n\n"
                f"Retrieved context:\n{ctx}\n\nRespond with JSON only."
            ),
        },
    ]

    payload = {
        "model": llm_model_id(),
        "messages": messages,
        "temperature": 0.2,
        "response_format": {"type": "json_object"},
    }

    with httpx.Client(timeout=120.0) as client:
        r = client.post(
            _OPENAI_URL,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            content=json.dumps(payload),
        )
        r.raise_for_status()
        data = r.json()

    content = data["choices"][0]["message"]["content"]
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        return None


try:
    from amc_nl_generation.generate import generate_json_answer
except ImportError:
    generate_json_answer = _legacy_generate_json_answer


def format_footer(fetched_at: str | None) -> str:
    """§7.1 footer line using cited chunk fetched_at."""
    if not fetched_at:
        ts = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    else:
        m = re.match(r"^(\d{4}-\d{2}-\d{2})", fetched_at.strip())
        ts = m.group(1) if m else datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return f"Last updated from sources: {ts}"

"""§7 — JSON-grounded generation via Groq (default) or OpenAI."""

from __future__ import annotations

import json
import logging

import httpx

from amc_nl_generation.config import (
    groq_api_key,
    groq_model_id,
    llm_provider,
    openai_api_key,
    openai_model_id,
)
from amc_nl_generation.prompts import system_prompt_json_citation, user_prompt_json
from amc_nl_runtime.models import RetrievedChunk

logger = logging.getLogger(__name__)

_GROQ_CHAT_URL = "https://api.groq.com/openai/v1/chat/completions"
_OPENAI_CHAT_URL = "https://api.openai.com/v1/chat/completions"


def _build_messages(
    user_message: str,
    context_chunks: list[RetrievedChunk],
    history_snippet: str,
) -> list[dict[str, str]]:
    blocks = []
    for c in context_chunks[:5]:
        blocks.append(
            f"chunk_id={c.chunk_id}\nscheme={c.scheme_name}\nurl={c.source_url}\nfetched_at={c.fetched_at}\n{c.text}"
        )
    ctx = "\n---\n".join(blocks) if blocks else "(no chunks retrieved)"
    user_content = user_prompt_json(user_message, ctx, history_snippet)
    return [
        {"role": "system", "content": system_prompt_json_citation()},
        {"role": "user", "content": user_content},
    ]


def _parse_response_content(data: dict) -> dict | None:
    try:
        content = data["choices"][0]["message"]["content"]
    except (KeyError, IndexError):
        return None
    if not content:
        return None
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        logger.warning("LLM returned non-JSON content")
        return None


def _post_chat(
    *,
    url: str,
    api_key: str,
    model: str,
    messages: list[dict[str, str]],
    json_mode: bool,
) -> dict | None:
    payload: dict = {
        "model": model,
        "messages": messages,
        "temperature": 0.2,
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}

    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}

    with httpx.Client(timeout=120.0) as client:
        r = client.post(url, headers=headers, json=payload)
        if r.status_code == 400 and json_mode:
            logger.info("Retrying chat without json_object (model may not support it)")
            return _post_chat(
                url=url,
                api_key=api_key,
                model=model,
                messages=messages,
                json_mode=False,
            )
        r.raise_for_status()
        return r.json()


def _generate_groq(
    user_message: str,
    context_chunks: list[RetrievedChunk],
    history_snippet: str,
) -> dict | None:
    key = groq_api_key()
    if not key:
        return None
    messages = _build_messages(user_message, context_chunks, history_snippet)
    data = _post_chat(
        url=_GROQ_CHAT_URL,
        api_key=key,
        model=groq_model_id(),
        messages=messages,
        json_mode=True,
    )
    return _parse_response_content(data) if data else None


def _generate_openai(
    user_message: str,
    context_chunks: list[RetrievedChunk],
    history_snippet: str,
) -> dict | None:
    key = openai_api_key()
    if not key:
        return None
    messages = _build_messages(user_message, context_chunks, history_snippet)
    data = _post_chat(
        url=_OPENAI_CHAT_URL,
        api_key=key,
        model=openai_model_id(),
        messages=messages,
        json_mode=True,
    )
    return _parse_response_content(data) if data else None


def generate_json_answer(
    user_message: str,
    context_chunks: list[RetrievedChunk],
    *,
    history_snippet: str = "",
) -> dict | None:
    """
    Returns parsed JSON with ``answer_sentences`` and ``citation_url``, or None if unavailable/failed.
    Provider: ``AMC_NL_LLM_PROVIDER`` — ``groq`` (default) or ``openai``.
    """
    prov = llm_provider()
    if prov == "openai":
        return _generate_openai(user_message, context_chunks, history_snippet)
    if prov in ("groq", "groq.com", ""):
        return _generate_groq(user_message, context_chunks, history_snippet)
    logger.warning("Unknown AMC_NL_LLM_PROVIDER=%s — using groq", prov)
    return _generate_groq(user_message, context_chunks, history_snippet)

"""LLM provider and model selection."""

from __future__ import annotations

import os


def llm_provider() -> str:
    """`groq` (default) or `openai`."""
    return os.environ.get("AMC_NL_LLM_PROVIDER", "groq").strip().lower()


def groq_api_key() -> str | None:
    k = os.environ.get("GROQ_API_KEY", "").strip()
    return k or None


def groq_model_id() -> str:
    return os.environ.get("AMC_NL_GROQ_MODEL", "llama-3.3-70b-versatile").strip()


def openai_api_key() -> str | None:
    k = os.environ.get("OPENAI_API_KEY", "").strip()
    return k or None


def openai_model_id() -> str:
    return os.environ.get("AMC_NL_LLM_MODEL", "gpt-4o-mini").strip()

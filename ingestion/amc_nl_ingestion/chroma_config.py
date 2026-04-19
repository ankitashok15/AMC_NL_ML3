"""Chroma Cloud (Try Chroma) settings — docs/rag-architecture.md §4.4."""

from __future__ import annotations

import os

# Default collection name (overridable per environment).
DEFAULT_CHROMA_COLLECTION = "amc_nl_groww_corpus"


def chroma_api_key() -> str | None:
    key = os.environ.get("CHROMA_API_KEY", "").strip()
    return key or None


def chroma_tenant() -> str | None:
    t = os.environ.get("CHROMA_TENANT", "").strip()
    return t or None


def chroma_database() -> str | None:
    d = os.environ.get("CHROMA_DATABASE", "").strip()
    return d or None


def chroma_collection_name() -> str:
    return os.environ.get("AMC_NL_CHROMA_COLLECTION", DEFAULT_CHROMA_COLLECTION).strip()


def chroma_credentials_configured() -> bool:
    """True when `CHROMA_API_KEY` is set (Try Chroma / CloudClient)."""
    return chroma_api_key() is not None

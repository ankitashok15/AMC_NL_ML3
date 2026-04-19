"""Align query embeddings with ingestion (BGE 1024-d)."""

from __future__ import annotations

import os

DEFAULT_EMBEDDING_MODEL_ID = "BAAI/bge-large-en-v1.5"
EMBEDDING_VECTOR_DIM = 1024


def embedding_model_id() -> str:
    return os.environ.get("AMC_NL_EMBEDDING_MODEL_ID", DEFAULT_EMBEDDING_MODEL_ID).strip()


def llm_model_id() -> str:
    return os.environ.get("AMC_NL_LLM_MODEL", "gpt-4o-mini").strip()

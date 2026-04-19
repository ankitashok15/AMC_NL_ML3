"""Embedding model id — single source of truth for chunk tokenization (Phase 4.2) and future Phase 4.3."""

from __future__ import annotations

import os

# Hugging Face id: BAAI/bge-large-en-v1.5 (English; often mis-typed as "bge-large-ev-v1.5")
DEFAULT_EMBEDDING_MODEL_ID = "BAAI/bge-large-en-v1.5"

# bge-large-en-v1.5 produces 1024-dimensional vectors (sentence-transformers / FlagEmbedding).
EMBEDDING_VECTOR_DIM = 1024

# Typical max length for this family (chunking should stay below to avoid truncation at embed time).
EMBEDDING_MAX_SEQ_LENGTH = 512


def embedding_model_id() -> str:
    return os.environ.get("AMC_NL_EMBEDDING_MODEL_ID", DEFAULT_EMBEDDING_MODEL_ID).strip()

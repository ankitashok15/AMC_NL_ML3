"""§4.3 Embed chunk texts with BGE (sentence-transformers) — chunking-embeddings §3.x."""

from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import numpy as np

from amc_nl_ingestion.chunking import ChunkRecord
from amc_nl_ingestion.embedding_config import (
    EMBEDDING_MAX_SEQ_LENGTH,
    EMBEDDING_VECTOR_DIM,
    embedding_model_id,
)
from amc_nl_ingestion.embedding_store import (
    MANIFEST_FILENAME,
    manifest_path,
    merge_phase_4_3_metadata,
    remove_embedding_artifacts,
    save_scheme_embeddings,
    vectors_path,
)

logger = logging.getLogger(__name__)


def embed_batch_size() -> int:
    raw = os.environ.get("AMC_NL_EMBED_BATCH_SIZE", "16").strip()
    try:
        n = int(raw)
        return max(1, min(n, 256))
    except ValueError:
        return 16


@lru_cache(maxsize=1)
def _sentence_transformer():
    from sentence_transformers import SentenceTransformer

    mid = embedding_model_id()
    logger.warning("Loading SentenceTransformer %s (first load may download weights)", mid)
    model = SentenceTransformer(mid)
    dim = model.get_sentence_embedding_dimension()
    if dim != EMBEDDING_VECTOR_DIM:
        logger.warning(
            "Model reports embedding dim %s (expected %s from embedding_config)",
            dim,
            EMBEDDING_VECTOR_DIM,
        )
    return model


def clear_sentence_transformer_cache() -> None:
    """Clear cached model (tests / model id switch)."""
    _sentence_transformer.cache_clear()


def _warn_if_truncated(texts: list[str], tokenizer, max_tokens: int) -> None:
    for i, t in enumerate(texts):
        n = len(tokenizer.encode(t, add_special_tokens=False))
        if n > max_tokens:
            logger.warning(
                "Chunk text index %s exceeds %s tokens (%s) — may truncate at encode",
                i,
                max_tokens,
                n,
            )


def encode_chunks(
    chunk_records: list[ChunkRecord],
    *,
    normalize_embeddings: bool = True,
) -> np.ndarray:
    """
    Batch-encode chunk texts in order; returns shape (n, dim) float32 array.
    Uses normalize_embeddings=True for L2-normalized vectors (§3.4).
    """
    if not chunk_records:
        return np.zeros((0, EMBEDDING_VECTOR_DIM), dtype=np.float32)

    model = _sentence_transformer()
    texts = [r.text for r in chunk_records]
    tokenizer = model.tokenizer
    _warn_if_truncated(texts, tokenizer, EMBEDDING_MAX_SEQ_LENGTH)

    vectors = model.encode(
        texts,
        batch_size=embed_batch_size(),
        normalize_embeddings=normalize_embeddings,
        convert_to_numpy=True,
        show_progress_bar=False,
    )
    arr = np.asarray(vectors, dtype=np.float32)
    if arr.ndim != 2:
        raise RuntimeError(f"Unexpected embedding shape {arr.shape}")
    return arr


@dataclass
class EmbedSchemeResult:
    skipped: bool
    reason: str | None
    chunks_embedded: int
    model_id: str


def embed_scheme_snapshot(
    scheme_dir: Path,
    chunk_records: list[ChunkRecord],
    *,
    parent_content_hash: str,
    content_changed_vs_previous: bool | None,
    force_embed: bool = False,
    skip_embed: bool = False,
    skip_if_unchanged: bool = True,
) -> EmbedSchemeResult:
    """
    Encode chunks and persist vectors + phase_4_3 metadata merge.

    Skip re-embedding when content hash unchanged (§3.5) unless force_embed.
    """
    meta_path = scheme_dir / "metadata.json"

    if skip_embed:
        if meta_path.is_file():
            merge_phase_4_3_metadata(
                meta_path,
                {
                    "skipped": True,
                    "reason": "skip_embed_flag",
                    "model_id": embedding_model_id(),
                    "chunks_embedded": 0,
                },
            )
        return EmbedSchemeResult(
            skipped=True,
            reason="skip_embed_flag",
            chunks_embedded=0,
            model_id=embedding_model_id(),
        )

    if not chunk_records:
        remove_embedding_artifacts(scheme_dir)
        if meta_path.is_file():
            merge_phase_4_3_metadata(
                meta_path,
                {
                    "skipped": True,
                    "reason": "no_chunks",
                    "model_id": embedding_model_id(),
                    "chunks_embedded": 0,
                },
            )
        return EmbedSchemeResult(
            skipped=True,
            reason="no_chunks",
            chunks_embedded=0,
            model_id=embedding_model_id(),
        )

    unchanged = content_changed_vs_previous is False
    vp = vectors_path(scheme_dir)
    if (
        skip_if_unchanged
        and unchanged
        and not force_embed
        and vp.is_file()
        and manifest_path(scheme_dir).is_file()
    ):
        try:
            man = json.loads(manifest_path(scheme_dir).read_text(encoding="utf-8"))
            if man.get("parent_content_hash") == parent_content_hash:
                if meta_path.is_file():
                    merge_phase_4_3_metadata(
                        meta_path,
                        {
                            "skipped": True,
                            "reason": "content_hash_unchanged",
                            "model_id": embedding_model_id(),
                            "chunks_embedded": man.get("chunk_count", 0),
                            "embedding_dim": man.get("embedding_dim"),
                            "vectors_file": "vectors.npz",
                            "normalize_embeddings_l2": True,
                        },
                    )
                return EmbedSchemeResult(
                    skipped=True,
                    reason="content_hash_unchanged",
                    chunks_embedded=int(man.get("chunk_count", 0)),
                    model_id=embedding_model_id(),
                )
        except (json.JSONDecodeError, OSError):
            pass

    vectors = encode_chunks(chunk_records, normalize_embeddings=True)
    chunk_ids = [r.chunk_id for r in chunk_records]

    save_scheme_embeddings(
        scheme_dir,
        vectors=vectors,
        chunk_ids=chunk_ids,
        model_id=embedding_model_id(),
        embedding_dim=int(vectors.shape[1]),
        parent_content_hash=parent_content_hash,
        normalized_l2=True,
    )

    phase = {
        "skipped": False,
        "model_id": embedding_model_id(),
        "embedding_dim": int(vectors.shape[1]),
        "chunks_embedded": len(chunk_records),
        "normalize_embeddings_l2": True,
        "vectors_file": "vectors.npz",
        "manifest_file": MANIFEST_FILENAME,
        "parent_content_hash": parent_content_hash,
    }
    if meta_path.is_file():
        merge_phase_4_3_metadata(meta_path, phase)

    return EmbedSchemeResult(
        skipped=False,
        reason=None,
        chunks_embedded=len(chunk_records),
        model_id=embedding_model_id(),
    )
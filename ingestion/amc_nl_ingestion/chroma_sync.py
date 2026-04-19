"""§4.4 Publish staged vectors + metadata to Chroma Cloud only (HTTPS) — rag-architecture §4.4."""

from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import numpy as np

from amc_nl_ingestion.chunking import ChunkRecord, chunk_records_from_chunks_json
from amc_nl_ingestion.chroma_config import (
    chroma_api_key,
    chroma_collection_name,
    chroma_credentials_configured,
    chroma_database,
    chroma_tenant,
)
from amc_nl_ingestion.embeddings import EmbedSchemeResult
from amc_nl_ingestion.embedding_config import EMBEDDING_VECTOR_DIM, embedding_model_id
from amc_nl_ingestion.embedding_store import (
    manifest_path,
    merge_phase_4_4_metadata,
    vectors_path,
)

logger = logging.getLogger(__name__)

CHROMA_UPSERT_BATCH = 100
_CHROMA_RETRIES = 3


@dataclass
class ChromaSyncResult:
    skipped: bool
    reason: str | None
    upserted: int
    collection: str | None
    error: str | None = None


def _with_retries(op: Callable[[], None]) -> None:
    last: Exception | None = None
    for attempt in range(_CHROMA_RETRIES):
        try:
            op()
            return
        except Exception as e:  # noqa: BLE001 — surface after retries
            last = e
            if attempt < _CHROMA_RETRIES - 1:
                delay = 0.5 * (2**attempt)
                logger.warning("Chroma operation failed (attempt %s): %s — retry in %ss", attempt + 1, e, delay)
                time.sleep(delay)
    assert last is not None
    raise last


def create_cloud_client():
    """`chromadb.CloudClient` — managed Chroma Cloud only; not `PersistentClient`."""
    import chromadb

    kw: dict[str, Any] = {}
    ak = chroma_api_key()
    if ak:
        kw["api_key"] = ak
    t = chroma_tenant()
    if t:
        kw["tenant"] = t
    d = chroma_database()
    if d:
        kw["database"] = d
    return chromadb.CloudClient(**kw)


def _load_staging_vectors_and_chunks(
    scheme_dir: Path,
    *,
    expected_parent_content_hash: str,
) -> tuple[list[ChunkRecord], np.ndarray]:
    cp = scheme_dir / "chunks.json"
    vp = vectors_path(scheme_dir)
    mp = manifest_path(scheme_dir)
    if not cp.is_file() or not vp.is_file() or not mp.is_file():
        raise FileNotFoundError("chunks.json, vectors.npz, and embedding_manifest.json are required for Chroma sync")

    manifest = json.loads(mp.read_text(encoding="utf-8"))
    if manifest.get("parent_content_hash") != expected_parent_content_hash:
        raise ValueError(
            "embedding_manifest parent_content_hash does not match current document hash — re-embed before sync"
        )

    records = chunk_records_from_chunks_json(cp)
    data = np.load(vp, allow_pickle=True)
    vectors = np.asarray(data["vectors"], dtype=np.float32)
    ids_arr = data["chunk_ids"]
    chunk_ids_np = [str(x) for x in ids_arr.tolist()]
    if vectors.ndim != 2 or vectors.shape[1] != EMBEDDING_VECTOR_DIM:
        raise ValueError(f"Unexpected vector shape {vectors.shape} (expected dim {EMBEDDING_VECTOR_DIM})")
    if len(chunk_ids_np) != len(records):
        raise ValueError("chunk_ids length does not match chunks.json length")
    for i, rec in enumerate(records):
        if chunk_ids_np[i] != rec.chunk_id:
            raise ValueError(f"chunk_id mismatch at row {i}: npz vs chunks.json")
    if vectors.shape[0] != len(records):
        raise ValueError("vectors row count does not match chunks.json length")
    return records, vectors


def _metadata_for_record(rec: ChunkRecord, *, model_id: str) -> dict[str, Any]:
    """Flat metadata only (Chroma filters / citations)."""
    return {
        "source_url": rec.source_url,
        "scheme_id": rec.scheme_id,
        "scheme_name": rec.scheme_name,
        "parent_content_hash": rec.parent_content_hash,
        "fetched_at": rec.fetched_at,
        "document_type": rec.document_type,
        "amc_name": rec.amc_name,
        "chunk_index": int(rec.chunk_index),
        "embedding_model_id": model_id,
    }


def _delete_stale_scheme_points(collection, *, scheme_id: str, parent_content_hash: str) -> None:
    """Remove Cloud points for this scheme from older scrapes (different document hash)."""

    def _del() -> None:
        collection.delete(
            where={
                "$and": [
                    {"scheme_id": {"$eq": scheme_id}},
                    {"parent_content_hash": {"$ne": parent_content_hash}},
                ]
            }
        )

    _with_retries(_del)


def _upsert_batches(
    collection,
    *,
    ids: list[str],
    embeddings: list[list[float]],
    metadatas: list[dict[str, Any]],
    documents: list[str],
) -> None:
    for i in range(0, len(ids), CHROMA_UPSERT_BATCH):
        sl = slice(i, i + CHROMA_UPSERT_BATCH)

        def _up(s: slice = sl) -> None:
            collection.upsert(
                ids=ids[s],
                embeddings=embeddings[s],
                metadatas=metadatas[s],
                documents=documents[s],
            )

        _with_retries(_up)


def sync_scheme_chroma(
    scheme_dir: Path,
    *,
    scheme_id: str,
    parent_content_hash: str,
    embed_result: EmbedSchemeResult,
    skip_chroma_sync: bool = False,
    force_chroma_sync: bool = False,
) -> ChromaSyncResult:
    """
    Upsert staging artifacts to Chroma Cloud. Skips when embedding was skipped for an unchanged
    hash (same logic as §4.3) unless ``force_chroma_sync`` republishes from disk.
    """
    meta_path = scheme_dir / "metadata.json"

    def _merge_phase(meta: dict[str, Any]) -> None:
        if meta_path.is_file():
            merge_phase_4_4_metadata(meta_path, meta)

    collection_name = chroma_collection_name()

    if skip_chroma_sync:
        _merge_phase(
            {
                "skipped": True,
                "reason": "skip_chroma_sync_flag",
                "upserted": 0,
                "collection": collection_name,
            }
        )
        return ChromaSyncResult(
            skipped=True,
            reason="skip_chroma_sync_flag",
            upserted=0,
            collection=collection_name,
        )

    # Align with Phase 4.3 skip: unchanged hash → skip Cloud upsert unless forced republish
    # (evaluate before credentials so local runs without CHROMA_API_KEY get a clear reason).
    if (
        embed_result.skipped
        and embed_result.reason == "content_hash_unchanged"
        and not force_chroma_sync
    ):
        _merge_phase(
            {
                "skipped": True,
                "reason": "embedding_skipped_unchanged_hash",
                "upserted": 0,
                "collection": collection_name,
            }
        )
        return ChromaSyncResult(
            skipped=True,
            reason="embedding_skipped_unchanged_hash",
            upserted=0,
            collection=collection_name,
        )

    if embed_result.skipped and embed_result.reason == "no_chunks":
        _merge_phase(
            {
                "skipped": True,
                "reason": "embedding_skipped_no_chunks",
                "upserted": 0,
                "collection": collection_name,
            }
        )
        return ChromaSyncResult(
            skipped=True,
            reason="embedding_skipped_no_chunks",
            upserted=0,
            collection=collection_name,
        )

    if embed_result.skipped and embed_result.reason == "skip_embed_flag" and not force_chroma_sync:
        _merge_phase(
            {
                "skipped": True,
                "reason": "embedding_skipped_skip_embed_flag",
                "upserted": 0,
                "collection": collection_name,
            }
        )
        return ChromaSyncResult(
            skipped=True,
            reason="embedding_skipped_skip_embed_flag",
            upserted=0,
            collection=collection_name,
        )

    if not chroma_credentials_configured():
        logger.info("Chroma sync skipped: CHROMA_API_KEY not set")
        _merge_phase(
            {
                "skipped": True,
                "reason": "chroma_credentials_missing",
                "upserted": 0,
                "collection": collection_name,
            }
        )
        return ChromaSyncResult(
            skipped=True,
            reason="chroma_credentials_missing",
            upserted=0,
            collection=collection_name,
        )

    try:
        records, vectors = _load_staging_vectors_and_chunks(
            scheme_dir,
            expected_parent_content_hash=parent_content_hash,
        )
    except (OSError, ValueError, json.JSONDecodeError, FileNotFoundError) as e:
        msg = str(e)
        logger.warning("Chroma sync cannot load staging artifacts: %s", msg)
        _merge_phase(
            {
                "skipped": True,
                "reason": "staging_load_failed",
                "error": msg,
                "upserted": 0,
                "collection": collection_name,
            }
        )
        return ChromaSyncResult(
            skipped=True,
            reason="staging_load_failed",
            upserted=0,
            collection=collection_name,
            error=msg,
        )

    if not records:
        _merge_phase(
            {
                "skipped": True,
                "reason": "no_chunks",
                "upserted": 0,
                "collection": collection_name,
            }
        )
        return ChromaSyncResult(skipped=True, reason="no_chunks", upserted=0, collection=collection_name)

    model_id = embedding_model_id()
    try:
        client = create_cloud_client()
        coll = client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"},
        )

        _delete_stale_scheme_points(coll, scheme_id=scheme_id, parent_content_hash=parent_content_hash)

        ids = [r.chunk_id for r in records]
        emb = vectors.tolist()
        metas = [_metadata_for_record(r, model_id=model_id) for r in records]
        docs = [r.text for r in records]

        _upsert_batches(coll, ids=ids, embeddings=emb, metadatas=metas, documents=docs)

        logger.info(
            "Chroma Cloud upserted %s points for scheme_id=%s collection=%s",
            len(ids),
            scheme_id,
            collection_name,
        )

        phase = {
            "skipped": False,
            "reason": None,
            "upserted": len(ids),
            "collection": collection_name,
            "embedding_model_id": model_id,
            "parent_content_hash": parent_content_hash,
        }
        _merge_phase(phase)
        return ChromaSyncResult(
            skipped=False,
            reason=None,
            upserted=len(ids),
            collection=collection_name,
        )
    except Exception as e:  # noqa: BLE001
        err = str(e)
        logger.exception("Chroma Cloud sync failed for scheme_id=%s", scheme_id)
        _merge_phase(
            {
                "skipped": True,
                "reason": "error",
                "error": err,
                "upserted": 0,
                "collection": collection_name,
            }
        )
        return ChromaSyncResult(
            skipped=True,
            reason="error",
            upserted=0,
            collection=collection_name,
            error=err,
        )

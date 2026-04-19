"""§6 — dense retrieval against Chroma Cloud + optional scheme filter."""

from __future__ import annotations

from functools import lru_cache

import numpy as np

from amc_nl_runtime.chroma_query import chroma_collection
from amc_nl_runtime.embedding_config import EMBEDDING_VECTOR_DIM, embedding_model_id
from amc_nl_runtime.models import RetrievedChunk


def clear_query_model_cache() -> None:
    _sentence_transformer.cache_clear()


@lru_cache(maxsize=1)
def _sentence_transformer():
    from sentence_transformers import SentenceTransformer

    mid = embedding_model_id()
    model = SentenceTransformer(mid)
    dim = model.get_sentence_embedding_dimension()
    if dim != EMBEDDING_VECTOR_DIM:
        raise RuntimeError(f"Model dim {dim} != expected {EMBEDDING_VECTOR_DIM}")
    return model


def encode_query(text: str) -> np.ndarray:
    """L2-normalized query vector (match §4.3 index normalization)."""
    model = _sentence_transformer()
    vec = model.encode(
        text,
        normalize_embeddings=True,
        convert_to_numpy=True,
        show_progress_bar=False,
    )
    arr = np.asarray(vec, dtype=np.float32).reshape(1, -1)
    return arr


def retrieve_chunks(
    query_text: str,
    *,
    scheme_id: str | None,
    top_k: int = 8,
) -> list[RetrievedChunk]:
    """
    §6.2 — metadata pre-filter when scheme identified, dense top-k.
    """
    coll = chroma_collection()
    qemb = encode_query(query_text).tolist()

    kw: dict = {
        "query_embeddings": qemb,
        "n_results": top_k,
        "include": ["documents", "metadatas", "distances"],
    }
    if scheme_id:
        kw["where"] = {"scheme_id": {"$eq": scheme_id}}

    raw = coll.query(**kw)

    out: list[RetrievedChunk] = []
    ids_list = raw.get("ids") or []
    docs_list = raw.get("documents") or []
    meta_list = raw.get("metadatas") or []
    dist_list = raw.get("distances") or []

    if not ids_list or not ids_list[0]:
        return []

    for i, cid in enumerate(ids_list[0]):
        md = meta_list[0][i] if meta_list and meta_list[0] else {}
        doc_text = docs_list[0][i] if docs_list and docs_list[0] else ""
        dist = dist_list[0][i] if dist_list and dist_list[0] else None
        out.append(
            RetrievedChunk(
                chunk_id=str(cid),
                text=str(doc_text or ""),
                source_url=str(md.get("source_url", "")),
                scheme_id=str(md.get("scheme_id", "")),
                scheme_name=str(md.get("scheme_name", "")),
                fetched_at=str(md.get("fetched_at", "")),
                distance=float(dist) if dist is not None else None,
            )
        )
    return out

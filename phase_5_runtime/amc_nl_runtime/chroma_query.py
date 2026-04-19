"""Chroma Cloud client for query-time only (rag-architecture §4.4 — remote only)."""

from __future__ import annotations

import os


def create_cloud_client():
    import chromadb

    kw: dict = {}
    ak = os.environ.get("CHROMA_API_KEY", "").strip()
    if ak:
        kw["api_key"] = ak
    t = os.environ.get("CHROMA_TENANT", "").strip()
    if t:
        kw["tenant"] = t
    d = os.environ.get("CHROMA_DATABASE", "").strip()
    if d:
        kw["database"] = d
    return chromadb.CloudClient(**kw)


def chroma_collection():
    """Active collection handle (query embeddings supplied by caller — no embedding function on collection)."""
    client = create_cloud_client()
    name = os.environ.get("AMC_NL_CHROMA_COLLECTION", "amc_nl_groww_corpus").strip()
    return client.get_collection(name=name)

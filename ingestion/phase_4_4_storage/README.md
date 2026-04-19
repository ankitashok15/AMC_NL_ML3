# Phase 4.4 — Storage (Chroma Cloud index)

Maps to **§4.4** in [`docs/rag-architecture.md`](../../docs/rag-architecture.md) and **§4** in [`docs/chunking-embeddings-architecture.md`](../../docs/chunking-embeddings-architecture.md).

## Decision

| Topic | Choice |
|-------|--------|
| **Production retrieval index** | **Chroma Cloud only** ([Try Chroma](https://www.trychroma.com)) — HTTPS + API credentials from the dashboard. |
| **Explicitly not used for production retrieval** | **`chromadb.PersistentClient`** / local `./chroma` folders / **`chroma.sqlite3`** as the deployed assistant’s vector DB. |
| **Staging on disk** | **`chunks.json`**, **`vectors.npz`**, **`embedding_manifest.json`** per scheme — inputs to **upload** via **`upsert`**, not the runtime query target. |

## Implementation (`amc_nl_ingestion.chroma_sync`)

1. **`chromadb.CloudClient`** — tenant / database / API key from **`CHROMA_TENANT`**, **`CHROMA_DATABASE`**, **`CHROMA_API_KEY`** (see [Chroma clients](https://docs.trychroma.com/docs/run-chroma/clients)); optional **`AMC_NL_CHROMA_COLLECTION`** (default `amc_nl_groww_corpus`).
2. Before upserting the current scrape: **`collection.delete`** with `where` **`scheme_id`** equals this fund **and** **`parent_content_hash`** **≠** the current document hash — removes stale Cloud rows from older scrapes.
3. **`collection.upsert`** — ids = **`chunk_id`**, embeddings from **`vectors.npz`**, **`documents`** = chunk text, metadata for citations/filters (`source_url`, `scheme_id`, `scheme_name`, `parent_content_hash`, `fetched_at`, `document_type`, `amc_name`, `chunk_index`, `embedding_model_id`).
4. **Skip policy (aligned with §4.3):** if embeddings were skipped because **`content_hash`** was unchanged, Chroma upsert is skipped unless **`--force-chroma-sync`**. **`--skip-embed`** skips Chroma too unless **`--force-chroma-sync`** (republish existing **`vectors.npz`** / **`chunks.json`** to Cloud). If **`CHROMA_API_KEY`** is unset, sync is skipped with reason **`chroma_credentials_missing`** once a sync is actually attempted. **`--skip-chroma-sync`** disables Cloud writes entirely.

## Pipeline / CLI

After a successful §4.3 embed step (or force republish), the scrape pipeline calls **`sync_scheme_chroma`**. Flags: **`--skip-chroma-sync`**, **`--force-chroma-sync`**.

## References

- [`docs/rag-architecture.md`](../../docs/rag-architecture.md) §**4.4**
- [`docs/chunking-embeddings-architecture.md`](../../docs/chunking-embeddings-architecture.md) §**4**

Phase 4.5 continues to own **scraping + scheduler**; enable Chroma sync in CI by setting Try Chroma secrets and omitting **`--skip-chroma-sync`** when embeddings run.

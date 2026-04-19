# Phase 4.3 — Embeddings

Implements **[§4.3](../../docs/rag-architecture.md#43-embeddings)** and **[§3](../../docs/chunking-embeddings-architecture.md#3-embeddings-architecture)** of `chunking-embeddings-architecture.md`.

## Model

| | |
|--|--|
| Checkpoint | **`BAAI/bge-large-en-v1.5`** (`embedding_config.py`, env `AMC_NL_EMBEDDING_MODEL_ID`) |
| Runtime | **`sentence_transformers.SentenceTransformer`** |
| Output | **L2-normalized** vectors (`normalize_embeddings=True`), dimension **1024** |
| Batching | Env **`AMC_NL_EMBED_BATCH_SIZE`** (default **16**) |

## Artifacts (per `data/snapshots/<scheme_id>/`)

| File | Content |
|------|---------|
| `vectors.npz` | `vectors` float32 array `(n_chunks, dim)`, `chunk_ids` object array aligned with `chunks.json` |
| `embedding_manifest.json` | Model id, dim, `parent_content_hash`, timestamps |
| `metadata.json` | **`phase_4_3`** — skipped flag, counts, paths |

## Incremental skip (§3.5)

If **`content_changed_vs_previous`** is **false** (same `content_hash` as last state), **`vectors.npz`** already exists, and **`embedding_manifest.json`** **`parent_content_hash`** matches → **skip** re-embedding unless **`--force-embed`**.

## CLI

```bash
python -m amc_nl_ingestion.cli --output-dir data/snapshots              # fetch + chunk + embed
python -m amc_nl_ingestion.cli --skip-embed --output-dir data/snapshots # corpus + chunks only
python -m amc_nl_ingestion.cli --force-embed --output-dir data/snapshots
```

GitHub Actions workflow uses **`--skip-embed`** so scheduled runs do not pull the full model on hosted runners unless you add cache/larger runners.

## Modules

| Module | Role |
|--------|------|
| [`embeddings.py`](../amc_nl_ingestion/embeddings.py) | Encode batches, truncation warnings, skip logic |
| [`embedding_store.py`](../amc_nl_ingestion/embedding_store.py) | `np.savez_compressed`, manifest, metadata merge |

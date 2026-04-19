# Phase 4.2 — Chunking

Implements **[§4.2](../../docs/rag-architecture.md#42-chunking-strategy)** and **[§2.4–§2.7](../../docs/chunking-embeddings-architecture.md#24-splitting-algorithm-recommended)** (`chunking-embeddings-architecture.md`).

## Behaviour

| Piece | Module | Role |
|-------|--------|------|
| Token proxy | [`token_counter.py`](../amc_nl_ingestion/token_counter.py) | Hugging Face **`AutoTokenizer`** for **`BAAI/bge-large-en-v1.5`** — same tokenizer as embeddings ([`embedding_config.py`](../amc_nl_ingestion/embedding_config.py)) |
| Phase A | [`chunking.phase_a_segments`](../amc_nl_ingestion/chunking.py) | New segment on **heading ≤ 2**, or when joining the next block would exceed **`max_tokens_per_chunk`** |
| Oversized tables | [`split_oversized_table`](../amc_nl_ingestion/chunking.py) | §2.5 — split body rows; **repeat header (+ separator row)** on each slice |
| Phase B | [`phase_b_window`](../amc_nl_ingestion/chunking.py) | Sliding windows: **`chunk_tokens`** with **`overlap_tokens`** stride |
| Min length | [`apply_min_chars_policy`](../amc_nl_ingestion/chunking.py) | Drops chunks **&lt; `min_chars`** when multiple chunks exist |
| Records | [`ChunkRecord`](../amc_nl_ingestion/chunking.py) | **`chunk_id`** = SHA-256(`source_url` + `parent_content_hash` + `chunk_index`) |

## Defaults (`ChunkConfig`)

| Field | Value |
|-------|-------|
| `chunk_tokens` | **512** (`EMBEDDING_MAX_SEQ_LENGTH`) — fits **BGE-large-en-v1.5** context |
| `overlap_tokens` | 96 |
| `max_tokens_per_chunk` | **512** |
| `min_chars` | 100 |

Override via env: **`AMC_NL_EMBEDDING_MODEL_ID`** must stay in sync if you change the embedder.

## Artifacts

After a successful ingest (`status_code == 200`), each scheme directory includes **`chunks.json`**: an array of `ChunkRecord` objects ready for Phase **4.3** embeddings. `metadata.json` gains **`phase_4_2`** with counts and parameters.

## Tests

```bash
pytest tests/test_phase_4_2_chunking.py -q
```

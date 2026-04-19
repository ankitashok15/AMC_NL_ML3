# Chunking & Embeddings Architecture

This document describes **how text is split into chunks** and **how those chunks are embedded** for the mutual fund FAQ assistant. It complements the main [RAG architecture](./rag-architecture.md) (ingestion scope, scraping, scheduler) and assumes input is **normalized plain text** (or markdown) produced by the scraping layer for each of the five Groww URLs in [§3.1 of rag-architecture.md](./rag-architecture.md#31-scope-this-implementation)—**no PDFs** in the current scope.

---

## 1. Role in the pipeline

```mermaid
flowchart LR
  Norm[Normalized document text per URL]
  Chunk[Chunking]
  Meta[Metadata attachment]
  Emb[Embedding]
  Upsert[Index upsert]

  Norm --> Chunk --> Meta --> Emb --> Upsert
```

| Stage | Output |
|-------|--------|
| **Normalize** (upstream) | One string (or ordered blocks) per `source_url`, plus document-level metadata: `scheme_id`, `fetched_at`, `content_hash`. |
| **Chunking** | Ordered list of **chunk records** with stable `chunk_index` and text. |
| **Embeddings** | One **dense vector** per chunk, same dimension for all chunks in the index. |
| **Storage** | Vectors + metadata in the vector store; optional raw chunk text for debugging and re-embed jobs. |

**Invariant:** Query-time embeddings MUST use the **same model identifier, dimensions, and preprocessing** as index-time. For this project that model is **`BAAI/bge-large-en-v1.5`** (1024-d vectors; local inference, not a vendor-specific API version).

---

## 2. Chunking architecture

### 2.1 Design goals

- **Retrieval precision:** Chunks small enough that a single hit is about one theme (fees, loads, minimums, risk, benchmark)—not an entire page in one blob.
- **Context continuity:** Overlap and structure-aware splits so facts split across boundaries still appear in at least one chunk.
- **Citation alignment:** Each chunk carries `source_url` and scheme metadata so the generator can cite the correct Groww page.

### 2.2 Unit of work

- **Document:** One logical document = **one scraped Groww scheme page** (one URL from the corpus table).
- **Chunk:** A contiguous segment of text from that document with inherited metadata.

### 2.3 Normalized text structure (before chunking)

After HTML stripping, prefer an **intermediate representation** used only inside the ingestion job:

1. Split the page into **blocks** in reading order: e.g. `[heading, paragraph, table, list, …]`.
2. For each block, keep a light label: `heading_level` (1–3), `table` (serialized as TSV or markdown table string), `paragraph`, `list`.

This allows **heading-first** splits (§2.4) without re-parsing raw HTML during chunking.

### 2.4 Splitting algorithm (recommended)

Implement as a **two-phase** splitter:

**Phase A — Structure-aware segmentation**

1. Walk blocks in order.
2. Start a new **segment** when:
   - A `heading` with level ≤ 2 appears (major section), **or**
   - Accumulated token count for the current segment would exceed **`max_tokens_per_chunk`** (see §2.6) if the next block is appended.
3. If a single block (e.g. a huge table) exceeds `max_tokens_per_chunk`, force-split that block in Phase B.

**Phase B — Token windowing within a segment**

1. Encode the segment text with the **same tokenizer as the embedding model** — for **`BAAI/bge-large-en-v1.5`**, use the Hugging Face **`AutoTokenizer`** from that checkpoint (not OpenAI `tiktoken`). This keeps chunk boundaries consistent with embed-time tokenization.
2. Produce windows of **`chunk_tokens`** tokens with **`overlap_tokens`** overlap between consecutive windows (stride = `chunk_tokens - overlap_tokens`). Keep **`chunk_tokens` ≤ 512** so chunks fit BGE’s typical max length without truncation.
3. Assign **`chunk_index`** as 0..N-1 in document order.

**Minimum chunk policy:** Drop chunks shorter than **`min_chars`** (e.g. 80 characters) unless they are the only chunk for that document—avoids embedding empty/nav leftovers.

### 2.5 Tables and dense facts

Groww pages often expose expense ratio, loads, SIP minimums in **tabular or key-value** layout:

- Prefer keeping a **serialized table** inside one chunk when total tokens ≤ **`chunk_tokens`**.
- If a table must split:
  - Duplicate the **table header row** (or column labels) into the following chunk, **or**
  - Duplicate a one-line **caption** (“Exit load”, “Expense ratio”) in both chunks.

This reduces retrieval misses when a user query matches a row that would otherwise sit alone in a tiny fragment.

### 2.6 Default parameters (tunable)

| Parameter | Suggested starting value | Notes |
|-----------|--------------------------|-------|
| `chunk_tokens` | **512** (with BGE-large-en-v1.5) | BGE English models typically cap near **512** tokens; do not use 600+ unless you switch embedding families. |
| `overlap_tokens` | 64–128 | ~10–20% overlap; improves recall at boundaries. |
| `max_tokens_per_chunk` | Same as `chunk_tokens` | Hard cap before sliding window splits a segment. |
| `min_chars` | 80–120 | Filters noise chunks. |

**Rule:** After choosing `chunk_tokens`, run a quick evaluation on real page text: measure distribution of chunk lengths and adjust so **most chunks** sit in a band that stays below the embedder’s max length (for BGE here, **≤512 tokens** per chunk).

### 2.7 Chunk record schema

Each chunk written to the embedding step should carry at least:

| Field | Description |
|------|-------------|
| `chunk_id` | Stable id: e.g. hash(`source_url` + `content_hash` + `chunk_index`)—rebuilds replace chunks with same logical id when document unchanged at that index. |
| `chunk_index` | Integer order within the document. |
| `text` | The substring to embed (utf-8). |
| `source_url` | Citation URL (Groww page). |
| `scheme_id` / `scheme_name` | From config mapping for that URL. |
| `document_type` | e.g. `groww_scheme_page`. |
| `amc_name` | e.g. HDFC. |
| `parent_content_hash` | Document hash after fetch; ties chunk to a specific scrape. |
| `fetched_at` | ISO-8601 from scrape (for “Last updated from sources”). |

---

## 3. Embeddings architecture

### 3.1 Model selection

**Chosen model for this codebase:** **`BAAI/bge-large-en-v1.5`** (English BGE; Hugging Face / FlagEmbedding ecosystem — do not confuse with similarly named typos such as **`bge-large-ev-v1.5`**).

| Property | Value |
|----------|--------|
| Hugging Face id | `BAAI/bge-large-en-v1.5` |
| Embedding dimension | **1024** |
| Typical max sequence length | **512** tokens |
| Runtime | **Local** — load via **`sentence_transformers.SentenceTransformer`** or **`transformers`** + backbone; **no OpenAI embedding API** |

- Use this **same** checkpoint for:
  - All **index** vectors (scheduled and manual re-ingestion).
  - All **query** vectors at chat time.
- Record in config/version control: **`AMC_NL_EMBEDDING_MODEL_ID`** (optional override), **`transformers` / `torch` versions**, and hardware notes if relevant.

**Alternatives** (not used unless you intentionally migrate): smaller BGE variants, OpenAI embeddings, or other APIs — would require changing tokenizer alignment in Phase 4.2 and rebuilding the index.

For five Groww pages, prioritize **deterministic dimensions (1024)** and **matching tokenizer** over chasing marginal gains from unrelated API embeddings.

### 3.2 Text passed to the embedder

- **Input:** `chunk.text` only, or **`title_prefix + "\n\n" + chunk.text`** where `title_prefix` is one line such as scheme name + “— facts from Groww” (optional; A/B whether it improves retrieval).
- **Do not** embed raw HTML.
- **Truncation:** If a chunk exceeds the model’s max tokens, **truncate from the end** after tokenizer split, and log a warning (should be rare if chunking caps are aligned).

### 3.3 Batching and throughput

- **Local inference:** Encode chunks in batches that fit GPU/CPU memory (e.g. 16–64 texts per forward pass for `bge-large-en-v1.5`, depending on hardware).
- **Order preservation:** Map batch outputs back to `chunk_id` in the same order as inputs.
- **Retries:** Retry transient load failures when downloading the model from Hugging Face; use **idempotent upsert keys** on the vector store side.

### 3.4 Vector normalization

- For **BGE** sentence-embedding pipelines, vectors are often **L2-normalized** before similarity search. **Use the same normalization rule at query time as at index time** (typically normalize query embedding if you normalized corpus embeddings). Do not mix embeddings from different checkpoints in one index.

### 3.5 Incremental indexing (interaction with `content_hash`)

When a document’s **`content_hash` changes:**

1. Delete or overwrite all chunks whose `parent_content_hash` belongs to that `source_url`’s previous version (or use `chunk_id` scheme that versions by hash).
2. Chunk the new text, embed **only new chunks**.
3. When **`content_hash` is unchanged** (same day re-run): **skip** re-embedding that URL to save cost (see [rag-architecture §4.5](./rag-architecture.md#45-scraping-service-and-daily-scheduler-github-actions)).

---

## 4. Storage and index write path (Phase 4.4 — Chroma Cloud only)

The **production vector store** for retrieval is **only Chroma Cloud** ([Try Chroma](https://www.trychroma.com)): **hosted** collections over **HTTPS** — **not** an embedded **`PersistentClient`** on disk, **not** a local `chroma.sqlite3` folder path, **not** the default retrieval backend for deployed chat. Phase 4.3 **`vectors.npz`** exists **only as staging input** for uploading to Cloud (and for offline rebuild); **similarity search at runtime** queries **Chroma Cloud** only.

| Out of scope for production retrieval | Use instead |
|----------------------------------------|-------------|
| Local file-based Chroma (`chromadb.PersistentClient("./chroma")`, etc.) as **the** assistant index | **Chroma Cloud** workspace + **`upsert`** / **`query`** against hosted API |
| Treating **`vectors.npz`** as the live index | **`vectors.npz`** → sync job → **Cloud collection** |
| Self-hosted Chroma VM as **designed default** | **Managed Chroma Cloud** on Try Chroma (revise docs if you intentionally self-host) |

```mermaid
sequenceDiagram
  participant Job as Ingestion job / GHA workflow
  participant ES as Local BGE encoder
  participant NPZ as vectors.npz / chunks.json
  participant Chr as Remote Chroma (Try Chroma)

  Job->>Job: Normalize → chunks (4.2)
  Job->>ES: Embed chunk texts (4.3)
  ES->>NPZ: Persist floats + chunk_ids
  Job->>Chr: Upsert(chunk_id, embedding, metadata)\nHTTPS + API credentials
```

| Concern | Recommendation |
|---------|----------------|
| **Backend** | **Chroma Cloud only** ([trychroma.com](https://www.trychroma.com)): configure **tenant / database / collection** per environment; official **`chromadb`** client in **remote** mode (HTTPS + API key). **Do not** point production sync/query at a **local persistence path**. |
| **Primary key** | **`chunk_id`** as Chroma **point id** (or id field in metadata + deterministic id) for **idempotent upsert**. |
| **Vector shape** | **1024** floats per point, matching **`BAAI/bge-large-en-v1.5`** and `vectors.npz`. |
| **Metadata** | Include at minimum: `source_url`, `scheme_id`, `scheme_name`, `parent_content_hash`, `fetched_at`, `document_type`, `amc_name`; optional: `chunk_index` for debugging. |
| **Metadata filters** | Enable **`where`** / filter on `scheme_id` (and `source_url` if needed) for per-fund retrieval. |
| **Incremental / replace** | On **`content_hash`** change for a scheme: **delete** that scheme’s old points (query+delete by metadata or maintain explicit id list), then **add** new upserts. |
| **Full rebuild** | Drop/truncate the collection (or delete all points in namespace) and **re-upsert** all schemes from disk artifacts. |
| **Credentials** | Never commit; pass **endpoint + token** via env (e.g. `CHROMA_*`) or secrets manager; same config for **query-time** Chroma access in the API service. |
| **Failure handling** | Retry transient HTTP/API errors; do not mark corpus “published” until Chroma confirms upsert (or record partial failure in job output). |

**Implementation note:** This section defines **target behavior** only; the ingestion CLI may gain a **`chroma-sync`** (or similar) step in a later milestone.


---

## 5. GitHub Actions integration

The **daily scrape** is triggered by GitHub Actions (see [rag-architecture §4.5](./rag-architecture.md#45-scraping-service-and-daily-scheduler-github-actions)). Chunking and embedding run **inside the same workflow** (or a reusable workflow) after fetch + normalize:

1. Checkout repo (or pull container with your ingestion CLI).
2. Install dependencies / run Docker image with chunk+embed scripts.
3. Load secrets: **Chroma Cloud** (Try Chroma) **API URL + token** for Phase **4.4** sync; LLM keys if needed for generation. **BGE embeddings** are local — cache Hugging Face weights (`HF_HOME` / `~/.cache/huggingface`) in CI when possible.
4. Execute: `normalize → chunk → embed (local) → upsert to remote Chroma` for each URL or for all in one pass (upsert step is Phase 4.4; may be skipped in CI when `--skip-embed` and no vectors exist).
5. Exit non-zero if any URL fails critically; use **partial success** policy aligned with the main RAG doc.

**Same code path locally and in CI:** The Python/Node CLI that chunks and embeds should be identical in dev and in the Action to avoid train/serve skew.

---

## 6. Evaluation hooks (lightweight)

- **Chunk stats:** Log per-document: chunk count, mean/median token length, count of truncated chunks (should be ~0).
- **Sanity retrieval:** After re-index, run 3–5 fixed queries per scheme (“expense ratio”, “exit load”) and verify the top chunk’s `source_url` matches that scheme’s Groww page.

---

## 7. Summary

| Layer | Responsibility |
|-------|----------------|
| **Chunking** | Structure-aware splits + token windows with overlap; table-aware duplication; rich metadata per chunk. |
| **Embeddings** | **`BAAI/bge-large-en-v1.5`** (1024-d), local batched encode, strict truncation rules; **`chunk_id`** stable keys. |
| **Storage / retrieval index** | **Chroma Cloud only** ([Try Chroma](https://www.trychroma.com)): **`upsert`** vectors + metadata from staged files; delete/replace per scheme on `content_hash` change. **No local Chroma DB** as production index. |
| **Ops** | GitHub Actions: scrape + optional embed; **Chroma credentials** in secrets when sync is enabled; skip embed when `content_hash` unchanged (then skip Chroma update for that scheme). |

For corpus URLs, scraping cadence, and scheduler details, see [rag-architecture.md](./rag-architecture.md).

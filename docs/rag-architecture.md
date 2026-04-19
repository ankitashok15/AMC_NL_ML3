# RAG Architecture: Mutual Fund FAQ Assistant

This document describes the retrieval-augmented generation (RAG) architecture for the **facts-only mutual fund FAQ assistant** defined in [problemstatement.md](./problemstatement.md). It aligns retrieval, generation, guardrails, and UX with **curated corpus–grounded** answers (this implementation’s scope is fixed in [§3.1](#31-scope-this-implementation)), **single citations**, **short responses**, and **multi-thread** conversations.

---

## 1. Goals and Non-Goals

| Goal | Description |
|------|-------------|
| **Factual accuracy** | Answers derive only from the [curated corpus URLs in §3.1](#31-scope-this-implementation) (no documents outside that allowlist). |
| **Verifiability** | Every accepted answer includes **exactly one** source URL and a **last updated from sources** date. |
| **Compliance** | No investment advice, opinions, comparisons, or return calculations; refusals with educational links where appropriate. |
| **Operational simplicity** | Lightweight ingestion, predictable retrieval, minimal moving parts suitable for a student/small-team deliverable. |

**Non-goals:** Personalized portfolio advice, real-time NAV prediction, scraping behind logins, or storing user PII.

---

## 2. High-Level System Overview

```mermaid
flowchart LR
  subgraph sources["Corpus sources (this build)"]
    GW[Groww HDFC scheme pages]
  end

  subgraph ingest["Ingestion & indexing"]
    Fetch[Fetch & normalize]
    Chunk[Chunk & enrich metadata]
    Embed[Embed text BGE]
    VS[(Chroma Cloud index\nTry Chroma only)]
    Fetch --> Chunk --> Embed --> VS
  end

  subgraph runtime["Query runtime"]
    UI[Chat UI]
    Orch[Orchestrator]
    Router[Query router]
    Retr[Retriever]
    Gen[LLM generator]
    Guard[Output & policy checks]
    UI --> Orch
    Orch --> Router
    Router -->|factual| Retr
    Router -->|advisory/refusal| Gen
    Retr --> VS
    VS --> Retr --> Gen --> Guard --> UI
  end

  GW --> Fetch
```

**Flow summary:**

1. **Ingestion:** The five Groww scheme URLs in §3.1 are fetched by the **scraping service** on demand or via **GitHub Actions** on the **daily 09:15** schedule (or loaded from equivalent offline markdown snapshots for dev), then cleaned, **chunked and embedded** per [chunking-embeddings-architecture.md](./chunking-embeddings-architecture.md); embeddings are staged on disk (**`vectors.npz`**) and **published to Chroma Cloud** ([Try Chroma](https://www.trychroma.com)) via **`ingestion/amc_nl_ingestion/chroma_sync.py`** (**§4.4**) — **not** a local Chroma DB as the production index. CI upserts when **`CHROMA_API_KEY`**, **`CHROMA_TENANT`**, and **`CHROMA_DATABASE`** secrets are configured; otherwise the workflow runs with **`--skip-chroma-sync`** so scrape/chunk/embed still succeed but the Cloud collection is unchanged. **PDFs are not used** (see §4.1).
2. **Runtime:** User messages enter an **orchestrator** that maintains **thread state**, routes each turn through **intent classification**, runs **retrieval** for factual queries, and **generates** under strict prompts; outputs pass **guardrails** before return.

---

## 3. Corpus and Document Model

### 3.1 Scope (this implementation)

- **AMC:** HDFC Mutual Fund (Groww listing context, per project reference).
- **Schemes:** Five open-ended schemes; corpus = **exactly these public Groww scheme pages** (each page is one logical document for ingestion and citations):

| # | Scheme (short) | Source URL |
|---|----------------|------------|
| 1 | HDFC Mid-Cap Fund – Direct – Growth | `https://groww.in/mutual-funds/hdfc-mid-cap-fund-direct-growth` |
| 2 | HDFC Small Cap Fund – Direct – Growth | `https://groww.in/mutual-funds/hdfc-small-cap-fund-direct-growth` |
| 3 | HDFC Multi Cap Fund – Direct – Growth | `https://groww.in/mutual-funds/hdfc-multi-cap-fund-direct-growth` |
| 4 | HDFC Large Cap Fund – Direct – Growth | `https://groww.in/mutual-funds/hdfc-large-cap-fund-direct-growth` |
| 5 | HDFC Large and Mid Cap Fund – Direct – Growth | `https://groww.in/mutual-funds/hdfc-large-and-mid-cap-fund-direct-growth` |

- **PDFs:** Not in scope for this build—no KIM/SID/factsheet PDFs are ingested; see §4.1.
- *Note:* The [problem statement](./problemstatement.md) describes a broader URL set (AMC/AMFI/SEBI); this architecture document locks the **current** corpus to the table above unless the scope is revised.

### 3.2 Logical document schema

Each ingested unit (file or logical “document”) should carry at least:

| Field | Purpose |
|------|---------|
| `source_url` | Canonical page URL used in the single citation. |
| `document_type` | For this corpus, e.g. `groww_scheme_page`; reserved for future: `factsheet`, `kim`, `sid`, `faq`, `regulatory`, `guide` |
| `scheme_id` / `scheme_name` | Tie chunks to one of the 3–5 schemes when applicable. |
| `amc_name` | Consistent labeling in UI and logs. |
| `fetched_at` | ISO date for **“Last updated from sources”** |
| `content_hash` | Detect changes on re-ingestion. |

Chunks inherit parent metadata and add:

| Field | Purpose |
|------|---------|
| `chunk_id` | Stable id for debugging and citation resolution. |
| `chunk_index` | Order within document (for neighboring context). |

---

## 4. Ingestion Pipeline

Live corpus updates rely on a **scraping service** plus a **daily scheduler** (see §4.5). During development you can still load **pre-saved markdown/plain text** snapshots of the same five URLs without hitting the network.

### 4.1 Fetch and normalize

- **Scraping service:** For production-style runs, HTTP requests are issued **only** to the five Groww URLs in [§3.1](#31-scope-this-implementation). The service downloads each page, extracts visible text/HTML for normalization, and passes content into the pipeline below (no login, no APIs beyond public GET).
- **HTTP fetch** with polite rate limits, timeouts, and robots.txt awareness where applicable, **or** ingestion of **pre-saved markdown/plain text** snapshots of the same five URLs (equivalent content to live pages for development).
- **HTML → text:** Strip boilerplate (nav, footers); preserve headings and tables where possible (tables often hold expense ratio, loads, minimums).
- **PDFs:** **Not used in the current scope.** There is no PDF ingestion pipeline for this milestone; all chunks come from HTML-derived or provided text/markdown only. If AMC PDFs are added later, introduce a PDF text layer extractor and extend metadata (`document_type`, page hints).
- **Deduplication:** Same URL re-fetched only when `content_hash` changes or on a scheduled refresh.

### 4.2 Chunking strategy

Chunking is specified in detail (splitting algorithm, token windows, overlap, tables, chunk schema) in **[chunking-embeddings-architecture.md](./chunking-embeddings-architecture.md)**. Token counts for segmentation and sliding windows use the **same Hugging Face tokenizer** as the embedding model (**`BAAI/bge-large-en-v1.5`**), so chunk boundaries align with how text will be embedded. Defaults target **≤512 tokens** per window (BGE’s typical max sequence length), with ~64–128-token overlap unless evaluation suggests otherwise.

### 4.3 Embeddings

**Embedding model (this implementation):** **`BAAI/bge-large-en-v1.5`** (BGE English on Hugging Face — sometimes written informally as “bge-large-ev-v1.5”; the canonical id uses **`en`**). **Output dimension:** **1024**. Runs **locally** via `sentence-transformers` / Hugging Face `transformers` (no OpenAI embedding API required for indexing).

Detailed batching, truncation, normalization, and incremental upserts are in **[chunking-embeddings-architecture.md](./chunking-embeddings-architecture.md)**. Principle: **one model** for index and queries; skip re-embedding when `content_hash` is unchanged.

### 4.4 Storage (Chroma Cloud only — Phase 4.4)

**Decision:** The **authoritative retrieval index** for production RAG lives **only on Chroma Cloud** ([Try Chroma](https://www.trychroma.com)): the hosted API / database your app connects to over **HTTPS** using dashboard-issued credentials. **There is no production reliance on Chroma running locally** (no embedded local Chroma database as the system of record for retrieval).

| What | Where it lives |
|------|----------------|
| **Query-time vector index** | **Chroma Cloud only** — collections created in the Try Chroma / Chroma Cloud workspace; **all** similarity search at runtime goes here. |
| **Staging / rebuild inputs** | **Local disk** under `ingestion/data/snapshots/<scheme_id>/`: **`chunks.json`**, **`vectors.npz`**, **`embedding_manifest.json`** (Phases 4.2–4.3). These files are **not** the production index; they feed the **sync job** that **uploads** vectors + metadata to Cloud via **`upsert`**. |

**Explicit exclusions (architecture — not optional “modes”):**

- **Do not** use **`chromadb.PersistentClient`** (or any Chroma client pointed at a **local folder** / `./chroma` / `chroma.sqlite3`) as the **production** retrieval store that the assistant queries in deployment.
- **Do not** treat a **self-hosted Chroma server on your VM** as the designed default unless you intentionally revise this document; the chosen path is **managed Chroma Cloud** on Try Chroma.
- **Do** use **only** the **remote** client configuration (HTTP/gRPC or Cloud SDK as documented by Chroma for [trychroma.com](https://www.trychroma.com)) for **publish** (ingestion sync) and **query** (retriever).

**Development note:** Unit tests or short-lived dev experiments may still use **ephemeral local** stores or mocks; **production** diagram and secrets target **Chroma Cloud only**.

| Component | Role |
|-----------|------|
| **Per-scheme artifacts (staging)** | Under each scheme snapshot folder: **`chunks.json`**, **`vectors.npz`**, **`embedding_manifest.json`** (Phases 4.2–4.3). Used to **rebuild or sync** the Cloud index; **not** where the live chat reads vectors from in production. |
| **Chroma Cloud collection** | **Single logical collection** per environment (e.g. `dev` / `prod`) on **Try Chroma**, holding **1024-d** vectors aligned with **`BAAI/bge-large-en-v1.5`**, keyed by **`chunk_id`**. Metadata supports citations and filters (`source_url`, `scheme_id`, `scheme_name`, `parent_content_hash`, `fetched_at`, `document_type`). |
| **Metadata filter** | At query time against **Cloud**, constrain by **`scheme_id`** (and optionally `source_url`) when the user names a fund; **`source_url`** on every point for citations. |

**Phase 4.4 — operational steps (architecture; implemented in [`ingestion/amc_nl_ingestion/chroma_sync.py`](../ingestion/amc_nl_ingestion/chroma_sync.py)):**

1. **Provision** a Try Chroma / Chroma Cloud workspace (see [trychroma.com](https://www.trychroma.com)) and obtain **connection settings**: API base URL, **tenant / database / collection** identifiers as applicable to the hosted product, and **credentials** (API token or equivalent).
2. **Define naming:** one **collection name** for this corpus (e.g. `amc_nl_groww_corpus`) and stable **embedding space** expectation (**1024** dimensions, same as Phase 4.3).
3. **Upsert policy:** for each snapshot run, **`upsert` by `chunk_id`** (idempotent). Payload = vector from `vectors.npz` row aligned with `chunks.json`, plus metadata from **`ChunkRecord`** fields.
4. **Incremental updates:** when **`content_hash`** changes for a scheme, **delete** existing points for that scheme (filter on `scheme_id` + prior `parent_content_hash`, or delete-by-`chunk_id` list from the previous manifest) then **insert** new vectors; when hash is unchanged and Phase 4.3 skipped embed, **skip Chroma upsert** for that scheme (same as embedding skip logic).
5. **Partial failure:** if Chroma write fails for one scheme, **do not** assume the remote index is consistent — log, retry with backoff, and optionally leave a **dirty flag** in run summary for operators.
6. **Secrets:** store **Chroma Cloud host + API token** (exact variable names per [Try Chroma](https://www.trychroma.com) / Chroma Cloud docs) in environment variables / **GitHub Actions secrets** (never commit). The **assistant** and **sync job** both use **the same Cloud project** — not a separate local DB path.
7. **Observability:** log collection name, counts upserted/deleted, and latency; no user message content in logs.

**Index rebuild policy:** Same as corpus lifecycle: **full rebuild** = truncate collection or recreate + re-upsert all five schemes from disk artifacts; **incremental** = per-scheme replace when `content_hash` changes.

**Relationship to Phase 4.5:** The scheduled scrape + local snapshot pipeline can remain **artifact-first**; a separate step (or extended job) performs **Chroma sync** after successful embed. CI may skip heavy steps (`--skip-embed`); **Chroma upsert** runs only when vectors exist or when explicitly invoking a “publish index” job.

### 4.5 Scraping service and daily scheduler (GitHub Actions)

| Component | Responsibility |
|-----------|----------------|
| **Scraping service** | For each corpus URL in §3.1: fetch page, normalize to text (§4.1), compute `content_hash`, optionally persist raw HTML/text to the URL snapshot store, then run **chunking → embedding → vector upsert** per [chunking-embeddings-architecture.md](./chunking-embeddings-architecture.md), only when content changed or on forced full rebuild. Emit structured logs (per-URL status, latency, errors—no user data). |
| **Scheduler** | **GitHub Actions** `workflow` with `schedule` (cron) triggers the same pipeline so the vector index reflects **latest** Groww page data without manual runs. |

**Schedule:** **Every day at 09:15** intended as **09:15 in `Asia/Kolkata` (IST)**. GitHub-hosted runners execute `schedule` in **UTC**, so map IST to UTC (e.g. **09:15 IST = 03:45 UTC** → cron `45 3 * * *`). Document the mapping in the workflow comments to avoid ambiguity. Also expose **`workflow_dispatch`** for manual “refresh index now.”

**Secrets & permissions:** Store **Chroma Cloud / Try Chroma** credentials (remote DB URL + API token), plus any LLM API keys for generation, in **GitHub Actions secrets** or a secrets manager; never commit keys. Use a **least-privilege** token for the hosted Chroma workspace. Embedding for **BGE** remains local unless you later move embed to a service; Chroma still requires **auth for upsert and query** against the remote store.

**Runner choice:** Default **GitHub-hosted** runners are sufficient for five URLs; if scrape targets block datacenter IPs, consider a **self-hosted runner** in a region/IP range that mirrors production.

**Semantics:** Expect **at-least-once** scheduled runs; make ingestion **idempotent** via `content_hash` so unchanged pages skip heavy re-embedding.

**Failure behavior:** On scrape failure for one URL, log and retry per policy; optionally alert (e.g. Slack/email from a workflow step). Partial success: update indexes for URLs that succeeded; do not wipe the entire index if one fetch fails unless using a transactional replace strategy.

**Implementation (this repo — §4.5 CLI & CI):**

| Piece | Detail |
|-------|--------|
| **Package** | `python -m amc_nl_ingestion.cli` (`ingestion/`), same entry as **[`.github/workflows/corpus-daily-scrape.yml`](../.github/workflows/corpus-daily-scrape.yml)** (`--cleanup-before --json-summary --output-dir data/snapshots`). |
| **Scheduler logs** | Optional **`--log-file`** / **`--log-dir`**; **`ingestion/scripts/run_local_scheduler.ps1`** / **`.sh`** mirror CI with a timestamped log under **`ingestion/logs/`**. |
| **Pre-run cleanup** | **`--cleanup-before`**: removes snapshot subdirectories not in the current corpus and rotates **`scheduler-*.log`** files ( **`AMC_NL_SCHEDULER_LOG_KEEP`** ). |
| **Artifacts** | Workflow uploads **`ingestion/data/snapshots`** as a **GitHub Actions artifact** for debugging; runtime **does not read** artifacts—the live assistant queries **Chroma Cloud** populated by successful sync (see §11). |

---

## 5. Runtime: Query Orchestration

**Implementation (this repo):** Python package under **`phase_5_runtime/`** (`amc_nl_runtime`): thread store (§5.1), rule-based router (§5.2), Chroma Cloud retriever + BGE query embeddings (§6), OpenAI chat generation (§7), and post-checks (§8). CLI: `python -m amc_nl_runtime.cli` after `pip install -e phase_5_runtime`.

### 5.1 Session and multi-thread model

The assistant must support **multiple independent conversations**.

| Concept | Behavior |
|---------|----------|
| **Thread / session id** | Opaque id (UUID) created per chat; sent with every API call. |
| **Server-side store** | Per thread: recent message turns (for coherence), optional **retrieved chunk ids** last used (for debugging, not shown to user). |
| **Isolation** | No cross-thread retrieval or memory; system prompts and corpus are shared, state is not. |

```mermaid
sequenceDiagram
  participant U as User
  participant API as API / backend
  participant R as Router
  participant V as Vector store
  participant L as LLM

  U->>API: Message + thread_id
  API->>R: Classify + context
  alt Advisory or out of scope
    R->>L: Refusal template + edu link
    L->>API: Short refusal
  else Factual
    R->>V: Hybrid / filtered retrieval
    V->>R: Top-k chunks + metadata
    R->>L: Grounded prompt + chunks + rules
    L->>API: Draft answer + citation
    API->>API: Validate sentences, links, footer
  end
  API->>U: Final message
```

### 5.2 Query routing (classification)

Before retrieval, classify the user message:

| Class | Action |
|-------|--------|
| **Advisory / subjective** | “Should I…”, “best fund”, “better than…”, implicit ranking → **refusal path** (no retrieval or minimal retrieval for educational link only). |
| **Performance / returns** | Per constraints: **no calculations**; respond with pointer to the **scheme’s Groww page URL** from the corpus only, plus refusal of comparative language if needed. |
| **Pure factual** | Proceed to retrieval (expense ratio, exit load, SIP minimum, ELSS lock-in, riskometer, benchmark, download steps). |
| **Out of corpus / procedural** | If not in documents, say information is not in curated sources and suggest AMFI/SEBI educational resources—without fabricating numbers. |

Implementation options: lightweight classifier (rules + keywords), a small LLM classification call, or a single LLM call with structured JSON output (`intent`, `needs_retrieval`).

---

## 6. Retrieval Layer

**Implementation (this repo):** Python package **`phase_6_retrieval/`** (`amc_nl_retrieval`): §6.1 query preprocessing for embedding, §6.2 dense Chroma retrieval + optional cross-encoder rerank + context packing, §6.3 evidence labels and recency ordering. Installs on top of **`phase_5_runtime`**. Environment variables are listed in `phase_6_retrieval/README.md`.

### 6.1 Query preprocessing

- **Normalize** fund names and map to `scheme_id` using a small alias table from your chosen schemes.
- **Expand** abbreviations (ELSS, SIP, STP) only for embedding query text; do not invent new facts.

### 6.2 Retrieval strategy

1. **Metadata pre-filter** when scheme is identified (reduces noise from other schemes).
2. **Dense retrieval:** top-`k` chunks (e.g., `k=5–8`).
3. **Optional re-ranking:** cross-encoder or LLM-based rerank on top-`k'` for 5–10 chunks (quality ↑, cost/latency ↑).
4. **Context assembly:** Pass **only** the top 3–5 chunks after rerank into the generator to stay within token limits and reduce hallucination.

### 6.3 Handling conflicting or missing evidence

- If retrieved chunks **do not** clearly support an answer: respond that the curated sources do not contain that detail **and** provide one link from the five Groww URLs in §3.1 when still relevant—do not guess.
- If **multiple chunks** disagree (e.g., page updated partially): prefer the **most recent `fetched_at`** for that scheme’s document and mention uncertainty briefly within the 3-sentence cap or defer to that scheme’s Groww URL only—per product policy.

---

## 7. Generation Layer

**Implementation (this repo):** Python package **`phase_7_generation/`** (`amc_nl_generation`): §7.1 prompts, structured JSON outputs (`answer_sentences`, `citation_url`). Default LLM provider is **Groq** (`GROQ_API_KEY`, OpenAI-compatible Chat Completions); optional **OpenAI** (`AMC_NL_LLM_PROVIDER=openai`). Phase 5 `amc_nl_runtime.generation.generate_json_answer` delegates here when Phase 7 is installed; otherwise a minimal OpenAI-only fallback remains in Phase 5.

### 7.1 System prompt constraints (summarized)

- Facts only; **no** advice, **no** “you should”, **no** comparisons, **no** predicted returns.
- Use **only** provided context chunks for numerical and procedural claims.
- Output **at most 3 sentences** of body text.
- Include **exactly one** citation: the **`source_url`** chosen from the chunk used (or a designated canonical URL for that answer).
- Append footer line: `Last updated from sources: <YYYY-MM-DD>` using **`fetched_at`** from the cited chunk’s parent document (or max date across used chunks—define one rule and stick to it).

### 7.2 Citation selection

- After generation, **programmatically** attach citation:
  - Either require the model to return structured output (`answer_sentences`, `citation_url`) **or**
  - Derive citation URL from the **single chunk** designated as primary support (e.g., highest rerank score among chunks that contributed numbers).

This reduces wrong or multiple links.

### 7.3 Refusal path

- Fixed templates + one educational link (AMFI/SEBI) from an allowlist stored in config.
- Tone: polite, brief, reinforces facts-only scope.

---

## 8. Guardrails and Validation (Post-Generation)

**Implementation (this repo):** Python package **`phase_8_guardrails/`** (`amc_nl_guardrails`): sentence/link/footer/advisory checks, optional URL-in-body detection, footer date parsing, optional **one repair** generation via Phase 7 (`AMC_NL_GUARDRAIL_REPAIR=1`), then **safe fallback** text. Phase 5 `validate_reply` delegates here when Phase 8 is installed; light **PII pattern** helpers align with §9 (`pii.py`).

Automated checks before returning to UI:

| Check | Intent |
|-------|--------|
| **Sentence count** | ≤ 3 sentences for accepted factual answers (exclude footer from count if desired—define consistently). |
| **Single HTTP(S) link** | Exactly one allowed URL in the body or a dedicated citation field; link must be in **allowlist** (curated corpus URLs + AMFI/SEBI edu links). |
| **Footer present** | Contains `Last updated from sources:` and a parseable date. |
| **Forbidden patterns** | Flag advisory language (“I recommend”, “best”, “should invest”) for retry or hard refusal. |

On failure: one **repair** LLM call with constraint reminders, or fall back to safe refusal + educational link.

---

## 9. Privacy and Security Architecture

Aligned with problem constraints:

| Requirement | Design implication |
|-------------|-------------------|
| No PAN, Aadhaar, accounts, OTPs, email, phone | UI and API **reject** or strip patterns; do not log raw messages containing them if accidentally pasted. |
| Minimal collection | Prefer **no accounts**; thread id is anonymous. |
| Logs | Log only technical metadata (latency, errors), not message content, unless explicitly required for debugging in a secured environment. |

**Implementation (this repo):** Python package **`phase_9_privacy/`** (`amc_nl_privacy`): regex **screening** (`screen_incoming_message`) — default **strict** refusal when PAN/Aadhaar-like, phone, email, long digit runs, or OTP-like tokens are detected (`AMC_NL_PRIVACY_STRICT=1`); optional **redact-and-continue** when strict is off. **Anonymous** `thread_id` validation helpers (UUID v4). **Safe logging** helper (`log_turn_metadata`) omits chat text unless `AMC_NL_LOG_USER_CONTENT=1`. Phase 5 **orchestrator** calls screening at the start of `handle_turn` when Phase 9 is installed. Phase 8 **`pii.py`** delegates scan/strip to Phase 9 when both packages are present.

---

## 10. API and UI Boundaries

| Surface | Responsibility |
|---------|----------------|
| **UI** | Welcome message, three example questions, visible disclaimer (“Facts-only. No investment advice.”), chat input, thread switching if multi-chat UX is implemented. |
| **Backend** | Thread CRUD, orchestration, retrieval, generation, validation. |
| **Static config** | AMC name, scheme list, allowlisted domains, educational URLs for refusals. |

**Implementation (this repo):** Python package **`phase_10_api_ui/`** (`amc_nl_api`): **FastAPI** server with **`GET /api/config`** (welcome, disclaimer, three example questions, corpus scheme list, allowlisted hosts, educational URLs), **thread CRUD** (`POST/GET/DELETE /api/threads`), chat via **`POST /api/threads/{thread_id}/messages`** (delegates to Phase 5 **orchestrator**). Bundled **static UI** (`amc_nl_api/static/`) — sidebar for **new chat / thread switching**, visible **disclaimer**, example prompts. CLI: **`amc-api`** after `pip install -e phase_10_api_ui`. Session store gains **`clear_thread`** for delete. An alternative **interactive** deployment surface is **Streamlit** (same **orchestrator** stack); see **[deployment-plan.md](./deployment-plan.md)**.

---

## 11. Deployment Topology (Reference)

```mermaid
flowchart TB
  subgraph client["Client"]
    Web[Minimal web UI]
  end

  subgraph app["Application tier"]
    API[HTTP API]
    Sess[Session / thread store]
    Pipe[RAG pipeline]
  end

  subgraph data["Data tier"]
    Vec[(Vector DB)]
    Cache[URL snapshot store]
  end

  subgraph jobs["Ingestion jobs"]
    Sched[GitHub Actions cron 09:15 IST]
    Scrape[Scraping + chunk + embed]
  end

  subgraph external["External read-only"]
    Src[Groww scheme pages §3.1]
  end

  Web --> API
  API --> Sess
  API --> Pipe
  Pipe --> Vec
  Sched --> Scrape
  Scrape --> Src
  Scrape --> Cache
  Scrape --> Vec
```

- **Development:** Single process + **Chroma Cloud** (or mocks in tests); optional snapshots under `ingestion/data/snapshots`; run the same **chunk → embed → upsert** CLI as in CI (see [chunking-embeddings-architecture.md](./chunking-embeddings-architecture.md)); trigger workflows manually via **`workflow_dispatch`** or **`ingestion/scripts/run_local_scheduler.*`** locally.
- **Small production:** **GitHub Actions** runs **daily at 09:15 IST** (§4.5, cron in UTC) to refresh snapshots and upsert to **Chroma Cloud**. The **runtime API or Streamlit app** (see **[deployment-plan.md](./deployment-plan.md)**) reads **only from Chroma** at query time—not from uploaded workflow artifacts (artifacts are for audit/debug).

---

## 12. Evaluation and Success Criteria Mapping

| Success criterion | Architectural mechanism |
|-------------------|-------------------------|
| Accurate retrieval | Curated corpus, scheme filters, reranking, abstain when evidence is weak. |
| Facts-only | Router + system prompt + output validation. |
| Valid citations | Allowlisted URLs + structured citation + single-link rule. |
| Proper refusal | Dedicated advisory path + educational links. |
| Multi-thread | Thread id + isolated server-side history. |

Suggested offline checks: small labeled set of queries (factual/advisory/out-of-scope) measuring retrieval hit rate, citation correctness, and refusal precision. A broader **edge-case checklist** for regression-style evaluation is in **[evaluation-edge-cases.md](./evaluation-edge-cases.md)**.

---

## 13. Known Limitations

- **Stale data:** Groww pages change; answers are only as current as last successful run of the scraping job (`fetched_at`). The **daily 09:15** schedule (§4.5) bounds staleness to roughly one day unless a run fails.
- **HTML/table extraction:** Layout-heavy pages can lose structure; manual spot-checking of the five URLs helps. (No PDF/OCR errors in this phase because PDFs are out of scope.)
- **Scope boundary:** Corpus is **five** Groww scheme pages only—many user questions will correctly receive “not in curated corpus” responses unless the scope is expanded.
- **LLM drift:** Even with RAG, models can over-generalize; validation and abstention rules are mandatory.

---

## 14. Summary

This RAG architecture prioritizes **trustworthy, source-grounded** responses over maximal cleverness: a **curated corpus** (currently the five HDFC Groww URLs in §3.1, **no PDFs**), refreshed by a **scraping service** orchestrated by **GitHub Actions** on a **daily 09:15 IST** schedule (§4.5), with **chunking** tokenizer-aligned and **embeddings** using **`BAAI/bge-large-en-v1.5`**, and **retrieval index on Chroma Cloud only** via **Try Chroma** ([trychroma.com](https://www.trychroma.com)) in §4.4 (**no local Chroma** as production store) (details in [chunking-embeddings-architecture.md](./chunking-embeddings-architecture.md)). The design uses **metadata-aware retrieval**, **strict routing** for advisory queries, **constrained generation** (three sentences, one link, dated footer), and **programmatic validation**. **Multi-thread** support is achieved through anonymous **session ids** and isolated per-thread history, without storing personal data—matching the mutual fund FAQ assistant’s compliance and transparency goals.

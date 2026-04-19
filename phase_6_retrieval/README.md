# Phase 6 — Retrieval layer (`docs/rag-architecture.md` §6)

| § | Implementation |
|---|------------------|
| **6.1** | `query_preprocess.py` — normalize whitespace; expand ELSS / SIP / STP / STP / SWP for **embedding text only** (does not alter user-visible strings). |
| **6.2** | `pipeline.py` — metadata filter via Phase 5 `retrieve_chunks`; dense top-`k`; optional **cross-encoder** rerank (`AMC_NL_RERANK=1`); **context assembly** top 3–5 chunks for the generator. |
| **6.3** | `evidence.py` — score/distance threshold → `strong` / `weak` / `empty`; **recency ordering** when chunk metadata disagrees (`fetched_at`); abstention copy when evidence is weak or empty. |

## Install (monorepo)

Phase 6 depends on **`amc-nl-runtime`** (Phase 5). From repo root:

```bash
pip install -e phase_5_runtime
pip install -e phase_6_retrieval
```

The Phase 5 orchestrator **auto-detects** `amc_nl_retrieval` and uses `retrieve_for_turn()` when import succeeds.

## Environment

| Variable | Default | Purpose |
|----------|---------|---------|
| `AMC_NL_RERANK` | `0` | Set `1` to load cross-encoder reranker (`cross-encoder/ms-marco-MiniLM-L-6-v2`). |
| `AMC_NL_RERANK_MODEL` | `cross-encoder/ms-marco-MiniLM-L-6-v2` | Cross-encoder id. |
| `AMC_NL_DENSE_TOP_K` | `12` | Initial Chroma hits before rerank/cap. |
| `AMC_NL_CONTEXT_CHUNKS` | `5` | Chunks passed to the LLM (§6.2). |
| `AMC_NL_RETRIEVAL_MAX_DIST` | `0.55` | Best-hit Chroma distance above this ⇒ **weak** evidence (cosine space; tune empirically). |

Same **Chroma + BGE** variables as ingestion / Phase 5.

## Tests

```bash
pytest tests -q
```

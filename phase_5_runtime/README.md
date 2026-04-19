# Phase 5 — Runtime: query orchestration

Implements **`docs/rag-architecture.md` §5–§8** (runtime orchestration, routing, retrieval against **Chroma Cloud**, constrained generation, guardrails).

| Area | Module |
|------|--------|
| §5.1 Sessions / threads | `amc_nl_runtime/session.py` |
| §5.2 Query routing | `amc_nl_runtime/routing.py` |
| §6 Retrieval | `amc_nl_runtime/retriever.py` (dense + metadata filter) |
| §7 Generation | `amc_nl_runtime/generation.py` |
| §8 Validation | `amc_nl_runtime/guardrails.py` |
| Pipeline | `amc_nl_runtime/orchestrator.py` |

## Install

From repo root:

```bash
cd phase_5_runtime
pip install -e ".[dev]"
```

## Environment

Same **Chroma Cloud** variables as ingestion (`CHROMA_API_KEY`, `CHROMA_TENANT`, `CHROMA_DATABASE`, optional `AMC_NL_CHROMA_COLLECTION`), plus **`AMC_NL_EMBEDDING_MODEL_ID`** (default `BAAI/bge-large-en-v1.5`) for query embeddings.

For LLM answers, install **`phase_7_generation`** and set **`GROQ_API_KEY`** (default) or **`AMC_NL_LLM_PROVIDER=openai`** with **`OPENAI_API_KEY`**. Without keys, advisory/refusal paths still work; factual answers fall back to a “generation not configured” notice.

Load `.env` from repo root when using the CLI (same pattern as ingestion).

## CLI smoke test

```bash
cd phase_5_runtime
python -m amc_nl_runtime.cli --message "What is the expense ratio for HDFC Mid-Cap?"
```

## Tests

```bash
pytest tests -q
```

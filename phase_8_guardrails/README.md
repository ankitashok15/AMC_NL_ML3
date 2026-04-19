# Phase 8 — Guardrails & validation (`docs/rag-architecture.md` §8)

| Check | Module |
|-------|--------|
| Sentence count (≤3), citation allowlist, footer + date | `validation.py` |
| Multiple URLs in body | `validation.py` |
| Optional PII hints (§9 alignment) | `pii.py` |
| One repair LLM round | `repair.py` (needs `phase_7_generation`) |
| Safe fallback when checks still fail | `fallback.py`, `pipeline.py` |

## Install

```bash
pip install -e phase_5_runtime
pip install -e phase_8_guardrails
# Optional repair (Groq/OpenAI):
pip install -e phase_7_generation
```

## Environment

| Variable | Default | Purpose |
|----------|---------|---------|
| `AMC_NL_GUARDRAIL_REPAIR` | `0` | Set `1` to run one repair generation pass when validation fails (requires Phase 7). |

Phase 5 `validate_reply` re-exports from this package when installed. The orchestrator calls `post_process_factual_answer` when Phase 8 is importable.

## Tests

```bash
pytest tests -q
```

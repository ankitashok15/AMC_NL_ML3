# Phase 7 — Generation layer (`docs/rag-architecture.md` §7)

Structured JSON generation (`answer_sentences`, `citation_url`) over retrieved chunks, with **Groq** as the default LLM (OpenAI-compatible Chat Completions API).

## Install

```bash
pip install -e phase_5_runtime
pip install -e phase_7_generation
```

Phase 5’s `amc_nl_runtime.generation` re-exports `generate_json_answer` from this package when installed.

## Environment

| Variable | Default | Purpose |
|----------|---------|---------|
| `AMC_NL_LLM_PROVIDER` | `groq` | `groq` or `openai` |
| `GROQ_API_KEY` | — | Required for Groq ([console.groq.com](https://console.groq.com)) |
| `AMC_NL_GROQ_MODEL` | `llama-3.3-70b-versatile` | Groq model id |
| `OPENAI_API_KEY` | — | If `AMC_NL_LLM_PROVIDER=openai` |
| `AMC_NL_LLM_MODEL` | `gpt-4o-mini` | OpenAI model id |

`format_footer` remains in `amc_nl_runtime.generation` (used by the orchestrator).

## Tests

```bash
pytest tests -q
```

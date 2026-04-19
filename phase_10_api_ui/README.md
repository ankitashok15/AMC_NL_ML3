# Phase 10 — API & UI boundaries (`docs/rag-architecture.md` §10)

| Piece | Role |
|-------|------|
| **`amc_nl_api.app`** | FastAPI app: **`GET /api/config`**, thread **CRUD** (`/api/threads`), **`POST …/messages`** → orchestrator |
| **`amc_nl_api.static/`** | Minimal chat UI: welcome, disclaimer, three example prompts, sidebar thread switcher |
| **`static_config.build_ui_config`** | AMC name, curated schemes, educational URLs, allowlisted domains — derived from `amc_nl_runtime.corpus` + config |

## Install

```bash
pip install -e ./phase_5_runtime
pip install -e ./phase_10_api_ui
```

Optional: install `phase_9_privacy` editable so thread ids match Phase 9 helpers and orchestrator privacy screening stays active.

## Run

```bash
amc-api --host 127.0.0.1 --port 8080
# or
python -m amc_nl_api.cli --reload
```

Open **http://127.0.0.1:8080/** — static UI talks to the API on the same origin.

## Environment

| Variable | Default | Purpose |
|----------|---------|---------|
| `AMC_NL_API_HOST` | `127.0.0.1` | Bind address |
| `AMC_NL_API_PORT` | `8080` | Bind port |
| `AMC_NL_API_CHUNK_PREVIEW` | `0` | If `1`, assistant responses include trimmed `retrieved_chunks` metadata |

Generation / Chroma variables are unchanged from Phase 5–7 (see repo `.env.example`).

## Tests

```bash
pip install -e ./phase_10_api_ui[dev]
pytest phase_10_api_ui/tests -q
```

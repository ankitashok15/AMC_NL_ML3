# Deployment plan — scheduler, backend, frontend

This document describes a **reference deployment** aligned with [rag-architecture.md §4.5, §10, §11](./rag-architecture.md):

| Tier | Platform | Responsibility |
|------|-----------|----------------|
| **Ingestion scheduler** | **GitHub Actions** | Daily corpus pipeline: scrape → chunk → embed → Chroma Cloud |
| **Backend API** | **Render** | FastAPI app (`phase_10_api_ui` / `amc_nl_api`): orchestration, RAG, thread store |
| **Frontend** | **Vercel** | Static hosting for the Phase 10 chat UI, calling the Render API over HTTPS |

---

## 1. Architecture (target)

```mermaid
flowchart LR
  subgraph ci["GitHub Actions"]
    CRON[schedule / workflow_dispatch]
    CLI[amc_nl_ingestion.cli]
    CHROMA[(Chroma Cloud)]
    CRON --> CLI
    CLI --> CHROMA
  end

  subgraph render["Render"]
    API[FastAPI / uvicorn]
  end

  subgraph vercel["Vercel"]
    UI[Static HTML/JS/CSS]
  end

  Users((Users)) --> UI
  UI -->|HTTPS JSON| API
  API --> CHROMA
```

- **Scheduler** does not run on Render or Vercel; it runs in CI and **only** updates the vector index (and local-style artifacts in workflow logs/artifacts).
- **Runtime chat** uses the **same** Chroma Cloud project/collection the sync job writes to.

---

## 2. GitHub Actions — ingestion scheduler

**Source:** [`.github/workflows/corpus-daily-scrape.yml`](../.github/workflows/corpus-daily-scrape.yml)

| Item | Detail |
|------|--------|
| **Trigger** | Cron **03:45 UTC** (= **09:15 IST**) and **`workflow_dispatch`** |
| **Working directory** | `ingestion/` |
| **Command** | `python -m amc_nl_ingestion.cli --cleanup-before --json-summary --output-dir data/snapshots` |
| **Artifacts** | Upload `ingestion/data/snapshots` for debugging (optional retention policy in workflow) |

**Repository secrets (required for full pipeline):**

| Secret | Purpose |
|--------|---------|
| `CHROMA_API_KEY` | Try Chroma / Chroma Cloud |
| `CHROMA_TENANT` | Tenant UUID |
| `CHROMA_DATABASE` | Database name |
| `HF_TOKEN` | Optional — gated Hugging Face models |

**Operational notes:**

- Fail the job if any corpus URL fails (workflow already enforces success).
- Schedulers use **UTC**; comments in the YAML document the IST mapping.
- **`--cleanup-before`** prunes orphan snapshot dirs (not in corpus) and old **`scheduler-*.log`**-style files under inferred log paths in CI context (minimal effect unless logs are persisted).

---

## 3. Render — backend (FastAPI)

### 3.1 Service shape

| Setting | Suggested value |
|---------|-------------------|
| **Type** | Web Service |
| **Runtime** | Python **3.12** (match CI where possible) |
| **Build command** | Install repo packages (example): `pip install -e ./phase_5_runtime -e ./phase_6_retrieval -e ./phase_7_generation -e ./phase_8_guardrails -e ./phase_9_privacy -e ./phase_10_api_ui` (trim optional phases to what you deploy) |
| **Start command** | `amc-api --host 0.0.0.0 --port $PORT` (Render sets **`PORT`**) |

Root directory in Render should be the **repository root** (or a subdirectory if you use a monorepo deploy subfolder), with **`PYTHONPATH`** / installs pointing at `phase_*` packages.

### 3.2 Environment variables (backend)

Set in Render **Environment** (never commit secrets):

| Variable | Notes |
|----------|--------|
| **`PORT`** | Injected by Render; use **`amc-api`** with `$PORT` as above. |
| **`CHROMA_API_KEY`**, **`CHROMA_TENANT`**, **`CHROMA_DATABASE`** | Same Cloud project as the GitHub scheduler. |
| **`GROQ_API_KEY`** / **`AMC_NL_LLM_*`** | Phase 7 generation per [`.env.example`](../.env.example). |
| **`AMC_NL_*`** | Retrieval, guardrails, privacy flags as needed. |

### 3.3 Cross-origin API (Render ↔ Vercel)

The Phase 10 UI today uses **same-origin** paths (`/api/config`, `/api/threads`, …). When the UI is on **Vercel** and the API on **Render**, the browser origin differs → you must:

1. **Backend:** Enable **CORS** on FastAPI for your Vercel origin(s), e.g. `https://your-app.vercel.app` (and preview URLs if desired).
2. **Frontend:** Point all API calls at the Render base URL (e.g. `https://amc-nl-api.onrender.com`) via a **build-time or runtime config** (environment variable on Vercel, or a small `config.js` generated at build).

Until CORS and a configurable API base URL are implemented in code, treat this as a **go-live checklist** item.

### 3.4 Session store

The default **`SessionStore`** is **in-memory** per process. On Render:

- **Single instance:** acceptable for demos.
- **Scale / multiple instances:** users may hit different replicas → thread history can appear inconsistent unless you add a **shared session store** (Redis, database) later.

Document this limitation in release notes.

---

## 4. Vercel — frontend

### 4.1 What to deploy

Deploy the **static assets** from `phase_10_api_ui/amc_nl_api/static/` (`index.html`, `styles.css`, `app.js`), **or** a small build step that copies them and injects `PUBLIC_API_BASE_URL`.

### 4.2 Vercel configuration (conceptual)

| Setting | Detail |
|---------|--------|
| **Framework** | Other / static |
| **Output** | Directory containing `index.html` |
| **Env** | `NEXT_PUBLIC_AMC_NL_API_URL` or `VITE_*` / plain `PUBLIC_API_BASE` — must match whatever the JS uses after you add the configurable base URL |

### 4.3 DNS and HTTPS

- Vercel provides HTTPS for the UI.
- Render provides HTTPS for the API.
- Ensure the UI never sends secrets; only the backend holds LLM/Chroma keys.

---

## 5. End-to-end data flow

1. **GitHub Actions** (scheduled) refreshes Groww snapshots, re-embeds when content changes, **upserts** vectors to **Chroma Cloud**.
2. **Render** runtime connects to the **same** Chroma collection for retrieval.
3. **Vercel** serves the chat UI; users call **Render** for `/api/config` and `/api/threads/...`.

---

## 6. Security and compliance (short)

| Topic | Action |
|-------|--------|
| Secrets | GitHub Secrets for CI; Render/Vercel env for runtime; never commit `.env`. |
| CORS | Restrict origins to your Vercel domain(s), not `*`, in production. |
| Privacy | Keep **`AMC_NL_PRIVACY_STRICT=1`** and **`AMC_NL_LOG_USER_CONTENT=0`** in production unless auditing under controlled access. |
| Rate limits | Consider Render plan limits and optional API throttling for abuse. |

---

## 7. Rollout checklist

1. [ ] Chroma Cloud collection populated by at least one successful **`workflow_dispatch`** run.
2. [ ] Render web service healthy (`GET /api/config` returns JSON).
3. [ ] CORS + absolute API URL wired for Vercel → Render.
4. [ ] Smoke test: create thread, send factual query, verify citation domain allowlist.
5. [ ] Confirm scheduler cron still runs and **`run_summary.json`** / artifacts look sane on failures.

---

## 8. Known gaps (document only)

- **Split UI/API:** requires code changes (CORS + configurable API base in `app.js`) — tracked as implementation work, not automatic from this document alone.
- **Sticky sessions:** not provided by default; multi-instance Render needs external session storage for strict thread continuity.

---

## Document history

- Initial deployment plan: GitHub Actions scheduler, Render backend, Vercel frontend.

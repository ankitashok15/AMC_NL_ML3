# Deployment plan — scheduler, backend, frontend

This document describes a **reference deployment** aligned with [rag-architecture.md §4.5, §10, §11](./rag-architecture.md):

| Tier | Platform | Responsibility |
|------|-----------|----------------|
| **Ingestion scheduler** | **GitHub Actions** | Daily corpus pipeline: scrape → chunk → embed → Chroma Cloud |
| **Backend** | **Streamlit** | Interactive app (orchestration, RAG, thread store, chat UI in one Python process) |
| **Frontend** | **Vercel** | Static hosting for the Phase 10 chat UI: `phase_10_api_ui/amc_nl_api/static/` |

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

  subgraph streamlit["Streamlit"]
    APP[Streamlit app]
  end

  subgraph vercel["Vercel"]
    UI[Static HTML/JS/CSS]
  end

  Users((Users)) --> APP
  Users --> UI
  APP --> CHROMA
```

- **Scheduler** does not run inside Streamlit or Vercel; it runs in CI and **only** updates the vector index (and local-style artifacts in workflow logs/artifacts).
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

## 3. Streamlit — backend (interactive app)

### 3.1 Service shape

| Setting | Suggested value |
|---------|-------------------|
| **Runtime** | Python **3.12** (match CI where possible) |
| **Dependencies** | Install repo packages (example): `pip install -e ./phase_5_runtime -e ./phase_6_retrieval -e ./phase_7_generation -e ./phase_8_guardrails -e ./phase_9_privacy streamlit` (trim optional phases to what you deploy) plus a **`streamlit run …`** entry module that calls the existing **orchestrator** (`phase_5_runtime`). |
| **Start command** | `streamlit run your_app.py --server.port $PORT --server.address 0.0.0.0` when the host injects **`PORT`** (e.g. Streamlit Community Cloud or any PaaS). |

Repository layout should expose **`phase_*`** packages from the **repository root**, same as local editable installs.

### 3.2 Environment variables (Streamlit app host)

Set in the Streamlit deployment **Secrets / Environment** (never commit secrets):

| Variable | Notes |
|----------|--------|
| **`CHROMA_API_KEY`**, **`CHROMA_TENANT`**, **`CHROMA_DATABASE`** | Same Cloud project as the GitHub scheduler. |
| **`GROQ_API_KEY`** / **`AMC_NL_LLM_*`** | Phase 7 generation per [`.env.example`](../.env.example). |
| **`AMC_NL_*`** | Retrieval, guardrails, privacy flags as needed. |

### 3.3 Streamlit ↔ Vercel static UI

If you **also** deploy the Phase 10 **static** bundle on **Vercel**, that UI expects HTTP JSON endpoints (`/api/config`, `/api/threads`, …). **Streamlit is not FastAPI**: it does not expose those routes unless you run **`phase_10_api_ui`** separately or add a thin API. Treat dual deployment as optional; the Streamlit app can own the full chat UX without Vercel.

### 3.4 Session store

The default **`SessionStore`** is **in-memory** per Streamlit process:

- **Single replica:** acceptable for demos.
- **Multiple replicas / restarts:** session state resets unless you add a **shared session store** (Redis, database) later.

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

- Vercel provides HTTPS for the static UI.
- Ensure the UI never sends secrets; only server-side processes hold LLM/Chroma keys.

---

## 5. End-to-end data flow

1. **GitHub Actions** (scheduled) refreshes Groww snapshots, re-embeds when content changes, **upserts** vectors to **Chroma Cloud**.
2. **Streamlit** runtime connects to the **same** Chroma collection for retrieval.
3. **Vercel** can serve the static chat assets if you maintain that path; otherwise users rely on the Streamlit UI only.

---

## 6. Security and compliance (short)

| Topic | Action |
|-------|--------|
| Secrets | GitHub Secrets for CI; Streamlit/Vercel env for runtime; never commit `.env`. |
| CORS | Relevant only if a **browser** static site on another origin calls a **REST API**; Streamlit’s default app is same-origin to itself. |
| Privacy | Keep **`AMC_NL_PRIVACY_STRICT=1`** and **`AMC_NL_LOG_USER_CONTENT=0`** in production unless auditing under controlled access. |
| Rate limits | Consider host plan limits (Streamlit Cloud / process limits) and optional throttling for abuse. |

---

## 7. Rollout checklist

1. [ ] Chroma Cloud collection populated by at least one successful **`workflow_dispatch`** run.
2. [ ] Streamlit app loads and can run a factual query against Chroma-backed retrieval.
3. [ ] If using Vercel static UI + separate API, CORS + API base URL wired (see Phase 10 FastAPI path only when that stack is deployed).
4. [ ] Smoke test: thread continuity within one Streamlit session; verify citation domain allowlist.
5. [ ] Confirm scheduler cron still runs and **`run_summary.json`** / artifacts look sane on failures.

---

## 8. Known gaps (document only)

- **Streamlit vs Phase 10 FastAPI:** This repo’s packaged HTTP API remains **`amc_nl_api`** (FastAPI). Streamlit deployment is an alternative **surface** using the same **`Orchestrator`** underneath unless you bridge both.
- **Sticky sessions:** not provided by default across Streamlit replicas or cold starts without external storage.

---

## Document history

- Initial deployment plan: GitHub Actions scheduler, Render backend, Vercel frontend.
- Backend hosting narrative updated from Render to **Streamlit** (same scheduler + Vercel frontend rows preserved).

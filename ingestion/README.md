# Ingestion pipeline (`docs/rag-architecture.md`)

Python package **`amc_nl_ingestion`** implements the ingestion stages for the mutual fund FAQ corpus.

| Folder | Phase (RAG doc) | Status |
|--------|-----------------|--------|
| [phase_4_1_fetch_normalize](./phase_4_1_fetch_normalize/) | §4.1 Fetch & normalize | Implemented — blocks + boilerplate strip + robots + offline MD ([README](./phase_4_1_fetch_normalize/README.md)) |
| [phase_4_2_chunking](./phase_4_2_chunking/) | §4.2 Chunking | Implemented — two-phase splitter, `chunks.json` ([README](./phase_4_2_chunking/README.md)) |
| [phase_4_3_embeddings](./phase_4_3_embeddings/) | §4.3 Embeddings | Implemented — BGE + `vectors.npz` ([README](./phase_4_3_embeddings/README.md)) |
| [phase_4_4_storage](./phase_4_4_storage/) | §4.4 Chroma Cloud only (Try Chroma) | Architecture documented; **code not started** — no local `PersistentClient` in prod ([README](./phase_4_4_storage/README.md)) |
| [phase_4_5_scrape_scheduler](./phase_4_5_scrape_scheduler/) | §4.5 Scrape + GitHub Actions | Implemented (`pipeline.py`, `snapshot_store.py`, `cli.py`; workflow in repo `.github/workflows/`) |

## Quick start (local)

From the **`ingestion/`** directory:

```bash
python -m pip install -e .
python -m amc_nl_ingestion.cli --output-dir data/snapshots --json-summary
```

After install, the console script `amc-scrape` may also be available if your Python `Scripts` directory is on `PATH`.

Snapshots are written under `data/snapshots/<scheme_id>/`: `page.html`, `normalized.txt`, **`blocks.json`** (§4.1), **`chunks.json`** (§4.2), `metadata.json`, plus `.ingestion_state.json` and `run_summary.json`.

Use **`--offline-dir`** with `<scheme_id>.md` files for development without HTTP; **`--skip-robots-check`** avoids an extra `robots.txt` request.

**Embeddings:** **`sentence-transformers`** loads **`BAAI/bge-large-en-v1.5`** for Phase 4.3 (first run downloads ~1.3GB model weights). Outputs **`vectors.npz`** + **`embedding_manifest.json`** per scheme. **`--skip-embed`** skips encoding (GitHub Actions default); **`--force-embed`** recomputes vectors even when `content_hash` is unchanged.

## Scheduled runs

GitHub Actions workflow **Corpus daily scrape** (`.github/workflows/corpus-daily-scrape.yml`) runs daily at **09:15 IST** (`cron: 45 3 * * *` UTC) and supports **workflow_dispatch** for manual runs.

### Run the same pipeline locally (verify all ingest phases)

This mirrors CI: fetch → normalize → snapshot → chunk → embed → Chroma upsert (unless you pass skips). Load **`CHROMA_*`** / **`HF_TOKEN`** from the repo-root `.env` like GitHub Secrets.

**Windows** (from repo root):

```powershell
.\ingestion\scripts\run_local_scheduler.ps1
```

**Linux/macOS**:

```bash
bash ingestion/scripts/run_local_scheduler.sh
```

Each run writes a detailed log to **`ingestion/logs/scheduler-YYYYMMDD-HHMMSS.log`** (ignored by git) and prints the path on stderr. Equivalent manual invocation:

```bash
python -m amc_nl_ingestion.cli --json-summary --output-dir data/snapshots --log-dir logs
```

Optional CLI flags: **`--log-file PATH`** (fixed filename), **`-v`** / **`--verbose`** (DEBUG). Any extra args can be appended to the shell scripts (e.g. **`--skip-embed`** for a lighter check).

**Stale data cleanup (`--cleanup-before`):** Before fetching, removes **snapshot subdirectories** whose names are **not** in the current corpus (e.g. old schemes), and keeps only the **newest N** files matching **`scheduler-*.log`** under `ingestion/logs` (same directory the local scheduler writes to). N defaults to **`10`**; override with **`--scheduler-log-keep`** or **`AMC_NL_SCHEDULER_LOG_KEEP`**. Use **`--scheduler-log-dir`** if your logs live outside the inferred path (`…/data/snapshots` → `…/logs`).

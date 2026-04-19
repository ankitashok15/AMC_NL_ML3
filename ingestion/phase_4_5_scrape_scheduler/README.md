# Phase 4.5 — Scraping service & daily scheduler (GitHub Actions)

Maps to **§4.5** in [`docs/rag-architecture.md`](../../docs/rag-architecture.md).

## Implementation

| Piece | Location |
|-------|----------|
| Orchestration | [`../amc_nl_ingestion/pipeline.py`](../amc_nl_ingestion/pipeline.py) — fetch all corpus URLs, write snapshots, update hash state |
| Snapshot store | [`../amc_nl_ingestion/snapshot_store.py`](../amc_nl_ingestion/snapshot_store.py) |
| CLI | [`../amc_nl_ingestion/cli.py`](../amc_nl_ingestion/cli.py) — run as `python -m amc_nl_ingestion.cli` (or `amc-scrape` if on `PATH`) |
| Scheduler | [`../../.github/workflows/corpus-daily-scrape.yml`](../../.github/workflows/corpus-daily-scrape.yml) — **09:15 IST** (`45 3 * * *` UTC), **`workflow_dispatch`** |

Chunking → embedding → vector upsert will attach here once Phases **4.2–4.4** exist; **`content_changed_vs_previous`** in each `metadata.json` supports skipping heavy steps when hashes match.

## Run locally

```bash
cd ingestion
pip install -e .
python -m amc_nl_ingestion.cli --output-dir data/snapshots --json-summary
```

# Phase 4.1 — Fetch & normalize

Implements **[§4.1](../../docs/rag-architecture.md#41-fetch-and-normalize)** of `rag-architecture.md` and **[§2.3](../../docs/chunking-embeddings-architecture.md#23-normalized-text-structure-before-chunking)** of `chunking-embeddings-architecture.md`.

## Outputs (per corpus URL)

| Artifact | Purpose |
|---------|---------|
| `page.html` | Raw HTML from GET (or markdown placeholder offline). |
| `normalized.txt` | Canonical flattened text (**content_hash** = SHA-256 of this UTF-8 string). |
| `blocks.json` | Ordered **blocks** (`heading`, `paragraph`, `table`, `list`) for Phase 4.2 chunking. |

## Modules (`amc_nl_ingestion`)

| Module | Role |
|--------|------|
| [`corpus.py`](../amc_nl_ingestion/corpus.py) | §3.1 corpus URLs |
| [`fetch_normalize.py`](../amc_nl_ingestion/fetch_normalize.py) | HTTP fetch, **`check_robots`**, `load_from_markdown_snapshot()` |
| [`normalize_html.py`](../amc_nl_ingestion/normalize_html.py) | Strip nav/footer/header/aside/scripts; **`html_to_blocks()`**; **`html_to_normalized_pipeline()`** |
| [`blocks.py`](../amc_nl_ingestion/blocks.py) | **`ContentBlock`** + **`blocks_to_normalized_text()`** |
| [`robots_policy.py`](../amc_nl_ingestion/robots_policy.py) | Optional **`robots.txt`** check — logs warning if path may be disallowed |
| [`markdown_normalize.py`](../amc_nl_ingestion/markdown_normalize.py) | Offline **`markdown_file_to_blocks()`** for saved exports |

## CLI

```bash
cd ingestion
pip install -e .

# Live fetch (Groww §3.1 URLs)
python -m amc_nl_ingestion.cli --output-dir data/snapshots

# Skip robots.txt GET (tests / CI)
python -m amc_nl_ingestion.cli --skip-robots-check --output-dir data/snapshots

# Offline markdown: one file per scheme_id, e.g. hdfc-mid-cap-direct-growth.md
python -m amc_nl_ingestion.cli --offline-dir path/to/md/dir --output-dir data/snapshots
```

## Tests

```bash
pip install -e ".[dev]"
pytest tests/test_phase_4_1_normalize.py -q
```

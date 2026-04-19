# Phase 9 — Privacy & security (`docs/rag-architecture.md` §9)

| Concern | Module |
|---------|--------|
| PAN / Aadhaar-like / phone / email / OTP-like / card-like patterns | `patterns.py`, `redaction.py` |
| Incoming message screening (reject or redact) | `screening.py` |
| Anonymous `thread_id` (UUID) | `threads.py` |
| Logs without user content — metadata only | `logging_safe.py` |

## Install

```bash
pip install -e phase_5_runtime
pip install -e phase_9_privacy
```

## Environment

| Variable | Default | Purpose |
|----------|---------|---------|
| `AMC_NL_PRIVACY_STRICT` | `1` | If `1`, block messages that contain sensitive patterns. If `0`, redact and continue. |
| `AMC_NL_LOG_USER_CONTENT` | `0` | If `1`, allow logging paths that include message text (only for secured debugging). |

The Phase 5 orchestrator calls **`screen_incoming_message`** at the start of each turn when Phase 9 is installed.

## Tests

```bash
pytest tests -q
```

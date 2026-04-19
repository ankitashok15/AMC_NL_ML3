#!/usr/bin/env bash
# Local "scheduler" — same pipeline as GitHub Actions corpus-daily-scrape.yml.
# Logs: ingestion/logs/scheduler-YYYYMMDD-HHMMSS.log
#
# Usage (from repo root):
#   bash ingestion/scripts/run_local_scheduler.sh
# Optional extra CLI args:
#   bash ingestion/scripts/run_local_scheduler.sh --skip-embed

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INGESTION_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
LOG_DIR="$INGESTION_ROOT/logs"
mkdir -p "$LOG_DIR"

TS="$(date +%Y%m%d-%H%M%S)"
LOG_FILE="$LOG_DIR/scheduler-$TS.log"

echo "Ingestion root: $INGESTION_ROOT"
echo "Log file:       $LOG_FILE"
echo ""

cd "$INGESTION_ROOT"
python -m amc_nl_ingestion.cli --cleanup-before --json-summary --output-dir data/snapshots --log-file "$LOG_FILE" "$@"
code=$?

echo ""
echo "Exit code: $code (0 = all schemes OK)"
exit "$code"

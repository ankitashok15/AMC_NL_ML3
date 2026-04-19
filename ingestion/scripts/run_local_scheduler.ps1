# Local "scheduler" — same pipeline as GitHub Actions (.github/workflows/corpus-daily-scrape.yml):
#   scrape -> chunk -> embed -> Chroma sync
# Logs: ingestion/logs/scheduler-YYYYMMDD-HHMMSS.log
#
# Usage (from repo root):
#   .\ingestion\scripts\run_local_scheduler.ps1
# Or from ingestion/:
#   .\scripts\run_local_scheduler.ps1

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$IngestionRoot = Resolve-Path (Join-Path $ScriptDir "..")
$LogDir = Join-Path $IngestionRoot "logs"

New-Item -ItemType Directory -Force -Path $LogDir | Out-Null

$Timestamp = Get-Date -Format "yyyyMMdd-HHmmss"
$LogFile = Join-Path $LogDir "scheduler-$Timestamp.log"

Write-Host "Ingestion root: $IngestionRoot"
Write-Host "Log file:       $LogFile"
Write-Host ""

Set-Location $IngestionRoot

# Same as CI: full pipeline with JSON summary + file log (Chroma env from .env at repo root).
python -m amc_nl_ingestion.cli --cleanup-before --json-summary --output-dir data/snapshots --log-file $LogFile @args

$exit = $LASTEXITCODE
Write-Host ""
Write-Host "Exit code: $exit (0 = all schemes OK)"
exit $exit

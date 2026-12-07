# The reference run, end to end (see scripts/full_run.sh for what each step does).
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
if (Test-Path .venv/Scripts/Activate.ps1) { . .venv/Scripts/Activate.ps1 }
New-Item -ItemType Directory -Force logs | Out-Null
if (-not $env:MLFLOW_RUN_NAME) { $env:MLFLOW_RUN_NAME = "reference" }
kedro run 2>&1 | Tee-Object logs/reference_run.log
python scripts/freeze_reference.py
Write-Host "Review: git diff reference/ lessons/ README.md"

# One-time setup: virtual environment, install, git hooks, .env (see setup.sh).
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
uv venv -p 3.12 .venv
$env:VIRTUAL_ENV = Join-Path (Get-Location) ".venv"
uv pip install -e ".[dev]"
& scripts/install_hooks.ps1
if (-not (Test-Path .env)) { Copy-Item .env.example .env; Write-Host "Fill in .env (EXA_API_KEY for research, HF_TOKEN optional)" }
Write-Host "Next: .venv\Scripts\Activate.ps1 ; kedro run --env smoke --pipeline offline"

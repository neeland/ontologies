#!/usr/bin/env bash
# One-time setup: virtual environment, install, git hooks, .env. PowerShell: scripts/setup.ps1.
set -euo pipefail
cd "$(dirname "$0")/.."
uv venv -p 3.12 .venv
VIRTUAL_ENV="$PWD/.venv" uv pip install -e ".[dev]"
scripts/install_hooks.sh
[ -f .env ] || { cp .env.example .env; echo "Fill in .env (EXA_API_KEY for research, HF_TOKEN optional)"; }
echo "Next: source .venv/bin/activate && kedro run --env smoke --pipeline offline"

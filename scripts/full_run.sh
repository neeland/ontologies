#!/usr/bin/env bash
# The reference run, end to end: every pipeline at the reference setup (conf/base), then
# freeze it into reference/ (which also exports figures and fills the lessons and README).
# The graph networks train on the CPU, the embeddings on CUDA, else Apple MPS, else the CPU
# (ONT_DEVICE overrides). The llm pipeline calls the model unless its answers are cached.
# PowerShell version: scripts/full_run.ps1.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f .venv/bin/activate ] && . .venv/bin/activate
mkdir -p logs
MLFLOW_RUN_NAME="${MLFLOW_RUN_NAME:-reference}" kedro run 2>&1 | tee logs/reference_run.log
python3 scripts/freeze_reference.py
echo "Review: git diff reference/ lessons/ README.md"

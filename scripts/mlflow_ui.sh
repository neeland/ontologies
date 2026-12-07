#!/usr/bin/env bash
# Browse runs: MLflow UI on http://127.0.0.1:5000 (metrics, figures, models, audit timings).
# Pipeline graph: `kedro viz`. PowerShell version: scripts/mlflow_ui.ps1.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f .venv/bin/activate ] && . .venv/bin/activate
mlflow ui --backend-store-uri sqlite:///mlflow.db --host 127.0.0.1 --port "${1:-5000}"

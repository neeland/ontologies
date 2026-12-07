# Browse runs: MLflow UI on http://127.0.0.1:5000 (see mlflow_ui.sh).
Set-Location (Join-Path $PSScriptRoot "..")
if (Test-Path .venv/Scripts/Activate.ps1) { . .venv/Scripts/Activate.ps1 }
$port = if ($args.Count -gt 0) { $args[0] } else { 5000 }
mlflow ui --backend-store-uri sqlite:///mlflow.db --host 127.0.0.1 --port $port

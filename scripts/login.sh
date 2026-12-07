#!/usr/bin/env bash
# Log in to the systems the work runs on, from .env where a token exists. Never prints a key.
#   scripts/login.sh hf       Hugging Face Hub (HF_TOKEN): higher download limits
#   scripts/login.sh claude   Claude Code CLI: the default backend of the llm pipeline
# PowerShell version: scripts/login.ps1.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f .venv/bin/activate ] && . .venv/bin/activate
set -a; [ -f .env ] && . ./.env; set +a
case "${1:-}" in
  hf)     hf auth login --token "$HF_TOKEN" >/dev/null && hf auth whoami ;;
  claude) claude auth status || claude auth login ;;
  *)      echo "usage: scripts/login.sh hf|claude"; exit 2 ;;
esac

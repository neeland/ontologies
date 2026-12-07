#!/usr/bin/env bash
# Run Helix Foundry itself (Apache 2.0, https://github.com/HelixDB/helix-foundry) on this
# computer, at the commit this repo reads its sample from, so the ontology of lesson 03 can be
# opened in the real product: http://localhost:3000 -> "Use the sample".
# Needs Docker with Compose v2, ports 3000 and 8333, and several GB for images. Drafting an
# ontology needs an AI provider: ANTHROPIC_API_KEY or OPENAI_API_KEY in this shell, or Ollama.
#   scripts/helix_foundry.sh up      clone (once) and start
#   scripts/helix_foundry.sh stop    stop; data stays in Docker volumes
# Never run `docker compose down -v` there: it deletes the data and the key sealing its secrets.
# PowerShell version: scripts/helix_foundry.ps1.
set -euo pipefail
cd "$(dirname "$0")/.."
dir=data/01_raw/helix-foundry
case "${1:-}" in
  up)
    [ -d "$dir" ] || git clone -q https://github.com/HelixDB/helix-foundry.git "$dir"
    git -C "$dir" checkout -q a758e3a
    (cd "$dir" && docker compose up -d --wait) && echo "Helix Foundry: http://localhost:3000" ;;
  stop) (cd "$dir" && docker compose stop) ;;
  *)    echo "usage: scripts/helix_foundry.sh up|stop"; exit 2 ;;
esac

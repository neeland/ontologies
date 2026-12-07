#!/usr/bin/env bash
# Re-vendor Hugging Face's agent skills (Apache-2.0, https://github.com/huggingface/skills,
# docs: https://huggingface.co/docs/hub/en/agents-skills) into .claude/skills/. Equivalent to
# `hf skills add <name>` but pinned in git so every learner and CI run gets the same text.
#   hf-cli                       Hub operations: download, upload, repos, jobs
#   huggingface-datasets         explore and publish datasets
#   huggingface-papers           read paper pages as markdown
# Review the diff before committing: skills are instructions your agent follows.
# PowerShell version: scripts/update_hf_skills.ps1.
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
git clone -q --depth 1 https://github.com/huggingface/skills "$tmp/skills"
for skill in hf-cli huggingface-datasets huggingface-papers; do
  rm -rf ".claude/skills/$skill"
  cp -R "$tmp/skills/skills/$skill" ".claude/skills/$skill"
  cp "$tmp/skills/LICENSE" ".claude/skills/$skill/LICENSE" 2>/dev/null || true
done
git --no-pager status --short -- .claude/skills | grep -E 'hf-cli|huggingface' | head -20

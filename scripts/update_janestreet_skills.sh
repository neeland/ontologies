#!/usr/bin/env bash
# Re-vendor Jane Street's agent skills (MIT, https://github.com/janestreet/agent_skills) into
# .claude/skills/, pinned to a commit so every learner gets the same text:
#   socratic-tutor   "teach me <topic>": a diagnostic, a skill map at levels 0-5, one
#                    question at a time, spaced review, a final assessment
# Pass a commit to move the pin. Review the diff before committing: skills are instructions
# your agent follows. PowerShell version: scripts/update_janestreet_skills.ps1.
set -euo pipefail
cd "$(dirname "$0")/.."
commit="${1:-45a7e47ad18b692e0df94df5619bc38b482f3d51}"
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
git clone -q https://github.com/janestreet/agent_skills "$tmp/skills"
git -C "$tmp/skills" checkout -q "$commit"
for skill in socratic-tutor; do
  rm -rf ".claude/skills/$skill"
  cp -R "$tmp/skills/$skill" ".claude/skills/$skill"
  cp "$tmp/skills/LICENSE.md" ".claude/skills/$skill/LICENSE.md"
  printf 'Vendored from https://github.com/janestreet/agent_skills/tree/%s/%s (MIT).\nRe-vendor with scripts/update_janestreet_skills.sh.\n' "$commit" "$skill" > ".claude/skills/$skill/SOURCE"
done
git --no-pager status --short -- .claude/skills | grep socratic || true

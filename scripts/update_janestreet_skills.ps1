# Re-vendor Jane Street's agent skills into .claude/skills/ (see update_janestreet_skills.sh).
param([string]$Commit = "45a7e47ad18b692e0df94df5619bc38b482f3d51")
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
$tmp = Join-Path ([System.IO.Path]::GetTempPath()) ([System.Guid]::NewGuid())
git clone -q https://github.com/janestreet/agent_skills "$tmp/skills"
git -C "$tmp/skills" checkout -q $Commit
foreach ($skill in "socratic-tutor") {
  Remove-Item -Recurse -Force ".claude/skills/$skill" -ErrorAction SilentlyContinue
  Copy-Item -Recurse "$tmp/skills/$skill" ".claude/skills/$skill"
  Copy-Item "$tmp/skills/LICENSE.md" ".claude/skills/$skill/LICENSE.md"
  "Vendored from https://github.com/janestreet/agent_skills/tree/$Commit/$skill (MIT).`nRe-vendor with scripts/update_janestreet_skills.ps1." |
    Set-Content ".claude/skills/$skill/SOURCE"
}
Remove-Item -Recurse -Force $tmp
git --no-pager status --short -- .claude/skills

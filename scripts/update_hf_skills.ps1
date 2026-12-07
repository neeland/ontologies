# Re-vendor Hugging Face's agent skills into .claude/skills/ (see update_hf_skills.sh).
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
$tmp = Join-Path ([System.IO.Path]::GetTempPath()) ([System.Guid]::NewGuid())
git clone -q --depth 1 https://github.com/huggingface/skills "$tmp/skills"
foreach ($skill in "hf-cli", "huggingface-datasets", "huggingface-papers") {
  Remove-Item -Recurse -Force ".claude/skills/$skill" -ErrorAction SilentlyContinue
  Copy-Item -Recurse "$tmp/skills/skills/$skill" ".claude/skills/$skill"
  Copy-Item "$tmp/skills/LICENSE" ".claude/skills/$skill/LICENSE" -ErrorAction SilentlyContinue
}
Remove-Item -Recurse -Force $tmp
git --no-pager status --short -- .claude/skills

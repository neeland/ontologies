# Log in to the systems the work runs on (see scripts/login.sh). Never prints a key.
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
if (Test-Path .env) { Get-Content .env | Where-Object { $_ -match "^\w+=" } | ForEach-Object { $k, $v = $_ -split "=", 2; Set-Item "env:$k" $v } }
switch ($args[0]) {
  "hf"     { hf auth login --token $env:HF_TOKEN | Out-Null; hf auth whoami }
  "claude" { claude auth status; if ($LASTEXITCODE -ne 0) { claude auth login } }
  default  { Write-Host "usage: scripts/login.ps1 hf|claude"; exit 2 }
}

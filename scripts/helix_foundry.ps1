# Run Helix Foundry itself on this computer (see scripts/helix_foundry.sh).
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
$dir = "data/01_raw/helix-foundry"
switch ($args[0]) {
  "up" {
    if (-not (Test-Path $dir)) { git clone -q https://github.com/HelixDB/helix-foundry.git $dir }
    git -C $dir checkout -q a758e3a
    Push-Location $dir; docker compose up -d --wait; Pop-Location
    Write-Host "Helix Foundry: http://localhost:3000"
  }
  "stop" { Push-Location $dir; docker compose stop; Pop-Location }
  default { Write-Host "usage: scripts/helix_foundry.ps1 up|stop"; exit 2 }
}

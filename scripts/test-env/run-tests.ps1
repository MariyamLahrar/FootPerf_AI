<#
.SYNOPSIS
  Lance toute la suite de tests sur l'environnement de TEST et prouve que la base principale
  n'a pas change (instantane avant / apres, en lecture seule).

.DESCRIPTION
  Pre-requis : instances de test lancees (start-test-backend.ps1 -> 8001,
  start-test-frontend.ps1 -> 5174). -SkipUi ignore le test navigateur.
#>
param([switch]$SkipUi)
# Les outils natifs ecrivent leurs journaux sur stderr : les erreurs sont detectees par code de sortie.
$ErrorActionPreference = "Continue"
$root = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$python = Join-Path $root ".venv\Scripts\python.exe"
$env:PYTHONIOENCODING = "utf-8"
Remove-Item Env:FOOTPERF_ENV_FILE -ErrorAction SilentlyContinue
$before = Join-Path $env:TEMP "footperf_main_before_tests.json"
$after = Join-Path $env:TEMP "footperf_main_after_tests.json"
$failures = @()

Push-Location (Join-Path $root "backend")
& $python -m app.cli.db_tools snapshot --out $before | Out-Null
& $python -m pytest -p no:warnings
if ($LASTEXITCODE -ne 0) { $failures += "pytest" }
Pop-Location

Push-Location $root
& $python scripts\smoke_api.py
if ($LASTEXITCODE -ne 0) { $failures += "smoke_api" }
if (-not $SkipUi) {
    node scripts\smoke_ui.mjs
    if ($LASTEXITCODE -ne 0) { $failures += "smoke_ui" }
}
Pop-Location

Push-Location (Join-Path $root "backend")
& $python -m app.cli.db_tools snapshot --out $after | Out-Null
Write-Host "`nBase principale avant / apres les tests :"
& $python -m app.cli.db_tools compare $before $after
if ($LASTEXITCODE -ne 0) { $failures += "base principale modifiee" }
Pop-Location

if ($failures.Count) { Write-Host "ECHECS : $($failures -join ', ')" -ForegroundColor Red; exit 1 }
Write-Host "Tous les tests sont passes sur l'environnement de test." -ForegroundColor Green

<#
.SYNOPSIS
  Lance l'instance backend de TEST : port 8001, base footperf_ai_test (backend/.env.test).
  L'application refuse de demarrer si ENVIRONMENT=test vise la base principale.
#>
# Les outils natifs ecrivent leurs journaux sur stderr : les erreurs sont detectees par code de sortie.
$ErrorActionPreference = "Continue"
$root = Resolve-Path (Join-Path $PSScriptRoot "..\..")
if (-not (Test-Path (Join-Path $root "backend\.env.test"))) {
    throw "backend/.env.test absent : lancer d'abord app.cli.setup_db_safety (voir docs/database-safety.md)."
}
Set-Location (Join-Path $root "backend")
$env:FOOTPERF_ENV_FILE = ".env.test"
& (Join-Path $root ".venv\Scripts\python.exe") -m uvicorn app.main:app --host 127.0.0.1 --port 8001

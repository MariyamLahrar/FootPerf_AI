<#
.SYNOPSIS
  Initialise la base de TEST footperf_ai_test : migrations + donnees synthetiques uniquement.

.DESCRIPTION
  Toutes les commandes s'executent avec FOOTPERF_ENV_FILE=.env.test. Le script verifie d'abord
  que la base ciblee est bien une base de test (refus sinon). Les identifiants des comptes de
  demonstration de test sont ecrits dans backend/.env.test.demo (ignore par Git).
  -Reset : remplace les donnees de demonstration de la base de TEST (jamais la principale).
#>
param([switch]$Reset)
# Les outils natifs ecrivent leurs journaux sur stderr : les erreurs sont detectees par code de sortie.
$ErrorActionPreference = "Continue"
$root = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$python = Join-Path $root ".venv\Scripts\python.exe"
Push-Location (Join-Path $root "backend")
try {
    $env:PYTHONIOENCODING = "utf-8"
    $env:FOOTPERF_ENV_FILE = ".env.test"
    & $python -c "from app.core.config import get_settings; from app.core.db_safety import assert_test_database as a; print('Base cible :', a(get_settings().database_url, 'init-test-db'))"
    if ($LASTEXITCODE -ne 0) { throw "Refus : backend/.env.test ne vise pas une base de test." }
    & $python -m alembic upgrade head
    if ($LASTEXITCODE -ne 0) { throw "Migrations de la base de test ECHOUEES." }
    if (-not (Test-Path ".env.test.demo")) {
        & $python -m app.cli.seed_demo_users
        if ($LASTEXITCODE -ne 0) { throw "Creation des comptes de test ECHOUEE." }
    }
    $seedArgs = @("-m", "app.cli.seed_demo_data")
    if ($Reset) { $seedArgs += "--reset" }
    & $python @seedArgs
    if ($LASTEXITCODE -ne 0) { throw "Donnees de test ECHOUEES." }
    Write-Host "Base de test prete (donnees synthetiques uniquement)." -ForegroundColor Green
}
finally {
    Remove-Item Env:FOOTPERF_ENV_FILE -ErrorAction SilentlyContinue
    Pop-Location
}

<#
.SYNOPSIS
  Sauvegarde complete et horodatee de la base principale footperf_ai (pg_dump, format custom compresse).

.DESCRIPTION
  - Lit la connexion dans backend/.env (mot de passe transmis via PGPASSWORD, jamais affiche).
  - Ecrit backups/footperf_ai_AAAAMMJJ_HHMMSS.dump + un manifeste .json (SHA-256, comptages par
    table, version Alembic). Le dossier backups/ est ignore par Git.
  - Valide le fichier avec pg_restore --list (donnees presentes pour chaque table).
  - Conserve les -Keep dernieres sauvegardes de la base (espace disque limite).
  - Avec -VerifyRestore : restaure aussi la sauvegarde dans une base TEMPORAIRE isolee
    (footperf_restore_check, role de test) puis la supprime. Jamais dans la base principale.

.EXAMPLE
  .\scripts\db\backup.ps1
  .\scripts\db\backup.ps1 -VerifyRestore -Keep 10
#>
param(
    [int]$Keep = 15,
    [switch]$VerifyRestore
)
# Les outils natifs ecrivent leurs journaux sur stderr : les erreurs sont detectees par code de sortie.
$ErrorActionPreference = "Continue"
$root = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$python = Join-Path $root ".venv\Scripts\python.exe"
Push-Location (Join-Path $root "backend")
try {
    $env:PYTHONIOENCODING = "utf-8"
    Remove-Item Env:FOOTPERF_ENV_FILE -ErrorAction SilentlyContinue
    & $python -m app.cli.db_tools backup --keep $Keep
    if ($LASTEXITCODE -ne 0) { throw "Sauvegarde ECHOUEE (code $LASTEXITCODE)." }
    if ($VerifyRestore) {
        & $python -m app.cli.db_tools verify-restore
        if ($LASTEXITCODE -ne 0) { throw "Verification de restauration ECHOUEE (code $LASTEXITCODE)." }
    }
    Write-Host "Sauvegarde terminee et validee." -ForegroundColor Green
}
finally {
    Pop-Location
}

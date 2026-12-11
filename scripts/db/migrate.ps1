<#
.SYNOPSIS
  Procedure OBLIGATOIRE pour toute migration de la base principale footperf_ai.

.DESCRIPTION
  Etapes (arret immediat a la premiere erreur) :
    1. Identifier la base ciblee et les migrations en attente.
    2. Sauvegarder la base principale (pg_dump).
    3. Verifier la sauvegarde : restauration dans une base temporaire isolee + test de la
       migration ascendante sur cette copie (aucune ligne perdue).
    4. Tester la migration sur la base de test footperf_ai_test.
    5. Executer les tests de non-regression (pytest, smoke API ; smoke UI sauf -SkipUi)
       sur l'environnement de test (instances 8001 / 5174 lancees).
    6. Verifier que la migration est non destructive (SQL genere hors ligne, aucun DROP /
       TRUNCATE / DELETE).
    7. Appliquer UNIQUEMENT "alembic upgrade head" sur la base principale - seulement avec
       -Apply. Sans -Apply, la procedure s'arrete avant (simulation complete).
    8. Verifier l'integrite apres migration (version, tables, cles etrangeres, aucune perte
       de lignes par rapport a la sauvegarde).
  Aucun downgrade n'est jamais execute.

.EXAMPLE
  .\scripts\db\migrate.ps1            # etapes 1 a 6 (simulation)
  .\scripts\db\migrate.ps1 -Apply     # etapes 1 a 8
#>
param(
    [switch]$Apply,
    [switch]$SkipUi
)
# Les outils natifs ecrivent leurs journaux sur stderr : les erreurs sont detectees par code de sortie.
$ErrorActionPreference = "Continue"
$root = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$python = Join-Path $root ".venv\Scripts\python.exe"
$backend = Join-Path $root "backend"
$env:PYTHONIOENCODING = "utf-8"
Remove-Item Env:FOOTPERF_ENV_FILE -ErrorAction SilentlyContinue

function Step([string]$title) { Write-Host "`n=== $title ===" -ForegroundColor Cyan }
function Invoke-Checked([string]$label, [scriptblock]$block) {
    & $block
    if ($LASTEXITCODE -ne 0) { throw "ARRET a l'etape : $label (code $LASTEXITCODE). Identifier le probleme avant de continuer." }
}

Push-Location $backend
try {
    Step "1/8 Base ciblee et migrations en attente"
    $pending = & $python -m app.cli.db_tools pending | ConvertFrom-Json
    if ($LASTEXITCODE -ne 0) { throw "ARRET : impossible de lire l'etat de la base principale." }
    Write-Host "Base : $($pending.database) | version actuelle : $($pending.current) | cible : $($pending.head)"
    if (-not $pending.pending) {
        Write-Host "Aucune migration en attente : rien a appliquer, procedure terminee." -ForegroundColor Green
        return
    }

    Step "2/8 Sauvegarde de la base principale"
    Invoke-Checked "sauvegarde" { & $python -m app.cli.db_tools backup }
    $backup = Get-ChildItem (Join-Path $root "backups") -Filter "footperf_ai_*.dump" | Sort-Object Name | Select-Object -Last 1

    Step "3/8 Verification de la sauvegarde + migration testee sur une copie restauree"
    Invoke-Checked "verification de la sauvegarde" { & $python -m app.cli.db_tools verify-restore --file $backup.FullName --upgrade }

    Step "4/8 Migration de la base de test"
    $env:FOOTPERF_ENV_FILE = ".env.test"
    Invoke-Checked "migration de la base de test" { & $python -m alembic upgrade head }
    Remove-Item Env:FOOTPERF_ENV_FILE

    Step "5/8 Tests de non-regression (environnement de test)"
    Invoke-Checked "pytest" { & $python -m pytest -p no:warnings }
    Push-Location $root
    try {
        Invoke-Checked "smoke API" { & $python scripts\smoke_api.py }
        if (-not $SkipUi) { Invoke-Checked "smoke UI" { node scripts\smoke_ui.mjs } }
    }
    finally { Pop-Location }

    Step "6/8 Controle du caractere non destructif"
    Invoke-Checked "migration destructive detectee" { & $python -m app.cli.db_tools scan-migrations }

    if (-not $Apply) {
        Write-Host "`nSimulation reussie (etapes 1 a 6). Relancer avec -Apply pour appliquer la migration ascendante." -ForegroundColor Yellow
        return
    }

    Step "7/8 Application de la migration ASCENDANTE sur la base principale"
    Invoke-Checked "alembic upgrade head (base principale)" { & $python -m alembic upgrade head }

    Step "8/8 Integrite apres migration"
    $after = Join-Path $env:TEMP "footperf_after_migration.json"
    Invoke-Checked "integrite" { & $python -m app.cli.db_tools integrity }
    Invoke-Checked "instantane" { & $python -m app.cli.db_tools snapshot --out $after | Out-Null }
    Invoke-Checked "perte de donnees detectee" { & $python -m app.cli.db_tools compare ($backup.FullName -replace '\.dump$', '.json') $after }
    Write-Host "`nMigration appliquee et verifiee. Sauvegarde de reference : $($backup.Name)" -ForegroundColor Green
}
finally {
    Remove-Item Env:FOOTPERF_ENV_FILE -ErrorAction SilentlyContinue
    Pop-Location
}

<#
.SYNOPSIS
  Verifie qu'une sauvegarde est restaurable, dans une base TEMPORAIRE isolee.

.DESCRIPTION
  Restaure la sauvegarde (la plus recente par defaut) dans footperf_restore_check avec le role
  de test footperf_test, compare les comptages au manifeste et la version Alembic, puis supprime
  la base temporaire. La base principale n'est jamais ciblee (refus code).
  -Upgrade : teste en plus "alembic upgrade head" sur la copie restauree (donnees reelles).

.EXAMPLE
  .\scripts\db\verify-restore.ps1
  .\scripts\db\verify-restore.ps1 -File backups\footperf_ai_20261211_192241.dump -Upgrade
#>
param(
    [string]$File,
    [switch]$Upgrade
)
# Les outils natifs ecrivent leurs journaux sur stderr : les erreurs sont detectees par code de sortie.
$ErrorActionPreference = "Continue"
$root = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$python = Join-Path $root ".venv\Scripts\python.exe"
Push-Location (Join-Path $root "backend")
try {
    $env:PYTHONIOENCODING = "utf-8"
    Remove-Item Env:FOOTPERF_ENV_FILE -ErrorAction SilentlyContinue
    $arguments = @("-m", "app.cli.db_tools", "verify-restore")
    if ($File) { $arguments += @("--file", (Resolve-Path (Join-Path $root $File)).Path) }
    if ($Upgrade) { $arguments += "--upgrade" }
    & $python @arguments
    if ($LASTEXITCODE -ne 0) { throw "Verification de restauration ECHOUEE (code $LASTEXITCODE)." }
}
finally {
    Pop-Location
}

<#
.SYNOPSIS
  Lance le frontend de TEST : port 5174, mode Vite "test" (frontend/.env.test -> API 8001).
#>
# Les outils natifs ecrivent leurs journaux sur stderr : les erreurs sont detectees par code de sortie.
$ErrorActionPreference = "Continue"
$root = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$frontend = Join-Path $root "frontend"
if (-not (Test-Path (Join-Path $frontend ".env.test"))) {
    Copy-Item (Join-Path $frontend ".env.test.example") (Join-Path $frontend ".env.test")
}
Set-Location $frontend
npm run dev:test

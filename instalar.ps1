# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only
# Instalador en 1 paso para NORMA (Windows / PowerShell)

$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$NormaDir = Join-Path $RepoRoot "NORMA"

if (-not (Test-Path $NormaDir)) {
    Write-Error "No se encontro el directorio NORMA en: $NormaDir"
    exit 1
}

$PythonExe = Get-Command python -ErrorAction SilentlyContinue
if (-not $PythonExe) {
    Write-Error "Python no esta instalado o no esta en PATH. Instala Python >= 3.9 desde https://www.python.org/downloads/ y vuelve a ejecutar .\instalar.ps1."
    exit 1
}

& python -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 9) else 1)"
if ($LASTEXITCODE -ne 0) {
    Write-Error "Se requiere Python 3.9 o superior."
    exit 1
}

Write-Host "[1/3] Instalando NORMA en modo global no-editable..."
& python -m pip install $NormaDir --no-build-isolation --no-deps --force-reinstall
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "[2/3] Registrando raiz e integraciones de agentes..."
& python -m norma integrar --save-root --repo $RepoRoot
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "[3/3] Verificando instalacion con norma doctor..."
& python -m norma --modo vibecoding doctor --repo $RepoRoot
exit $LASTEXITCODE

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

function Find-GitExe {
    $cmd = Get-Command git -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    $candidatas = @(
        "$env:ProgramFiles\Git\cmd\git.exe",
        "${env:ProgramFiles(x86)}\Git\cmd\git.exe",
        "$env:LOCALAPPDATA\Programs\Git\cmd\git.exe",
        "$env:LOCALAPPDATA\Programs\MinGit\cmd\git.exe"
    )
    foreach ($ruta in $candidatas) {
        if ($ruta -and (Test-Path $ruta)) { return $ruta }
    }
    return $null
}

Write-Host "[1/4] Comprobando dependencia obligatoria: Git..."
$GitExe = Find-GitExe
if (-not $GitExe) {
    Write-Host "Git no encontrado. Intentando descarga e instalacion automatica..."
    if (Get-Command winget -ErrorAction SilentlyContinue) {
        & winget install --id Git.Git -e --source winget --accept-package-agreements --accept-source-agreements --silent
    } elseif (Get-Command choco -ErrorAction SilentlyContinue) {
        & choco install git -y
    } elseif (Get-Command scoop -ErrorAction SilentlyContinue) {
        & scoop install git
    } else {
        Write-Error "Git es obligatorio y no hay gestor automatico (winget/choco/scoop). Instalalo desde https://git-scm.com/download/win y vuelve a ejecutar .\instalar.ps1."
        exit 1
    }
    $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
    $GitExe = Find-GitExe
    if (-not $GitExe) {
        Write-Error "Git se instalo pero no fue localizado en PATH. Reinicia la terminal y vuelve a ejecutar .\instalar.ps1."
        exit 1
    }
}

$GitDir = Split-Path -Parent $GitExe
if ($env:Path -notlike "*$GitDir*") { $env:Path = "$GitDir;$env:Path" }

$DefaultBranch = (& $GitExe config --global --get init.defaultBranch 2>$null)
if (-not $DefaultBranch) {
    & $GitExe config --global init.defaultBranch main
}
$GitName = (& $GitExe config --global --get user.name 2>$null)
$GitEmail = (& $GitExe config --global --get user.email 2>$null)
if (-not $GitName -or -not $GitEmail) {
    Write-Warning "Identidad Git incompleta para commits DCO (-s). Configurala con:`n  git config --global user.name `"Tu Nombre`"`n  git config --global user.email `"tu@correo`""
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

& python -c "import importlib.util, sys; sys.exit(0 if importlib.util.find_spec('setuptools') else 1)"
if ($LASTEXITCODE -ne 0) {
    Write-Host "Dependencia de compilacion 'setuptools' no encontrada (habitual en Python >= 3.12). Instalando setuptools..."
    & python -m pip install setuptools
    if ($LASTEXITCODE -ne 0) {
        Write-Error "No se pudo instalar 'setuptools'. Instalalo manualmente con 'python -m pip install setuptools' y vuelve a ejecutar .\instalar.ps1."
        exit $LASTEXITCODE
    }
}

Write-Host "[2/4] Instalando NORMA en modo global no-editable..."
& python -m pip install $NormaDir --no-build-isolation --no-deps --force-reinstall
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "[3/4] Registrando raiz e integraciones de agentes..."
& python -m norma integrar --save-root --repo $RepoRoot
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "[4/4] Verificando instalacion con norma doctor..."
& python -m norma --modo vibecoding doctor --repo $RepoRoot
exit $LASTEXITCODE

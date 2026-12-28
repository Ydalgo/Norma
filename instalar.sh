#!/usr/bin/env sh
# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only
# Instalador en 1 paso para NORMA (Linux / macOS)

set -eu

REPO_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
NORMA_DIR="$REPO_ROOT/NORMA"

if [ ! -d "$NORMA_DIR" ]; then
    echo "Error: no se encontro el directorio NORMA en $NORMA_DIR" >&2
    exit 1
fi

echo "[1/4] Comprobando dependencia obligatoria: Git..."
if ! command -v git >/dev/null 2>&1; then
    echo "Git no encontrado. Intentando descarga e instalacion automatica..."
    SUDO=""
    if [ "$(id -u)" -ne 0 ] && command -v sudo >/dev/null 2>&1; then
        SUDO="sudo"
    fi
    if command -v apt-get >/dev/null 2>&1; then
        $SUDO apt-get update && $SUDO apt-get install -y git
    elif command -v dnf >/dev/null 2>&1; then
        $SUDO dnf install -y git
    elif command -v yum >/dev/null 2>&1; then
        $SUDO yum install -y git
    elif command -v pacman >/dev/null 2>&1; then
        $SUDO pacman -S --noconfirm git
    elif command -v zypper >/dev/null 2>&1; then
        $SUDO zypper install -y git
    elif command -v apk >/dev/null 2>&1; then
        $SUDO apk add --no-cache git
    elif command -v brew >/dev/null 2>&1; then
        brew install git
    else
        echo "Error: Git es obligatorio y no se detecto gestor automatico. Instalalo desde https://git-scm.com/downloads" >&2
        exit 1
    fi
fi

if ! git config --global --get init.defaultBranch >/dev/null 2>&1; then
    git config --global init.defaultBranch main || true
fi
if ! git config --global --get user.name >/dev/null 2>&1 || ! git config --global --get user.email >/dev/null 2>&1; then
    echo "Aviso: configura tu identidad Git para commits DCO (-s):" >&2
    echo '  git config --global user.name "Tu Nombre"' >&2
    echo '  git config --global user.email "tu@correo"' >&2
fi

if command -v python3 >/dev/null 2>&1; then
    PY=python3
elif command -v python >/dev/null 2>&1; then
    PY=python
else
    echo "Error: Python no esta instalado o no esta en PATH. Instala Python >= 3.9." >&2
    exit 1
fi

"$PY" -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 9) else 1)" || {
    echo "Error: se requiere Python 3.9 o superior." >&2
    exit 1
}

if ! "$PY" -c "import importlib.util, sys; sys.exit(0 if importlib.util.find_spec('setuptools') else 1)"; then
    echo "Dependencia de compilacion 'setuptools' no encontrada (habitual en Python >= 3.12). Instalando setuptools..."
    "$PY" -m pip install setuptools || {
        echo "Error: no se pudo instalar 'setuptools'. Instalalo manualmente con '$PY -m pip install setuptools' y vuelve a ejecutar ./instalar.sh." >&2
        exit 1
    }
fi

echo "[2/4] Instalando NORMA en modo global no-editable..."
"$PY" -m pip install "$NORMA_DIR" --no-build-isolation --no-deps --force-reinstall

echo "[3/4] Registrando raiz e integraciones de agentes..."
"$PY" -m norma integrar --save-root --repo "$REPO_ROOT"

echo "[4/4] Verificando instalacion con norma doctor..."
"$PY" -m norma --modo vibecoding doctor --repo "$REPO_ROOT"

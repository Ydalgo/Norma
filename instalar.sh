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

echo "[1/3] Instalando NORMA en modo global no-editable..."
"$PY" -m pip install "$NORMA_DIR" --no-build-isolation --no-deps --force-reinstall

echo "[2/3] Registrando raiz e integraciones de agentes..."
"$PY" -m norma integrar --save-root --repo "$REPO_ROOT"

echo "[3/3] Verificando instalacion con norma doctor..."
"$PY" -m norma --modo vibecoding doctor --repo "$REPO_ROOT"

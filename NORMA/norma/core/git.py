# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Ejecución de git compartida por los analizadores.

Las consultas locales de solo lectura (`status`, `diff`, `branch`) usan el
cliente `git` directamente. Las operaciones que impliquen autenticación o
GitHub se delegan en `gtm` cuando está disponible, sin duplicar gestión de
credenciales.
"""

import subprocess

from ..dependencias import delegar_gtm, disponible


def run_git(repo, args):
    """Ejecuta git en `repo` capturando timeout y ausencia del ejecutable."""
    try:
        return subprocess.run(
            ["git", "-C", str(repo)] + args,
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(args, returncode=1, stdout="", stderr="timeout")
    except OSError as exc:
        return subprocess.CompletedProcess(args, returncode=1, stdout="", stderr=str(exc))


def delegar_git_gtm(args, cwd=None, timeout_s=60):
    """Delega una operacion Git/GitHub en `gtm` cuando esta en PATH."""
    if not disponible("gtm"):
        return {
            "ok": False,
            "delegado": False,
            "error": "No se encontro 'gtm' en PATH.",
            "sugerencia": "Instala/habilita `gtm` para operaciones Git/GitHub seguras.",
        }
    return delegar_gtm(list(args), cwd=cwd, timeout_s=timeout_s)

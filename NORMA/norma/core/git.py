# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Ejecución de git compartida por los analizadores."""

import subprocess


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

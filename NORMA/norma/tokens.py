# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Medicion de tokens para DevTools."""

import subprocess
from pathlib import Path

from .contexto import generar_contexto
from .core.output import build_result, emit
from .verificar import verificar

TIPO = "tokens"
OPERACIONES = ("contexto", "cambios", "verificacion")


def _estimar_tokens(texto: str) -> int:
    return max(1, int(len(texto) / 4))


def _tokens_baseline(root: Path, operacion: str) -> int:
    if operacion == "contexto":
        try:
            out = subprocess.run(
                ["git", "-C", str(root), "ls-files", "-z"],
                capture_output=True,
                text=True,
                check=False,
                timeout=60,
            )
        except subprocess.TimeoutExpired:
            return 1
        total = 0
        if out.returncode == 0:
            for f in out.stdout.split("\0"):
                if not f.strip():
                    continue
                try:
                    total += len((root / f).read_bytes())
                except Exception:
                    total += len(f.encode("utf-8"))
        return max(1, int(total / 4))
    return 200


def medir_tokens(repo: str = ".", operacion: str = "contexto") -> dict:
    if operacion not in OPERACIONES:
        return build_result(
            tipo=TIPO,
            estado="error",
            resumen={"verificados": 0, "superados": 0, "fallidos": 0, "advertencias": 0},
            incidencias=[
                {
                    "identificador": "TOK-001",
                    "tipo": TIPO,
                    "severidad": "error",
                    "referencia": operacion,
                    "detalle": "operacion no reconocida",
                }
            ],
            evidencia="tokens",
        )

    if operacion == "contexto":
        resultado = generar_contexto(repo)
    elif operacion == "cambios":
        from .analyzers.changes import analyze

        resultado = analyze(repo)
    else:
        resultado = verificar(repo)

    tokens_usados = _estimar_tokens(emit(resultado))
    baseline = _tokens_baseline(Path(repo).resolve(), operacion)
    ahorro = max(baseline - tokens_usados, 0)

    return build_result(
        tipo=TIPO,
        estado="ok",
        resumen={
            "verificados": tokens_usados,
            "superados": baseline,
            "fallidos": 0,
            "advertencias": 0,
        },
        incidencias=[],
        evidencia=(
            f"informe: tokens (operacion: {operacion}, "
            f"usados: {tokens_usados}, base: {baseline}, ahorro: {ahorro})"
        ),
    )

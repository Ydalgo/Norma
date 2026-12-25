# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Medicion de tokens para DevTools.

Metodología (declarada en cada evidencia): los tokens usados son una
estimación `len(salida)/4`. La base compara contra la estrategia ingenua
equivalente ejecutada por código:
- contexto/verificacion: leer en texto todo el repo versionado.
- cambios: leer enteros los ficheros cambiados (o el corpus si no hay
  cambios).
Es una estimación reproducible de contexto necesario, no el conteo exacto
del proveedor del modelo.
"""

import json
import subprocess
from pathlib import Path

from .contexto import generar_contexto
from .core.output import build_result, emit
from .dependencias import delegar_gt, disponible
from .verificar import verificar

TIPO = "tokens"
OPERACIONES = ("contexto", "cambios", "verificacion")

_EXT_TEXTO = {
    ".py", ".md", ".txt", ".toml", ".json", ".yml", ".yaml", ".sh", ".ps1",
    ".js", ".ts", ".css", ".html", ".rs", ".go", ".java", ".c", ".h",
    ".cpp", ".sql", ".cfg", ".ini", ".xml",
}

_METODOLOGIA = (
    "usados=estimacion len(salida)/4 (tokens procesados); base=bytes de texto "
    "del corpus (contexto/verificacion: repo versionado; cambios: ficheros "
    "cambiados) /4. Facturables y cache: sin datos del proveedor en este "
    "calculo (null); el coste marginal depende de la reutilizacion de cache. "
    "Estimacion reproducible, no conteo del proveedor."
)


def _estimar_tokens(texto: str) -> int:
    return max(1, int(len(texto) / 4))


def _ficheros_versionados(root: Path) -> list:
    try:
        out = subprocess.run(
            ["git", "-C", str(root), "ls-files", "-z"],
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )
    except (subprocess.TimeoutExpired, OSError):
        return []
    if out.returncode != 0:
        return []
    return [f for f in out.stdout.split("\0") if f.strip()]


def _bytes_corpus(root: Path, ficheros=None) -> int:
    if ficheros is None:
        ficheros = _ficheros_versionados(root)
        if not ficheros:
            ficheros = [
                str(p.relative_to(root))
                for p in sorted(root.rglob("*"))
                if p.is_file() and ".git" not in p.parts
            ]
    total = 0
    for f in ficheros:
        ruta = root / f
        if ruta.suffix.lower() not in _EXT_TEXTO:
            continue
        try:
            total += len(ruta.read_bytes())
        except OSError:
            total += len(f.encode("utf-8"))
    return total


def _tokens_baseline(root: Path, operacion: str, resultado: dict) -> int:
    if operacion == "cambios":
        ev = resultado.get("evidencia")
        if isinstance(ev, str):
            try:
                ev = json.loads(ev)
            except (json.JSONDecodeError, TypeError):
                ev = {}
        cambiados = []
        for clave in ("modificados", "anadidos", "eliminados"):
            valor = ev.get(clave) if isinstance(ev, dict) else None
            if isinstance(valor, list):
                cambiados.extend(str(x) for x in valor)
        if cambiados:
            return max(1, int(_bytes_corpus(root, cambiados) / 4))
    return max(1, int(_bytes_corpus(root) / 4))


def _delegacion_tokens_gt(cwd: Path) -> dict:
    """Consulta a `gt` el informe de ahorro de tokens sin duplicar su auditoria.

    `gt` no expone un contador generico de texto, por lo que el calculo local de
    esta operacion se mantiene; si `gt` esta disponible se delega en el la
    auditoria de transcripts (`gt report`) para enriquecer la evidencia.
    """
    if not disponible("gt"):
        return {"herramienta": "gt", "disponible": False, "delegado": False}
    res = delegar_gt(["report", "--limit", "5"], cwd=str(cwd), timeout_s=15)
    datos = res.get("json_data")
    informe = {
        "herramienta": "gt",
        "disponible": True,
        "delegado": bool(res.get("delegado")),
        "ok": bool(res.get("ok")),
        "exit_code": res.get("exit_code"),
    }
    if isinstance(datos, dict):
        informe["resultado"] = datos
        if res.get("ok") and isinstance(datos.get("json_data"), dict):
            informe["resultado"] = datos["json_data"]
    if res.get("error"):
        informe["error"] = str(res["error"])[:200]
    return informe


def medir_tokens(repo: str = ".", operacion: str = "contexto") -> dict:
    if operacion not in OPERACIONES:
        return build_result(
            tipo=TIPO,
            estado="error",
            resumen={"verificados": 0, "superados": 0, "fallidos": 1, "advertencias": 0},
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
    root = Path(repo).resolve()
    baseline = _tokens_baseline(root, operacion, resultado)
    ahorro = baseline - tokens_usados
    porcentaje = round(100 * ahorro / baseline, 1) if baseline else 0.0

    return build_result(
        tipo=TIPO,
        estado="ok",
        resumen={"verificados": 1, "superados": 1, "fallidos": 0, "advertencias": 0},
        incidencias=[],
        evidencia={
            "operacion": operacion,
            "tokens_usados": tokens_usados,
            "tokens_procesados": tokens_usados,
            "tokens_facturables": None,
            "tokens_cache": None,
            "tokens_base": baseline,
            "ahorro": ahorro,
            "ahorro_pct": porcentaje,
            "metodologia": _METODOLOGIA,
            "delegacion": {
                "tokens": _delegacion_tokens_gt(root),
                "git": {
                    "herramienta": "gtm",
                    "disponible": disponible("gtm"),
                    "delegacion": "operaciones Git/GitHub autenticadas",
                },
            },
        },
    )

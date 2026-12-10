# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Generador de contexto del proyecto para DevTools."""

import json
from pathlib import Path

from .core.git import run_git as _ejecutar
from .core.output import build_result

TIPO = "contexto"


def _tecnologias(root: Path):
    encontradas = []
    nombres = {
        "pyproject.toml": "python",
        "requirements.txt": "python",
        "package.json": "javascript",
        "Cargo.toml": "rust",
        "go.mod": "go",
        "pom.xml": "java",
        "build.gradle": "java",
    }
    for nombre, tecnologia in nombres.items():
        if (root / nombre).exists():
            encontradas.append(tecnologia)
    if (root / "Dockerfile").exists():
        encontradas.append("docker")
    return encontradas


def _estructura(root: Path):
    elementos = []
    for entrada in sorted(root.iterdir()):
        if entrada.name in (".git", "node_modules", "__pycache__", "dist", "build"):
            continue
        elementos.append(entrada.name)
    return elementos


def _puntos_entrada(root: Path):
    candidatos = [
        "src/main.py",
        "src/app.py",
        "main.py",
        "app/main.py",
        "src/index.py",
        "index.py",
    ]
    return [c for c in candidatos if (root / c).exists()]


def _modulos(root: Path):
    src = root / "src"
    if src.is_dir():
        return sorted(
            p.name
            for p in src.iterdir()
            if p.is_dir() and (p / "__init__.py").exists()
        )
    return sorted(p.name for p in root.iterdir() if p.is_dir() and (p / "__init__.py").exists())


def _comandos(root: Path):
    scripts = []
    try:
        import tomllib

        datos = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
        scripts = list(datos.get("project", {}).get("scripts", {}).keys())
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        scripts = []
    return scripts


def _git(root: Path):
    estado = _ejecutar(root, ["status", "--porcelain"])
    ramo = _ejecutar(root, ["branch", "--show-current"])
    return {
        "ramo": (ramo.stdout or "desconocido").strip(),
        "cambios": len([l for l in (estado.stdout or "").splitlines() if l.strip()]),
    }


def generar_contexto(root: str = ".") -> dict:
    root = Path(root).resolve()
    if not root.is_dir():
        return build_result(
            tipo=TIPO,
            estado="error",
            resumen={"verificados": 0, "superados": 0, "fallidos": 1, "advertencias": 0},
            incidencias=[
                {
                    "identificador": "CTX-001",
                    "tipo": TIPO,
                    "severidad": "error",
                    "referencia": str(root),
                    "detalle": "repositorio no encontrado",
                }
            ],
            evidencia="contexto",
        )
    estructura = _estructura(root)
    tec = _tecnologias(root)
    entradas = _puntos_entrada(root)
    modulos = _modulos(root)
    comandos = _comandos(root)
    datos_git = _git(root)

    total = len(estructura) + len(tec) + len(entradas) + len(modulos)
    return build_result(
        tipo=TIPO,
        estado="ok",
        resumen={
            "verificados": total,
            "superados": total,
            "fallidos": 0,
            "advertencias": 0,
        },
        incidencias=[],
        evidencia=json.dumps(
            {
                "estructura": estructura,
                "tecnologias": tec,
                "puntos_entrada": entradas,
                "modulos": modulos,
                "comandos": comandos,
                "git": datos_git,
            },
            ensure_ascii=False,
        ),
    )

# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Generador de contexto del proyecto para DevTools."""

import json
from pathlib import Path

from .core.config import leer_config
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
    estado = _ejecutar(root, ["status", "--porcelain", "--untracked-files=all"])
    ramo = _ejecutar(root, ["branch", "--show-current"])
    lineas = [l for l in (estado.stdout or "").splitlines() if l.strip()]
    archivos = [l[3:].strip().strip('"') for l in lineas if len(l) > 3]
    return {
        "ramo": (ramo.stdout or "desconocido").strip(),
        "cambios": len(lineas),
        "archivos": archivos,
    }


_REGLAS_NORMAS = [
    ((".py",), ["UNIVERSALES/codigo.md", "UNIVERSALES/pruebas.md"]),
    (
        ("cripto", "crypto", "pem", "key", "token", "auth", "secret", "password", "cert"),
        ["UNIVERSALES/criptografia.md", "UNIVERSALES/seguridad.md", "UNIVERSALES/identidad_y_acceso.md"],
    ),
    ((".md",), ["UNIVERSALES/documentacion.md"]),
    (
        (".github/workflows", "dockerfile"),
        ["UNIVERSALES/repositorio.md", "UNIVERSALES/cadena_suministro.md"],
    ),
    (("license", "licencia", "copying"), ["UNIVERSALES/licencias.md"]),
    ((".css", ".html", ".htm"), ["UNIVERSALES/desarrollo_seguro.md"]),
    ((".tf", "terraform"), ["UNIVERSALES/infraestructura_segura.md"]),
]


def _normas_relevantes(root: Path, archivos) -> list:
    """Qué normas cargar según los ficheros tocados (carga contextual, no todo)."""
    reglas = list(_REGLAS_NORMAS)
    cfg = leer_config(root).get("contexto") or {}
    mapa = cfg.get("mapa") if isinstance(cfg, dict) else None
    if isinstance(mapa, list):
        for item in mapa:
            if (
                isinstance(item, dict)
                and isinstance(item.get("patron"), str)
                and isinstance(item.get("normas"), list)
            ):
                reglas.append(((item["patron"].lower(),), [str(n) for n in item["normas"]]))
    encontradas = set()
    for ruta in archivos or []:
        p = str(ruta).lower()
        for claves, normas in reglas:
            if any(c in p for c in claves):
                encontradas.update(normas)
    if not encontradas:
        encontradas = {"UNIVERSALES/arquitectura.md", "UNIVERSALES/seguridad.md"}
    return sorted(encontradas)


_CLAVES_CRITICAS = (
    "cripto",
    "crypto",
    "pem",
    "key",
    "token",
    "auth",
    "secret",
    "password",
    "cert",
    ".github/workflows",
    "dockerfile",
    ".sql",
    "migra",
)


def _nivel_sugerido(archivos) -> str:
    """Nivel de intervención según lo tocado (lo decide el código, no el modelo).

    - critico: autenticación, criptografía, secretos, workflows, datos.
    - normal: varios ficheros o varias áreas.
    - minimo: cambios pequeños y localizados.
    El nivel mínimo nunca desactiva protecciones universales (secretos, PQC, DCO).
    """
    rutas = [str(a).lower() for a in (archivos or [])]
    if not rutas:
        return "minimo"
    if any(any(c in r for c in _CLAVES_CRITICAS) for r in rutas):
        return "critico"
    areas = {r.split("/")[0] for r in rutas}
    if len(rutas) > 3 or len(areas) > 1:
        return "normal"
    return "minimo"


def _decisiones(root: Path) -> list:
    """ADR del proyecto: decisiones ya tomadas que no deben re-debatirse."""
    carpeta = root / "docs" / "DECISIONES"
    if not carpeta.is_dir():
        return []
    return sorted(f"docs/DECISIONES/{p.name}" for p in carpeta.glob("*.md"))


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
                "normas_relevantes": _normas_relevantes(root, datos_git.get("archivos", [])),
                "decisiones": _decisiones(root),
                "nivel_sugerido": _nivel_sugerido(datos_git.get("archivos", [])),
            },
            ensure_ascii=False,
        ),
    )

# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Generador de contexto del proyecto para DevTools."""

import re
import unicodedata
from pathlib import Path

from .core.config import leer_config
from .core.git import run_git as _ejecutar
from .core.herramientas_dev import detectar_herramientas_dev
from .core.output import build_result

TIPO = "contexto"


_SUBCARPETAS_MANIFIESTO = ("", "configuracion", "config", "conf", "packaging")
_IGNORAR_SUBDIRS = {".git", "node_modules", "__pycache__", "dist", "build", ".venv", "venv"}


def _buscar_manifiestos(root: Path, nombre: str) -> list:
    encontrados = []
    for sub in _SUBCARPETAS_MANIFIESTO:
        ruta = (root / sub / nombre) if sub else (root / nombre)
        if ruta.is_file():
            encontrados.append(ruta)
    if root.is_dir():
        for hijo in sorted(root.iterdir()):
            if hijo.is_dir() and hijo.name not in _IGNORAR_SUBDIRS and hijo.name not in _SUBCARPETAS_MANIFIESTO:
                ruta = hijo / nombre
                if ruta.is_file():
                    encontrados.append(ruta)
    return encontrados


def _tecnologias(root: Path):
    encontradas = []
    nombres = {
        "pyproject.toml": "python",
        "requirements.txt": "python",
        "tsconfig.json": "typescript",
        "package.json": "javascript",
        "Cargo.toml": "rust",
        "go.mod": "go",
        "pom.xml": "java",
        "build.gradle": "java",
        "composer.json": "php",
        "CMakeLists.txt": "cpp",
        "Makefile": "c",
    }
    for nombre, tecnologia in nombres.items():
        if _buscar_manifiestos(root, nombre) and tecnologia not in encontradas:
            encontradas.append(tecnologia)
    if root.is_dir() and "csharp" not in encontradas:
        if any(root.glob("*.csproj")) or any(root.glob("*.sln")):
            encontradas.append("csharp")
    if (root / "Dockerfile").exists() and "docker" not in encontradas:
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
    for manifiesto in _buscar_manifiestos(root, "pyproject.toml"):
        try:
            import tomllib

            datos = tomllib.loads(manifiesto.read_text(encoding="utf-8"))
            for nombre in datos.get("project", {}).get("scripts", {}).keys():
                if nombre not in scripts:
                    scripts.append(nombre)
        except (ImportError, OSError, ValueError, KeyError, TypeError, AttributeError):
            continue

    tests_dir = root / "tests"
    if tests_dir.is_dir() and any(tests_dir.glob("test_*.py")):
        scripts.append("python -m pytest tests/")

    for carpeta in ("herramientas", "scripts"):
        dir_scripts = root / carpeta
        if not dir_scripts.is_dir():
            continue
        for ruta in sorted(dir_scripts.glob("*.py")):
            nombre_bajo = ruta.name.lower()
            if nombre_bajo.startswith(("verificar_", "check_")):
                rel = ruta.relative_to(root).as_posix()
                scripts.append(f"python {rel}")
    return scripts


def _git(root: Path):
    estado = _ejecutar(root, ["status", "--porcelain", "--untracked-files=all"])
    ramo = _ejecutar(root, ["branch", "--show-current"])
    lineas = [linea for linea in (estado.stdout or "").splitlines() if linea.strip()]
    archivos = [linea[3:].strip().strip('"') for linea in lineas if len(linea) > 3]
    return {
        "ramo": (ramo.stdout or "desconocido").strip(),
        "cambios": len(lineas),
        "archivos": archivos,
    }


def _tokens_ruta(ruta: str) -> list:
    """Tokens de una ruta por fronteras no alfanuméricas, sin acentos."""
    plano = "".join(
        c for c in unicodedata.normalize("NFKD", ruta.lower()) if not unicodedata.combining(c)
    )
    return [t for t in re.split(r"[^a-z0-9]+", plano) if t]


def _coincide(ruta: str, claves) -> bool:
    """Coincidencia precisa: extensión al final, palabra exacta por token o ruta compuesta.

    Nunca subcadenas dentro de una palabra: `author` no es `auth` y
    `monkey` no es `key`. Ante la duda, un falso positivo solo eleva el
    nivel de revisión; un falso negativo no debe eludir protecciones.
    """
    p = ruta.lower()
    tokens = set(_tokens_ruta(ruta))
    for clave in claves:
        c = clave.lower()
        if "/" in c:
            if c in p:
                return True
        elif c.startswith("."):
            if p.endswith(c):
                return True
        elif c in tokens:
            return True
    return False


_REGLAS_NORMAS = [
    ((".py",), ["UNIVERSALES/codigo.md", "UNIVERSALES/pruebas.md", "TECNOLOGIAS/python.md"]),
    ((".ts", ".tsx", ".mts", ".cts"), ["UNIVERSALES/codigo.md", "UNIVERSALES/pruebas.md", "TECNOLOGIAS/typescript.md"]),
    ((".js", ".jsx", ".mjs", ".cjs"), ["UNIVERSALES/codigo.md", "UNIVERSALES/pruebas.md", "TECNOLOGIAS/javascript.md"]),
    ((".rs",), ["UNIVERSALES/codigo.md", "UNIVERSALES/pruebas.md", "TECNOLOGIAS/rust.md"]),
    ((".c", ".h"), ["UNIVERSALES/codigo.md", "UNIVERSALES/pruebas.md", "TECNOLOGIAS/c.md"]),
    ((".cpp", ".cc", ".cxx", ".hpp", ".hh", ".hxx"), ["UNIVERSALES/codigo.md", "UNIVERSALES/pruebas.md", "TECNOLOGIAS/cpp.md"]),
    ((".cs",), ["UNIVERSALES/codigo.md", "UNIVERSALES/pruebas.md", "TECNOLOGIAS/csharp.md"]),
    ((".java",), ["UNIVERSALES/codigo.md", "UNIVERSALES/pruebas.md", "TECNOLOGIAS/java.md"]),
    ((".go",), ["UNIVERSALES/codigo.md", "UNIVERSALES/pruebas.md", "TECNOLOGIAS/go.md"]),
    ((".php",), ["UNIVERSALES/codigo.md", "UNIVERSALES/pruebas.md", "TECNOLOGIAS/php.md"]),
    ((".sql",), ["UNIVERSALES/datos.md", "TECNOLOGIAS/sql.md"]),
    (
        (
            "criptografia", "criptografico", "cripto", "crypto", "cryptography",
            "pem", "key", "keys", "token", "tokens", "auth", "autenticacion",
            "secret", "secreto", "secrets", "password", "passwd", "cert",
            "certificado", "certificates", "credential", "credentials",
            "credencial", "credenciales", "session", "sesion",
        ),
        ["UNIVERSALES/criptografia.md", "UNIVERSALES/seguridad.md", "UNIVERSALES/identidad_y_acceso.md"],
    ),
    ((".md",), ["UNIVERSALES/documentacion.md"]),
    ((".github/workflows",), ["UNIVERSALES/repositorio.md", "UNIVERSALES/cadena_suministro.md"]),
    (("dockerfile",), ["UNIVERSALES/repositorio.md", "UNIVERSALES/cadena_suministro.md", "TECNOLOGIAS/docker.md"]),
    (("license", "licencia", "copying"), ["UNIVERSALES/licencias.md"]),
    ((".html", ".htm"), ["UNIVERSALES/desarrollo_seguro.md", "TECNOLOGIAS/html.md"]),
    ((".css",), ["UNIVERSALES/desarrollo_seguro.md", "TECNOLOGIAS/css.md"]),
    ((".sh", ".bash"), ["TECNOLOGIAS/shell.md"]),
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
        for claves, normas in reglas:
            if _coincide(str(ruta), claves):
                encontradas.update(normas)
    if not encontradas:
        encontradas = {"UNIVERSALES/arquitectura.md", "UNIVERSALES/seguridad.md"}
    return sorted(encontradas)


_CLAVES_CRITICAS = (
    "criptografia",
    "criptografico",
    "cripto",
    "crypto",
    "cryptography",
    "pem",
    "key",
    "keys",
    "token",
    "tokens",
    "auth",
    "autenticacion",
    "secret",
    "secreto",
    "secrets",
    "password",
    "passwd",
    "cert",
    "certificado",
    "certificates",
    "credential",
    "credentials",
    "credencial",
    "credenciales",
    "session",
    "sesion",
    ".github/workflows",
    "dockerfile",
    ".sql",
    "migracion",
    "migraciones",
    "migration",
    "migrations",
)


def _nivel_sugerido(archivos) -> str:
    """Nivel de intervención según lo tocado (lo decide el código, no el modelo).

    - critico: autenticación, criptografía, secretos, workflows, datos.
    - normal: varios ficheros o varias áreas.
    - minimo: cambios pequeños y localizados.
    El nivel mínimo nunca desactiva protecciones universales (secretos, PQC, DCO).
    La coincidencia es por token de ruta exacto (ver `_coincide`): un falso
    positivo solo eleva la revisión; ante la duda se clasifica hacia arriba.
    """
    rutas = [str(a) for a in (archivos or [])]
    if not rutas:
        return "minimo"
    if any(_coincide(r, _CLAVES_CRITICAS) for r in rutas):
        return "critico"
    areas = {r.replace("\\", "/").split("/")[0] for r in rutas}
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
        evidencia={
            "estructura": estructura,
            "tecnologias": tec,
            "herramientas_dev": detectar_herramientas_dev(tec),
            "puntos_entrada": entradas,
            "modulos": modulos,
            "comandos": comandos,
            "git": datos_git,
            "normas_relevantes": _normas_relevantes(root, datos_git.get("archivos", [])),
            "decisiones": _decisiones(root),
            "nivel_sugerido": _nivel_sugerido(datos_git.get("archivos", [])),
        },
    )

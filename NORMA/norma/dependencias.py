# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Registro canonico de identidad, constantes, rutas, overrides y dependencias.

NORMA no tiene dependencias externas obligatorias de PyPI en tiempo de
ejecucion: funciona con la biblioteca estandar de Python 3.9 o superior en
Windows y Linux. Este modulo es la fuente unica de verdad para:

- Identidad y version del paquete (`APP_VERSION`, `USER_AGENT`, URLs).
- Contrato de salida (`SCHEMA`, `SCHEMA_VERSION`) y Python minimo.
- Nombres y rutas por defecto (`.norma/`, base global, copias, runs, DB).
- Overrides de entorno (`NORMA_HOME`, `GT_TOOLS_DIR`, `GT_REPO_*`).
- Registro de pilares del ecosistema (`gt`, `gtm`, `norma`) y herramientas
  externas opcionales (`gt`, `gtm`, `git`).
- Utilidades puras y seguras de portabilidad compartidas por los modulos.

Las operaciones que pertenecen a otro pilar se delegan sin duplicar logica:
- `gt`: medicion/ahorro de tokens, auditoria de transcripts y reparacion JSON.
- `gtm`: autenticacion GitHub, tokens temporales y operaciones Git/GitHub.
- `git`: cliente local para analizar cambios y estado del repositorio.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional


# ---------------------------------------------------------------------------
# Identidad y version del proyecto (fuente unica)
# ---------------------------------------------------------------------------
APP_NOMBRE: str = "NORMA"
APP_SLUG: str = "norma"
APP_DIR_NAME: str = "norma"
APP_VERSION: str = "1.2.1"
APP_URL: str = "https://github.com/Ydalgo/Norma"
APP_AUTOR: str = "Ydalgo"
APP_LICENCIA: str = "EUPL-1.2 OR AGPL-3.0-only"
APP_COPYRIGHT: str = "Copyright (C) 2026 Ydalgo"
USER_AGENT: str = f"{APP_SLUG}/{APP_VERSION}"

# ---------------------------------------------------------------------------
# Contrato de salida determinista y requisitos de Python
# ---------------------------------------------------------------------------
SCHEMA_VERSION: int = 1
SCHEMA: str = f"{APP_SLUG}/v{SCHEMA_VERSION}"
PYTHON_MINIMO: tuple[int, int] = (3, 9)
PYTHON_MINIMO_TEXTO: str = f"{PYTHON_MINIMO[0]}.{PYTHON_MINIMO[1]}"

DEPENDENCIAS_PYTHON_OBLIGATORIAS: tuple[str, ...] = ()
DEPENDENCIAS_PYTHON_BUILD: tuple[str, ...] = ("setuptools>=61",)
DEPENDENCIAS_EXTERNAS_OBLIGATORIAS: tuple[str, ...] = ("git",)
# ---------------------------------------------------------------------------
# Nombres canonicos de rutas y ficheros dentro de un proyecto NORMA
# ---------------------------------------------------------------------------
NORMA_DIR_NAME: str = ".norma"
CONFIG_FILE_NAME: str = "config.json"
PREFERENCIAS_FILE_NAME: str = "preferencias.json"
PROJECT_ROOT_FILE_NAME: str = "project_root.txt"
SELLO_FILE_NAME: str = "sello.json"
SELLO_SCHEMA: str = "sello/v1"
RUNS_FILE_NAME: str = "runs.jsonl"
PROJECT_DB_FILE_NAME: str = "project.db"
EVENTS_FILE_NAME: str = "events.jsonl"
GLOBAL_DIR_NAME: str = "global"
GLOBAL_DB_FILE_NAME: str = "norma_global.db"
EPHEMERAL_DIR_NAME: str = "ephemeral"
EPHEMERAL_DB_FILE_NAME: str = "ephemeral.db"
BACKUPS_DIR_NAME: str = "backups"
BACKUPS_PRIMARY_SUBDIR: str = "primary"
MEMORIA_MAX_RUNS_DEFECTO: int = 1000
PROJECT_VERSION_DEFECTO: str = "0.1.0"

# Preferencias por defecto editables por el usuario en `preferencias.json`.
AUTO_UPDATE_TTL_S_DEFECTO: int = 86400
IDIOMA_DEFECTO: str = "es-ES"
PAIS_DEFECTO: str = "ES"
LICENCIA_PRESET_DEFECTO: str = "dual-eupl-agpl-only"
LICENCIA_SPDX_DEFECTO: str = "EUPL-1.2 OR AGPL-3.0-only"
HOST_LOCAL_DEFECTO: str = "127.0.0.1"

# Activos web empaquetados: HTML, CSS y JS separados con fuente unica.
PLANTILLAS_DIR: Path = Path(__file__).resolve().parent / "plantillas"
WEB_DIR: Path = PLANTILLAS_DIR / "web"
INFORME_HTML_NAME: str = "informe.html"
INFORME_CSS_NAME: str = "informe.css"
INFORME_JS_NAME: str = "informe.js"

# ---------------------------------------------------------------------------
# Overrides de entorno y resolucion portable de rutas
# ---------------------------------------------------------------------------
def _entorno(nombre: str) -> str:
    """Devuelve el valor de una variable de entorno limpio, o cadena vacia."""
    return (os.environ.get(nombre) or "").strip()


def home_seguro() -> Path:
    """Devuelve el home del usuario sin lanzar excepciones en sandboxes."""
    try:
        return Path.home()
    except (OSError, RuntimeError):
        base = _entorno("USERPROFILE") or _entorno("HOME") or "."
        return Path(base)


def directorio_config_usuario() -> Path:
    """Carpeta de configuracion del usuario (`NORMA_CONFIG_DIR`).

    Windows: `%APPDATA%\\norma`; Linux/macOS: `~/.config/norma`.
    """
    override = _entorno("NORMA_CONFIG_DIR")
    if override:
        return Path(override).expanduser()
    if os.name == "nt":
        appdata = _entorno("APPDATA")
        if appdata:
            return Path(appdata) / APP_SLUG
    xdg = _entorno("XDG_CONFIG_HOME")
    if xdg:
        return Path(xdg) / APP_SLUG
    return home_seguro() / ".config" / APP_SLUG


def ruta_config_usuario() -> Path:
    """Ruta al `config.json` global del usuario."""
    return directorio_config_usuario() / CONFIG_FILE_NAME


def directorio_datos_usuario() -> Path:
    """Carpeta de datos del usuario (`NORMA_USER_DATA_DIR`).

    Windows: `%LOCALAPPDATA%\\norma`; Linux/macOS: `~/.local/share/norma`.
    Si se define `NORMA_HOME`, se respeta por compatibilidad hacia atras.
    """
    override = _entorno("NORMA_USER_DATA_DIR")
    if override:
        return Path(override).expanduser()
    legacy = _entorno("NORMA_HOME")
    if legacy:
        return Path(legacy).expanduser()
    if os.name == "nt":
        local_appdata = _entorno("LOCALAPPDATA")
        if local_appdata:
            return Path(local_appdata) / APP_SLUG
    xdg_data = _entorno("XDG_DATA_HOME")
    if xdg_data:
        return Path(xdg_data) / APP_SLUG
    return home_seguro() / ".local" / "share" / APP_SLUG


def norma_home() -> Path:
    """Carpeta base global de NORMA (`NORMA_HOME` / `NORMA_USER_DATA_DIR`)."""
    legacy = _entorno("NORMA_HOME")
    if legacy:
        return Path(legacy).expanduser()
    user_data = _entorno("NORMA_USER_DATA_DIR")
    if user_data:
        return Path(user_data).expanduser()
    return home_seguro() / NORMA_DIR_NAME


def leer_config_usuario() -> dict[str, Any]:
    """Lee `config.json` de usuario; devuelve dict vacio si no existe o falla."""
    ruta = ruta_config_usuario()
    if not es_archivo_seguro(ruta):
        return {}
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8", errors="replace"))
        return datos if isinstance(datos, dict) else {}
    except (OSError, ValueError):
        return {}


def guardar_config_usuario(datos: dict[str, Any]) -> Optional[Path]:
    """Escribe `config.json` de usuario de forma segura."""
    ruta = ruta_config_usuario()
    try:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(
            json.dumps(datos, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        return ruta
    except OSError:
        return None


def actualizar_config_usuario(**campos: Any) -> Optional[Path]:
    """Actualiza claves concretas en `config.json` de usuario."""
    datos = leer_config_usuario()
    datos.update(campos)
    return guardar_config_usuario(datos)


def ttl_auto_update_s() -> int:
    """TTL en segundos para autoactualizacion (`NORMA_AUTO_UPDATE_TTL_S`)."""
    raw = _entorno("NORMA_AUTO_UPDATE_TTL_S")
    if raw.isdigit():
        return max(0, int(raw))
    return AUTO_UPDATE_TTL_S_DEFECTO


def auto_update_desactivado() -> bool:
    return _entorno("NORMA_NO_AUTO_UPDATE").lower() in ("1", "true", "yes", "si")


def auto_integraciones_desactivado() -> bool:
    return _entorno("NORMA_NO_AUTO_INTEGRATIONS").lower() in ("1", "true", "yes", "si")


def directorio_global_defecto() -> Path:
    return norma_home() / GLOBAL_DIR_NAME


def directorio_efimero_defecto() -> Path:
    return norma_home() / EPHEMERAL_DIR_NAME


def directorio_backups_defecto() -> Path:
    return norma_home() / BACKUPS_DIR_NAME / BACKUPS_PRIMARY_SUBDIR


def tools_dir_defecto() -> Path:
    """Carpeta base para instalar pilares faltantes (GT_TOOLS_DIR)."""
    override = _entorno("GT_TOOLS_DIR") or _entorno("NORMA_TOOLS_DIR")
    if override:
        return Path(override).expanduser()
    return home_seguro() / ".local" / "share" / "ydalgo-tools"


def ruta_capa_norma(root: Any) -> Path:
    return Path(root) / NORMA_DIR_NAME


def ruta_config(root: Any) -> Path:
    return ruta_capa_norma(root) / CONFIG_FILE_NAME


def ruta_preferencias_proyecto(root: Any) -> Path:
    return ruta_capa_norma(root) / PREFERENCIAS_FILE_NAME


def ruta_preferencias_global() -> Path:
    return norma_home() / PREFERENCIAS_FILE_NAME


def ruta_puntero_repo_origen() -> Path:
    """Archivo de usuario que guarda la ruta del clon origen de NORMA."""
    return norma_home() / PROJECT_ROOT_FILE_NAME


def es_repo_norma(ruta: Any) -> bool:
    """Indica si una carpeta parece ser el clon origen de NORMA."""
    if not ruta:
        return False
    try:
        base = Path(ruta).expanduser().resolve()
    except OSError:
        return False
    return es_archivo_seguro(base / "NORMA" / "pyproject.toml")


def leer_repo_origen() -> tuple[Optional[Path], Optional[str]]:
    """Lee el repo origen desde `NORMA_PROJECT_ROOT`, `config.json` o puntero heredado."""
    override = _entorno("NORMA_PROJECT_ROOT")
    if override:
        candidato = Path(override).expanduser()
        if es_repo_norma(candidato):
            return candidato.resolve(), "env"
    cfg = leer_config_usuario()
    cfg_root = str(cfg.get("project_root") or "").strip()
    if cfg_root:
        candidato = Path(cfg_root).expanduser()
        if es_repo_norma(candidato):
            return candidato.resolve(), "config_json"
    puntero = ruta_puntero_repo_origen()
    if es_archivo_seguro(puntero):
        try:
            contenido = puntero.read_text(encoding="utf-8", errors="replace").strip()
        except OSError:
            contenido = ""
        if contenido:
            candidato = Path(contenido).expanduser()
            if es_repo_norma(candidato):
                return candidato.resolve(), "puntero"
    return None, None


def obtener_project_root() -> Optional[Path]:
    """Devuelve la raiz del repo origen si es valida, segun el contrato unificado."""
    repo, _ = leer_repo_origen()
    if repo is not None:
        return repo
    fallback = Path(__file__).resolve().parents[2]
    if es_repo_norma(fallback):
        return fallback
    return None


def guardar_repo_origen(ruta: Any) -> Optional[Path]:
    """Persiste la ruta resuelta del clon origen en `config.json` (y puntero heredado)."""
    if not es_repo_norma(ruta):
        return None
    raiz = Path(ruta).expanduser().resolve()
    cfg_path = actualizar_config_usuario(project_root=str(raiz))
    puntero = ruta_puntero_repo_origen()
    try:
        puntero.parent.mkdir(parents=True, exist_ok=True)
        puntero.write_text(str(raiz) + "\n", encoding="utf-8")
    except OSError:
        pass
    return cfg_path or puntero


def ruta_sello(root: Any) -> Path:
    return ruta_capa_norma(root) / SELLO_FILE_NAME


def ruta_runs(root: Any) -> Path:
    return ruta_capa_norma(root) / RUNS_FILE_NAME


def ruta_db_proyecto(root: Any) -> Path:
    return ruta_capa_norma(root) / PROJECT_DB_FILE_NAME


def ruta_eventos(root: Any) -> Path:
    return ruta_capa_norma(root) / EVENTS_FILE_NAME


def ruta_db_global_defecto() -> Path:
    return directorio_global_defecto() / GLOBAL_DB_FILE_NAME


def ruta_db_efimera_defecto() -> Path:
    return directorio_efimero_defecto() / EPHEMERAL_DB_FILE_NAME


def ruta_activo_web(nombre: str) -> Path:
    """Ruta de un activo web empaquetado (HTML, CSS o JS)."""
    return WEB_DIR / nombre


def leer_activo_web(nombre: str) -> str:
    """Lee un activo web empaquetado en UTF-8."""
    return ruta_activo_web(nombre).read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# Utilidades puras y seguras de portabilidad
# ---------------------------------------------------------------------------
def es_dir_seguro(ruta: Any) -> bool:
    """Indica si la ruta es un directorio sin lanzar OSError."""
    try:
        return Path(ruta).is_dir()
    except OSError:
        return False


def es_archivo_seguro(ruta: Any) -> bool:
    """Indica si la ruta es un archivo sin lanzar OSError."""
    try:
        return Path(ruta).is_file()
    except OSError:
        return False


def es_escribible(ruta: Any) -> bool:
    """Indica si la ruta permite escritura sin lanzar OSError."""
    try:
        return os.access(Path(ruta), os.W_OK)
    except OSError:
        return False


def ahora_utc_iso() -> str:
    """Fecha/hora actual en UTC en formato ISO-8601."""
    return datetime.now(timezone.utc).isoformat()


def sha256_texto(texto: str) -> str:
    """Digest SHA-256 hexadecimal de una cadena UTF-8."""
    return hashlib.sha256(texto.encode("utf-8", errors="replace")).hexdigest()


def sha256_archivo(ruta: Any) -> str:
    """Digest SHA-256 hexadecimal de un archivo leido por bloques."""
    digest = hashlib.sha256()
    with Path(ruta).open("rb") as fh:
        for bloque in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(bloque)
    return digest.hexdigest()


def python_version() -> str:
    return f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"


def python_ok() -> bool:
    return sys.version_info >= PYTHON_MINIMO


# ---------------------------------------------------------------------------
# Registro canonico del ecosistema (ECOSISTEMA_V1)
# ---------------------------------------------------------------------------
REPOS_ECOSISTEMA: dict[str, dict[str, str]] = {
    "gt": {
        "ejecutable": "gt",
        "dir_nombre": "Guarda-Tokens",
        "repo_url": "https://github.com/Ydalgo/Guarda-Tokens.git",
        "env_override": "GT_REPO_GT",
        "delegacion": "Medicion y ahorro de tokens, auditoria de transcripts y reparacion JSON.",
    },
    "gtm": {
        "ejecutable": "gtm",
        "dir_nombre": "GitHub-Token-Manager",
        "repo_url": "https://github.com/Ydalgo/GitHub-Token-Manager.git",
        "env_override": "GT_REPO_GTM",
        "delegacion": "Autenticacion GitHub, tokens temporales y operaciones Git/GitHub.",
    },
    "norma": {
        "ejecutable": "norma",
        "dir_nombre": "Norma",
        "repo_url": APP_URL + ".git",
        "env_override": "GT_REPO_NORMA",
        "delegacion": "Gobernanza documental, estado, verificacion, auditoria y roadmap.",
    },
}

MODULOS_INTERNOS: dict[str, dict[str, str]] = {
    "cli": {
        "capa": "transporte",
        "responsabilidad": "CLI oficial norma: flags globales, subcomandos y salida JSON.",
    },
    "actualizador": {
        "capa": "infraestructura",
        "responsabilidad": "Autoactualizacion, pilares del ecosistema e integracion obligatoria en agentes.",
    },
    "core.output": {
        "capa": "nucleo",
        "responsabilidad": "Contrato determinista norma/v1 (schema, ok, version, estado, evidencia).",
    },
    "core.git": {
        "capa": "infraestructura",
        "responsabilidad": "Ejecucion de git local y delegacion GitHub en gtm.",
    },
    "core.config": {
        "capa": "base",
        "responsabilidad": "Lectura y escritura de .norma/config.json.",
    },
    "core.runs": {
        "capa": "persistencia",
        "responsabilidad": "Memoria append-only de ejecuciones en .norma/runs.jsonl y SQLite.",
    },
    "dependencias": {
        "capa": "base",
        "responsabilidad": "Registro canonico de identidad, constantes, paths, overrides y dependencias.",
    },
    "ecosistema": {
        "capa": "base",
        "responsabilidad": "Version, doctor y contrato comun norma/v1 del ecosistema.",
    },
    "reporting.html": {
        "capa": "presentacion",
        "responsabilidad": "Informe HTML autocontenido con CSS/JS canonicos de plantillas/web.",
    },
    "tokens": {
        "capa": "dominio",
        "responsabilidad": "Medicion reproducible del ahorro de tokens con delegacion opcional a gt.",
    },
}

HERRAMIENTAS_EXTERNAS_OPCIONALES: dict[str, dict[str, str]] = {
    "gt": {
        "ejecutable": "gt",
        "delegacion": "Medicion y ahorro de tokens, auditoria de transcripts y reparacion JSON.",
    },
    "gtm": {
        "ejecutable": "gtm",
        "delegacion": "Autenticacion GitHub, tokens temporales y operaciones Git/GitHub.",
    },
    "git": {
        "ejecutable": "git",
        "delegacion": "Estado, diff y metadatos locales del repositorio.",
    },
}

DIR_TOOLS_DEFECTO: Path = tools_dir_defecto()


def repo_url_ecosistema(nombre: str) -> str:
    """URL efectiva de un pilar aplicando su override de entorno."""
    info = REPOS_ECOSISTEMA.get(nombre)
    if not info:
        raise KeyError(f"Pilar no registrado: {nombre}")
    override = _entorno(info["env_override"])
    return override or info["repo_url"]


def pilares_hermanos() -> tuple[str, ...]:
    """Pilares del ecosistema distintos de NORMA, en orden estable."""
    return tuple(nombre for nombre in REPOS_ECOSISTEMA if nombre != APP_SLUG)


def disponibilidad_herramientas() -> dict[str, dict[str, Any]]:
    """Disponibilidad en PATH de las herramientas externas declaradas."""
    resultado: dict[str, dict[str, Any]] = {}
    for nombre, info in HERRAMIENTAS_EXTERNAS_OPCIONALES.items():
        ruta = ruta_ejecutable(nombre)
        resultado[nombre] = {
            "disponible": ruta is not None,
            "ruta": ruta,
            "delegacion": info["delegacion"],
        }
    return resultado


def disponible(nombre: str) -> bool:
    """Indica si una herramienta declarada esta disponible en PATH."""
    info = HERRAMIENTAS_EXTERNAS_OPCIONALES.get(nombre)
    if not info:
        return shutil.which(nombre) is not None
    return shutil.which(info["ejecutable"]) is not None


def ruta_ejecutable(nombre: str) -> Optional[str]:
    """Devuelve la ruta en PATH de una herramienta declarada, o None."""
    info = HERRAMIENTAS_EXTERNAS_OPCIONALES.get(nombre)
    ejecutable = info["ejecutable"] if info else nombre
    return shutil.which(ejecutable)


def as_dict() -> dict[str, Any]:
    """Exporta el registro canonico en una estructura serializable a JSON."""
    opcionales = disponibilidad_herramientas()
    return {
        "ok": python_ok(),
        "app": APP_SLUG,
        "nombre": APP_NOMBRE,
        "version": APP_VERSION,
        "user_agent": USER_AGENT,
        "url": APP_URL,
        "licencia": APP_LICENCIA,
        "schema": SCHEMA,
        "schema_version": SCHEMA_VERSION,
        "python": python_version(),
        "python_minimo": PYTHON_MINIMO_TEXTO,
        "plataforma": platform.system(),
        "dependencias_obligatorias": list(DEPENDENCIAS_EXTERNAS_OBLIGATORIAS),
        "dependencias_python_obligatorias": list(DEPENDENCIAS_PYTHON_OBLIGATORIAS),
        "dependencias_build": list(DEPENDENCIAS_PYTHON_BUILD),
        "modulos_internos": len(MODULOS_INTERNOS),
        "opcionales": opcionales,
        "pilares": {
            nombre: {
                "ejecutable": info["ejecutable"],
                "dir_nombre": info["dir_nombre"],
                "repo_url": repo_url_ecosistema(nombre),
                "env_override": info["env_override"],
                "delegacion": info["delegacion"],
            }
            for nombre, info in REPOS_ECOSISTEMA.items()
        },
    }


def verificar_dependencias() -> dict[str, Any]:
    """Devuelve un informe JSON compacto del entorno y dependencias declaradas."""
    return as_dict()


def delegar_cli(
    nombre_bin: str,
    args: list[str],
    *,
    cwd: Optional[str] = None,
    timeout_s: int = 60,
) -> dict[str, Any]:
    """Ejecuta un CLI hermano del ecosistema y devuelve su salida estructurada."""
    ejecutable = shutil.which(nombre_bin)
    if not ejecutable:
        return {
            "ok": False,
            "delegado": False,
            "error": f"No se encontro '{nombre_bin}' en PATH.",
            "sugerencia": f"Instala/habilita `{nombre_bin}` para delegar esta operacion.",
        }
    try:
        proc = subprocess.run(
            [ejecutable, *args],
            cwd=cwd or None,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=max(1, int(timeout_s)),
        )
    except subprocess.TimeoutExpired:
        return {
            "ok": False,
            "delegado": True,
            "estado": "timeout",
            "error": f"{nombre_bin} excedio {timeout_s}s",
        }
    except OSError as exc:
        return {"ok": False, "delegado": True, "error": str(exc)}

    salida = (proc.stdout or "").strip()
    error = (proc.stderr or "").strip()
    resultado: dict[str, Any] = {
        "ok": proc.returncode == 0,
        "delegado": True,
        "herramienta": nombre_bin,
        "exit_code": proc.returncode,
        "salida": salida,
        "error": error if proc.returncode != 0 else "",
    }
    if salida.startswith("{") or salida.startswith("["):
        try:
            resultado["json_data"] = json.loads(salida)
        except json.JSONDecodeError:
            pass
    return resultado


def delegar_gt(args: list[str], *, cwd: Optional[str] = None, timeout_s: int = 60) -> dict[str, Any]:
    """Delega en `gt` (ahorro de tokens) cuando esta disponible."""
    return delegar_cli("gt", args, cwd=cwd, timeout_s=timeout_s)


def delegar_gtm(args: list[str], *, cwd: Optional[str] = None, timeout_s: int = 60) -> dict[str, Any]:
    """Delega en `gtm` (Git/GitHub seguro) cuando esta disponible."""
    return delegar_cli("gtm", args, cwd=cwd, timeout_s=timeout_s)


def main(argv: Optional[list[str]] = None) -> int:
    """Consulta el registro canonico por CLI: `python -m norma.dependencias --json`."""
    parser = argparse.ArgumentParser(
        prog="python -m norma.dependencias",
        description="Consulta el registro canonico de dependencias y constantes de NORMA.",
    )
    parser.add_argument("--json", action="store_true", help="Emite el registro como JSON.")
    args = parser.parse_args(argv)
    datos = as_dict()
    if args.json:
        print(json.dumps(datos, ensure_ascii=False, sort_keys=True))
    else:
        print(f"{APP_NOMBRE} {APP_VERSION} (schema {SCHEMA}, Python >= {PYTHON_MINIMO_TEXTO})")
        for nombre, datos_h in datos["opcionales"].items():
            estado = "disponible" if datos_h["disponible"] else "no disponible"
            print(f"- {nombre}: {estado}")
    return 0 if datos["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

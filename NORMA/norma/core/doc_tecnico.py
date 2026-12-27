# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Generador determinista del documento tecnico local oculto de GitHub.

Escanea la estructura real del repositorio (paquetes, modulos, ADRs, normas
NORMA-DEV, subcomandos CLI, herramientas MCP y herramientas DEV-TOOL) y genera
un Markdown completo con enlaces directos al remoto de GitHub, de modo que las
altas y bajas se propaguen automaticamente sin triggers SQL fragiles.
"""

from __future__ import annotations

import re
from pathlib import Path

from ..contexto import _tecnologias
from .git import run_git
from .herramientas_dev import detectar_herramientas_dev

RUTA_SALIDA_DEFECTO = "docs/DOCUMENTO_TECNICO_LOCAL.md"


def _url_base_github(root: Path, rama: str = "main") -> str | None:
    res = run_git(root, ["config", "--get", "remote.origin.url"])
    raw = (res.stdout or "").strip() if res.returncode == 0 else ""
    if not raw:
        return None
    if raw.startswith("git@github.com:"):
        slug = raw[len("git@github.com:") :]
    elif "github.com/" in raw:
        slug = raw.split("github.com/", 1)[1]
    else:
        return None
    slug = re.sub(r"\.git$", "", slug.strip("/"))
    if not slug or "/" not in slug:
        return None
    return f"https://github.com/{slug}/blob/{rama}"


def _enlace(base: str | None, rel: str, etiqueta: str | None = None) -> str:
    txt = etiqueta or rel
    if base:
        return f"[{txt}]({base}/{rel})"
    return f"`{txt}`"


def _contar_paquetes(base_pkg: Path) -> list[tuple[str, int, int]]:
    paquetes: dict[str, list[int]] = {}
    if not base_pkg.is_dir():
        return []
    for archivo in sorted(base_pkg.rglob("*.py")):
        if "__pycache__" in archivo.parts:
            continue
        rel = archivo.relative_to(base_pkg).as_posix()
        clave = rel.split("/")[0] if "/" in rel else "<raiz>"
        lineas = len(archivo.read_text(encoding="utf-8", errors="ignore").splitlines())
        paquetes.setdefault(clave, [0, 0])
        paquetes[clave][0] += 1
        paquetes[clave][1] += lineas
    return [(k, v[0], v[1]) for k, v in sorted(paquetes.items())]


def _listar_md(root: Path, rel_dir: str) -> list[str]:
    carpeta = root / rel_dir
    if not carpeta.is_dir():
        return []
    return sorted(
        f"{rel_dir}/{p.name}"
        for p in carpeta.glob("*.md")
        if p.is_file()
    )


def _seccion_paquetes(root: Path, base_url: str | None) -> list[str]:
    candidatos = [root / "NORMA" / "norma", root / "src"]
    pkg_dir = next((d for d in candidatos if d.is_dir()), None)
    if pkg_dir is None:
        return ["- *No se detectó paquete fuente en `NORMA/norma/` ni `src/`.*"]
    rel_pkg = pkg_dir.relative_to(root).as_posix()
    filas = _contar_paquetes(pkg_dir)
    if not filas:
        return [f"- *Sin archivos Python en `{rel_pkg}/`.*"]
    total_arch = sum(n for _, n, _ in filas)
    total_lin = sum(l_cnt for _, _, l_cnt in filas)
    out = [
        f"Paquete analizado: `{rel_pkg}/` — **{total_arch} archivos**, **{total_lin} líneas**.",
        "",
        "| Paquete | Archivos | Líneas | Enlace |",
        "|---|---:|---:|---|",
    ]
    for nombre, n_arch, n_lin in filas:
        ruta_ref = rel_pkg if nombre == "<raiz>" else f"{rel_pkg}/{nombre}"
        out.append(f"| `{nombre}` | {n_arch} | {n_lin} | {_enlace(base_url, ruta_ref, ruta_ref)} |")
    return out


def _seccion_cli_mcp() -> list[str]:
    try:
        from ..cli_parsers import construir_parser
        from ..mcp.tools import TOOLS

        parser = construir_parser()
        sub = next((a for a in parser._actions if a.dest == "comando"), None)
        cmds = sorted(sub.choices.keys()) if sub and sub.choices else []
        tools = sorted(t["name"] for t in TOOLS if isinstance(t, dict) and "name" in t)
        return [
            f"- **CLI ({len(cmds)} subcomandos):** " + ", ".join(f"`{c}`" for c in cmds),
            f"- **MCP ({len(tools)} herramientas):** " + ", ".join(f"`{t}`" for t in tools),
        ]
    except Exception:
        return ["- *No disponible fuera del paquete NORMA.*"]


def generar_doc_tecnico_markdown(repo: str = ".") -> str:
    """Construye el contenido Markdown actualizado del documento tecnico local."""
    root = Path(repo).resolve()
    base_url = _url_base_github(root)
    tecs = _tecnologias(root)
    herramientas = detectar_herramientas_dev(tecs)
    adrs = _listar_md(root, "docs/DECISIONES")
    fichas_tec = _listar_md(root, "TECNOLOGIAS")
    universales = _listar_md(root, "UNIVERSALES")

    lineas: list[str] = [
        f"# {root.name} — Documento Técnico Completo (Local, NO subir a GitHub)",
        "",
        "> **Generado automáticamente por `norma.core.doc_tecnico`.**",
        "> Este archivo está excluido de Git mediante `.gitignore` (`docs/DOCUMENTO_TECNICO_LOCAL.md`).",
        "> Las altas y bajas de módulos, normas, ADRs, comandos y herramientas se propagan",
        "> automáticamente al regenerarlo.",
        "",
        "## 1. Resumen del repositorio",
        "",
        f"- **Tecnologías detectadas:** {', '.join(f'`{t}`' for t in tecs) if tecs else '*ninguna*'}",
        f"- **Remoto GitHub:** `{base_url}`" if base_url else "- **Remoto GitHub:** *no detectado*",
        "",
        "### Herramientas de verificación (`DEV-TOOL`)",
        "",
    ]
    if herramientas:
        for h in herramientas:
            disp = ", ".join(f"`{x}`" for x in h["disponibles"]) or "*ninguna*"
            aus = ", ".join(f"`{x}`" for x in h["ausentes"]) or "*ninguna*"
            lineas.append(f"- **`{h['tecnologia']}`** — disponibles: {disp} · ausentes: {aus}")
    else:
        lineas.append("- *Sin herramientas detectadas.*")

    lineas.extend(["", "## 2. Arquitectura y volumen real", ""])
    lineas.extend(_seccion_paquetes(root, base_url))

    if (root / "NORMA" / "norma" / "cli.py").is_file():
        lineas.extend(["", "## 3. Interfaces activas (CLI y MCP)", ""])
        lineas.extend(_seccion_cli_mcp())

    lineas.extend(["", "## 4. Documentos clave", ""])
    for clave in ("AGENTS.md", "INDICE.md", "CREDITS.md", "CHECKLIST.md", "CHANGELOG.md", "docs/ROADMAP.md", "docs/ARQUITECTURA.md", "docs/ARQUITECTURA_MSDA.md"):
        if (root / clave).is_file():
            lineas.append(f"- {_enlace(base_url, clave)}")

    if adrs:
        lineas.extend(["", "## 5. Decisiones arquitectónicas (ADRs)", ""])
        for adr in adrs:
            lineas.append(f"- {_enlace(base_url, adr)}")

    if fichas_tec:
        lineas.extend(["", "## 6. Normas por tecnología (`NORMA-DEV`)", ""])
        for ficha in fichas_tec:
            lineas.append(f"- {_enlace(base_url, ficha)}")

    if universales:
        lineas.extend(["", "## 7. Normas universales", ""])
        for uni in universales:
            lineas.append(f"- {_enlace(base_url, uni)}")

    return "\n".join(lineas) + "\n"


def escribir_doc_tecnico_local(repo: str = ".", destino: str = RUTA_SALIDA_DEFECTO) -> Path:
    """Genera y escribe el documento tecnico local en disco."""
    root = Path(repo).resolve()
    salida = root / destino
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(generar_doc_tecnico_markdown(str(root)), encoding="utf-8")
    return salida

# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Auditoria documental para DevTools."""

import re
from pathlib import Path

from ..core.config import leer_config, nivel_estructura
from ..core.output import build_result

TIPO = "documentacion"

OBLIGATORIOS = [
    "AGENTS.md",
    "CHECKLIST.md",
    "CHANGELOG.md",
    "GLOSARIO.md",
    "INDICE.md",
    "AREAS.md",
    "README.md",
    "SIVP.md",
    "docs/PLANTILLAS/FICHA_TECNICA.md",
    "docs/PLANTILLAS/FICHA_IDEA.md",
    "docs/PLANTILLAS/FICHA_ROADMAP.md",
    "docs/ROADMAP.md",
    "UNIVERSALES/arquitectura.md",
    "UNIVERSALES/codigo.md",
    "UNIVERSALES/seguridad.md",
    "UNIVERSALES/criptografia.md",
    "UNIVERSALES/licencias.md",
    "UNIVERSALES/repositorio.md",
    "UNIVERSALES/pruebas.md",
    "PROCEDIMIENTOS/verificar-cambios.md",
    "VERIFICACION/baterias.md",
]

OBLIGATORIOS_BASICOS = [
    "AGENTS.md",
    "CHANGELOG.md",
    "README.md",
    "docs/PLANTILLAS/FICHA_TECNICA.md",
    "docs/PLANTILLAS/FICHA_IDEA.md",
    "docs/PLANTILLAS/FICHA_ROADMAP.md",
    "docs/ROADMAP.md",
    "UNIVERSALES/arquitectura.md",
    "UNIVERSALES/seguridad.md",
    "UNIVERSALES/criptografia.md",
    "UNIVERSALES/licencias.md",
    "UNIVERSALES/pruebas.md",
]


def obligatorios_para(root: Path) -> list:
    """Documentos obligatorios según el perfil `estructura.nivel` del proyecto."""
    if nivel_estructura(leer_config(root)) == "basica":
        return list(OBLIGATORIOS_BASICOS)
    return list(OBLIGATORIOS)


def _enlaces_markdown(ruta: Path):
    contenido = ruta.read_text(encoding="utf-8", errors="ignore")
    return re.findall(r"\]\(([^)#]+)\)", contenido)


def _rotos(root: Path):
    rotos = []
    for ruta in sorted(root.rglob("*.md")):
        if ".git" in ruta.parts:
            continue
        for destino in _enlaces_markdown(ruta):
            if destino.startswith(("http://", "https://", "mailto:", "#")):
                continue
            objetivo = (ruta.parent / destino).resolve()
            if not objetivo.exists():
                rotos.append(
                    {
                        "identificador": f"DOC-REF-{len(rotos) + 1:03d}",
                        "tipo": TIPO,
                        "severidad": "advertencia",
                        "referencia": str(destino),
                        "detalle": "enlace roto",
                    }
                )
    return rotos


def auditar_documentacion(root: str = ".") -> dict:
    root = Path(root).resolve()
    incidencias = []
    existentes = 0
    ausentes = 0
    perfil = obligatorios_para(root)

    for rel in perfil:
        if (root / rel).exists():
            existentes += 1
        else:
            ausentes += 1
            incidencias.append(
                {
                    "identificador": f"DOC-{len(incidencias) + 1:03d}",
                    "tipo": TIPO,
                    "severidad": "error",
                    "referencia": rel,
                    "detalle": "documento obligatorio ausente",
                }
            )

    enlaces_rotos = _rotos(root)
    incidencias.extend(enlaces_rotos)

    estado = "ok" if not incidencias else "incidencias"
    return build_result(
        tipo=TIPO,
        estado=estado,
        resumen={
            "verificados": len(perfil),
            "superados": existentes,
            "fallidos": ausentes,
            "advertencias": len(enlaces_rotos),
        },
        incidencias=incidencias,
        evidencia="informe: auditoria documental",
    )

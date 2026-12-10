# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Documentador para DevTools."""

from pathlib import Path

from .analyzers.documentation import auditar_documentacion, obligatorios_para
from .core.output import build_result
from .generadores.documento import TIPOS, generar_documento

TIPO = "documentacion"


def _slug(nombre: str) -> str:
    return "-".join(p.lower() for p in Path(nombre).stem.split("_") if p)


def documentar(repo: str = ".") -> dict:
    root = Path(repo).resolve()

    missing = [rel for rel in obligatorios_para(root) if not (root / rel).exists()]

    generados = []
    for rel in missing:
        slug = _slug(rel)
        if slug not in TIPOS:
            continue
        ruta = root / rel
        ruta.parent.mkdir(parents=True, exist_ok=True)
        generar_documento(slug, str(ruta))
        generados.append(rel)

    resultado = auditar_documentacion(repo)
    return build_result(
        tipo=TIPO,
        estado=resultado["estado"],
        resumen=dict(resultado["resumen"]),
        incidencias=list(resultado["incidencias"]),
        evidencia=f"informe: documentacion (documentos generados: {len(generados)})",
    )

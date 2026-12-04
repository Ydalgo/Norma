"""Ejecutor de verificacion para DevTools."""

from .analyzers.changes import analyze
from .core.output import build_result

TIPO = "verificacion"


def verificar(repo: str = ".") -> dict:
    """Verifica los cambios del repositorio y emite el veredicto (esquema v1)."""

    analisis = analyze(repo)
    estado = "ok" if len(analisis["incidencias"]) == 0 else "incidencias"
    return build_result(
        tipo=TIPO,
        estado=estado,
        resumen=dict(analisis["resumen"]),
        incidencias=list(analisis["incidencias"]),
        evidencia=analisis["evidencia"],
    )

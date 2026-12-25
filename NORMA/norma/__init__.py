# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""NORMA: normativa operativa y herramienta de verificacion para agentes."""

_META_DEPENDENCIAS = {
    "__author__": "APP_AUTOR",
    "__copyright__": "APP_COPYRIGHT",
    "__license__": "APP_LICENCIA",
    "__url__": "APP_URL",
    "__version__": "APP_VERSION",
}

__all__ = list(_META_DEPENDENCIAS)


def __getattr__(nombre: str):
    """Expone metadatos desde `dependencias` sin cargarlo al importar el paquete."""
    if nombre in _META_DEPENDENCIAS:
        from . import dependencias

        valor = getattr(dependencias, _META_DEPENDENCIAS[nombre])
        globals()[nombre] = valor
        return valor
    raise AttributeError(f"module {__name__!r} has no attribute {nombre!r}")

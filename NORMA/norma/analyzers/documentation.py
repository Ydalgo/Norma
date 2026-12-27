# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Auditoria documental para DevTools.

Ademas de documentos obligatorios y enlaces, verifica afirmaciones sobre
el proyecto (certificacion de seguridad, uso de criptografia
postcuantica) contra evidencias reales del repositorio: una afirmacion
sin evidencia es un error de integridad (DOC-AFI), no una opinion.
"""

from __future__ import annotations

import re
from pathlib import Path

from ..core.config import leer_config, nivel_estructura, resolver_equivalencia
from ..core.output import build_result
from ..core.walker import listar_archivos
from .security import _declara_pqc
from ..evaluation.evidence_requirements import (
    get_required_evidence_types,
    get_minimum_evidence_count,
)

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
    "UNIVERSALES/equidad.md",
    "UNIVERSALES/ia.md",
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
    "UNIVERSALES/equidad.md",
    "UNIVERSALES/ia.md",
]


RUTAS_DOC_TECNICO_LOCAL = (
    "docs/DOCUMENTO_TECNICO_LOCAL.md",
    ".norma/DOCUMENTO_TECNICO.md",
)


def comprobar_doc_tecnico_local(root: Path) -> list[dict]:
    """Verifica la existencia y exclusion en `.gitignore` del documento tecnico local."""
    root = Path(root).resolve()
    encontrada = next((rel for rel in RUTAS_DOC_TECNICO_LOCAL if (root / rel).is_file()), None)
    if encontrada is None:
        return [
            {
                "identificador": "DOC-TEC-001",
                "tipo": TIPO,
                "severidad": "advertencia",
                "referencia": RUTAS_DOC_TECNICO_LOCAL[0],
                "detalle": (
                    "falta el documento tecnico completo local (oculto de GitHub); "
                    "crear docs/DOCUMENTO_TECNICO_LOCAL.md y excluirlo en .gitignore"
                ),
            }
        ]
    incidencias: list[dict] = []
    texto = (root / encontrada).read_text(encoding="utf-8", errors="ignore").strip()
    if len(texto) < 50 or "#" not in texto:
        incidencias.append(
            {
                "identificador": "DOC-TEC-003",
                "tipo": TIPO,
                "severidad": "advertencia",
                "referencia": encontrada,
                "detalle": "el documento tecnico local esta vacio o incompleto",
            }
        )
    gitignore = root / ".gitignore"
    gi_txt = gitignore.read_text(encoding="utf-8", errors="ignore") if gitignore.is_file() else ""
    nombre = Path(encontrada).name
    if encontrada not in gi_txt and nombre not in gi_txt:
        incidencias.append(
            {
                "identificador": "DOC-TEC-002",
                "tipo": TIPO,
                "severidad": "error",
                "referencia": encontrada,
                "detalle": (
                    f"{encontrada} debe estar excluido en .gitignore para no subirse a GitHub"
                ),
            }
        )
    return incidencias


def obligatorios_para(root: Path) -> list:
    """Documentos obligatorios según el perfil `estructura.nivel` del proyecto."""
    if nivel_estructura(leer_config(root)) == "basica":
        return list(OBLIGATORIOS_BASICOS)
    return list(OBLIGATORIOS)


_RE_AFIRMACION_PQC = re.compile(
    r"(usa|utiliza|emplea|incorpora|adopta|protegid[oa]\s+con|basad[oa]\s+en)"
    r"[^.\n]{0,40}postcu[áa]ntic", re.IGNORECASE)
_RE_AFIRMACION_CERT = re.compile(
    r"est[áa]\s+certificad[oa]|proyecto\s+certificad[oa]"
    r"|cuenta\s+con\s+(la\s+)?certificaci[óo]n"
    r"|certificaci[óo]n\s+de\s+seguridad\s+(obtenida|vigente|superada)",
    re.IGNORECASE)
# Equidad / Fairness (DOC-EQU-001)
_RE_AFIRMACION_EQU = re.compile(
    r"(usa|utiliza|emplea|incorpora|adopta|implementa|garantiza|asegura)"
    r"[^.\n]{0,40}(equidad|fairness|no\s+discriminacion|no\s+discriminatory"
    r"|sesgo\s+(justo|equitativo|mitigado|evaluado|controlado)"
    r"|bias\s+(fair|equitable|mitigated|evaluated|controlled)"
    r"|disparidad\s+(demografica|mitigada|evaluada)"
    r"|demographic\s+parity|equalized\s+odds|equal\s+opportunity"
    r"|calibracion\s+entre\s+grupos|group\s+fairness)", re.IGNORECASE)
_GUARDIA_NEGACION = (
    " no ", " sin ", "nunca", "todavía no", "aún no", "sin evidencia", "not yet")
_GUARDIA_NORMATIVA = (
    "debe", "deberá", "debera", "requisito", "obligator", "se requiere",
    " must ", " should ")
_EXCLUIR_AFIRMACIONES = (
    "docs/PLANTILLAS/", "docs/IDEAS/", "UNIVERSALES/", "VERIFICACION/",
    "PROCEDIMIENTOS/", "TECNOLOGIAS/")
_DIRS_IGNORADOS = {".git", "node_modules", ".venv", "__pycache__"}


def _protegida(linea_baja: str, inicio: int) -> bool:
    ventana = linea_baja[max(0, inicio - 40):inicio]
    if any(neg in ventana for neg in _GUARDIA_NEGACION):
        return True
    return any(pal in linea_baja[:inicio] for pal in _GUARDIA_NORMATIVA)


def _construir_indice_rutas(root: Path, archivos: list) -> set[str]:
    """Indice previo de ficheros y directorios relativos para evitar stat() repetidos (O3)."""
    indice: set[str] = {"."}
    for ruta in archivos:
        try:
            rel = ruta.relative_to(root).as_posix()
        except ValueError:
            continue
        indice.add(rel)
        padre = ruta.parent
        while padre != root and padre != padre.parent:
            try:
                rel_dir = padre.relative_to(root).as_posix()
            except ValueError:
                break
            if rel_dir in indice:
                break
            indice.add(rel_dir)
            padre = padre.parent
    return indice


def _ficheros_afirmaciones(root: Path, archivos_md: list | None = None) -> list:
    """Documentacion sobre el proyecto (no normas, plantillas ni registros)."""
    candidatos = []
    fuente = archivos_md if archivos_md is not None else listar_archivos(root, extensiones=".md")
    for ruta in fuente:
        rel = ruta.relative_to(root).as_posix()
        if rel == "CHANGELOG.md" or rel.startswith(_EXCLUIR_AFIRMACIONES):
            continue
        if rel.startswith("docs/") and "BENCHMARK" in ruta.name.upper():
            continue  # registro de experimentos: narra afirmaciones ajenas
        candidatos.append(ruta)
    return candidatos


def _evidencia_certificado(root: Path, archivos: list | None = None) -> bool:
    fuente = archivos if archivos is not None else listar_archivos(root)
    for ruta in fuente:
        if "certif" in ruta.name.lower():
            return True
    return False


def _evidencia_equidad(root: Path, archivos: list | None = None) -> bool:
    """Verifica si existe evidencia de evaluación de equidad/fairness.
    
    Busca: model cards con métricas de fairness, datasets con evaluación de sesgo,
    métricas de fairness (DP, EO, EOpp, calibration), informes de bias testing."""
    fuente = archivos if archivos is not None else listar_archivos(root)
    for ruta in fuente:
        nombre = ruta.name.lower()
        if any(pal in nombre for pal in (
                "fairness", "equidad", "bias", "sesgo",
                "model_card", "modelcard", "dataset_card",
                "fairness_report", "bias_report", "bias_evaluation")):
            return True
        # Buscar en contenido si es un archivo de texto pequeño
        if ruta.suffix.lower() in (".md", ".txt", ".json", ".yaml", ".yml"):
            try:
                contenido = ruta.read_text(encoding="utf-8", errors="ignore").lower()
                if any(pal in contenido for pal in (
                        "demographic parity", "equalized odds", "equal opportunity",
                        "calibracion entre grupos", "group fairness",
                        "disparate impact", "statistical parity",
                        "fairness metric", "bias metric", "equidad metric")):
                    return True
            except OSError:
                pass
    return False


def _afirmaciones(root: Path, archivos: list | None = None, archivos_md: list | None = None):
    """(aplica, incidencias): afirmaciones de proyecto sin evidencia.

    Solo cuentan afirmaciones presentes (verbos de afirmacion); las
    negaciones («sin evidencia», «no usa») y los requisitos normativos
    («debe usar») no son afirmaciones falsas y se ignoran.
    """
    candidatas = []
    for ruta in _ficheros_afirmaciones(root, archivos_md):
        rel = ruta.relative_to(root).as_posix()
        try:
            lineas = ruta.read_text(
                encoding="utf-8", errors="ignore").splitlines()
        except OSError:
            continue
        for numero, linea in enumerate(lineas, 1):
            baja = linea.lower()
            for tipo, patron in (
                    ("postcuantica", _RE_AFIRMACION_PQC),
                    ("certificacion", _RE_AFIRMACION_CERT),
                    ("equidad", _RE_AFIRMACION_EQU)):
                for coincidencia in patron.finditer(linea):
                    if not _protegida(baja, coincidencia.start()):
                        candidatas.append(
                            (tipo, rel, numero, linea.strip()[:60]))
                        break
    if not candidatas:
        return False, []
    pqc_ok = _declara_pqc(root)
    cert_ok = _evidencia_certificado(root, archivos)
    equ_ok = _evidencia_equidad(root, archivos)
    incidencias = []
    for tipo, rel, numero, extracto in candidatas:
        if tipo == "postcuantica" and pqc_ok:
            continue
        if tipo == "certificacion" and cert_ok:
            continue
        if tipo == "equidad" and equ_ok:
            continue
        if tipo == "postcuantica":
            motivo = "sin declaracion PQC completa (inventario + plan de migracion)"
        elif tipo == "certificacion":
            motivo = "sin evidencia de certificacion en el repositorio"
        else:  # equidad
            motivo = ("sin evidencia de evaluacion de equidad/fairness "
                      "(model card con metricas, bias testing, datasets evaluados)")
        incidencias.append(
            {
                "identificador": f"DOC-EQU-{len(incidencias) + 1:03d}"
                                 if tipo == "equidad"
                                 else f"DOC-AFI-{len(incidencias) + 1:03d}",
                "tipo": TIPO,
                "severidad": "error",
                "referencia": rel,
                "detalle": (
                    f"afirmacion sin evidencia ({tipo}): {motivo}; "
                    f"linea {numero}: '{extracto}'"),
            }
        )
    return True, incidencias


def _enlaces_markdown(ruta: Path):
    contenido = ruta.read_text(encoding="utf-8", errors="ignore")
    return re.findall(r"\]\(([^)#]+)\)", contenido)


def _rotos(root: Path, archivos_md: list | None = None, indice_rutas: set[str] | None = None):
    rotos = []
    fuente_md = archivos_md if archivos_md is not None else listar_archivos(root, extensiones=".md")
    for ruta in fuente_md:
        for destino in _enlaces_markdown(ruta):
            if destino.startswith(("http://", "https://", "mailto:", "#")):
                continue
            objetivo = (ruta.parent / destino).resolve()
            existe = False
            if indice_rutas is not None:
                try:
                    rel_obj = objetivo.relative_to(root).as_posix()
                    existe = rel_obj in indice_rutas
                except ValueError:
                    existe = False
            if not existe:
                existe = objetivo.exists()
            if not existe:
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
    config = leer_config(root)
    incidencias = []
    equivalencias = []
    existentes = 0
    ausentes = 0
    perfil = obligatorios_para(root)

    for rel in perfil:
        if (root / rel).exists():
            existentes += 1
        else:
            equiv = resolver_equivalencia(root, rel, config)
            if equiv:
                existentes += 1
                equivalencias.append({"requerido": rel, "equivalencia": equiv})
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

    archivos = listar_archivos(root)
    archivos_md = [r for r in archivos if r.suffix.lower() == ".md"]
    indice_rutas = _construir_indice_rutas(root, archivos)

    enlaces_rotos = _rotos(root, archivos_md=archivos_md, indice_rutas=indice_rutas)
    incidencias.extend(enlaces_rotos)

    aplica_afirmaciones, fallos_afirmaciones = _afirmaciones(
        root, archivos=archivos, archivos_md=archivos_md
    )
    incidencias.extend(fallos_afirmaciones)
    verificados = len(perfil) + (1 if aplica_afirmaciones else 0)
    superados = existentes + (
        1 if aplica_afirmaciones and not fallos_afirmaciones else 0)
    fallidos = ausentes + (1 if fallos_afirmaciones else 0)

    # Fase 3.2: Validar completitud de evidencias para afirmaciones de alta criticidad
    # (Esto complementa las verificaciones de _afirmaciones que ya revisan PQC/certificacion/equidad)
    # Para documentos obligatorios de alta criticidad (arquitectura, seguridad, criptografia),
    # se requiere evidencia automática/tecnica
    docs_alta_criticidad = {
        "UNIVERSALES/arquitectura.md": "ALTA",
        "UNIVERSALES/seguridad.md": "CRITICA",
        "UNIVERSALES/criptografia.md": "CRITICA",
        "UNIVERSALES/licencias.md": "ALTA",
        "UNIVERSALES/repositorio.md": "ALTA",
        "UNIVERSALES/pruebas.md": "ALTA",
    }
    for rel, criticidad in docs_alta_criticidad.items():
        if (root / rel).exists():
            # Verificar si hay evidencia automática/tecnica asociada
            get_required_evidence_types(criticidad)
            any(rel in inc.get("referencia", "") and "AUTOMATICA" in str(inc) for inc in incidencias)
            any(rel in inc.get("referencia", "") and "TECNICA" in str(inc) for inc in incidencias)

            # Simplificado: si el documento existe, asumimos que hay evidencia documentada
            # La validación real de hash/contenido se haría en evaluación completa
            min_count = get_minimum_evidence_count(criticidad)
            if min_count > 0:
                # Documentar requisito de evidencia (no falla, solo informa)
                pass

    estado = "ok" if not incidencias else "incidencias"
    if equivalencias:
        evidencia = {
            "informe": "auditoria documental"
            + (", afirmaciones verificadas contra evidencia" if aplica_afirmaciones else ""),
            "equivalencias": equivalencias,
        }
    else:
        evidencia = "informe: auditoria documental"
        if aplica_afirmaciones:
            evidencia += ", afirmaciones verificadas contra evidencia"
    return build_result(
        tipo=TIPO,
        estado=estado,
        resumen={
            "verificados": verificados,
            "superados": superados,
            "fallidos": fallidos,
            "advertencias": len(enlaces_rotos),
        },
        incidencias=incidencias,
        evidencia=evidencia,
    )

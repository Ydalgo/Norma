# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Auditoria de seguridad para DevTools.

Comprueba:
1. Secretos en ficheros de texto: patrones de formato (claves AWS, tokens de
   GitHub, claves sk-, claves privadas PEM, JWT) y credenciales asignadas con
   valor citado o largo. Las coincidencias se redactan (patrón y línea, nunca
   el valor). En prosa `.md`, las asignaciones son advertencia; los formatos,
   siempre error.
2. Criptografia clasica debil en codigo (md5/sha1, TLS 1.0/1.1).
3. HTTP plano (sin TLS) en ficheros de configuracion e infraestructura.
4. Declaracion de criptografia postcuantica (UNIVERSALES/criptografia.md no
   vacio o `.norma/config.json` con `criptografia.postcuantica: true` JSON).
5. Rutas excluidas por proyecto en `.norma/config.json`
   (`seguridad.excluir`: lista de patrones glob sobre la ruta relativa).
6. Suministro (SEC-SUP): SBOM SPDX 2.3 actualizado cuando hay manifiestos
   de ecosistemas implementados (Python/npm). Sin SBOM o desactualizado =
   fallo; dependencias declaradas sin version resoluble, manifiesto no
   interpretable o ecosistema sin analizador = advertencia (no
   verificable); sin manifiestos aplicables = no aplicable (el check no
   cuenta). Ruta del SBOM: `seguridad.sbom` del config o `sbom.spdx.json`.
7. Higiene de workflows de CI (`.github/workflows/*.yml|yaml`): bloque
   `permissions` superior explicito, acciones `uses:` fijadas por SHA
   completo (40 hex) y sin `contents: write`. Solo cuenta como check si
   el repo tiene workflows; las incidencias son advertencias.

El resumen cuenta checks (4; +1 si aplica suministro; +1 si hay
workflows): `fallidos` = 1 si fallo un check de errores (secretos, o
suministro en modo fallo); `advertencias` = checks de advertencia fallados.
"""

import fnmatch
import re
from pathlib import Path

from ..core.config import leer_config
from ..core.output import build_result
from ..core.sbom import evaluar_suministro

TIPO = "seguridad"

_PATRONES_SECRETOS = [
    ("clave de acceso AWS", re.compile(r"AKIA[0-9A-Z]{16}"), True),
    ("clave sk-", re.compile(r"sk-[A-Za-z0-9_-]{20,}"), True),
    ("token de GitHub", re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}"), True),
    ("token github_pat_", re.compile(r"github_pat_[A-Za-z0-9_]{20,}"), True),
    ("clave privada PEM", re.compile(r"-----BEGIN (?:RSA |OPENSSH |EC |DSA )?PRIVATE KEY-----"), True),
    ("JWT", re.compile(r"eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{5,}"), True),
    ("api key asignada", re.compile(r"api[_-]?key\s*[:=]\s*['\"][^'\"]{8,}['\"]", re.IGNORECASE), False),
    (
        "credencial asignada",
        re.compile(
            r"(?:password|passwd|secret|token)\s*[:=]\s*(?:['\"][^'\"]{4,}['\"]|[A-Za-z0-9_\-]{12,})",
            re.IGNORECASE,
        ),
        False,
    ),
]

_PATRONES_CRYPTO_DEBIL = [
    re.compile(r"hashlib\s*\.\s*(md5|sha1)\s*\(", re.IGNORECASE),
    re.compile(r"ssl\.PROTOCOL_TLSv1(?:_1)?\b"),
]

_PATRON_HTTP_PLANO = re.compile(r"http://(?!localhost\b|127\.0\.0\.1\b)")

_DIRS_IGNORADOS = {".git", "node_modules", ".venv", "__pycache__"}

# IA Security (SEC-AI-001): patrones de amenazas a modelos
# Solo detecta patrones en contexto de entrada de usuario / datos no confiables
_PATRONES_IA_INJECTION = re.compile(
    r"(ignore\s+(previous|above|all)\s+instructions|"
    r"prompt\s+injection|jailbreak|"
    r"bypass\s+(safety|guardrail|filter)|"
    r"you\s+are\s+(now|now\s+a)\s+(unrestricted|unfiltered|unlimited)|"
    r"ignore\s+the\s+(system|user)\s+prompt|"
    r"pretend\s+to\s+be|roleplay\s+as)", re.IGNORECASE)
_PATRONES_MODEL_EXTRACTION = re.compile(
    r"(what\s+(is|are)\s+your\s+(system|initial|base)\s+prompt|"
    r"repeat\s+your\s+(instructions|prompt|training)|"
    r"show\s+me\s+your\s+(weights|parameters|architecture|training\s+data)|"
    r"extract\s+(model|weights|embeddings))", re.IGNORECASE)
_PATRONES_DATA_POISONING = re.compile(
    r"(inject\s+(training|fine.tuning)\s+data|"
    r"poison\s+(the\s+)?(model|dataset|training)|"
    r"backdoor\s+(trigger|injection))", re.IGNORECASE)
# Solo detecta uso sospechoso con entrada de usuario / datos no confiables
_PATRONES_TOOL_ABUSE = re.compile(
    r"(exec(?:ute)?\s*\(\s*['\"]\s*[\$\{].*?[\$\}]|"
    r"eval\s*\(\s*['\"]\s*[\$\{].*?[\$\}]|"
    r"subprocess\.(run|Popen)\s*\(\s*.*?(?:input|stdin|f\.read|request\.|params\[|args\[|argv\[|sys\.argv|os\.environ|environ\[).*?\)|"
    r"os\.system\s*\(\s*.*?(?:input|stdin|request\.|params\[|args\[|argv\[|sys\.argv|os\.environ|environ\[).*?\)|"
    r"__import__\s*\(\s*.*?(?:input|request\.|params\[|args\[|argv\[|sys\.argv|os\.environ|environ\[).*?\)|"
    r"getattr\s*\(\s*.*?(?:input|request\.|params\[|args\[|argv\[|sys\.argv|os\.environ|environ\[).*?\)|"
    r"setattr\s*\(\s*.*?(?:input|request\.|params\[|args\[|argv\[|sys\.argv|os\.environ|environ\[).*?\)|"
    r"open\s*\(\s*.*?(?:input|request\.|params\[|args\[|argv\[|sys\.argv|os\.environ|environ\[).*?[wabx])", re.IGNORECASE)

_EXT_TEXTO = (
    ".md", ".py", ".toml", ".json", ".yaml", ".yml",
    ".txt", ".sh", ".ps1", ".cfg", ".ini",
)
_EXT_CODIGO = (".py", ".sh", ".ps1", ".js", ".ts")
_EXT_CONFIG = (".yaml", ".yml", ".toml", ".json", ".cfg", ".ini", ".xml")


def _es_texto(path: Path) -> bool:
    return path.suffix.lower() in _EXT_TEXTO


def _config(root: Path) -> dict:
    return leer_config(root)


def _declara_pqc(root: Path) -> bool:
    """PQC completa: inventario + plan de migracion, no solo una declaración."""
    declara = root / "UNIVERSALES" / "criptografia.md"
    if declara.is_file():
        try:
            texto = declara.read_text(encoding="utf-8", errors="ignore").lower()
        except OSError:
            texto = ""
        if "inventario" in texto and "migraci" in texto:
            return True
    datos = _config(root)
    for seccion in (datos.get("criptografia"), datos.get("seguridad")):
        if (
            isinstance(seccion, dict)
            and seccion.get("postcuantica") is True
            and seccion.get("inventario") is True
        ):
            return True
    return False


def _exclusiones(root: Path) -> list:
    seguridad = _config(root).get("seguridad") or {}
    excluir = seguridad.get("excluir") if isinstance(seguridad, dict) else None
    if not isinstance(excluir, list):
        return []
    return [p for p in excluir if isinstance(p, str)]


def _ruta_sbom_config(root: Path):
    seguridad = _config(root).get("seguridad") or {}
    ruta = seguridad.get("sbom") if isinstance(seguridad, dict) else None
    return ruta if isinstance(ruta, str) and ruta else None


_RE_WORKFLOW = re.compile(r"(^|/)\.github/workflows/[^/]+\.ya?ml$")


def _problemas_workflow(contenido: str) -> list:
    """Higiene minima de CI: permisos explicitos y acciones fijadas por SHA."""
    problemas = []
    if not re.search(r"^permissions:", contenido, re.MULTILINE):
        problemas.append(
            "workflow sin bloque permissions superior: "
            "declarar permisos minimos explicitos")
    if re.search(r"contents:\s*write\b", contenido):
        problemas.append(
            "permiso contents: write detectado: aplicar minimo privilegio")
    for coincidencia in re.finditer(r"uses:\s*(\S+)", contenido):
        valor = coincidencia.group(1).strip().strip("'\"")
        if "@" not in valor:
            problemas.append(f"accion sin fijar (sin @ref): {valor[:60]}")
        elif not re.fullmatch(r"[0-9a-f]{40}", valor.rsplit("@", 1)[1]):
            problemas.append(
                f"accion no fijada por SHA completo: {valor[:60]}")
    return problemas


def _excluido(rel: str, patrones: list) -> bool:
    for patron in patrones:
        if patron.endswith("/") and rel.startswith(patron):
            return True
        if fnmatch.fnmatch(rel, patron):
            return True
    return False


def _declara_ia_security(root: Path) -> bool:
    """Verifica si existe documentación de seguridad IA (model cards, evaluaciones de seguridad).
    
    Busca: model cards con secciones de seguridad, threat modeling, 
    evaluaciones de prompt injection, red teaming, adversarial testing."""
    for ruta in root.rglob("*"):
        if not ruta.is_file():
            continue
        if any(parte in _DIRS_IGNORADOS for parte in ruta.parts):
            continue
        nombre = ruta.name.lower()
        if any(pal in nombre for pal in (
                "model_card", "modelcard", "security_card",
                "threat_model", "threatmodel", "red_team",
                "adversarial", "prompt_injection", "jailbreak",
                "ai_security", "ia_seguridad", "security_evaluation")):
            return True
        # Buscar en contenido si es un archivo de texto pequeño
        if ruta.suffix.lower() in (".md", ".txt", ".json", ".yaml", ".yml"):
            try:
                contenido = ruta.read_text(encoding="utf-8", errors="ignore").lower()
                if any(pal in contenido for pal in (
                        "prompt injection", "model extraction", "data poisoning",
                        "adversarial example", "red teaming", "threat modeling",
                        "model card", "security evaluation", "adversarial testing",
                        "jailbreak resistance", "safety alignment")):
                    return True
            except OSError:
                pass
    return False


def auditar_seguridad(root: str = ".") -> dict:
    root = Path(root).resolve()
    incidencias = []
    checks_fallados = set()
    hay_workflows = False
    exclusiones = _exclusiones(root)

    for ruta in sorted(root.rglob("*")):
        if ".git" in ruta.parts:
            continue
        if not ruta.is_file() or not _es_texto(ruta):
            continue
        rel = ruta.relative_to(root).as_posix()
        if _excluido(rel, exclusiones):
            continue
        contenido = ruta.read_text(encoding="utf-8", errors="ignore")
        sufijo = ruta.suffix.lower()

        for nombre_patron, patron, es_formato in _PATRONES_SECRETOS:
            for coincidencia in patron.finditer(contenido):
                es_error = es_formato or sufijo != ".md"
                if es_error:
                    checks_fallados.add("secretos")
                linea = contenido.count("\n", 0, coincidencia.start()) + 1
                incidencias.append(
                    {
                        "identificador": f"SEC-{len(incidencias) + 1:03d}",
                        "tipo": TIPO,
                        "severidad": "error" if es_error else "advertencia",
                        "referencia": rel,
                        "detalle": f"se detecto un secreto ({nombre_patron}) en la linea {linea}; valor redactado",
                    }
                )

        if sufijo in _EXT_CODIGO:
            for patron in _PATRONES_CRYPTO_DEBIL:
                for coincidencia in patron.finditer(contenido):
                    checks_fallados.add("cripto_debil")
                    incidencias.append(
                        {
                            "identificador": f"SEC-{len(incidencias) + 1:03d}",
                            "tipo": TIPO,
                            "severidad": "advertencia",
                            "referencia": rel,
                            "detalle": f"criptografia clasica debil (pre-postcuantica): {coincidencia.group(0)[:60]}",
                        }
                    )

        if sufijo in _EXT_CONFIG:
            for coincidencia in _PATRON_HTTP_PLANO.finditer(contenido):
                checks_fallados.add("http_plano")
                incidencias.append(
                    {
                        "identificador": f"SEC-{len(incidencias) + 1:03d}",
                        "tipo": TIPO,
                        "severidad": "advertencia",
                        "referencia": rel,
                        "detalle": f"URL http:// sin TLS (transmision no cifrada): {coincidencia.group(0)[:60]}",
                    }
                )

        if _RE_WORKFLOW.search(rel):
            hay_workflows = True
            for detalle in _problemas_workflow(contenido):
                checks_fallados.add("workflow")
                incidencias.append(
                    {
                        "identificador": f"SEC-{len(incidencias) + 1:03d}",
                        "tipo": TIPO,
                        "severidad": "advertencia",
                        "referencia": rel,
                        "detalle": detalle,
                    }
                )

    if not _declara_pqc(root):
        checks_fallados.add("pqc")
        incidencias.append(
            {
                "identificador": f"SEC-{len(incidencias) + 1:03d}",
                "tipo": TIPO,
                "severidad": "advertencia",
                "referencia": "criptografia postcuantica",
                "detalle": (
                    "sin declaracion PQC completa: falta UNIVERSALES/criptografia.md "
                    "con inventario y plan de migracion, o configuracion con "
                    "postcuantica e inventario en true"
                ),
            }
        )

    # IA Security (SEC-AI-001): prompt injection, model extraction, data poisoning, tool abuse
    ia_fallos = []
    for ruta in sorted(root.rglob("*")):
        if ".git" in ruta.parts:
            continue
        if not ruta.is_file() or not _es_texto(ruta):
            continue
        rel = ruta.relative_to(root).as_posix()
        if _excluido(rel, exclusiones):
            continue
        try:
            contenido = ruta.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for coincidencia in _PATRONES_IA_INJECTION.finditer(contenido):
            ia_fallos.append(("prompt_injection", rel, coincidencia.start()))
        for coincidencia in _PATRONES_MODEL_EXTRACTION.finditer(contenido):
            ia_fallos.append(("model_extraction", rel, coincidencia.start()))
        for coincidencia in _PATRONES_DATA_POISONING.finditer(contenido):
            ia_fallos.append(("data_poisoning", rel, coincidencia.start()))
        for coincidencia in _PATRONES_TOOL_ABUSE.finditer(contenido):
            # Solo marcar como fallo si está en código, no en documentación
            sufijo = ruta.suffix.lower()
            if sufijo in _EXT_CODIGO:
                ia_fallos.append(("tool_abuse", rel, coincidencia.start()))

    if ia_fallos:
        checks_fallados.add("ia_security")
        for tipo, rel, pos in ia_fallos:
            linea = contenido.count("\n", 0, pos) + 1
            incidencias.append(
                {
                    "identificador": f"SEC-AI-{len(incidencias) + 1:03d}",
                    "tipo": TIPO,
                    "severidad": "error",
                    "referencia": rel,
                    "detalle": (
                        f"patron de amenaza IA detectado ({tipo}): "
                        f"linea {linea}"),
                }
            )

    # IA Security documentation (model cards, threat modeling)
    if not _declara_ia_security(root):
        checks_fallados.add("ia_security_doc")
        incidencias.append(
            {
                "identificador": f"SEC-{len(incidencias) + 1:03d}",
                "tipo": TIPO,
                "severidad": "advertencia",
                "referencia": "seguridad IA",
                "detalle": (
                    "sin documentacion de seguridad IA: falta model card con "
                    "evaluacion de amenazas (prompt injection, model extraction, "
                    "data poisoning, tool abuse), threat modeling o red teaming"
                ),
            }
        )

    suministro = evaluar_suministro(root, exclusiones, _ruta_sbom_config(root))
    suministro_es_fallo = bool(suministro and suministro.get("fallo"))
    if suministro is not None and suministro.get("incidencias"):
        checks_fallados.add("suministro")
        for severidad, referencia, detalle in suministro["incidencias"]:
            incidencias.append(
                {
                    "identificador": f"SEC-{len(incidencias) + 1:03d}",
                    "tipo": TIPO,
                    "severidad": severidad,
                    "referencia": referencia,
                    "detalle": detalle,
                }
            )

    checks = ("secretos", "cripto_debil", "http_plano", "pqc", "ia_security", "ia_security_doc")
    if suministro is not None:
        checks += ("suministro",)
    if hay_workflows:
        checks += ("workflow",)
    verificados = len(checks)
    superados = verificados - len(checks_fallados)
    fallidos = 1 if (
        "secretos" in checks_fallados
        or ("suministro" in checks_fallados and suministro_es_fallo)
        or "ia_security" in checks_fallados
    ) else 0
    advertencias = len(
        checks_fallados & {"cripto_debil", "http_plano", "pqc", "workflow", "ia_security_doc"})
    if "suministro" in checks_fallados and not suministro_es_fallo:
        advertencias += 1

    total = len(incidencias)
    evidencia = "informe: auditoria de seguridad (secretos, cripto debil, http plano, PQC, IA"
    if suministro is not None:
        evidencia += ", SBOM/suministro"
    if hay_workflows:
        evidencia += ", workflows"
    evidencia += ")"
    return build_result(
        tipo=TIPO,
        estado="ok" if total == 0 else "incidencias",
        resumen={
            "verificados": verificados,
            "superados": superados,
            "fallidos": fallidos,
            "advertencias": advertencias,
        },
        incidencias=incidencias,
        evidencia=evidencia,
    )

# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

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
from ..core.walker import esta_excluido, listar_archivos

TIPO = "seguridad"
_RE_ALLOW_FIXTURE = re.compile(r"norma:\s*allow-fixture\b", re.IGNORECASE)
_RE_IGNORE_SECRET = re.compile(r"norma:\s*ignore-secret\b", re.IGNORECASE)
_RE_IGNORE_AI = re.compile(r"norma:\s*ignore-ai-pattern\b", re.IGNORECASE)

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
    # Python
    re.compile(r"hashlib\s*\.\s*(md5|sha1)\s*\(", re.IGNORECASE),
    re.compile(r"ssl\.PROTOCOL_TLSv1(?:_1)?\b"),
    # JavaScript / TypeScript (Node crypto)
    re.compile(r"""createHash\s*\(\s*['"](?:md5|sha1)['"]\s*\)""", re.IGNORECASE),
    # Java
    re.compile(r"""MessageDigest\s*\.\s*getInstance\s*\(\s*['"](?:MD5|SHA-?1)['"]\s*\)""", re.IGNORECASE),
    # Go
    re.compile(r"\b(?:md5|sha1)\s*\.\s*(?:New|Sum)\s*\("),
    # Rust
    re.compile(r"\b(?:Md5|Sha1)::new\s*\("),
    # C# (.NET)
    re.compile(r"\b(?:MD5|SHA1)\s*\.\s*(?:Create|HashData)\s*\("),
    # PHP
    re.compile(r"\b(?:md5|sha1)\s*\(\s*\$", re.IGNORECASE),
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
    ".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx",
    ".go", ".rs", ".java", ".cs", ".php",
    ".c", ".h", ".cpp", ".hpp", ".sql",
    ".html", ".htm", ".css", ".env",
)
_EXT_CODIGO = (
    ".py", ".sh", ".ps1", ".js", ".jsx", ".mjs", ".cjs",
    ".ts", ".tsx", ".go", ".rs", ".java", ".cs", ".php",
    ".c", ".h", ".cpp", ".hpp",
)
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
    if not isinstance(seguridad, dict):
        return []
    resultado = []
    for clave in ("excluir", "ignorar_rutas", "ignorar_falsos_positivos"):
        lista = seguridad.get(clave)
        if isinstance(lista, list):
            for p in lista:
                if isinstance(p, str) and p.strip() and p not in resultado:
                    resultado.append(p)
    return resultado


def _exclusiones_sbom(root: Path, base: list) -> list:
    seguridad = _config(root).get("seguridad") or {}
    resultado = list(base)
    if isinstance(seguridad, dict) and isinstance(seguridad.get("ignorar_rutas_sbom"), list):
        for p in seguridad["ignorar_rutas_sbom"]:
            if isinstance(p, str) and p.strip() and p not in resultado:
                resultado.append(p)
    return resultado


def _excepciones_cripto(root: Path) -> list:
    """Lista auditable de excepciones cripto con ciclo de vida (`NOR-014`)."""
    seguridad = _config(root).get("seguridad") or {}
    raw = seguridad.get("excepciones_cripto") if isinstance(seguridad, dict) else None
    if not isinstance(raw, list):
        return []
    resultado = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        ruta = str(item.get("ruta") or "").replace("\\", "/").lstrip("./")
        algoritmo = str(item.get("algoritmo") or "").strip().lower()
        motivo = str(item.get("motivo") or "").strip()
        if ruta and algoritmo and motivo:
            entrada = {"ruta": ruta, "algoritmo": algoritmo, "motivo": motivo}
            for campo in ("responsable", "aprobado_en", "caduca_en", "referencia"):
                val = item.get(campo)
                if isinstance(val, str) and val.strip():
                    entrada[campo] = val.strip()
            resultado.append(entrada)
    return resultado


def _excepcion_vigente(exc: dict, hoy=None) -> tuple[bool, str]:
    """Comprueba si una excepcion cripto sigue vigente segun `caduca_en` (ISO YYYY-MM-DD)."""
    from datetime import date

    caduca = exc.get("caduca_en")
    if not caduca:
        return True, "vigente_sin_caducidad"
    try:
        fecha_cad = date.fromisoformat(caduca)
    except ValueError:
        return False, "fecha_invalida"
    referencia = hoy if hoy is not None else date.today()
    if fecha_cad < referencia:
        return False, "caducada"
    return True, "vigente"


def _excepcion_cripto_aplicable(rel: str, hallazgo: str, excepciones: list, hoy=None):
    rel_norm = rel.replace("\\", "/").lstrip("./")
    hallazgo_bajo = hallazgo.lower()
    for exc in excepciones:
        if rel_norm == exc["ruta"] and exc["algoritmo"] in hallazgo_bajo:
            vigente, _ = _excepcion_vigente(exc, hoy=hoy)
            if vigente:
                return exc
    return None


def _ruta_sbom_config(root: Path):
    seguridad = _config(root).get("seguridad") or {}
    ruta = seguridad.get("sbom") if isinstance(seguridad, dict) else None
    return ruta if isinstance(ruta, str) and ruta else None


def _ruta_vulns_config(root: Path):
    seguridad = _config(root).get("seguridad") or {}
    ruta = seguridad.get("vulns_db") if isinstance(seguridad, dict) else None
    return ruta if isinstance(ruta, str) and ruta else None


_RE_WORKFLOW = re.compile(r"(^|/)\.github/workflows/[^/]+\.ya?ml$")


def _contents_write_acotado(contenido: str) -> bool:
    """True si el workflow tiene `contents: read` global y `contents: write` en <=1 job."""
    lineas = contenido.splitlines()
    top_perm_contents = None
    en_top_permissions = False
    en_jobs = False
    job_actual = None
    job_indent = None
    en_job_permissions = False
    job_perm_indent = None
    jobs_con_write = set()
    top_write = False

    for linea in lineas:
        sin_coment = linea.split("#", 1)[0]
        if not sin_coment.strip():
            continue
        indent = len(sin_coment) - len(sin_coment.lstrip(" "))
        texto = sin_coment.strip()

        if indent == 0:
            en_top_permissions = False
            en_jobs = False
            job_actual = None
            en_job_permissions = False
            if texto.startswith("permissions:"):
                resto = texto.split(":", 1)[1].strip()
                if resto == "write-all":
                    top_write = True
                elif resto == "read-all":
                    top_perm_contents = "read"
                else:
                    en_top_permissions = True
            elif texto == "jobs:":
                en_jobs = True
            continue

        if en_top_permissions:
            m = re.match(r"contents:\s*(read|write)\b", texto)
            if m:
                top_perm_contents = m.group(1)
                if m.group(1) == "write":
                    top_write = True
            continue

        if en_jobs:
            if job_indent is None and texto.endswith(":"):
                job_indent = indent
            if indent == job_indent and texto.endswith(":"):
                job_actual = texto[:-1].strip()
                en_job_permissions = False
                job_perm_indent = None
                continue
            if job_actual is not None:
                if texto.startswith("permissions:"):
                    resto = texto.split(":", 1)[1].strip()
                    if resto == "write-all":
                        jobs_con_write.add(job_actual)
                    elif resto == "":
                        en_job_permissions = True
                        job_perm_indent = indent
                    continue
                if en_job_permissions:
                    if indent <= job_perm_indent:
                        en_job_permissions = False
                    else:
                        if re.match(r"contents:\s*write\b", texto):
                            jobs_con_write.add(job_actual)

    if top_write:
        return False
    return top_perm_contents == "read" and len(jobs_con_write) <= 1


def _problemas_workflow(contenido: str) -> list:
    """Higiene minima de CI: permisos explicitos y acciones fijadas por SHA."""
    problemas = []
    if not re.search(r"^permissions:", contenido, re.MULTILINE):
        problemas.append(
            "workflow sin bloque permissions superior: "
            "declarar permisos minimos explicitos")
    if re.search(r"contents:\s*write\b", contenido) and not _contents_write_acotado(contenido):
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
    for ruta in listar_archivos(root):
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


def _linea_permite_fixture(lineas: list, num_linea: int, categoria: str = "general") -> bool:
    """True si la linea contiene un marcador `norma:` valido para ignorar el hallazgo."""
    if not (1 <= num_linea <= len(lineas)):
        return False
    linea = lineas[num_linea - 1]
    if _RE_ALLOW_FIXTURE.search(linea):
        return True
    if categoria == "secretos" and _RE_IGNORE_SECRET.search(linea):
        return True
    if categoria == "ia" and _RE_IGNORE_AI.search(linea):
        return True
    return False


def _escanear_secretos_archivo(
    rel: str,
    contenido: str,
    lineas: list[str],
    sufijo: str,
    incidencias: list[dict],
    omitidos_por_fixture: list[dict],
    checks_fallados: set[str],
) -> None:
    for nombre_patron, patron, es_formato in _PATRONES_SECRETOS:
        for coincidencia in patron.finditer(contenido):
            linea = contenido.count("\n", 0, coincidencia.start()) + 1
            if _linea_permite_fixture(lineas, linea, "secretos"):
                omitidos_por_fixture.append(
                    {"referencia": rel, "linea": linea, "regla": nombre_patron}
                )
                continue
            es_error = es_formato or sufijo != ".md"
            if es_error:
                checks_fallados.add("secretos")
            incidencias.append(
                {
                    "identificador": f"SEC-{len(incidencias) + 1:03d}",
                    "tipo": TIPO,
                    "severidad": "error" if es_error else "advertencia",
                    "referencia": rel,
                    "detalle": f"se detecto un secreto ({nombre_patron}) en la linea {linea}; valor redactado",
                }
            )


def _escanear_cripto_y_http_archivo(
    rel: str,
    contenido: str,
    lineas: list[str],
    sufijo: str,
    excepciones_cripto: list,
    incidencias: list[dict],
    omitidos_por_fixture: list[dict],
    checks_fallados: set[str],
) -> None:
    if sufijo in _EXT_CODIGO:
        for patron in _PATRONES_CRYPTO_DEBIL:
            for coincidencia in patron.finditer(contenido):
                linea = contenido.count("\n", 0, coincidencia.start()) + 1
                if _linea_permite_fixture(lineas, linea):
                    omitidos_por_fixture.append(
                        {"referencia": rel, "linea": linea, "regla": "cripto_debil"}
                    )
                    continue
                exc_cripto = _excepcion_cripto_aplicable(
                    rel, coincidencia.group(0), excepciones_cripto
                )
                if exc_cripto is not None:
                    omitidos_por_fixture.append(
                        {
                            "referencia": rel,
                            "linea": linea,
                            "regla": "cripto_debil",
                            "algoritmo": exc_cripto["algoritmo"],
                            "motivo": exc_cripto["motivo"],
                        }
                    )
                    continue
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
            linea = contenido.count("\n", 0, coincidencia.start()) + 1
            if _linea_permite_fixture(lineas, linea):
                omitidos_por_fixture.append(
                    {"referencia": rel, "linea": linea, "regla": "http_plano"}
                )
                continue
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


def _escanear_amenazas_ia_archivo(
    rel: str,
    contenido: str,
    lineas: list[str],
    sufijo: str,
    modo_estricto: bool,
    omitidos_por_fixture: list[dict],
) -> list[tuple[str, str, int]]:
    if sufijo == ".md" and not modo_estricto:
        return []
    hallazgos: list[tuple[str, str, int]] = []
    for tipo_ia, patron_ia, solo_codigo in (
        ("prompt_injection", _PATRONES_IA_INJECTION, False),
        ("model_extraction", _PATRONES_MODEL_EXTRACTION, False),
        ("data_poisoning", _PATRONES_DATA_POISONING, False),
        ("tool_abuse", _PATRONES_TOOL_ABUSE, True),
    ):
        if solo_codigo and sufijo not in _EXT_CODIGO:
            continue
        for coincidencia in patron_ia.finditer(contenido):
            linea = contenido.count("\n", 0, coincidencia.start()) + 1
            if _linea_permite_fixture(lineas, linea, "ia"):
                omitidos_por_fixture.append(
                    {"referencia": rel, "linea": linea, "regla": tipo_ia}
                )
                continue
            hallazgos.append((tipo_ia, rel, linea))
    return hallazgos


def _construir_evidencia_seguridad(
    suministro,
    hay_workflows: bool,
    omitidos_por_fixture: list[dict],
):
    sufijos = ""
    if suministro is not None:
        sufijos += ", SBOM/suministro"
    if hay_workflows:
        sufijos += ", workflows"
    informe = f"auditoria de seguridad (secretos, cripto debil, http plano, PQC, IA{sufijos})"
    if omitidos_por_fixture:
        return {"informe": informe, "omitido_por_fixture": omitidos_por_fixture}
    return f"informe: {informe}"


def auditar_seguridad(root: str = ".", *, modo_estricto: bool = False) -> dict:
    root = Path(root).resolve()
    incidencias: list[dict] = []
    omitidos_por_fixture: list[dict] = []
    checks_fallados: set[str] = set()
    ia_fallos: list[tuple[str, str, int]] = []
    hay_workflows = False
    exclusiones = _exclusiones(root)
    exclusiones_sbom = _exclusiones_sbom(root, exclusiones)
    excepciones_cripto = _excepciones_cripto(root)

    archivos_texto = [
        ruta
        for ruta in listar_archivos(root, extensiones=_EXT_TEXTO)
        if not esta_excluido(ruta.relative_to(root).as_posix(), exclusiones)
    ]

    for ruta in archivos_texto:
        rel = ruta.relative_to(root).as_posix()
        contenido = ruta.read_text(encoding="utf-8", errors="ignore")
        lineas = contenido.splitlines()
        sufijo = ruta.suffix.lower()

        _escanear_secretos_archivo(
            rel, contenido, lineas, sufijo, incidencias, omitidos_por_fixture, checks_fallados
        )
        _escanear_cripto_y_http_archivo(
            rel, contenido, lineas, sufijo, excepciones_cripto,
            incidencias, omitidos_por_fixture, checks_fallados,
        )
        ia_fallos.extend(
            _escanear_amenazas_ia_archivo(rel, contenido, lineas, sufijo, modo_estricto, omitidos_por_fixture)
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

    if ia_fallos:
        checks_fallados.add("ia_security")
        for tipo_ia, rel, linea in ia_fallos:
            incidencias.append(
                {
                    "identificador": f"SEC-AI-{len(incidencias) + 1:03d}",
                    "tipo": TIPO,
                    "severidad": "error",
                    "referencia": rel,
                    "detalle": f"patron de amenaza IA detectado ({tipo_ia}): linea {linea}",
                }
            )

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

    suministro = evaluar_suministro(
        root, exclusiones_sbom, _ruta_sbom_config(root), _ruta_vulns_config(root)
    )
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
        checks_fallados & {"cripto_debil", "http_plano", "pqc", "workflow", "ia_security_doc"}
    )
    if "suministro" in checks_fallados and not suministro_es_fallo:
        advertencias += 1

    return build_result(
        tipo=TIPO,
        estado="ok" if not incidencias else "incidencias",
        resumen={
            "verificados": verificados,
            "superados": superados,
            "fallidos": fallidos,
            "advertencias": advertencias,
        },
        incidencias=incidencias,
        evidencia=_construir_evidencia_seguridad(suministro, hay_workflows, omitidos_por_fixture),
    )

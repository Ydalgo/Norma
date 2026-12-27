# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Generador determinista de docs/ROADMAP.md y CHANGELOG.md desde base de datos.

Fase 4.1 - Sincronización automática roadmap/CHANGELOG.
"""

from __future__ import annotations
import re
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from norma.persistence.connection import ProjectDatabase
from norma.persistence.repositories import SQLiteTaskRepository
from norma.domain.entities import TaskState, RoadmapTask


# Marcadores para preservar secciones manuales
AUTO_START = "<!-- NORMA:AUTO:START -->"
AUTO_END = "<!-- NORMA:AUTO:END -->"

# Marcadores para CHANGELOG
CHANGELOG_AUTO_START = "<!-- NORMA:CHANGELOG:AUTO:START -->"
CHANGELOG_AUTO_END = "<!-- NORMA:CHANGELOG:AUTO:END -->"

# Estados considerados "activos" vs "completados"
ACTIVE_STATES = {TaskState.PENDING, TaskState.IN_PROGRESS, TaskState.BLOCKED}
COMPLETED_STATES = {TaskState.COMPLETED, TaskState.CANCELLED}


@dataclass
class PhaseInfo:
    """Información de una fase del roadmap."""
    id: str
    name: str
    display_order: int
    description: str = ""
    tasks: list[RoadmapTask] = None

    def __post_init__(self):
        if self.tasks is None:
            self.tasks = []


def _get_connection(project_root: Path, conn: Optional[sqlite3.Connection] = None) -> sqlite3.Connection:
    """Obtiene una conexión a la BD del proyecto.

    Si se proporciona `conn`, la usa directamente.
    Si no, crea una nueva (para uso standalone/CLI/MCP).
    """
    if conn is not None:
        return conn
    db = ProjectDatabase(project_root)
    db.initialize()
    return db.connect()


def _inferir_project_id(conn: sqlite3.Connection) -> str:
    """Devuelve el id del proyecto real en BD o 'PRJ-1' como fallback."""
    try:
        fila = conn.execute("SELECT id FROM project LIMIT 1").fetchone()
        if fila and fila[0]:
            return str(fila[0])
    except sqlite3.Error:
        pass
    return "PRJ-1"


def ensure_phases_in_db(
    conn: sqlite3.Connection,
    phases_config: Optional[list[tuple[str, str, int, str]]] = None,
) -> list[PhaseInfo]:
    """Garantiza que las fases del roadmap existan en la BD y las devuelve."""
    # Definición canónica de fases (extraída de docs/ROADMAP.md)
    canonical_phases = phases_config or [
        ("F0", "Fase 0 - Fundacion", 0, "Fundacion del proyecto: AGENTS.md, INDICE.md, niveles UNIVERSALES/TECNOLOGIAS/PROCEDIMIENTOS/VERIFICACION"),
        ("F1", "Fase 1 - Contenido semilla", 1, "Contenido semilla: normas universales, tecnologias, procedimientos, criterios de verificacion"),
        ("F2", "Fase 2 - Funciones de normas", 2, "Funciones de normas: esquema v1, 19 acciones CLI, 17 herramientas MCP, API formal, personalizacion, adoptar"),
        ("F2.1", "Fase 2.1 - Coherencia y pruebas", 3, "Coherencia y pruebas: seccion Reglas, recuentos sincronizados, tokens en MCP, suite 27 tests en CI"),
        ("F3", "Fase 3 - Adopcion", 4, "Adopcion: repositorio publico, DCO, PQC, licencia/estructura, adoptar, primer proyecto real (GTM)"),
        ("F4", "Fase 4 - Consolidacion", 5, "Consolidacion: baterias genericas, verificar real, SBOM/SEC-SUP, controles v2, fragmentacion niveles, auditoria seguridad, renombrar, limite ficheros, NORMA-SEC-001"),
        ("F4.1", "Fase 4.1 - Automatizacion roadmap/CHANGELOG", 6, "Automatizacion determinista roadmap/CHANGELOG desde BD: fases<->tareas, tasks COMPLETED->releases, vistas activos/completados, event log, CLI/MCP sync, check en verificar"),
    ]

    # Upsert fases
    for phase_id, name, order, desc in canonical_phases:
        conn.execute("""
            INSERT OR REPLACE INTO roadmap_phases (id, name, display_order, description)
            VALUES (?, ?, ?, ?)
        """, (phase_id, name, order, desc))

    conn.commit()

    # Leer y devolver
    phases = []
    cursor = conn.execute("SELECT id, name, display_order, description FROM roadmap_phases ORDER BY display_order")
    for row in cursor.fetchall():
        phases.append(PhaseInfo(
            id=row["id"],
            name=row["name"],
            display_order=row["display_order"],
            description=row["description"] or "",
        ))
    return phases


def load_roadmap_from_db(project_root: Path, conn: Optional[sqlite3.Connection] = None) -> tuple[list[PhaseInfo], list[RoadmapTask]]:
    """Carga fases y tareas desde la base de datos del proyecto.

    Args:
        project_root: Raíz del proyecto
        conn: Conexión existente opcional (para tests, evita locking en Windows)

    Returns:
        Tupla (lista de fases ordenadas, lista de todas las tareas)
    """
    own_conn = False
    if conn is None:
        conn = _get_connection(project_root)
        own_conn = True

    try:
        # Si existe .norma/roadmap.json, propagar sus altas/bajas a SQLite antes de leer.
        from norma.core.roadmap_fuente import reconstruir_fases_si_existe_json

        if reconstruir_fases_si_existe_json(project_root, conn) is not None:
            cursor = conn.execute(
                "SELECT id, name, display_order, description FROM roadmap_phases ORDER BY display_order"
            )
            phases = [
                PhaseInfo(
                    id=row["id"],
                    name=row["name"],
                    display_order=row["display_order"],
                    description=row["description"] or "",
                )
                for row in cursor.fetchall()
            ]
        else:
            phases = ensure_phases_in_db(conn)

        repo = SQLiteTaskRepository(conn)

        # Inferir project_id real desde la BD en lugar de asumir 'PRJ-1'
        project_id = _inferir_project_id(conn)
        all_tasks = repo.get_by_project(project_id)
        if not all_tasks:
            cursor = conn.execute("SELECT * FROM roadmap_tasks")
            import json
            all_tasks = []
            for row in cursor.fetchall():
                all_tasks.append(RoadmapTask(
                    id=row["id"],
                    finding_id=row["finding_id"],
                    requirement_id=row["requirement_id"],
                    decision_id=row["decision_id"],
                    phase_id=row["phase_id"],
                    milestone_id=row["milestone_id"],
                    release_version=row["release_version"],
                    titulo=row["title"],
                    descripcion=row["description"] or "",
                    criticidad_intrinseca=row["intrinsic_criticality"],
                    prioridad_efectiva=row["effective_priority"],
                    depende_de=json.loads(row["depends_on"] or "[]"),
                    bloquea=json.loads(row["blocks"] or "[]"),
                    criterios_aceptacion=json.loads(row["acceptance_criteria"] or "[]"),
                    comandos_verificacion=json.loads(row["verification_commands"] or "[]"),
                    archivos_afectados=json.loads(row["affected_files"] or "[]"),
                    evidencias_requeridas=json.loads(row["required_evidence"] or "[]"),
                    estado=TaskState(row["state"]),
                    asignado_a=row["assigned_to"],
                    creado_en=row["created_at"],
                    iniciado_en=row["started_at"],
                    completado_en=row["completed_at"],
                    vencimiento=row["due_date"],
                ))

        # Agrupar tareas por fase
        phase_map = {p.id: p for p in phases}
        for task in all_tasks:
            if task.phase_id and task.phase_id in phase_map:
                phase_map[task.phase_id].tasks.append(task)

        # Ordenar tareas dentro de cada fase
        for phase in phases:
            phase.tasks.sort(key=lambda t: (-t.prioridad_efectiva, t.creado_en))

        return phases, all_tasks
    finally:
        if own_conn and conn:
            conn.close()


def format_task_line(task: RoadmapTask, show_state: bool = True) -> str:
    """Formatea una tarea como línea de checkbox markdown.

    Args:
        task: Tarea a formatear
        show_state: Si True, añade estado entre paréntesis

    Returns:
        Línea tipo "- [x] Título (CRITICALITY) [phase: F4.1]"
    """
    checkbox = "[x]" if task.estado in COMPLETED_STATES else "[ ]"
    crit = task.criticidad_intrinseca
    parts = [f"- {checkbox} {task.titulo} ({crit})"]

    if task.phase_id:
        parts.append(f"[phase: {task.phase_id}]")
    if task.milestone_id:
        parts.append(f"[milestone: {task.milestone_id}]")
    if task.release_version:
        parts.append(f"[release: {task.release_version}]")

    if show_state and task.estado not in (TaskState.PENDING,):
        parts.append(f"({task.estado.value})")

    return " ".join(parts)


def generate_phases_section(phases: list[PhaseInfo]) -> str:
    """Genera la sección '## 2. Fases' únicamente con fases y tareas pendientes."""
    lines = ["## 2. Fases", ""]
    for phase in phases:
        pendientes = [t for t in phase.tasks if t.estado in ACTIVE_STATES]
        if not pendientes:
            continue
        lines.append(f"### {phase.name}")
        if phase.description:
            lines.extend([f">{phase.description}", ""])
        lines.extend(format_task_line(t, show_state=True) for t in pendientes)
        lines.append("")
    if len(lines) == 2:
        lines.extend(["*Sin tareas pendientes en el roadmap.*", ""])
    return "\n".join(lines)


def generate_active_section(all_tasks: list[RoadmapTask]) -> str:
    """Genera sección '## Activos' (PENDING, IN_PROGRESS, BLOCKED)."""
    active = [t for t in all_tasks if t.estado in ACTIVE_STATES]
    active.sort(key=lambda t: (-t.prioridad_efectiva, t.creado_en))

    lines = ["## Activos", ""]
    if not active:
        lines.append("*Sin tareas activas*")
    else:
        for task in active:
            lines.append(format_task_line(task, show_state=True))

    lines.append("")
    return "\n".join(lines)


def generate_completed_section(all_tasks: list[RoadmapTask]) -> str:
    """Genera sección '## Completados' (COMPLETED, CANCELLED)."""
    completed = [t for t in all_tasks if t.estado in COMPLETED_STATES]
    completed.sort(key=lambda t: (t.completado_en or t.creado_en), reverse=True)

    lines = ["## Completados", ""]
    if not completed:
        lines.append("*Sin tareas completadas*")
    else:
        for task in completed:
            lines.append(format_task_line(task, show_state=False))

    lines.append("")
    return "\n".join(lines)


def generate_changelog_from_tasks(all_tasks: list[RoadmapTask]) -> str:
    """Genera entradas de CHANGELOG.md desde tareas COMPLETED agrupadas por release_version.

    Returns:
        Texto en formato Keep a Changelog (solo secciones ### Añadido / ### Corregido)
    """
    completed = [t for t in all_tasks if t.estado == TaskState.COMPLETED and t.release_version]
    if not completed:
        return ""

    # Agrupar por release_version
    from collections import defaultdict
    by_release = defaultdict(list)
    for task in completed:
        by_release[task.release_version].append(task)

    # Ordenar releases por versión (semver simple)
    def version_key(v: str):
        try:
            parts = v.split(".")
            return tuple(int(p) for p in parts[:3])
        except ValueError:
            return (0, 0, 0)

    lines = []
    for version in sorted(by_release.keys(), key=version_key, reverse=True):
        tasks = by_release[version]
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        lines.append(f"## [{version}] - {today}")
        lines.append("")

        # Separar por tipo: Añadido (nuevas funcionalidades) vs Corregido (fixes)
        added = [t for t in tasks if "nueva" in t.titulo.lower() or "añad" in t.titulo.lower() or "implement" in t.titulo.lower()]
        fixed = [t for t in tasks if t not in added]

        if added:
            lines.append("### Añadido")
            for task in added:
                lines.append(f"- {task.titulo}")
            lines.append("")

        if fixed:
            lines.append("### Corregido")
            for task in fixed:
                lines.append(f"- {task.titulo}")
            lines.append("")

    return "\n".join(lines)


def _find_repo_root(project_root: Path) -> Path:
    """Encuentra la raíz del repositorio (donde están CHANGELOG.md y docs/ROADMAP.md)."""
    repo_root = project_root
    while repo_root != repo_root.parent:
        # CHANGELOG.md está en la raíz del repo, docs/ROADMAP.md está en subdirectorio docs/
        has_changelog = (repo_root / "CHANGELOG.md").exists()
        has_roadmap = (repo_root / "docs" / "ROADMAP.md").exists()
        if has_changelog and has_roadmap:
            return repo_root
        repo_root = repo_root.parent
    # Fallback: si no se encuentra, usar project_root
    return project_root


def sync_roadmap_md(project_root: Path, roadmap_path: Optional[Path] = None, conn: Optional[sqlite3.Connection] = None, repo_root: Optional[Path] = None) -> bool:
    """Sincroniza docs/ROADMAP.md desde la base de datos.

    Preserva secciones manuales (1, 1.1, 3, 4) y reemplaza la sección automática
    entre marcadores NORMA:AUTO, eliminando la sección "## 2. Fases" original duplicada.

    Args:
        project_root: Raíz del proyecto (donde está .norma/)
        roadmap_path: Ruta a docs/ROADMAP.md (por defecto repo_root/docs/ROADMAP.md)
        conn: Conexión existente opcional
        repo_root: Raíz del repositorio (donde están CHANGELOG.md y docs/). Si None, se auto-detecta.

    Returns:
        True si hubo cambios, False si ya estaba sincronizado
    """
    if repo_root is None:
        repo_root = _find_repo_root(project_root)
    if roadmap_path is None:
        roadmap_path = repo_root / "docs" / "ROADMAP.md"

    phases, all_tasks = load_roadmap_from_db(project_root, conn)

    # Generar secciones automáticas (solo pendientes; completados van a CHANGELOG.md)
    phases_section = generate_phases_section(phases)
    active_section = generate_active_section(all_tasks)

    auto_content = f"{AUTO_START}\n{phases_section}\n{active_section}\n{AUTO_END}"

    # Leer archivo actual
    if roadmap_path.exists():
        original_content = roadmap_path.read_text(encoding="utf-8")
    else:
        original_content = ""

    # PASO 1: Eliminar TODO lo que esté entre el primer AUTO_START y el último AUTO_END
    # (incluye casos con marcadores duplicados; debe hacerse ANTES de quitar ## 2. Fases
    # porque el AUTO_END puede estar dentro de esa sección)
    start_idx = original_content.find(AUTO_START)
    end_idx = original_content.rfind(AUTO_END)
    if start_idx >= 0 and end_idx >= 0 and end_idx > start_idx:
        current = original_content[:start_idx] + original_content[end_idx + len(AUTO_END):]
    else:
        current = original_content

    # PASO 2: Eliminar sección original "## 2. Fases" ... "## 3." si existe
    phases_pattern = re.compile(r"(##\s*2\.\s*Fases\b.*?)(?=\n##\s*3\.|\Z)", re.DOTALL)
    current = phases_pattern.sub("", current)

    # PASO 3: Insertar sección automática después de "## 1.1 Definiciones..." o al final de la sección 1
    insert_after = "## 1.1 Definiciones y distinciones (criterio NORMA)"
    idx = current.find(insert_after)
    if idx >= 0:
        next_section = current.find("\n## ", idx + len(insert_after))
        if next_section < 0:
            next_section = len(current)
        new_content = current[:next_section] + "\n\n" + auto_content + "\n" + current[next_section:]
    else:
        new_content = current + "\n\n" + auto_content

    # Limpiar líneas en blanco excesivas
    new_content = re.sub(r"\n{4,}", "\n\n\n", new_content)

    changed = new_content != original_content
    if changed:
        roadmap_path.parent.mkdir(parents=True, exist_ok=True)
        roadmap_path.write_text(new_content, encoding="utf-8")

    return changed


def sync_changelog_md(project_root: Path, changelog_path: Optional[Path] = None, conn: Optional[sqlite3.Connection] = None, repo_root: Optional[Path] = None) -> bool:
    """Sincroniza CHANGELOG.md desde tareas completadas.

    Inserta entradas generadas después de '## [Unreleased]' preservando el resto.
    Usa marcadores de inicio/fin para reemplazar solo la sección auto-generada.

    Args:
        project_root: Raíz del proyecto (donde está .norma/)
        changelog_path: Ruta a CHANGELOG.md (por defecto repo_root/CHANGELOG.md)
        conn: Conexión existente opcional
        repo_root: Raíz del repositorio (donde está CHANGELOG.md). Si None, se auto-detecta.

    Returns:
        True si hubo cambios
    """
    if repo_root is None:
        repo_root = _find_repo_root(project_root)
    if changelog_path is None:
        changelog_path = repo_root / "CHANGELOG.md"

    _, all_tasks = load_roadmap_from_db(project_root, conn)
    generated = generate_changelog_from_tasks(all_tasks)

    if not generated:
        if not changelog_path.exists():
            return False
        current = changelog_path.read_text(encoding="utf-8")
        pattern = re.compile(
            r"\n*" + re.escape(CHANGELOG_AUTO_START) + r".*?" + re.escape(CHANGELOG_AUTO_END) + r"\n*",
            re.DOTALL,
        )
        cleaned = pattern.sub("\n\n", current)
        if cleaned != current:
            changelog_path.write_text(cleaned, encoding="utf-8")
            return True
        return False

    if changelog_path.exists():
        current = changelog_path.read_text(encoding="utf-8")
    else:
        current = "# Changelog\n\nTodas las modificaciones relevantes se registran aquí.\n\n## [Unreleased]\n\n"

    # Buscar sección [Unreleased]
    unreleased_pattern = re.compile(r"(##\s*\[Unreleased\])")
    match = unreleased_pattern.search(current)
    if not match:
        # No hay sección Unreleased, añadir al final
        new_content = current + "\n\n" + CHANGELOG_AUTO_START + "\n" + generated + "\n" + CHANGELOG_AUTO_END
        changed = new_content != current
        if changed:
            changelog_path.write_text(new_content, encoding="utf-8")
        return changed

    insert_pos = match.end()  # Justo después de "## [Unreleased]"

    # Verificar si ya existen marcadores
    start_marker_pos = current.find(CHANGELOG_AUTO_START, insert_pos)
    end_marker_pos = current.find(CHANGELOG_AUTO_END, insert_pos)

    auto_content = f"{CHANGELOG_AUTO_START}\n{generated}\n{CHANGELOG_AUTO_END}"

    if start_marker_pos >= 0 and end_marker_pos >= 0 and end_marker_pos > start_marker_pos:
        # Ya existen ambos marcadores nuevos: reemplazar contenido entre ellos
        new_content = (
            current[:start_marker_pos] +
            auto_content +
            current[end_marker_pos + len(CHANGELOG_AUTO_END):]
        )
        # Limpiar marcador antiguo y su contenido si existe en cualquier parte después del nuevo END
        old_marker = "<!-- NORMA:CHANGELOG:AUTO -->"
        old_pos = new_content.find(old_marker, end_marker_pos + len(CHANGELOG_AUTO_END))
        if old_pos >= 0:
            # Eliminar desde el marcador antiguo hasta el final (es contenido duplicado auto-generado)
            new_content = new_content[:old_pos]
        else:
            # También buscar el marcador antiguo ANTES del nuevo START (por si el archivo se invirtió)
            old_pos_before = new_content.find(old_marker, 0, start_marker_pos)
            if old_pos_before >= 0:
                # Eliminar marcador antiguo y su contenido si está antes del nuevo START
                next_section = new_content.find("\n## [", old_pos_before)
                if next_section >= 0 and next_section < start_marker_pos:
                    new_content = new_content[:old_pos_before] + new_content[next_section:]
                else:
                    new_content = new_content[:old_pos_before]
    elif start_marker_pos >= 0 or end_marker_pos >= 0:
        # Marcadores inconsistentes: limpiar y reinsetar
        cleaned = current
        if start_marker_pos >= 0:
            end_pos = cleaned.find(CHANGELOG_AUTO_END, start_marker_pos)
            if end_pos >= 0:
                cleaned = cleaned[:start_marker_pos] + cleaned[end_pos + len(CHANGELOG_AUTO_END):]
            else:
                cleaned = cleaned[:start_marker_pos]
        elif end_marker_pos >= 0:
            cleaned = cleaned[end_marker_pos + len(CHANGELOG_AUTO_END):]
        new_content = cleaned[:insert_pos] + "\n\n" + auto_content + "\n" + cleaned[insert_pos:]
    else:
        # Primera vez: insertar después de Unreleased
        new_content = current[:insert_pos] + "\n\n" + auto_content + "\n" + current[insert_pos:]

    changed = new_content != current
    if changed:
        changelog_path.write_text(new_content, encoding="utf-8")

    return changed


def sync_all(project_root: Path, conn: Optional[sqlite3.Connection] = None) -> tuple[bool, bool]:
    """Ejecuta sincronización completa: ROADMAP.md y CHANGELOG.md.

    Returns:
        Tupla (roadmap_changed, changelog_changed)
    """
    # Resolver a ruta absoluta para que _find_repo_root funcione correctamente
    project_root = project_root.resolve()
    repo_root = _find_repo_root(project_root)
    roadmap_changed = sync_roadmap_md(project_root, conn=conn, repo_root=repo_root)
    changelog_changed = sync_changelog_md(project_root, conn=conn, repo_root=repo_root)
    return roadmap_changed, changelog_changed


def check_sync(project_root: Path, conn: Optional[sqlite3.Connection] = None) -> tuple[bool, bool]:
    """Verifica si hay deriva sin modificar archivos (--check-only).

    Returns:
        Tupla (roadmap_ok, changelog_ok) - True si sincronizado
    """
    # Auto-detectar repo_root para leer los archivos correctos
    repo_root = _find_repo_root(project_root)
    
    # Simular sincronización en memoria
    phases, all_tasks = load_roadmap_from_db(project_root, conn)

    # ROADMAP.md (solo pendientes; completados van a CHANGELOG.md)
    phases_section = generate_phases_section(phases)
    active_section = generate_active_section(all_tasks)
    expected_auto = f"{AUTO_START}\n{phases_section}\n{active_section}\n{AUTO_END}"

    roadmap_path = repo_root / "docs" / "ROADMAP.md"
    roadmap_ok = True
    if roadmap_path.exists():
        current = roadmap_path.read_text(encoding="utf-8")
        pattern = re.compile(re.escape(AUTO_START) + r".*?" + re.escape(AUTO_END), re.DOTALL)
        match = pattern.search(current)
        if match:
            roadmap_ok = match.group(0) == expected_auto
        else:
            # Verificar si la sección "## 2. Fases" original coincide con lo generado
            phases_pattern = re.compile(r"(##\s*2\.\s*Fases\b.*?)(?=\n##\s*3\.|\Z)", re.DOTALL)
            match = phases_pattern.search(current)
            if match:
                roadmap_ok = match.group(1).strip() == phases_section.strip()
            else:
                roadmap_ok = False

    # CHANGELOG.md
    changelog_path = repo_root / "CHANGELOG.md"
    changelog_ok = True
    if changelog_path.exists():
        current = changelog_path.read_text(encoding="utf-8")
        generated = generate_changelog_from_tasks(all_tasks)
        start_pos = current.find(CHANGELOG_AUTO_START)
        end_pos = current.find(CHANGELOG_AUTO_END)
        if generated:
            expected_block = f"{CHANGELOG_AUTO_START}\n{generated}\n{CHANGELOG_AUTO_END}"
            if start_pos >= 0 and end_pos >= 0 and end_pos > start_pos:
                actual_block = current[start_pos : end_pos + len(CHANGELOG_AUTO_END)]
                changelog_ok = actual_block == expected_block
            else:
                # Compatibilidad con marcador antiguo de bloque único.
                old_marker = "<!-- NORMA:CHANGELOG:AUTO -->"
                auto_pattern = re.compile(re.escape(old_marker) + r".*?(?=\n## |\Z)", re.DOTALL)
                match = auto_pattern.search(current)
                changelog_ok = bool(match and match.group(0).startswith(old_marker + "\n" + generated))
        elif start_pos >= 0 or end_pos >= 0:
            # No hay releases generadas pero queda bloque automático obsoleto.
            changelog_ok = False

    return roadmap_ok, changelog_ok


if __name__ == "__main__":
    import sys
    from pathlib import Path

    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.cwd()
    check_only = "--check-only" in sys.argv

    if check_only:
        roadmap_ok, changelog_ok = check_sync(root)
        if roadmap_ok and changelog_ok:
            print("OK: ROADMAP.md y CHANGELOG.md sincronizados")
            sys.exit(0)
        else:
            print(f"DERIVA: ROADMAP={'OK' if roadmap_ok else 'FALLO'}, CHANGELOG={'OK' if changelog_ok else 'FALLO'}")
            sys.exit(1)
    else:
        r_changed, c_changed = sync_all(root)
        print(f"Sincronizado: ROADMAP={'SÍ' if r_changed else 'no'}, CHANGELOG={'SÍ' if c_changed else 'no'}")
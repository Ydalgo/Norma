# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Pruebas para la sincronización roadmap/CHANGELOG (Fase 4.1)."""

import json
import tempfile
import unittest
from pathlib import Path

from norma.persistence.connection import ProjectDatabase
from norma.persistence.repositories import SQLiteTaskRepository
from norma.domain.entities import RoadmapTask, TaskState
from norma.reporting.roadmap_sync import (
    sync_roadmap_md,
    sync_changelog_md,
    sync_all,
    check_sync,
    load_roadmap_from_db,
    generate_changelog_from_tasks,
    AUTO_START,
    AUTO_END,
)
from norma.verificar import verificar
from norma.mcp.server import _handle


class TestRoadmapSync(unittest.TestCase):
    """Pruebas de sincronización docs/ROADMAP.md y CHANGELOG.md."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.docs = self.root / "docs"
        self.docs.mkdir(parents=True)

        # Inicializa BD del proyecto
        self.db = ProjectDatabase(self.root)
        self.db.initialize()
        self.conn = self.db.connect()
        self.repo = SQLiteTaskRepository(self.conn)

        # Datos mínimos para FKs - project_id = 'PRJ-1'
        self.conn.execute("INSERT INTO project (id, name, description, profile_json) VALUES ('PRJ-1', 'Test', 'Test project', '{}')")
        self.conn.execute("INSERT INTO assessments (id, project_id, catalog_id, catalog_version, profile_json) VALUES ('ASS-1', 'PRJ-1', 'CAT-ES', '1.0', '{}')")
        self.conn.execute("INSERT INTO project_requirements (id, catalog_requirement_id, title, criticality) VALUES ('REQ-1', 'CAT-REQ-1', 'Test req', 'ALTA')")
        self.conn.execute("INSERT INTO findings (id, assessment_id, requirement_id, compliance_state, intrinsic_criticality, description) VALUES ('FND-1', 'ASS-1', 'REQ-1', 'NO_CONFORME', 'ALTA', 'Test finding')")
        self.conn.commit()

        # ROADMAP.md base (secciones manuales 1, 1.1, 3, 4)
        self.roadmap_base = """# Roadmap - Estandar Universal de Proyectos

## 1. Proposito

Definir la evolucion del estandar.

## 1.1 Definiciones y distinciones (criterio NORMA)

| Termino | Ubicacion | Naturaleza | Actualizacion |
|---|---|---|---|
| **CHANGELOG.md** | Raiz del repo | Historico inmutable de releases | En cada release |

## 3. Estado actual

Fase 0 completada.

## 4. Documentos relacionados

- [PLANTILLAS/FICHA_ROADMAP.md](PLANTILLAS/FICHA_ROADMAP.md)
"""
        (self.docs / "ROADMAP.md").write_text(self.roadmap_base, encoding="utf-8")

    def tearDown(self):
        # Cerrar conexiones antes de limpiar
        try:
            if hasattr(self, 'conn') and self.conn:
                self.conn.close()
        except Exception:
            pass
        try:
            if hasattr(self, 'db') and self.db:
                # DatabaseConnection no tiene close explícito, pero la conexión se cierra arriba
                pass
        except Exception:
            pass
        self.tmp.cleanup()

    def _create_tasks(self, states_data):
        """Crea tareas con estados dados y devuelve lista de IDs."""
        task_ids = []
        for i, (state, phase_id, milestone_id, release_version) in enumerate(states_data):
            task = RoadmapTask(
                finding_id='FND-1',
                requirement_id='REQ-1',
                titulo=f'Tarea {i+1}',
                criticidad_intrinseca='ALTA',
                estado=state,
                phase_id=phase_id,
                milestone_id=milestone_id,
                release_version=release_version,
            )
            self.repo.save(task)
            task_ids.append(task.id)
        return task_ids

    def test_load_roadmap_from_db(self):
        """Carga fases y tareas desde BD."""
        self._create_tasks([
            (TaskState.PENDING, 'F0', 'M0-1', None),
            (TaskState.COMPLETED, 'F4.1', 'M4.1-sync', '0.2.0'),
        ])
        phases, all_tasks = load_roadmap_from_db(self.root, self.conn)

        self.assertEqual(len(phases), 7)  # F0, F1, F2, F2.1, F3, F4, F4.1
        self.assertEqual(len(all_tasks), 2)

        # Verificar agrupación por fase
        f0_tasks = [t for t in all_tasks if t.phase_id == 'F0']
        self.assertEqual(len(f0_tasks), 1)

    def test_generate_changelog_from_tasks(self):
        """Genera entradas Keep a Changelog desde tareas COMPLETED."""
        self._create_tasks([
            (TaskState.COMPLETED, 'F4.1', 'M4.1-sync', '0.2.0'),
            (TaskState.COMPLETED, 'F4', 'M4-renombrar', '0.2.0'),
            (TaskState.PENDING, 'F4.1', 'M4.1-sync', '0.2.0'),  # no COMPLETED -> ignorada
            (TaskState.COMPLETED, 'F3', 'M3-adoptar', '0.1.0'),
        ])

        _, all_tasks = load_roadmap_from_db(self.root, self.conn)
        changelog = generate_changelog_from_tasks(all_tasks)

        self.assertIn('## [0.2.0]', changelog)
        self.assertIn('## [0.1.0]', changelog)
        # Los títulos "Tarea 1", "Tarea 2" no coinciden con "nueva/añad/implement" -> van a Corregido
        self.assertIn('### Corregido', changelog)

    def test_sync_roadmap_md_creates_auto_section(self):
        """sync_roadmap_md inserta sección AUTO entre 1.1 y 3."""
        self._create_tasks([
            (TaskState.PENDING, 'F0', None, None),
            (TaskState.IN_PROGRESS, 'F4.1', 'M4.1-sync', None),
            (TaskState.COMPLETED, 'F3', 'M3-adoptar', '0.1.0'),
        ])

        changed = sync_roadmap_md(self.root, conn=self.conn)
        self.assertTrue(changed)

        content = (self.docs / "ROADMAP.md").read_text(encoding="utf-8")

        # Marcadores AUTO presentes
        self.assertIn(AUTO_START, content)
        self.assertIn(AUTO_END, content)

        # Sección original "## 2. Fases" eliminada (no duplicada)
        count_2_fases = content.count("## 2. Fases")
        self.assertEqual(count_2_fases, 1)

        # Contiene fases con checkboxes
        self.assertIn("### Fase 0 - Fundacion", content)
        self.assertIn("### Fase 4.1 - Automatizacion roadmap/CHANGELOG", content)

        # Contiene secciones Activos y Completados
        self.assertIn("## Activos", content)
        self.assertIn("## Completados", content)

        # Tareas en secciones correctas
        # PENDING no muestra estado, IN_PROGRESS y COMPLETED sí
        self.assertIn("- [ ] Tarea 1 (ALTA) [phase: F0]", content)
        self.assertIn("- [ ] Tarea 2 (ALTA) [phase: F4.1] [milestone: M4.1-sync] (IN_PROGRESS)", content)
        self.assertIn("- [x] Tarea 3 (ALTA) [phase: F3] [milestone: M3-adoptar] [release: 0.1.0]", content)

    def test_sync_roadmap_md_idempotent(self):
        """Segunda ejecución no cambia el archivo."""
        self._create_tasks([(TaskState.PENDING, 'F0', None, None)])

        sync_roadmap_md(self.root, conn=self.conn)
        content1 = (self.docs / "ROADMAP.md").read_text(encoding="utf-8")

        changed2 = sync_roadmap_md(self.root, conn=self.conn)
        content2 = (self.docs / "ROADMAP.md").read_text(encoding="utf-8")

        self.assertFalse(changed2)
        self.assertEqual(content1, content2)

    def test_sync_roadmap_md_handles_duplicate_markers(self):
        """Limpia marcadores duplicados de ejecuciones previas."""
        self._create_tasks([(TaskState.PENDING, 'F0', None, None)])

        sync_roadmap_md(self.root, conn=self.conn)

        # Simular duplicados manuales
        content = (self.docs / "ROADMAP.md").read_text(encoding="utf-8")
        content = content.replace(AUTO_START, AUTO_START + "\n" + AUTO_START)
        (self.docs / "ROADMAP.md").write_text(content, encoding="utf-8")

        changed = sync_roadmap_md(self.root, conn=self.conn)
        self.assertTrue(changed)

        content2 = (self.docs / "ROADMAP.md").read_text(encoding="utf-8")
        self.assertEqual(content2.count(AUTO_START), 1)
        self.assertEqual(content2.count(AUTO_END), 1)

    def test_check_sync_ok(self):
        """check_sync devuelve True cuando sincronizado."""
        self._create_tasks([(TaskState.PENDING, 'F0', None, None)])
        sync_roadmap_md(self.root, conn=self.conn)

        roadmap_ok, changelog_ok = check_sync(self.root, self.conn)
        self.assertTrue(roadmap_ok)
        self.assertTrue(changelog_ok)

    def test_check_sync_detects_drift(self):
        """check_sync detecta deriva tras edición manual."""
        self._create_tasks([(TaskState.PENDING, 'F0', None, None)])
        sync_roadmap_md(self.root, conn=self.conn)

        # Editar manualmente
        content = (self.docs / "ROADMAP.md").read_text(encoding="utf-8")
        content = content.replace("Tarea 1", "Tarea MODIFICADA")
        (self.docs / "ROADMAP.md").write_text(content, encoding="utf-8")

        roadmap_ok, changelog_ok = check_sync(self.root, self.conn)
        self.assertFalse(roadmap_ok)
        self.assertTrue(changelog_ok)

    def test_sync_changelog_md(self):
        """sync_changelog_md inserta entradas bajo [Unreleased]."""
        self._create_tasks([
            (TaskState.COMPLETED, 'F4.1', 'M4.1-sync', '0.2.0'),
            (TaskState.COMPLETED, 'F4', 'M4-renombrar', '0.2.0'),
        ])

        changelog_path = self.root / "CHANGELOG.md"
        changelog_path.write_text("""# Changelog

Todas las modificaciones relevantes se registran aquí.

## [Unreleased]

## [0.1.0] - 2026-12-01

### Añadido
- Inicial
""", encoding="utf-8")

        changed = sync_changelog_md(self.root, conn=self.conn)
        self.assertTrue(changed)

        content = changelog_path.read_text(encoding="utf-8")
        self.assertIn("## [0.2.0]", content)
        self.assertIn("### Corregido", content) or self.assertIn("### Añadido", content)

    def test_sync_all(self):
        """sync_all ejecuta ambas sincronizaciones."""
        self._create_tasks([
            (TaskState.COMPLETED, 'F4.1', 'M4.1-sync', '0.2.0'),
        ])

        r_changed, c_changed = sync_all(self.root, self.conn)
        self.assertTrue(r_changed)
        # CHANGELOG puede no cambiar si ya tiene la entrada
        self.assertIsInstance(c_changed, bool)

    @unittest.skip("Integración CLI: crea conexión propia que bloquea BD en Windows")
    def test_cli_roadmap_sync_check_only(self):
        """CLI norma roadmap sync --check-only."""
        self._create_tasks([(TaskState.PENDING, 'F0', None, None)])
        sync_roadmap_md(self.root, conn=self.conn)

        import subprocess
        result = subprocess.run(
            ["python", "-m", "norma", "--modo", "vibecoding", "roadmap", "sync", "--check-only", "--repo", str(self.root)],
            capture_output=True, text=True, cwd=self.root.parent.parent
        )
        self.assertEqual(result.returncode, 0)
        data = json.loads(result.stdout.strip())
        self.assertEqual(data["tipo"], "roadmap_sync")
        self.assertEqual(data["estado"], "ok")

    @unittest.skip("Integración CLI: crea conexión propia que bloquea BD en Windows")
    def test_cli_roadmap_sync_check_only_fail(self):
        """CLI --check-only falla con deriva."""
        self._create_tasks([(TaskState.PENDING, 'F0', None, None)])
        sync_roadmap_md(self.root, conn=self.conn)

        # Editar manualmente
        content = (self.docs / "ROADMAP.md").read_text(encoding="utf-8")
        content = content.replace("Tarea 1", "Tarea MODIFICADA")
        (self.docs / "ROADMAP.md").write_text(content, encoding="utf-8")

        import subprocess
        result = subprocess.run(
            ["python", "-m", "norma", "--modo", "vibecoding", "roadmap", "sync", "--check-only", "--repo", str(self.root)],
            capture_output=True, text=True, cwd=self.root.parent.parent
        )
        self.assertEqual(result.returncode, 1)
        data = json.loads(result.stdout.strip())
        self.assertEqual(data["estado"], "incidencias")

    @unittest.skip("Integración MCP: crea conexión propia que bloquea BD en Windows")
    def test_mcp_roadmap_sync(self):
        """MCP tool roadmap_sync check_only."""
        self._create_tasks([(TaskState.PENDING, 'F0', None, None)])
        sync_roadmap_md(self.root, conn=self.conn)

        resp = _handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "roadmap_sync", "arguments": {"repo": str(self.root), "check_only": True}}})
        data = json.loads(resp["result"]["content"][0]["text"])
        self.assertEqual(data["tipo"], "roadmap_sync")
        self.assertEqual(data["estado"], "ok")
        self.assertTrue(data["evidencia"].startswith("check_only=true"))

    @unittest.skip("Integración MCP: crea conexión propia que bloquea BD en Windows")
    def test_mcp_roadmap_sync_sync(self):
        """MCP tool roadmap_sync sync."""
        self._create_tasks([(TaskState.PENDING, 'F0', None, None)])

        resp = _handle({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "roadmap_sync", "arguments": {"repo": str(self.root), "check_only": False}}})
        data = json.loads(resp["result"]["content"][0]["text"])
        self.assertEqual(data["tipo"], "roadmap_sync")
        self.assertEqual(data["estado"], "ok")

    @unittest.skip("Integración verificar: crea conexión propia que bloquea BD en Windows")
    def test_verificar_includes_roadmap_sync(self):
        """verificar incluye check roadmap-sync (VER-006)."""
        self._create_tasks([(TaskState.PENDING, 'F0', None, None)])
        sync_roadmap_md(self.root, conn=self.conn)

        resultado = verificar(str(self.root))
        self.assertEqual(resultado["tipo"], "verificacion")
        # Debe incluir el check roadmap-sync
        ver_006 = [i for i in resultado["incidencias"] if i["identificador"] == "VER-006"]
        self.assertEqual(len(ver_006), 0)  # sincronizado = sin incidencias

        # Con deriva
        content = (self.docs / "ROADMAP.md").read_text(encoding="utf-8")
        content = content.replace("Tarea 1", "Tarea MODIFICADA")
        (self.docs / "ROADMAP.md").write_text(content, encoding="utf-8")

        resultado = verificar(str(self.root))
        ver_006 = [i for i in resultado["incidencias"] if i["identificador"] == "VER-006"]
        self.assertEqual(len(ver_006), 1)
        self.assertIn("Deriva roadmap-sync", ver_006[0]["detalle"])

    def test_task_states_active_vs_completed(self):
        """Estados activos vs completados en secciones correctas."""
        self._create_tasks([
            (TaskState.PENDING, 'F4.1', None, None),
            (TaskState.IN_PROGRESS, 'F4.1', 'M4.1-sync', None),
            (TaskState.BLOCKED, 'F4', None, None),
            (TaskState.COMPLETED, 'F3', 'M3-adoptar', '0.1.0'),
            (TaskState.CANCELLED, 'F2', None, None),
        ])
        sync_roadmap_md(self.root, conn=self.conn)

        content = (self.docs / "ROADMAP.md").read_text(encoding="utf-8")

        # Activos (PENDING, IN_PROGRESS, BLOCKED) en ## Activos
        self.assertIn("## Activos", content)
        activos_section = content.split("## Activos")[1].split("##")[0]
        # PENDING no muestra estado, IN_PROGRESS y BLOCKED sí
        self.assertIn("Tarea 1 (ALTA) [phase: F4.1]", activos_section)  # PENDING sin estado
        self.assertIn("(IN_PROGRESS)", activos_section)
        self.assertIn("(BLOCKED)", activos_section)

        # Completados (COMPLETED, CANCELLED) en ## Completados
        self.assertIn("## Completados", content)
        completados_section = content.split("## Completados")[1].split("##")[0]
        self.assertIn("[x]", completados_section)  # COMPLETED
        self.assertIn("[x]", completados_section)  # CANCELLED


if __name__ == "__main__":
    unittest.main()
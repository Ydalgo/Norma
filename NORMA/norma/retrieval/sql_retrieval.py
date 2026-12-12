# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Recuperación basada en SQL para NORMA: consultas exactas, resultados deterministas."""

from __future__ import annotations
import sqlite3
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple, Union
from enum import Enum

from norma.domain.entities import Requirement, Finding, Evidence
from norma.domain.identifiers import generate_finding_id, generate_evidence_id
from norma.catalog.models import Requirement as CatalogRequirement
from norma.persistence.connection import ProjectDatabase, GlobalDatabase


class QueryType(str, Enum):
    """Tipos de consultas SQL admitidas."""
    EXACT_ID = "exact_id"           # Coincidencia exacta de identificador
    EXACT_SYMBOL = "exact_symbol"   # Coincidencia exacta de símbolo/ruta
    PATTERN = "pattern"             # Patrón SQL LIKE
    FULL_TEXT = "full_text"         # FTS5 (delegado al recuperador FTS)
    RELATIONAL = "relational"       # Recorrido de grafo vía SQL


@dataclass
class SQLRetrieverConfig:
    """Configuración del recuperador SQL."""
    project_db: Optional[ProjectDatabase] = None
    global_db: Optional[GlobalDatabase] = None
    max_results: int = 100
    timeout_ms: int = 5000


@dataclass
class RetrievalResult:
    """Resultado de una operación de recuperación."""
    query: str
    query_type: QueryType
    results: List[Dict[str, Any]]
    total_count: int
    execution_time_ms: float
    query_plan: Optional[str] = None


class SQLRetriever:
    """
    Recuperador basado en SQL para consultas exactas y deterministas.

    Es el recuperador PRINCIPAL: siempre funciona, sin dependencias,
    resultados deterministas. Los demás recuperadores (FTS, Grafo, Embeddings)
    son COMPLEMENTARIOS y pueden fallar de forma controlada.
    """

    def __init__(self, config: SQLRetrieverConfig):
        self.config = config
        self.project_db = config.project_db
        self.global_db = config.global_db

    def _get_connection(self, scope: str) -> sqlite3.Connection:
        """Obtiene la conexión de base de datos adecuada."""
        if scope == "global" and self.global_db:
            return self.global_db.connect()
        elif scope == "project" and self.project_db:
            return self.project_db.connect()
        raise ValueError(f"No hay base de datos para el ámbito: {scope}")

    def retrieve_by_id(
        self,
        entity_type: str,
        entity_id: str,
        scope: str = "project"
    ) -> Optional[Dict[str, Any]]:
        """Recupera una entidad por identificador exacto."""
        conn = self._get_connection(scope)
        table_map = {
            "requirement": "project_requirements",
            "finding": "findings",
            "decision": "decisions",
            "task": "roadmap_tasks",
            "evidence": "evidences",
            "assessment": "assessments",
            "project": "project",
        }
        table = table_map.get(entity_type)
        if not table:
            return None

        row = conn.execute(f"SELECT * FROM {table} WHERE id = ?", (entity_id,)).fetchone()
        return dict(row) if row else None

    def retrieve_by_exact_symbol(
        self,
        symbol: str,
        scope: str = "project",
        entity_type: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Recupera por coincidencia exacta de símbolo/ruta."""
        conn = self._get_connection(scope)

        # Busca en project_requirements
        results = []
        if entity_type is None or entity_type == "requirement":
            rows = conn.execute("""
                SELECT * FROM project_requirements 
                WHERE article = ? OR operative_paraphrase LIKE ?
            """, (symbol, f"%{symbol}%")).fetchall()
            for row in rows:
                r = dict(row)
                r["_entity_type"] = "requirement"
                results.append(r)

        # Busca en findings
        if entity_type is None or entity_type == "finding":
            rows = conn.execute("""
                SELECT * FROM findings 
                WHERE requirement_id = ? OR description LIKE ?
            """, (symbol, f"%{symbol}%")).fetchall()
            for row in rows:
                r = dict(row)
                r["_entity_type"] = "finding"
                results.append(r)

        return results[:self.config.max_results]

    def retrieve_by_pattern(
        self,
        pattern: str,
        scope: str = "project",
        fields: Optional[List[str]] = None,
        entity_types: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """Recupera con un patrón SQL LIKE (sin distinguir mayúsculas)."""
        conn = self._get_connection(scope)

        if not fields:
            fields = ["operative_paraphrase", "description", "official_text", "article", "title", "description"]

        # Construye la cláusula WHERE
        like_pattern = f"%{pattern}%"
        where_clauses = []
        params = []

        table_fields = {
            "requirement": ["operative_paraphrase", "article", "title", "obligated_subject", "subject_role", "applicability_condition", "applicability_reason", "criticality"],
            "finding": ["description"],
            "decision": ["description", "justification"],
            "task": ["title", "description"],
            "evidence": ["description", "output"],
            "assessment": [],
        }

        entity_types = entity_types or list(table_fields.keys())
        results = []

        for entity_type in entity_types:
            table = f"project_{entity_type}s" if entity_type != "requirement" else "project_requirements"
            if entity_type == "requirement":
                table = "project_requirements"
            elif entity_type == "assessment":
                table = "assessments"
            else:
                table = f"{entity_type}s"

            fields_for_type = table_fields.get(entity_type, [])
            if not fields_for_type:
                continue

            where_clauses = " OR ".join([f"{f} LIKE ?" for f in fields_for_type])
            params = [like_pattern] * len(fields_for_type)

            try:
                rows = conn.execute(f"SELECT * FROM {table} WHERE {where_clauses}", params).fetchall()
                for row in rows:
                    r = dict(row)
                    r["_entity_type"] = entity_type
                    results.append(r)
            except sqlite3.OperationalError:
                continue  # Puede que la tabla no exista

        return results[:self.config.max_results]

    def retrieve_relational(
        self,
        start_entity_id: str,
        start_entity_type: str,
        relationship_types: Optional[List[str]] = None,
        max_depth: int = 3,
        scope: str = "project"
    ) -> List[Dict[str, Any]]:
        """Recorre relaciones vía SQL (recorrido de grafo)."""
        conn = self._get_connection(scope)

        # Define las relaciones reales por clave ajena del esquema
        # Formato: (tabla_origen, columna_ajena_origen, tabla_destino, pk_destino, nombre_relacion)
        relationships = [
            # findings -> project_requirements
            ("findings", "requirement_id", "project_requirements", "id", "requirement_finding"),
            # decisions -> findings
            ("decisions", "finding_id", "findings", "id", "finding_decision"),
            # decisions -> project_requirements
            ("decisions", "requirement_id", "project_requirements", "id", "requirement_decision"),
            # roadmap_tasks -> findings
            ("roadmap_tasks", "finding_id", "findings", "id", "finding_task"),
            # roadmap_tasks -> project_requirements
            ("roadmap_tasks", "requirement_id", "project_requirements", "id", "requirement_task"),
            # roadmap_tasks -> decisions
            ("roadmap_tasks", "decision_id", "decisions", "id", "decision_task"),
            # evidences -> findings
            ("evidences", "finding_id", "findings", "id", "finding_evidence"),
            # evidences -> project_requirements
            ("evidences", "requirement_id", "project_requirements", "id", "requirement_evidence"),
            # evidences -> roadmap_tasks
            ("evidences", "task_id", "roadmap_tasks", "id", "task_evidence"),
        ]

        allowed = set(relationship_types) if relationship_types else set(r[4] for r in relationships)

        # Recorrido en anchura (BFS)
        visited = set()
        queue = [(start_entity_id, 0)]
        results = []

        while queue and len(results) < self.config.max_results:
            entity_id, depth = queue.pop(0)
            if entity_id in visited or depth > max_depth:
                continue
            visited.add(entity_id)

            # Obtiene la entidad
            entity = self._get_entity_by_id(conn, entity_id)
            if entity:
                entity["_depth"] = depth
                results.append(entity)

            if depth == max_depth:
                continue

            # Obtiene los vecinos vía claves ajenas
            for src_table, src_fk, tgt_table, tgt_pk, rel_name in relationships:
                if rel_name not in allowed:
                    continue

                # Salientes: busca entidades en src_table que referencian entity_id en tgt_table
                # es decir, donde src_table.src_fk = entity_id y queremos src_table.id
                rows = conn.execute(
                    f"SELECT id as target_id FROM {src_table} WHERE {src_fk} = ?",
                    (entity_id,)
                ).fetchall()
                for row in rows:
                    if row["target_id"] not in visited:
                        queue.append((row["target_id"], depth + 1))

                # Entrantes: busca entidades en tgt_table referenciadas por entity_id en src_table
                # es decir, donde src_table.id = entity_id y queremos src_table.src_fk (que es tgt_table.tgt_pk)
                rows = conn.execute(
                    f"SELECT {src_fk} as target_id FROM {src_table} WHERE id = ? AND {src_fk} IS NOT NULL",
                    (entity_id,)
                ).fetchall()
                for row in rows:
                    if row["target_id"] and row["target_id"] not in visited:
                        queue.append((row["target_id"], depth + 1))

            # Gestiona también depends_on y blocks de las tareas (matrices JSON)
            if "task_depends_on" in allowed or "task_blocks" in allowed:
                # Obtiene el depends_on de la tarea
                row = conn.execute(
                    "SELECT depends_on, blocks FROM roadmap_tasks WHERE id = ?",
                    (entity_id,)
                ).fetchone()
                if row:
                    for field_name, rel_name in [("depends_on", "task_depends_on"), ("blocks", "task_blocks")]:
                        if rel_name not in allowed:
                            continue
                        val = row[field_name]
                        if val:
                            try:
                                dep_ids = json.loads(val)
                                for dep_id in dep_ids:
                                    if dep_id not in visited:
                                        queue.append((dep_id, depth + 1))
                            except (json.JSONDecodeError, TypeError):
                                pass

        return results

    def _get_entity_by_id(self, conn: sqlite3.Connection, entity_id: str) -> Optional[Dict]:
        """Intenta encontrar la entidad en cualquier tabla."""
        tables = [
            "project_requirements", "findings", "decisions",
            "roadmap_tasks", "evidences", "assessments", "projects"
        ]
        for table in tables:
            row = conn.execute(f"SELECT * FROM {table} WHERE id = ?", (entity_id,)).fetchone()
            if row:
                return dict(row)
        return None

    def count_entities(
        self,
        scope: str = "project",
        entity_type: Optional[str] = None,
        filters: Optional[Dict[str, Any]] = None
    ) -> int:
        """Cuenta las entidades que cumplen los filtros."""
        conn = self._get_connection(scope)

        if entity_type:
            tables = {entity_type: f"{entity_type}s" if entity_type != "requirement" else "project_requirements"}
        else:
            tables = {
                "requirement": "project_requirements",
                "finding": "findings",
                "decision": "decisions",
                "task": "roadmap_tasks",
                "evidence": "evidences",
                "assessment": "assessments",
            }

        total = 0
        for entity_type, table in tables.items():
            try:
                where = ""
                params = []
                if filters:
                    where_clauses = []
                    for k, v in filters.items():
                        where_clauses.append(f"{k} = ?")
                        params.append(v)
                    if where_clauses:
                        where = "WHERE " + " AND ".join(where_clauses)

                count = conn.execute(
                    f"SELECT COUNT(*) as c FROM {table} {where}", params
                ).fetchone()["c"]
                total += count
            except sqlite3.OperationalError:
                continue

        return total

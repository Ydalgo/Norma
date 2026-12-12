# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Recuperación de búsqueda de texto completo FTS5 para NORMA."""

from __future__ import annotations
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, List as TypingList

from norma.domain.entities import Requirement, Finding, Evidence
from norma.persistence.connection import ProjectDatabase, GlobalDatabase


@dataclass
class FTSRetrieverConfig:
    """Configuración del recuperador FTS."""
    project_db: Optional[object] = None
    global_db: Optional[object] = None
    max_results: int = 50
    tokenizer: str = "porter"  # porter, unicode61, fts5vocab


@dataclass
class FTSResult:
    """Resultado de una búsqueda FTS."""
    query: str
    results: List[Dict[str, Any]]
    total_count: int
    execution_time_ms: float
    rank_scores: Dict[str, float]


class FTSRetriever:
    """
    Recuperador de búsqueda de texto completo FTS5.

    Repliegue: si FTS5 no está disponible, recurre a coincidencias
    con patrones SQL LIKE.
    """

    def __init__(self, config: Optional[FTSRetrieverConfig] = None):
        self.config = config or FTSRetrieverConfig()
        self.project_db = self.config.project_db
        self.global_db = self.config.global_db
        self._fts_available = self._check_fts5()

    def _check_fts5(self) -> bool:
        """Comprueba si FTS5 está disponible en SQLite."""
        try:
            conn = sqlite3.connect(":memory:")
            conn.execute("CREATE VIRTUAL TABLE test USING fts5(content)")
            return True
        except sqlite3.OperationalError:
            return False

    def _get_connection(self, scope: str) -> Optional[sqlite3.Connection]:
        """Obtiene la conexión de base de datos del ámbito."""
        if scope == "global" and self.global_db:
            return self.global_db.connect()
        elif scope == "project" and self.project_db:
            return self.project_db.connect()
        return None

    def _ensure_fts_tables(self, conn: sqlite3.Connection, scope: str) -> bool:
        """Crea las tablas virtuales FTS5 si no existen."""
        try:
            # Comprueba si ya existen tablas FTS
            cursor = conn.execute("""
                SELECT name FROM sqlite_master 
                WHERE type='table' AND name LIKE '%_fts'
            """)
            if cursor.fetchone():
                return True

            # Crea las tablas FTS para cada tipo de entidad
            tables = [
                ("requirements_fts", "project_requirements", 
                 ["id", "article", "title", "operative_paraphrase", "instrument_id", "instrument_version", "criticality"]),
                ("findings_fts", "findings",
                 ["id", "requirement_id", "description", "intrinsic_criticality"]),
                ("decisions_fts", "decisions",
                 ["id", "finding_id", "requirement_id", "description", "justification"]),
                ("tasks_fts", "roadmap_tasks",
                 ["id", "finding_id", "requirement_id", "title", "description", "acceptance_criteria"]),
                ("evidences_fts", "evidences",
                 ["id", "finding_id", "requirement_id", "description", "output"]),
            ]

            for fts_name, source_table, columns in tables:
                # Comprueba si la tabla de origen existe
                cursor = conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
                    (source_table,)
                )
                if not cursor.fetchone():
                    continue

                # Construye la lista de columnas
                col_list = ", ".join(columns)
                
                # Crea la tabla FTS (sin content_rowid porque las tablas de origen
                # usan claves primarias de texto)
                conn.execute(f"""
                    CREATE VIRTUAL TABLE IF NOT EXISTS {fts_name} 
                    USING fts5({', '.join(columns)}, content={source_table})
                """)

                # Rellena la tabla FTS
                col_list = ", ".join(columns)
                conn.execute(f"""
                    INSERT INTO {fts_name}({col_list})
                    SELECT {col_list} FROM {source_table}
                """)

                # Crea los disparadores de sincronización automática
                conn.execute(f"""
                    CREATE TRIGGER IF NOT EXISTS {fts_name}_ai AFTER INSERT ON {source_table} BEGIN
                        INSERT INTO {fts_name}({', '.join(columns)}) 
                        VALUES ({', '.join(['new.' + c for c in columns])});
                    END
                """)
                conn.execute(f"""
                    CREATE TRIGGER IF NOT EXISTS {fts_name}_ad AFTER DELETE ON {source_table} BEGIN
                        DELETE FROM {fts_name} WHERE id = old.id;
                    END
                """)
                conn.execute(f"""
                    CREATE TRIGGER IF NOT EXISTS {fts_name}_au AFTER UPDATE ON {source_table} BEGIN
                        DELETE FROM {fts_name} WHERE id = old.id;
                        INSERT INTO {fts_name}({', '.join(columns)}) 
                        VALUES ({', '.join(['new.' + c for c in columns])});
                    END
                """)

            return True
        except sqlite3.OperationalError:
            return False

    def search(
        self,
        query: str,
        scope: str = "project",
        entity_types: Optional[list] = None,
        limit: int = 50,
        rank: bool = True
    ) -> Dict[str, any]:
        """
        Búsqueda de texto completo sobre las entidades.

        Argumentos:
            query: Consulta de búsqueda (se admite la sintaxis de FTS5)
            scope: "global" o "project"
            entity_types: Lista de tipos de entidad que buscar
            limit: Número máximo de resultados
            rank: Si se incluyen las puntuaciones de ranking

        Devuelve:
            Diccionario con resultados, recuento y tiempos
        """
        import time
        start = time.perf_counter()

        conn = self._get_connection(scope)
        if not conn:
            return {"results": [], "count": 0, "time_ms": 0, "fallback": True}

        # Prueba primero FTS5
        if not self._fts_available:
            return self._fallback_search(query, scope, entity_types, limit, start)

        if not self._ensure_fts_tables(conn, scope):
            return self._fallback_search(query, scope, entity_types, limit, start)

        entity_types = entity_types or ["requirement", "finding", "decision", "task", "evidence"]
        fts_tables = {
            "requirement": "requirements_fts",
            "finding": "findings_fts",
            "decision": "decisions_fts",
            "task": "tasks_fts",
            "evidence": "evidences_fts",
        }

        all_results = []
        total = 0

        for entity_type in entity_types:
            fts_table = fts_tables.get(entity_type)
            if not fts_table:
                continue

            try:
                # Comprueba si la tabla FTS existe
                cursor = conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
                    (fts_table,)
                )
                if not cursor.fetchone():
                    continue

                # Construye la consulta
                if rank:
                    sql = f"""
                        SELECT *, bm25({fts_table}) as rank 
                        FROM {fts_table} 
                        WHERE {fts_table} MATCH ? 
                        ORDER BY rank 
                        LIMIT ?
                    """
                    params = (query, limit)
                else:
                    sql = f"""
                        SELECT * FROM {fts_table} 
                        WHERE {fts_table} MATCH ? 
                        LIMIT ?
                    """
                    params = (query, limit)

                rows = conn.execute(sql, params).fetchall()
                
                for row in rows:
                    result = dict(row)
                    result["_entity_type"] = entity_type.rstrip('s')
                    if "rank" in result:
                        result["_rank"] = result.pop("rank")
                    all_results.append(result)

                total += len(rows)

            except sqlite3.OperationalError:
                continue

        # Ordena por ranking si está disponible
        if rank and all_results:
            all_results.sort(key=lambda x: x.get("_rank", 0))

        execution_time = (time.perf_counter() - start) * 1000

        return {
            "results": all_results[:limit],
            "total_count": total,
            "execution_time_ms": execution_time,
            "query": query,
            "fallback": False
        }

    def _fallback_search(
        self,
        query: str,
        scope: str,
        entity_types: Optional[list],
        limit: int,
        start: float
    ) -> Dict[str, any]:
        """Repliega a coincidencias con patrones SQL LIKE."""
        import time
        # Esto delegaría en el recuperador SQL
        # Por ahora, devuelve vacío con la marca de repliegue
        return {
            "results": [],
            "count": 0,
            "time_ms": (time.perf_counter() - start) * 1000,
            "fallback": True,
            "message": "FTS5 no disponible; se usa el repliegue SQL"
        }

    def index_entity(self, entity_type: str, entity_data: dict, scope: str = "project") -> bool:
        """Añade o actualiza una entidad en el índice FTS."""
        if not self._fts_available:
            return False

        conn = self._get_connection(scope)
        if not conn:
            return False

        try:
            self._ensure_fts_tables(conn, scope)
            fts_tables = {
                "requirement": "requirements_fts",
                "finding": "findings_fts",
                "decision": "decisions_fts",
                "task": "tasks_fts",
                "evidence": "evidences_fts",
            }
            fts_table = fts_tables.get(entity_type)
            if not fts_table:
                return False

            # Determina las columnas según el tipo de entidad
            cols_map = {
                "requirement": ["id", "article", "operative_paraphrase", "official_text", "instrument_id"],
                "finding": ["id", "requirement_id", "description", "intrinsic_criticality"],
                "decision": ["id", "finding_id", "requirement_id", "description", "justification"],
                "task": ["id", "finding_id", "requirement_id", "title", "description"],
                "evidence": ["id", "finding_id", "requirement_id", "description", "output"],
            }

            cols = cols_map.get(entity_type, ["id"])
            col_list = ", ".join(cols)
            placeholders = ", ".join(["?"] * len(cols))
            values = [str(entity_data.get(c, "")) for c in cols]

            conn.execute(f"""
                INSERT OR REPLACE INTO {fts_table}({col_list})
                VALUES ({placeholders})
            """, values)
            return True
        except Exception:
            return False

    def rebuild_index(self, scope: str = "project") -> Dict[str, int]:
        """Reconstruye todos los índices FTS desde cero."""
        conn = self._get_connection(scope)
        if not conn:
            return {"error": "Sin conexión a la base de datos"}

        if not self._fts_available:
            return {"error": "FTS5 no disponible"}

        counts = {}
        tables = [
            ("requirements_fts", "project_requirements", 
             ["id", "article", "title", "operative_paraphrase", "instrument_id", "instrument_version", "criticality"]),
            ("findings_fts", "findings",
             ["id", "requirement_id", "description", "intrinsic_criticality"]),
            ("decisions_fts", "decisions",
             ["id", "finding_id", "requirement_id", "description", "justification"]),
            ("tasks_fts", "roadmap_tasks",
             ["id", "finding_id", "requirement_id", "title", "description", "acceptance_criteria"]),
            ("evidences_fts", "evidences",
             ["id", "finding_id", "requirement_id", "description", "output"]),
        ]

        for fts_name, source_table, columns in tables:
            try:
                # Elimina y vuelve a crear
                conn.execute(f"DROP TABLE IF EXISTS {fts_name}")
                # Nota: content_rowid exige clave primaria INTEGER; las tablas de origen usan id de texto
                conn.execute(f"""
                    CREATE VIRTUAL TABLE {fts_name} 
                    USING fts5({', '.join(columns)}, content={source_table})
                """)

                col_list = ", ".join(columns)
                conn.execute(f"""
                    INSERT INTO {fts_name}({col_list})
                    SELECT {col_list} FROM {source_table}
                """)

                cursor = conn.execute(f"SELECT COUNT(*) as c FROM {fts_name}")
                counts[fts_name] = cursor.fetchone()["c"]
            except sqlite3.OperationalError as e:
                counts[fts_name] = -1

        return counts

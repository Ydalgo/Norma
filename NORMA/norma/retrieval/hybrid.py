# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Recuperador híbrido para NORMA: combina todos los modos de recuperación."""

from __future__ import annotations
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple, List as TypingList
from enum import Enum

from norma.retrieval.sql_retrieval import SQLRetriever, SQLRetrieverConfig, RetrievalResult, QueryType
from norma.retrieval.fts_retrieval import FTSRetriever, FTSRetrieverConfig
from norma.retrieval.graph_retrieval import GraphRetriever, GraphRetrieverConfig
from norma.retrieval.ast_retrieval import ASTRetriever, ASTRetrieverConfig
from norma.retrieval.embedding_retrieval import EmbeddingRetriever, EmbeddingRetrieverConfig
from norma.persistence.connection import ProjectDatabase, GlobalDatabase, EphemeralDatabase


class RetrievalMode(str, Enum):
    """Modos de recuperación del recuperador híbrido."""
    SQL_ONLY = "sql_only"
    FTS_ONLY = "fts_only"
    GRAPH_ONLY = "graph_only"
    AST_ONLY = "ast_only"
    EMBEDDING_ONLY = "embedding_only"
    HYBRID = "hybrid"
    HYBRID_FAST = "hybrid_fast"  # SQL + FTS + Grafo (sin embeddings)
    HYBRID_FULL = "hybrid_full"  # Todos los recuperadores


@dataclass
class HybridRetrieverConfig:
    """Configuración del recuperador híbrido."""
    project_db: Optional[object] = None
    global_db: Optional[object] = None
    ephemeral_db: Optional[object] = None
    project_root: Optional[Path] = None
    
    # Modos de recuperación
    default_mode: str = "hybrid"
    enable_sql: bool = True
    enable_fts: bool = True
    enable_graph: bool = True
    enable_ast: bool = True
    enable_embedding: bool = False  # Opcional, costoso
    
    # Límites
    max_results: int = 50
    max_sql_results: int = 100
    max_fts_results: int = 50
    max_graph_results: int = 100
    max_ast_results: int = 20
    max_embedding_results: int = 20
    
    # Configuración FTS
    fts_tokenizer: str = "porter"
    
    # Configuración de embeddings
    embedding_model: str = "paraphrase-multilingual-MiniLM-L12-v2"
    embedding_device: str = "cpu"
    similarity_threshold: float = 0.7
    
    # Configuración AST
    ast_max_file_size: int = 1024 * 1024
    ast_max_complexity: int = 50


@dataclass
class HybridResult:
    """Resultado de una recuperación híbrida."""
    query: str
    mode: RetrievalMode
    results: List[Dict[str, Any]]
    total_count: int
    execution_time_ms: float
    breakdown: Dict[str, Dict[str, Any]]  # Estadísticas por recuperador


class HybridRetriever:
    """
    Recuperador híbrido que combina todos los modos de recuperación.

    Orden de precedencia (de mayor a menor prioridad):
    1. SQL (exacto, determinista) - PRINCIPAL
    2. FTS5 (texto completo) - SECUNDARIO
    3. Grafo (relaciones) - TERCIARIO
    4. AST (estructura de código) - CUATERNARIO
    5. Embeddings (semántico) - COMPLEMENTARIO

    Los resultados se combinan con desduplicación y ranking por prioridad.
    """

    def __init__(self, config: HybridRetrieverConfig):
        self.config = config
        
        # Inicializa los subrecuperadores
        self.sql = None
        self.fts = None
        self.graph = None
        self.ast = None
        self.embedding = None
        
        self._init_retrievers()

    def _init_retrievers(self):
        """Inicializa los subrecuperadores según la configuración."""
        if self.config.enable_sql:
            self.sql = SQLRetriever(SQLRetrieverConfig(
                project_db=self.config.project_db,
                global_db=self.config.global_db,
                max_results=self.config.max_sql_results,
            ))
        
        if self.config.enable_fts:
            self.fts = FTSRetriever(FTSRetrieverConfig(
                project_db=self.config.project_db,
                global_db=self.config.global_db,
                max_results=self.config.max_fts_results,
            ))
        
        if self.config.enable_graph:
            self.graph = GraphRetriever(GraphRetrieverConfig(
                project_db=self.config.project_db,
                global_db=self.config.global_db,
                max_depth=self.config.max_graph_results,
                max_results=self.config.max_graph_results,
            ))
        
        if self.config.enable_ast and self.config.project_root:
            self.ast = ASTRetriever(ASTRetrieverConfig(
                project_root=self.config.project_root,
                max_file_size=self.config.ast_max_file_size,
                max_complexity=self.config.ast_max_complexity,
            ))
        
        # Recuperador de embeddings (opcional, costoso)
        if self.config.enable_embedding:
            from norma.retrieval.embedding_retrieval import EmbeddingRetriever, EmbeddingRetrieverConfig
            self.embedding = EmbeddingRetriever(EmbeddingRetrieverConfig(
                project_db=self.config.project_db,
                global_db=self.config.global_db,
                ephemeral_db=None,  # Se pasaría por separado
                max_results=self.config.max_embedding_results,
                model_name=self.config.embedding_model,
                device=self.config.embedding_device,
                similarity_threshold=0.7,
            ))

    def _get_mode(self, mode: Optional[str] = None) -> RetrievalMode:
        """Obtiene el modo de recuperación."""
        mode = mode or self.config.default_mode
        try:
            return RetrievalMode(mode)
        except ValueError:
            return RetrievalMode.HYBRID

    def retrieve(
        self,
        query: str,
        mode: Optional[str] = None,
        scope: str = "project",
        entity_types: Optional[List[str]] = None,
        limit: Optional[int] = None,
        **kwargs
    ) -> HybridResult:
        """
        Punto de entrada principal de recuperación.

        Argumentos:
            query: Consulta de búsqueda
            mode: Modo de recuperación que anula el predeterminado
            scope: "global" o "project"
            entity_types: Filtro por tipos de entidad
            limit: Número máximo de resultados
            **kwargs: Argumentos adicionales específicos del recuperador

        Devuelve:
            HybridResult con los resultados combinados y ordenados
        """
        start = time.perf_counter()
        mode = self._get_mode(mode)
        limit = limit or self.config.max_results
        
        # Despacha al método adecuado
        if mode == RetrievalMode.SQL_ONLY:
            return self._retrieve_sql_only(query, scope, entity_types, limit, kwargs)
        elif mode == RetrievalMode.FTS_ONLY:
            return self._retrieve_fts_only(query, scope, entity_types, limit, kwargs)
        elif mode == RetrievalMode.GRAPH_ONLY:
            return self._retrieve_graph_only(query, scope, entity_types, limit, kwargs)
        elif mode == RetrievalMode.AST_ONLY:
            return self._retrieve_ast_only(query, scope, entity_types, limit, kwargs)
        elif mode == RetrievalMode.EMBEDDING_ONLY:
            return self._retrieve_embedding_only(query, scope, entity_types, limit, kwargs)
        elif mode == RetrievalMode.HYBRID_FAST:
            return self._retrieve_hybrid_fast(query, scope, entity_types, limit, kwargs)
        elif mode == RetrievalMode.HYBRID_FULL:
            return self._retrieve_hybrid_full(query, scope, entity_types, limit, kwargs)
        else:  # HYBRID
            return self._retrieve_hybrid(query, scope, entity_types, limit, kwargs)

    def _retrieve_sql_only(
        self,
        query: str,
        scope: str,
        entity_types: Optional[List[str]],
        limit: int,
        kwargs: Dict
    ) -> HybridResult:
        """Recuperación solo SQL (coincidencias exactas)."""
        start = time.perf_counter()
        
        # Prueba primero el identificador exacto
        if kwargs.get("entity_id"):
            result = self.sql.retrieve_by_id(
                kwargs.get("entity_type", "requirement"),
                kwargs["entity_id"],
                scope
            )
            results = [result] if result else []
        else:
            # Coincidencia por patrón
            results = self.sql.retrieve_by_pattern(
                query, scope, entity_types
            )
        
        return HybridResult(
            query=query,
            mode=RetrievalMode.SQL_ONLY,
            results=results[:limit],
            total_count=len(results),
            execution_time_ms=(time.perf_counter() - start) * 1000,
            breakdown={"sql": {"count": len(results), "time_ms": (time.perf_counter() - start) * 1000}}
        )

    def _retrieve_fts_only(
        self,
        query: str,
        scope: str,
        entity_types: Optional[List[str]],
        limit: int,
        kwargs: Dict
    ) -> HybridResult:
        """Recuperación solo FTS."""
        start = time.perf_counter()
        
        result = self.fts.search(query, scope, entity_types, limit)
        
        return HybridResult(
            query=query,
            mode=RetrievalMode.FTS_ONLY,
            results=result.get("results", []),
            total_count=result.get("total_count", 0),
            execution_time_ms=result.get("execution_time_ms", 0),
            breakdown={"fts": {"count": len(result.get("results", [])), "time_ms": result.get("execution_time_ms", 0)}}
        )

    def _retrieve_graph_only(
        self,
        query: str,
        scope: str,
        entity_types: Optional[List[str]],
        limit: int,
        kwargs: Dict
    ) -> HybridResult:
        """Recuperación solo grafo (recorrido desde entidades semilla)."""
        start = time.perf_counter()
        
        # La recuperación por grafo necesita entidades semilla
        # Para consultas, habría que encontrar primero las semillas vía SQL/FTS
        # Por ahora, devuelve vacío: el grafo es complementario
        return HybridResult(
            query=query,
            mode=RetrievalMode.GRAPH_ONLY,
            results=[],
            total_count=0,
            execution_time_ms=(time.perf_counter() - start) * 1000,
            breakdown={"graph": {"count": 0, "time_ms": 0}}
        )

    def _retrieve_ast_only(
        self,
        query: str,
        scope: str,
        entity_types: Optional[List[str]],
        limit: int,
        kwargs: Dict
    ) -> HybridResult:
        """Recuperación solo AST (búsqueda de código)."""
        start = time.perf_counter()
        
        if not self.ast:
            return HybridResult(
                query=query,
                mode=RetrievalMode.AST_ONLY,
                results=[],
                total_count=0,
                execution_time_ms=(time.perf_counter() - start) * 1000,
                breakdown={"ast": {"count": 0, "time_ms": 0}}
            )
        
        # Busca símbolos
        results = self.ast.find_symbol(query)
        results = [(str(p), s) for p, s in results][:self.config.max_ast_results]
        
        formatted = [
            {
                "file": str(p),
                "symbol": s.name,
                "type": s.node_type.value,
                "line": s.line_start,
                "docstring": s.docstring,
            }
            for p, s in results
        ]
        
        return HybridResult(
            query=query,
            mode=RetrievalMode.AST_ONLY,
            results=formatted,
            total_count=len(formatted),
            execution_time_ms=(time.perf_counter() - start) * 1000,
            breakdown={"ast": {"count": len(formatted), "time_ms": (time.perf_counter() - start) * 1000}}
        )

    def _retrieve_embedding_only(
        self,
        query: str,
        scope: str,
        entity_types: Optional[List[str]],
        limit: int,
        kwargs: Dict
    ) -> HybridResult:
        """Recuperación solo embeddings."""
        start = time.perf_counter()
        
        if not self.embedding:
            return HybridResult(
                query=query,
                mode=RetrievalMode.EMBEDDING_ONLY,
                results=[],
                total_count=0,
                execution_time_ms=(time.perf_counter() - start) * 1000,
                breakdown={"embedding": {"count": 0, "time_ms": 0, "available": False}}
            )
        
        result = self.embedding.search(query, limit=limit)
        
        return HybridResult(
            query=query,
            mode=RetrievalMode.EMBEDDING_ONLY,
            results=result.get("results", []),
            total_count=result.get("count", 0),
            execution_time_ms=result.get("time_ms", 0),
            breakdown={"embedding": {"count": result.get("count", 0), "time_ms": result.get("time_ms", 0)}}
        )

    def _retrieve_hybrid_fast(
        self,
        query: str,
        scope: str,
        entity_types: Optional[List[str]],
        limit: int,
        kwargs: Dict
    ) -> HybridResult:
        """Híbrido rápido: SQL + FTS + Grafo (sin embeddings)."""
        start = time.perf_counter()
        
        # Ejecuta los tres (secuencial por ahora)
        breakdown = {}
        all_results = []
        
        # 1. SQL (exacto, prioridad máxima)
        sql_start = time.perf_counter()
        sql_results = []
        if kwargs.get("entity_id"):
            result = self.sql.retrieve_by_id(
                kwargs.get("entity_type", "requirement"),
                kwargs["entity_id"],
                scope
            )
            if result:
                sql_results = [result]
        else:
            sql_results = self.sql.retrieve_by_pattern(query, scope, None)[:self.config.max_sql_results]
        breakdown["sql"] = {"count": len(sql_results), "time_ms": (time.perf_counter() - sql_start) * 1000}
        all_results.extend(self._format_sql_results(sql_results))
        
        # 2. FTS (texto completo, secundario)
        fts_start = time.perf_counter()
        fts_result = self.fts.search(query, scope, None, self.config.max_fts_results)
        fts_results = fts_result.get("results", [])[:self.config.max_fts_results]
        breakdown["fts"] = {"count": len(fts_results), "time_ms": (time.perf_counter() - fts_start) * 1000}
        all_results.extend(fts_results)
        
        # 3. Grafo (relaciones)
        graph_start = time.perf_counter()
        graph = self.graph.build_dependency_graph("", "project")
        breakdown["graph"] = {"count": 0, "time_ms": (time.perf_counter() - graph_start) * 1000}
        
        # Desduplica y combina
        merged = self._merge_results(all_results, limit)
        
        return HybridResult(
            query=query,
            mode=RetrievalMode.HYBRID_FAST,
            results=merged,
            total_count=len(merged),
            execution_time_ms=(time.perf_counter() - start) * 1000,
            breakdown=breakdown
        )

    def _retrieve_hybrid_full(
        self,
        query: str,
        scope: str,
        entity_types: Optional[List[str]],
        limit: int,
        kwargs: Dict
    ) -> HybridResult:
        """Híbrido completo: todos los recuperadores incluidos los embeddings."""
        start = time.perf_counter()
        
        breakdown = {}
        all_results = []
        
        # SQL
        sql_start = time.perf_counter()
        sql_results = self.sql.retrieve_by_pattern(query, scope, None)[:self.config.max_sql_results]
        breakdown["sql"] = {"count": len(sql_results), "time_ms": (time.perf_counter() - sql_start) * 1000}
        all_results.extend(self._format_sql_results(sql_results))
        
        # FTS
        fts_start = time.perf_counter()
        fts_result = self.fts.search(query, scope, None, self.config.max_fts_results)
        fts_results = fts_result.get("results", [])[:self.config.max_fts_results]
        breakdown["fts"] = {"count": len(fts_results), "time_ms": (time.perf_counter() - fts_start) * 1000}
        all_results.extend(fts_results)
        
        # Grafo
        graph_start = time.perf_counter()
        breakdown["graph"] = {"count": 0, "time_ms": (time.perf_counter() - graph_start) * 1000}
        
        # AST
        ast_start = time.perf_counter()
        ast_results = []
        if self.ast:
            ast_results = [(str(p), s) for p, s in self.ast.find_symbol(query)][:self.config.max_ast_results]
        breakdown["ast"] = {"count": len(ast_results), "time_ms": (time.perf_counter() - ast_start) * 1000}
        all_results.extend([{"file": str(p), "symbol": s.name, "type": s.node_type.value} for p, s in ast_results])
        
        # Embeddings
        emb_start = time.perf_counter()
        emb_results = []
        breakdown["embedding"] = {"count": 0, "time_ms": (time.perf_counter() - emb_start) * 1000}
        all_results.extend(emb_results)
        
        # Combina y ordena
        merged = self._merge_results(all_results, limit)
        
        return HybridResult(
            query=query,
            mode=RetrievalMode.HYBRID_FULL,
            results=merged,
            total_count=len(merged),
            execution_time_ms=(time.perf_counter() - start) * 1000,
            breakdown=breakdown
        )

    def _retrieve_hybrid(
        self,
        query: str,
        scope: str,
        entity_types: Optional[List[str]],
        limit: int,
        kwargs: Dict
    ) -> HybridResult:
        """Híbrido por defecto: SQL + FTS + Grafo equilibrados."""
        result = self._retrieve_hybrid_fast(query, scope, entity_types, limit, kwargs)
        # Sustituye el modo por HYBRID en lugar de HYBRID_FAST
        return HybridResult(
            query=result.query,
            mode=RetrievalMode.HYBRID,
            results=result.results,
            total_count=result.total_count,
            execution_time_ms=result.execution_time_ms,
            breakdown=result.breakdown
        )

    def _format_sql_results(self, results: List[Dict]) -> List[Dict]:
        """Formatea los resultados SQL para una salida unificada."""
        formatted = []
        for r in results:
            formatted.append({
                "source": "sql",
                "entity_type": r.get("_entity_type", "unknown"),
                "id": r.get("id", ""),
                "title": r.get("title", r.get("operative_paraphrase", r.get("description", "")))[:200],
                "score": 1.0,  # Coincidencia exacta
            })
        return formatted

    def _merge_results(
        self,
        results: List[Dict],
        limit: int
    ) -> List[Dict]:
        """Combina y desduplica los resultados de varios recuperadores."""
        seen = set()
        merged = []
        
        # Orden de prioridad: SQL > FTS > Grafo > AST > Embedding
        priority = {"sql": 5, "fts": 4, "graph": 3, "ast": 2, "embedding": 1}
        
        # Ordena por prioridad
        sorted_results = sorted(results, key=lambda r: priority.get(r.get("source", ""), 0), reverse=True)
        
        for r in sorted_results:
            # Crea la clave de desduplicación
            key = f"{r.get('source', '')}:{r.get('id', r.get('file', ''))}:{r.get('symbol', r.get('title', ''))}"
            if key not in seen:
                seen.add(key)
                merged.append(r)
                if len(merged) >= 50:  # Límite estricto
                    break
        
        return merged[:50]

    def explain_retrieval(self, query: str, mode: Optional[str] = None) -> Dict[str, Any]:
        """Explica cómo se procesaría una consulta."""
        mode = self._get_mode(mode)
        
        return {
            "query": query,
            "mode": mode.value,
            "retrievers_active": {
                "sql": self.config.enable_sql,
                "fts": self.config.enable_fts,
                "graph": self.config.enable_graph,
                "ast": self.config.enable_ast,
                "embedding": self.config.enable_embedding,
            },
            "execution_order": self._get_execution_order(mode),
            "estimated_latency_ms": self._estimate_latency(mode),
        }

    def _get_execution_order(self, mode: RetrievalMode) -> List[str]:
        """Obtiene el orden de ejecución del modo."""
        orders = {
            RetrievalMode.SQL_ONLY: ["sql"],
            RetrievalMode.FTS_ONLY: ["fts"],
            RetrievalMode.GRAPH_ONLY: ["graph"],
            RetrievalMode.AST_ONLY: ["ast"],
            RetrievalMode.EMBEDDING_ONLY: ["embedding"],
            RetrievalMode.HYBRID_FAST: ["sql", "fts", "graph"],
            RetrievalMode.HYBRID_FULL: ["sql", "fts", "graph", "ast", "embedding"],
            RetrievalMode.HYBRID: ["sql", "fts", "graph", "ast"],
        }
        return orders.get(mode, ["sql", "fts", "graph"])

    def _estimate_latency(self, mode: RetrievalMode) -> int:
        """Estima la latencia en milisegundos."""
        estimates = {
            RetrievalMode.SQL_ONLY: 5,
            RetrievalMode.FTS_ONLY: 15,
            RetrievalMode.GRAPH_ONLY: 50,
            RetrievalMode.AST_ONLY: 100,
            RetrievalMode.EMBEDDING_ONLY: 200,
            RetrievalMode.HYBRID_FAST: 30,
            RetrievalMode.HYBRID_FULL: 200,
            RetrievalMode.HYBRID: 40,
        }
        return estimates.get(mode, 50)

    def reindex_all(self) -> Dict[str, Any]:
        """Vuelve a indexar todos los recuperadores."""
        results = {}
        
        if self.fts:
            results["fts"] = self.fts.rebuild_index()
        
        if self.ast:
            self.ast.clear_cache()
            self.ast.parse_project()
            results["ast"] = {"files_indexed": len(self.ast._cache)}
        
        return results

# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Recuperación basada en grafos para NORMA: recorrido de relaciones y análisis de dependencias."""

from __future__ import annotations
import sqlite3
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple, List as TypingList
from collections import defaultdict, deque
from enum import Enum

from norma.domain.entities import Requirement, Finding, Evidence
from norma.domain.relationships import RelationshipType, DependencyGraph
from norma.persistence.connection import ProjectDatabase, GlobalDatabase


class GraphTraversalMode(str, Enum):
    """Modos de recorrido del grafo."""
    BFS = "bfs"           # En anchura
    DFS = "dfs"           # En profundidad
    TOPOLOGICAL = "topological"  # Orden topológico
    SHORTEST_PATH = "shortest_path"
    ALL_PATHS = "all_paths"


@dataclass
class GraphRetrieverConfig:
    """Configuración del recuperador de grafos."""
    project_db: Optional[object] = None
    global_db: Optional[object] = None
    max_depth: int = 5
    max_results: int = 1000


@dataclass
class GraphPath:
    """Un camino en el grafo."""
    nodes: List[Dict[str, Any]]
    edges: List[Dict[str, Any]]
    length: int
    weight: float = 1.0


@dataclass
class GraphResult:
    """Resultado de una consulta al grafo."""
    query_type: str
    nodes: List[Dict[str, Any]]
    edges: List[Dict[str, Any]]
    paths: List[GraphPath]
    stats: Dict[str, Any]


class GraphRetriever:
    """
    Recuperador basado en grafos para el recorrido de relaciones y el análisis de dependencias.

    Trabaja con el DependencyGraph de domain.relationships.
    """

    def __init__(self, config: GraphRetrieverConfig):
        self.config = config
        self.project_db = config.project_db
        self.global_db = config.global_db

    def _get_connection(self, scope: str) -> sqlite3.Connection:
        """Obtiene la conexión de base de datos."""
        if scope == "global" and self.global_db:
            return self.global_db.connect()
        elif scope == "project" and self.project_db:
            return self.project_db.connect()
        raise ValueError(f"No hay base de datos para el ámbito: {scope}")

    def build_dependency_graph(
        self,
        project_id: str,
        scope: str = "project"
    ) -> DependencyGraph:
        """Construye el DependencyGraph desde la base de datos."""
        conn = self._get_connection(scope)
        
        graph = DependencyGraph()
        
        # Carga las tareas y sus dependencias
        tasks = self._get_connection(scope).execute("""
            SELECT id, finding_id, requirement_id, title, description,
                   intrinsic_criticality, effective_priority, depends_on, blocks,
                   state
            FROM roadmap_tasks
        """).fetchall()
        
        # Añade los nodos
        for task in tasks:
            graph.add_node(task["id"], {
                "effective_priority": task["effective_priority"],
                "intrinsic_criticality": task["intrinsic_criticality"],
                "state": task["state"],
                "title": task["title"],
            })

        # Añade las aristas con blocks (una tarea bloquea a otras = aristas hacia delante)
        for task in tasks:
            blocks = task["blocks"]
            if blocks:
                try:
                    blocked_ids = json.loads(blocks)
                    for blocked_id in blocked_ids:
                        graph.add_edge(task["id"], blocked_id, "TASK_DEPENDS_ON", check_cycle=False)
                except (json.JSONDecodeError, TypeError):
                    pass
        
        return graph

    def find_all_paths(
        self,
        start_id: str,
        end_id: str,
        max_paths: int = 10,
        max_depth: int = 10,
        scope: str = "project"
    ) -> List[List[str]]:
        """Encuentra todos los caminos entre dos nodos."""
        graph = self.build_dependency_graph("", scope)
        
        paths = []
        stack = [(start_id, [start_id])]
        
        while stack and len(paths) < max_paths:
            node, path = stack.pop()
            
            if len(path) > max_depth:
                continue
                
            if node == end_id:
                paths.append(path)
                continue
            
            # Obtiene las aristas salientes
            for target, _ in graph._edges.get(node, []):
                if target not in path:  # Evita los ciclos
                    stack.append((target, path + [target]))
        
        return paths

    def shortest_path(
        self,
        start_id: str,
        end_id: str,
        scope: str = "project"
    ) -> Optional[List[str]]:
        """Encuentra el camino más corto entre dos nodos (BFS)."""
        graph = self.build_dependency_graph("", scope)
        
        if start_id == end_id:
            return [start_id]
        
        visited = {start_id}
        queue = deque([(start_id, [start_id])])
        
        while queue:
            node, path = queue.popleft()
            
            for target, _ in graph._edges.get(node, []):
                if target == end_id:
                    return path + [target]
                if target not in visited:
                    visited.add(target)
                    queue.append((target, path + [target]))
        
        return None

    def find_cycles(
        self,
        scope: str = "project",
        max_cycles: int = 100
    ) -> List[List[str]]:
        """Detecta ciclos en el grafo de dependencias."""
        graph = self.build_dependency_graph("", scope)
        cycles = []
        visited = set()
        rec_stack = set()
        path = []

        def dfs(node: str):
            if len(cycles) >= 100:
                return
            if node in rec_stack:
                # Ciclo encontrado
                idx = path.index(node)
                cycle = path[idx:] + [node]
                if cycle not in cycles:
                    cycles.append(cycle)
                return
            
            if node in visited:
                return
            
            visited.add(node)
            rec_stack.add(node)
            path.append(node)
            
            for target, _ in graph._edges.get(node, []):
                dfs(target)
            
            path.pop()
            rec_stack.remove(node)

        for node in list(graph._edges.keys()):
            if node not in visited:
                dfs(node)
                if len(cycles) >= max_cycles:
                    break

        return cycles

    def get_critical_path(
        self,
        scope: str = "project"
    ) -> Optional[List[str]]:
        """Encuentra el camino crítico (camino ponderado más largo) en el DAG."""
        graph = self.build_dependency_graph("", scope)
        
        try:
            topo_order = graph.topological_sort()
        except Exception:
            return None

        # Camino más largo en un DAG mediante programación dinámica
        dist = {node: 0 for node in topo_order}
        prev = {node: None for node in topo_order}

        for node in topo_order:
            for target, _ in graph._edges.get(node, []):
                if target not in dist:
                    continue
                weight = 1  # Podría mejorarse con la duración de las tareas
                if dist[node] + weight > dist[target]:
                    dist[target] = dist[node] + weight
                    prev[target] = node

        # Busca el nodo con la distancia máxima
        max_node = max(dist.keys(), key=lambda k: dist[k])
        if dist[max_node] == 0:
            return None

        # Reconstruye el camino
        path = []
        curr = max_node
        while curr:
            path.append(curr)
            curr = prev[curr]
        return list(reversed(path))

    def get_upstream_impact(
        self,
        node_id: str,
        scope: str = "project"
    ) -> Dict[str, Any]:
        """Analiza el impacto de modificar un nodo (qué depende de él)."""
        graph = self.build_dependency_graph("", scope)
        
        downstream = graph.get_all_dependents(node_id)
        upstream = graph.get_all_dependencies(node_id)
        
        # Clasifica por criticidad
        critical_downstream = []
        high_downstream = []
        
        for dep in downstream:
            # Haría falta comprobar la criticidad en los datos del nodo
            pass

        return {
            "node_id": node_id,
            "upstream_count": len(upstream),
            "downstream_count": len(downstream),
            "upstream_nodes": list(upstream),
            "downstream_nodes": list(downstream),
            "blocked_tasks": list(downstream),
        }

    def get_blocking_analysis(
        self,
        scope: str = "project"
    ) -> Dict[str, Any]:
        """Analiza las relaciones de bloqueo entre todas las tareas."""
        graph = self.build_dependency_graph("", scope)
        
        blocked = []
        blockers = []
        
        for node in graph._nodes:
            deps = graph.get_dependencies(node)
            dependents = graph.get_dependents(node)
            
            if deps and not any(graph._nodes[d].get("state") == "COMPLETED" for d in deps):
                blocked.append({
                    "task_id": node,
                    "blocked_by": deps,
                    "blocked_count": len(deps)
                })
            
            if dependents:
                blockers.append({
                    "task_id": node,
                    "blocks": dependents,
                    "blocks_count": len(dependents)
                })
        
        # Ordena por número de bloqueos
        blocked.sort(key=lambda x: x["blocked_count"], reverse=True)
        blockers.sort(key=lambda x: x["blocks_count"], reverse=True)
        
        return {
            "total_tasks": len(graph._nodes),
            "blocked_tasks": len(blocked),
            "blocking_tasks": len(blockers),
            "most_blocked": blocked[:10],
            "top_blockers": blockers[:10],
        }

    def explain_priority_propagation(
        self,
        task_id: str,
        scope: str = "project"
    ) -> Dict[str, Any]:
        """Explica cómo se propagó la prioridad hasta una tarea."""
        graph = self.build_dependency_graph("", scope)
        
        return graph.explain_priority_propagation(
            task_id=task_id,
            base_priority=0,  # Vendría de los datos de la tarea
            criticality_map={},
            deadline_map={},
            base_priorities={},
        )

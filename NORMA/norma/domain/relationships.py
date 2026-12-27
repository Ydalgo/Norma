# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Relaciones y grafo de dependencias para las entidades del dominio."""

from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from typing import TYPE_CHECKING, Optional
from collections import defaultdict, deque

if TYPE_CHECKING:
    from .entities import RoadmapTask


class CycleDetectedError(ValueError):
    """Excepción cuando se detecta un ciclo en el grafo de dependencias."""
    pass


class RelationshipType(str, Enum):
    """Tipos de relaciones entre entidades (arquitectura 1.5, 1.7)."""
    # Requisito -> Hallazgo
    REQUIREMENT_FINDING = "REQUIREMENT_FINDING"
    # Hallazgo -> Decisión
    FINDING_DECISION = "FINDING_DECISION"
    # Decisión -> Tarea
    DECISION_TASK = "DECISION_TASK"
    # Requisito -> Tarea (directa)
    REQUIREMENT_TASK = "REQUIREMENT_TASK"
    # Tarea -> Tarea (dependencia)
    TASK_DEPENDS_ON = "TASK_DEPENDS_ON"
    # Tarea -> Evidencia
    Task_EVIDENCE = "TASK_EVIDENCE"
    # Hallazgo -> Evidencia
    FINDING_EVIDENCE = "FINDING_EVIDENCE"
    # Requisito -> Control (catálogo)
    REQUIREMENT_CONTROL = "REQUIREMENT_CONTROL"
    # Control -> Verificador
    CONTROL_VERIFIER = "CONTROL_VERIFIER"
    # Instrumento -> Requisito (jerarquía catálogo)
    INSTRUMENT_REQUIREMENT = "INSTRUMENT_REQUIREMENT"
    # Jurisdicción -> Instrumento
    JURISDICTION_INSTRUMENT = "JURISDICTION_INSTRUMENT"
    # Perfil -> Requisito aplicable
    PROFILE_REQUIREMENT = "PROFILE_REQUIREMENT"
    # Decisión -> Excepción
    DECISION_EXCEPTION = "DECISION_EXCEPTION"
    # Evaluación -> Ítem
    ASSESSMENT_ITEM = "ASSESSMENT_ITEM"


@dataclass(frozen=True)
class Relationship:
    """Relación direccionada entre dos entidades."""
    type: RelationshipType
    source_id: str
    target_id: str
    # Metadatos opcionales
    weight: float = 1.0
    metadata: dict = field(default_factory=dict)
    created_at: str = ""

    def __post_init__(self):
        if not self.source_id or not self.target_id:
            raise ValueError("source_id y target_id son obligatorios")
        if self.source_id == self.target_id:
            raise ValueError("Una entidad no puede relacionarse consigo misma")


@dataclass
class DependencyGraph:
    """Grafo de dependencias para tareas y propagación de prioridad (arquitectura 1.9).

    Detecta ciclos, calcula prioridad efectiva, explica propagación.
    """

    # Adyacencia: node_id -> conjunto de (target_id, relationship_type)
    _edges: dict[str, list[tuple[str, RelationshipType]]] = field(default_factory=lambda: defaultdict(list))
    # Reverse adyacencia para consultas upstream
    _reverse_edges: dict[str, list[tuple[str, RelationshipType]]] = field(default_factory=lambda: defaultdict(list))
    # Metadatos de nodos
    _node_data: dict[str, dict] = field(default_factory=dict)

    def add_node(self, node_id: str, data: Optional[dict] = None) -> None:
        """Añade/actualiza nodo con metadatos."""
        if data:
            self._node_data[node_id] = data

    def add_edge(
        self,
        source: str,
        target: str,
        rel_type: RelationshipType = RelationshipType.TASK_DEPENDS_ON,
        weight: float = 1.0,
        metadata: Optional[dict] = None,
        check_cycle: bool = True,
    ) -> None:
        """Añade arista direccionada source -> target.

        Verifica ciclos antes de añadir (por defecto).
        """
        if source == target:
            raise ValueError("No se permiten auto-dependencias")

        # Verificar si añadir esta arista crearía un ciclo
        if check_cycle and self._would_create_cycle(source, target):
            raise CycleDetectedError(
                f"Añadir dependencia {source} -> {target} crearía un ciclo. "
                f"Ruta existente: {self._find_path(target, source)}"
            )

        self._edges[source].append((target, rel_type))
        self._reverse_edges[target].append((source, rel_type))

        if metadata:
            self._node_data.setdefault(source, {}).setdefault("out_edges", {})[target] = metadata
            self._node_data.setdefault(target, {}).setdefault("in_edges", {})[source] = metadata

    def _would_create_cycle(self, source: str, target: str) -> bool:
        """Verifica si añadir source->target crearía ciclo (DFS desde target a source)."""
        return self._has_path(target, source)

    def _has_path(self, start: str, end: str) -> bool:
        """DFS para detectar camino start -> end."""
        visited = set()
        stack = [start]
        while stack:
            node = stack.pop()
            if node == end:
                return True
            if node in visited:
                continue
            visited.add(node)
            for neighbor, _ in self._edges.get(node, []):
                if neighbor not in visited:
                    stack.append(neighbor)
        return False

    def _find_path(self, start: str, end: str) -> list[str]:
        """Encuentra un camino start -> end (BFS para camino más corto)."""
        if start == end:
            return [start]
        queue = deque([(start, [start])])
        visited = {start}
        while queue:
            node, path = queue.popleft()
            for neighbor, _ in self._edges.get(node, []):
                if neighbor == end:
                    return path + [neighbor]
                if neighbor not in visited:
                    visited.add(neighbor)
                    queue.append((neighbor, path + [neighbor]))
        return []

    def get_dependencies(self, node_id: str) -> list[str]:
        """Devuelve dependencias directas (nodos que este nodo requiere)."""
        edges = self._edges.get(node_id, [])
        result = []
        for edge in edges:
            if isinstance(edge, (tuple, list)) and len(edge) >= 1:
                target = edge[0]
                if isinstance(target, str):
                    result.append(target)
        return result

    def get_dependents(self, node_id: str) -> list[str]:
        """Devuelve dependientes directos (nodos que requieren este nodo)."""
        edges = self._reverse_edges.get(node_id, [])
        result = []
        for edge in edges:
            if isinstance(edge, (tuple, list)) and len(edge) >= 1:
                source = edge[0]
                if isinstance(source, str):
                    result.append(source)
        return result

    def get_all_dependencies(self, node_id: str) -> set[str]:
        """Todas las dependencias transitivas (upstream)."""
        result = set()
        stack = list(self.get_dependencies(node_id))
        while stack:
            dep = stack.pop()
            if dep not in result:
                result.add(dep)
                stack.extend(self.get_dependencies(dep))
        return result

    def get_all_dependents(self, node_id: str) -> set[str]:
        """Todos los dependientes transitivos (downstream)."""
        result = set()
        stack = list(self.get_dependents(node_id))
        while stack:
            dep = stack.pop()
            if dep not in result:
                result.add(dep)
                stack.extend(self.get_dependents(dep))
        return result

    def topological_sort(self, nodes: Optional[list[str]] = None) -> list[str]:
        """Orden topológico de nodos (algoritmo de Kahn) para resolución de dependencias.

        En nuestra convención, source -> target significa "source depende de target".
        Para ejecutar tareas, las dependencias (target) deben ir ANTES que los dependientes (source).
        Este método devuelve el orden de ejecución: dependencias primero.

        Usamos grado de SALIDA (número de dependencias de cada nodo) como métrica de Kahn:
        - Nodos con 0 dependencias (out_degree=0) = tareas base que pueden ejecutarse primero
        - Al "ejecutar" un nodo, reducimos el out_degree de sus dependientes

        Argumentos:
            nodes: Subconjunto de nodos a ordenar. Si None, todos los nodos del grafo.

        Devuelve:
            Lista ordenada topológicamente (dependencias antes que dependientes).

        Lanza:
            CycleDetectedError: Si hay ciclo en el subgrafo.
        """
        if nodes is None:
            nodes = list(set(self._edges.keys()) | set(self._reverse_edges.keys()))

        node_set = set(nodes)
        # out_degree = número de dependencias que tiene cada nodo (aristas salientes)
        out_degree = {n: 0 for n in nodes}
        for source in nodes:
            for target, _ in self._edges.get(source, []):
                if target in node_set:
                    out_degree[source] += 1  # source depende de target

        # Nodos sin dependencias (out_degree=0) = tareas base (no dependen de nada)
        queue = deque([n for n in nodes if out_degree[n] == 0])
        result = []

        while queue:
            node = queue.popleft()
            result.append(node)
            # Al "ejecutar" node, sus dependientes (reverse edges) pierden una dependencia
            for dependent, _ in self._reverse_edges.get(node, []):
                if dependent in node_set:
                    out_degree[dependent] -= 1
                    if out_degree[dependent] == 0:
                        queue.append(dependent)

        if len(result) != len(nodes):
            # Hay ciclo en el subgrafo
            remaining = [n for n in nodes if n not in result]
            raise CycleDetectedError(
                f"Ciclo detectado en subgrafo. Nodos en ciclo: {remaining}. "
                f"Ruta ejemplo: {self._find_path(remaining[0], remaining[0])}"
            )

        return result

    def get_critical_path(self, start_node: str, end_node: str) -> list[str]:
        """Camino crítico (más largo ponderado) entre dos nodos.

        Usa pesos de aristas (por defecto 1.0).
        """
        # Bellman-Ford para camino más largo en DAG
        # Primero orden topológico del subgrafo alcanzable
        reachable = self._get_reachable_subgraph(start_node)
        if end_node not in reachable:
            return []

        topo = self.topological_sort(list(reachable))
        dist = {n: float('-inf') for n in reachable}
        prev = {n: None for n in reachable}
        dist[start_node] = 0

        for node in topo:
            if dist[node] == float('-inf'):
                continue
            for target, _ in self._edges.get(node, []):
                if target not in reachable:
                    continue
                weight = 1.0
                if node in self._node_data and "out_edges" in self._node_data[node]:
                    weight = self._node_data[node]["out_edges"].get(target, {}).get("weight", 1.0)
                if dist[node] + weight > dist[target]:
                    dist[target] = dist[node] + weight
                    prev[target] = node

        # Reconstruir camino
        if dist[end_node] == float('-inf'):
            return []
        path = []
        curr = end_node
        while curr is not None:
            path.append(curr)
            curr = prev[curr]
        return list(reversed(path))

    def _get_reachable_subgraph(self, start: str) -> set[str]:
        """Nodos alcanzables desde start."""
        reachable = set()
        stack = [start]
        while stack:
            node = stack.pop()
            if node in reachable:
                continue
            reachable.add(node)
            for target, _ in self._edges.get(node, []):
                stack.append(target)
        return reachable

    def explain_priority_propagation(
        self,
        task_id: str,
        base_priority: int,
        criticality_map: dict[str, str],
    ) -> dict:
        """Explica cómo se propaga la prioridad efectiva (arquitectura 1.9).

        Devuelve:
            Dict con: effective_priority, upstream_causes, downstream_impact, cycles_detected
        """
        upstream = self.get_all_dependencies(task_id)
        downstream = self.get_all_dependents(task_id)

        # Causas upstream: tareas que bloquean esta y su criticidad
        upstream_causes = []
        for dep in upstream:
            dep_data = self._node_data.get(dep, {})
            upstream_causes.append({
                "task_id": dep,
                "criticidad": criticality_map.get(dep, "DESCONOCIDA"),
                "prioridad_base": dep_data.get("prioridad_efectiva", 0),
                "relationship": "BLOQUEA" if dep in self.get_dependencies(task_id) else "TRANSITIVA",
            })

        # Impacto downstream: tareas que esta bloquea
        downstream_impact = []
        for dep in downstream:
            dep_data = self._node_data.get(dep, {})
            downstream_impact.append({
                "task_id": dep,
                "criticidad": criticality_map.get(dep, "DESCONOCIDA"),
                "prioridad_base": dep_data.get("prioridad_efectiva", 0),
            })

        # Detectar dependencias imposibles (ciclos reportados por topological_sort)
        cycles = []
        try:
            self.topological_sort(list(upstream | {task_id} | downstream))
        except CycleDetectedError as e:
            cycles.append(str(e))

        return {
            "task_id": task_id,
            "base_priority": base_priority,
            "effective_priority": base_priority,  # Se calcula fuera
            "upstream_causes": upstream_causes,
            "downstream_impact": downstream_impact,
            "cycles_detected": cycles,
            "total_upstream": len(upstream),
            "total_downstream": len(downstream),
        }


# =============================================================================
# FUNCIONES DE UTILIDAD
# =============================================================================

def build_task_dependency_graph(tasks: list["RoadmapTask"], check_cycles: bool = True) -> DependencyGraph:
    """Construye grafo de dependencias desde lista de tareas."""

    graph = DependencyGraph()
    for task in tasks:
        graph.add_node(task.id, {
            "prioridad_efectiva": task.prioridad_efectiva,
            "criticidad_intrinseca": task.criticidad_intrinseca,
            "estado": task.estado.value,
        })
    for task in tasks:
        for dep_id in task.depende_de:
            graph.add_edge(task.id, dep_id, RelationshipType.TASK_DEPENDS_ON, check_cycle=check_cycles)
    return graph


def detect_cycles_in_tasks(tasks: list["RoadmapTask"]) -> list[list[str]]:
    """Detecta todos los ciclos en lista de tareas."""
    graph = build_task_dependency_graph(tasks, check_cycles=False)
    cycles = []
    visited = set()

    def dfs(node: str, path: list[str], rec_stack: set[str]):
        if node in rec_stack:
            # Encontrado ciclo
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
            dfs(target, path, rec_stack)
        path.pop()
        rec_stack.remove(node)

    for task in tasks:
        if task.id not in visited:
            dfs(task.id, [], set())

    return cycles
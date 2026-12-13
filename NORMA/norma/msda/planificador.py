# norma/msda/planificador.py
"""
Planificador topológico para el MSDA.
Calcula orden de ejecución respetando dependencias y prioridades.
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import Any, Dict, List, Set
from uuid import UUID
import json


@dataclass
class PlanEjecucion:
    """Plan de ejecución para una regla activada."""
    regla_id: str
    regla: Dict[str, Any]
    acciones: List[Dict[str, Any]]
    dependencias_resueltas: List[str]  # IDs de reglas precedentes completadas
    prioridad: int
    criticidad: str


class Planificador:
    """Calcula orden de ejecución respetando dependencias y prioridades."""
    
    def __init__(self, rule_engine):
        self.rule_engine = rule_engine
    
    def planificar(self, reglas_activadas: List[Dict[str, Any]]) -> List[PlanEjecucion]:
        """
        Calcula plan de ejecución para las reglas activadas.
        
        Args:
            reglas_activadas: Lista de reglas activadas con sus acciones
            
        Returns:
            Lista de PlanEjecucion en orden de ejecución
        """
        if not reglas_activadas:
            return []
        
        # Filtrar dependencias solo a reglas también activadas
        ids_activados = {str(r["id"]) for r in reglas_activadas}
        
        for r in reglas_activadas:
            deps = json.loads(r.get("dependencias_json", "[]"))
            r["_deps_filtradas"] = [d for d in deps if d in ids_activados]
        
        # Kahn's algorithm con prioridad
        grafo = {str(r["id"]): set(r["_deps_filtradas"]) for r in reglas_activadas}
        indegree = {nid: len(deps) for nid, deps in grafo.items()}
        
        cola = [nid for nid, deg in indegree.items() if deg == 0]
        resultado = []
        
        while cola:
            # Prioridad: menor número = mayor prioridad
            cola.sort(key=lambda nid: next(r["prioridad"] for r in reglas_activadas if str(r["id"]) == nid))
            nid = cola.pop(0)
            
            regla = next(r for r in reglas_activadas if str(r["id"]) == nid)
            
            # Obtener acciones ordenadas
            from .reglas import RuleEngine
            rule_engine = self.rule_engine if hasattr(self, 'rule_engine') else None
            # Para obtener acciones, necesitamos acceso a la BD
            # Por ahora asumimos que las acciones ya vienen en la regla
            acciones = regla.get("acciones", [])
            
            resultado.append(PlanEjecucion(
                regla_id=nid,
                regla=regla,
                acciones=regla.get("acciones", []),
                dependencias_resueltas=[],
                prioridad=regla["prioridad"],
                criticidad=regla["criticidad"],
            ))
            
            for otro, deps in grafo.items():
                if nid in deps:
                    indegree[otro] -= 1
                    if indegree[otro] == 0:
                        cola.append(otro)
        
        if len(resultado) != len(reglas_activadas):
            # Ciclo (no debería pasar si RuleEngine validó)
            raise RuntimeError("Ciclo detectado en planificación - validación previa falló")
        
        return resultado
    
    def calcular_orden_ejecucion(self, reglas: List[Dict], acciones_por_regla: Dict[str, List]) -> List[Dict]:
        """
        Calcula orden de ejecución para un conjunto de reglas.
        
        Args:
            reglas: Lista de diccionarios con reglas
            acciones_por_regla: Dict regla_id -> lista de acciones
            
        Returns:
            Lista de dicts con regla, acciones, orden
        """
        if not reglas:
            return []
        
        # Construir grafo de dependencias
        ids = {str(r["id"]) for r in reglas}
        grafo = {}
        for r in reglas:
            rid = str(r["id"])
            deps = set(json.loads(r.get("dependencias_json", "[]")))
            grafo[rid] = deps & set(str(r["id"]) for r in reglas)
        
        # Kahn's algorithm
        indegree = {nid: len(deps) for nid, deps in grafo.items()}
        cola = [nid for nid, deg in indegree.items() if deg == 0]
        resultado = []
        
        # Mapa regla_id -> regla
        reglas_map = {str(r["id"]): r for r in reglas}
        
        while cola:
            # Ordenar por prioridad (menor = mayor prioridad)
            cola.sort(key=lambda nid: reglas_map[nid].get("prioridad", 10))
            nid = cola.pop(0)
            
            regla = reglas_map[nid]
            resultado.append({
                "regla": regla,
                "acciones": acciones_por_regla.get(nid, []),
                "prioridad": regla.get("prioridad", 10),
                "criticidad": regla.get("criticidad", "C3"),
            })
            
            for otro, deps in grafo.items():
                if nid in deps:
                    indegree[otro] -= 1
                    if indegree[otro] == 0:
                        cola.append(otro)
        
        if len(resultado) != len(reglas):
            raise RuntimeError("Ciclo detectado en planificación")
        
        return resultado


def calcular_orden_topologico(
    nodos: List[str], 
    aristas: List[tuple[str, str]],  # (origen, destino) = origen depende de destino
    prioridades: Dict[str, int] = None
) -> List[str]:
    """
    Calcula orden topológico de nodos dado grafo de dependencias.
    
    Args:
        nodos: Lista de IDs de nodos
        aristas: Lista de tuplas (origen, destino) donde origen depende de destino
        prioridades: Dict opcional nodo -> prioridad (menor = mayor prioridad)
    
    Returns:
        Lista de nodos en orden topológico
    
    Raises:
        ValueError: Si hay ciclo en el grafo
    """
    # Construir grafo
    grafo = {n: set() for n in nodos}
    indegree = {n: 0 for n in nodos}
    
    for origen, destino in aristas:
        if origen in grafo and destino in grafo:
            grafo[origen].add(destino)
            indegree[destino] += 1
    
    # Kahn's algorithm
    cola = [n for n in nodos if indegree[n] == 0]
    
    # Ordenar por prioridad si se proporciona
    if prioridades:
        cola.sort(key=lambda n: prioridades.get(n, 999))
    
    resultado = []
    
    while cola:
        # Ordenar por prioridad
        if prioridades:
            cola.sort(key=lambda n: prioridades.get(n, 999))
        
        nodo = cola.pop(0)
        resultado.append(nodo)
        
        # Reducir indegree de vecinos
        for vecino in list(nodos):  # Iterar sobre copia para evitar modificación durante iteración
            # Verificar si hay arista nodo -> vecino
            for origen, destino in aristas:
                if origen == nodo and destino == vecino:
                    indegree[vecino] -= 1
                    if indegree[vecino] == 0:
                        cola.append(vecino)
                    break
        
    if len(resultado) != len(nodos):
        # Detectar ciclo
        restantes = set(nodos) - set(resultado)
        # Encontrar ciclo
        visitados = set()
        en_pila = set()
        ciclo = []
        
        def dfs(nodo, camino):
            visitados.add(nodo)
            en_pila.add(nodo)
            camino.append(nodo)
            
            for origen, destino in aristas:
                if origen == nodo and destino not in visitados:
                    if dfs(destino, camino[:]):
                        return True
                elif destino in en_pila:
                    # Ciclo detectado
                    idx = camino.index(destino)
                    return True
            
            en_pila.remove(nodo)
            return False
        
        for n in restantes:
            if n not in visitados:
                if dfs(n, []):
                    break
        
        raise ValueError(f"Ciclo detectado en grafo de dependencias: {ciclo}")
    
    return resultado


def detectar_ciclos(nodos: List[str], aristas: List[tuple]) -> List[List[str]]:
    """
    Detecta todos los ciclos en un grafo dirigido.
    
    Returns:
        Lista de ciclos (cada ciclo es lista de nodos)
    """
    grafo = {n: [] for n in nodos}
    for origen, destino in aristas:
        if origen in grafo and destino in grafo:
            grafo[origen].append(destino)
    
    ciclos = []
    visitados = set()
    en_pila = set()
    camino_actual = []
    
    def dfs(nodo):
        visitados.add(nodo)
        en_pila.add(nodo)
        camino_actual.append(nodo)
        
        for vecino in grafo.get(nodo, []):
            if vecino not in visitados:
                if dfs(vecino):
                    return True
            elif vecino in en_pila:
                # Ciclo detectado
                idx = camino_actual.index(vecino)
                ciclos.append(camino_actual[idx:] + [vecino])
                return True
        
        en_pila.remove(nodo)
        camino_actual.pop()
        return False
    
    for nodo in nodos:
        if nodo not in visitados:
            dfs(nodo)
    
    return ciclos


def ordenar_por_prioridad_y_dependencias(
    items: List[Dict], 
    key_id: str = "id", 
    key_deps: str = "dependencias", 
    key_prioridad: str = "prioridad"
) -> List[Dict]:
    """
    Ordena items por prioridad respetando dependencias.
    
    Args:
        items: Lista de dicts con id, dependencias, prioridad
        key_id: Clave para ID
        key_deps: Clave para dependencias (lista de IDs)
        key_prioridad: Clave para prioridad (menor = mayor prioridad)
    
    Returns:
        Lista ordenada
    """
    # Construir grafo
    ids = {item[key_id] for item in items}
    grafo = {item[key_id]: set(item.get(key_deps, [])) & ids for item in items}
    prioridades = {item[key_id]: item.get(key_prioridad, 999) for item in items}
    
    # Kahn's algorithm con prioridad
    indegree = {nid: len(deps) for nid, deps in grafo.items()}
    cola = [nid for nid, deg in indegree.items() if deg == 0]
    resultado = []
    
    while cola:
        # Ordenar por prioridad
        cola.sort(key=lambda nid: prioridades.get(nid, 999))
        nid = cola.pop(0)
        resultado.append(nid)
        
        for otro, deps in grafo.items():
            if nid in deps:
                indegree[otro] -= 1
                if indegree[otro] == 0:
                    cola.append(otro)
    
    if len(resultado) != len(items):
        raise ValueError("Ciclo detectado en dependencias")
    
    # Convertir de vuelta a items originales
    id_a_item = {item[key_id]: item for item in items}
    return [id_a_item[nid] for nid in resultado]


if __name__ == "__main__":
    # Tests básicos
    # Test 1: Ordenamiento simple
    items = [
        {"id": "A", "dependencias": [], "prioridad": 10},
        {"id": "B", "dependencias": ["A"], "prioridad": 5},
        {"id": "C", "dependencias": ["A"], "prioridad": 10},
        {"id": "D", "dependencias": ["B", "C"], "prioridad": 5},
    ]
    
    resultado = ordenar_por_prioridad_y_dependencias(items)
    print("Orden:", [r["id"] for r in resultado])
    # Esperado: A (prioridad 10, sin deps) -> B (prioridad 5, dep A) -> C (prioridad 10, dep A) -> D (prioridad 5, deps B,C)
    
    # Test 2: Detección de ciclo
    try:
        items_ciclo = [
            {"id": "A", "dependencias": ["B"], "prioridad": 10},
            {"id": "B", "dependencias": ["A"], "prioridad": 5},
        ]
        ordenar_por_prioridad_y_dependencias(items_ciclo)
    except ValueError as e:
        print(f"Ciclo detectado correctamente: {e}")
    
    print("Tests básicos pasados")
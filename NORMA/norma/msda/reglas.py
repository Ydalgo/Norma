# norma/msda/reglas.py
"""
RuleEngine - Motor de reglas para el MSDA.
Evalúa condiciones JSONLogic, resuelve dependencias, detecta ciclos.
"""

from __future__ import annotations
import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Set
from uuid import UUID
import jsonlogic

from .modelos import ReglaAutomatizacion, AccionRegla, TipoAccion


@dataclass
class ReglaActivada:
    """Regla activada lista para ejecutar."""
    regla: Dict[str, Any]
    acciones: List[dict]
    evento: Dict[str, Any]


class RuleEngine:
    """Motor de reglas: evalúa condiciones JSONLogic, resuelve dependencias, detecta ciclos."""
    
    def __init__(self, db_automatizacion: Path):
        self.db_path = Path(db_automatizacion)
        self._init_schema()
    
    def _init_schema(self) -> None:
        """Verifica que las tablas existan (creadas por migración)."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("PRAGMA foreign_keys = ON")
            # Verificar tablas existen
            cursor = conn.execute("""
                SELECT name FROM sqlite_master 
                WHERE type='table' AND name IN ('regla_automatizacion', 'accion_regla')
            """)
            tablas = {row[0] for row in cursor.fetchall()}
            if "regla_automatizacion" not in tablas:
                raise RuntimeError("Tabla regla_automatizacion no existe. Ejecutar migración 09_automatizacion.sql primero.")
            if "accion_regla" not in tablas:
                raise RuntimeError("Tabla accion_regla no existe. Ejecutar migración 09_automatizacion.sql primero.")
    
    def cargar_reglas_activas(self) -> List[Dict[str, Any]]:
        """Carga todas las reglas activas con sus acciones, ordenadas por prioridad."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("""
                SELECT r.*, 
                       json_group_array(json_object(
                           'id', a.id, 'orden', a.orden, 'tipo', a.tipo_accion,
                           'parametros', a.parametros_json, 'condicion', a.condicion_json,
                           'reversible', a.reversible, 'compensacion', a.accion_compensatoria_json,
                           'requiere_aprobacion', a.requiere_aprobacion, 'timeout', a.timeout_segundos
                       )) as acciones_json
                FROM regla_automatizacion r
                LEFT JOIN accion_regla a ON a.regla_id = r.id
                WHERE r.estado = 'activa'
                GROUP BY r.id
                ORDER BY r.prioridad, r.id
            """).fetchall()
            
            reglas = []
            for row in rows:
                regla = dict(row)
                regla["acciones"] = json.loads(regla["acciones_json"]) if regla["acciones_json"] else []
                regla["dependencias"] = json.loads(regla.get("dependencias_json", "[]"))
                regla["condiciones"] = json.loads(regla.get("condiciones_json", "{}"))
                regla["acciones_json"] = regla.pop("acciones_json", None)  # Remove raw JSON
                reglas.append(regla)
            
            return reglas
    
    def cargar_regla_por_id(self, regla_id: UUID) -> Optional[Dict[str, Any]]:
        """Carga una regla específica con sus acciones."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute("""
                SELECT r.*, 
                       json_group_array(json_object(
                           'id', a.id, 'orden', a.orden, 'tipo', a.tipo_accion,
                           'parametros', a.parametros_json, 'condicion', a.condicion_json,
                           'reversible', a.reversible, 'compensacion', a.accion_compensatoria_json,
                           'requiere_aprobacion', a.requiere_aprobacion, 'timeout', a.timeout_segundos
                       )) as acciones_json
                FROM regla_automatizacion r
                LEFT JOIN accion_regla a ON a.regla_id = r.id
                WHERE r.id = ?
                GROUP BY r.id
            """, (str(regla_id),)).fetchone()
            
            if not row:
                return None
            
            regla = dict(row)
            regla["acciones"] = json.loads(regla["acciones_json"]) if regla["acciones_json"] else []
            regla["dependencias"] = json.loads(regla.get("dependencias_json", "[]"))
            regla["condiciones"] = json.loads(regla.get("condiciones_json", "{}"))
            return regla
    
    def evaluar_condiciones(self, regla: Dict[str, Any], evento: Dict[str, Any], contexto: Dict[str, Any]) -> bool:
        """
        Evalúa condiciones JSONLogic contra evento + contexto.
        
        Args:
            regla: Diccionario con la regla (incluye 'condiciones' como JSONLogic)
            evento: Diccionario con datos del evento
            contexto: Contexto adicional (proyecto, configuración, etc.)
        
        Returns:
            True si se cumplen las condiciones, False en caso contrario.
        """
        condiciones = regla.get("condiciones")
        if not condiciones:
            return True  # Sin condiciones = siempre se ejecuta
        
        try:
            ctx = {
                "evento": evento,
                "contexto": contexto,
            }
            return jsonlogic.jsonLogic(json.loads(regla.get("condiciones_json", "{}")), ctx)
        except Exception as e:
            # Log error y retornar False por seguridad
            print(f"Error evaluando condiciones regla {regla.get('identificador')}: {e}")
            return False
    
    def obtener_reglas_para_evento(self, evento: Dict[str, Any], contexto: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Obtiene todas las reglas que deben activarse para un evento dado.
        
        Args:
            evento: Evento que ocurrió
            contexto: Contexto adicional (proyecto, configuración, etc.)
        
        Returns:
            Lista de reglas activadas con sus acciones, ordenadas por prioridad.
        """
        reglas_activas = self.cargar_reglas_activas()
        reglas_activadas = []
        
        for regla in reglas_activas:
            # Verificar si el evento coincide con el evento_origen de la regla
            if not self._coincide_evento(regla, evento):
                continue
            
            # Evaluar condiciones
            if self.evaluar_condiciones(regla, evento, contexto):
                # Cargar acciones
                acciones = self.obtener_acciones(UUID(regla["id"]))
                reglas_activadas.append({
                    "regla": regla,
                    "acciones": acciones,
                    "evento": evento,
                })
        
        return reglas_activadas
    
    def _coincide_evento(self, regla: Dict[str, Any], evento: Dict[str, Any]) -> bool:
        """Verifica si el evento coincide con el evento_origen de la regla."""
        evento_origen = regla.get("evento_origen", "")
        if not evento_origen:
            return False
        
        # Formato evento_origen: "base.entidad.accion" (ej: "catalogo.obligacion.actualizada")
        partes_regla = evento_origen.split(".")
        if len(partes_regla) != 3:
            return False
        
        base_esperada, entidad_esperada, accion_esperada = partes_regla
        
        # Verificar coincidencia
        if evento.get("origen_base") != base_esperada:
            return False
        if evento.get("entidad_tipo") != entidad_esperada:
            return False
        if evento.get("accion") != accion_esperada:
            return False
        
        return True
    
    def obtener_acciones(self, regla_id: UUID) -> List[Dict[str, Any]]:
        """Obtiene las acciones de una regla ordenadas por orden de ejecución."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("""
                SELECT * FROM accion_regla WHERE regla_id = ? ORDER BY orden
            """, (str(regla_id),)).fetchall()
            
            acciones = []
            for row in rows:
                accion = dict(row)
                accion["parametros"] = json.loads(accion["parametros_json"] or "{}")
                accion["condicion"] = json.loads(accion["condicion_json"] or "{}")
                accion["accion_compensatoria"] = json.loads(accion["accion_compensatoria_json"] or "{}")
                acciones.append(accion)
            return acciones
    
    def validar_dag(self, reglas: List[Dict[str, Any]]) -> tuple[bool, List[str]]:
        """
        Valida que el grafo de dependencias no tiene ciclos.
        Usa algoritmo de Kahn (topological sort).
        
        Returns:
            (es_valido, lista_errores)
        """
        # Construir grafo de dependencias
        grafo = {}
        ids_reglas = set()
        
        for regla in reglas:
            regla_id = str(regla["id"])
            ids_reglas.add(regla_id)
            deps = set(json.loads(regla.get("dependencias_json", "[]")))
            # Filtrar solo dependencias que están en el conjunto de reglas a ejecutar
            grafo[regla_id] = {d for d in deps if d in ids_reglas}
        
        # Kahn's algorithm para topological sort
        indegree = {nid: 0 for nid in grafo}
        for nid, deps in grafo.items():
            for dep in deps:
                if dep in indegree:
                    indegree[dep] += 1
        
        # Cola de nodos sin dependencias
        cola = [nid for nid, deg in indegree.items() if deg == 0]
        ordenados = []
        
        while cola:
            # Ordenar por prioridad (menor = mayor prioridad)
            cola.sort(key=lambda nid: next(r["prioridad"] for r in reglas if str(r["id"]) == nid))
            nid = cola.pop(0)
            ordenados.append(nid)
            
            for otro, deps in grafo.items():
                if nid in deps:
                    indegree[otro] -= 1
                    if indegree[otro] == 0:
                        cola.append(otro)
        
        if len(ordenados) != len(grafo):
            # Hay ciclo
            restantes = set(grafo.keys()) - set(ordenados)
            return False, [f"Ciclo detectado involucrando: {', '.join(restantes)}"]
        
        return True, []


class Planificador:
    """Calcula orden de ejecución respetando dependencias y prioridades."""
    
    def __init__(self, rule_engine: RuleEngine):
        self.rule_engine = rule_engine
    
    def planificar(self, reglas_activadas: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Devuelve lista de reglas en orden de ejecución.
        
        Args:
            reglas_activadas: Lista de reglas ya filtradas y activadas
            
        Returns:
            Lista de reglas en orden de ejecución (respetando dependencias y prioridad)
        """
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
            resultado.append(regla)
            
            for otro, deps in grafo.items():
                if nid in deps:
                    indegree[otro] -= 1
                    if indegree[otro] == 0:
                        cola.append(otro)
        
        if len(resultado) != len(reglas_activadas):
            # Ciclo (no debería pasar si RuleEngine validó)
            raise RuntimeError("Ciclo detectado en planificación - validación previa falló")
        
        return resultado


def evaluar_jsonlogic(condicion: Dict[str, Any], contexto: Dict[str, Any]) -> bool:
    """Evalúa una condición JSONLogic de forma segura."""
    try:
        return jsonlogic.jsonLogic(condicion, contexto)
    except Exception:
        return False
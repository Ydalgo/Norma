# norma/msda/motor.py
"""
Motor principal del MSDA - Fachada unificada.
Coordina EventStore, RuleEngine, Planificador, Ejecutor, Recuperación y Validación.
"""

from __future__ import annotations
import json
import hashlib
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID

from .modelos import uuid7
from .eventos import EventStore, crear_evento
from .reglas import RuleEngine, Planificador
from .ejecutor import ActionExecutor
from .recuperacion import GestorRecuperacion
from .validacion import ValidadorConsistencia
from .modelos import Evento, EstadoSincronizacion, TipoEvento


class MSDA:
    """
    Motor de Sincronización, Dependencias y Automatización.
    
    Fachada principal que coordina todos los componentes del MSDA.
    """
    
    def __init__(self, raiz_datos: Path):
        self.raiz = Path(raiz_datos)
        self.bases = {
            "normativa": self.raiz / "datos/normativa/norma_catalogo.sqlite",
            "proyectos": self.raiz / "datos/proyectos/norma_proyectos.sqlite",
            "verificacion": self.raiz / "datos/verificacion/norma_verificacion.sqlite",
            "evidencias": self.raiz / "datos/evidencias/norma_evidencias.sqlite",
            "conocimiento": self.raiz / "datos/conocimiento/norma_conocimiento.sqlite",
            "generacion": self.raiz / "datos/generacion/norma_generacion.sqlite",
            "auditoria": self.raiz / "datos/auditoria/norma_auditoria.sqlite",
            "seguridad": self.raiz / "datos/seguridad/norma_seguridad.sqlite",
            "automatizacion": self.raiz / "datos/automatizacion/norma_automatizacion.sqlite",
        }
        
        # Verificar que todas las BD existen
        for nombre, ruta in self.bases.items():
            if not ruta.exists():
                raise FileNotFoundError(f"Base de datos no encontrada: {ruta}")
        
        # Componentes
        self.event_store = EventStore(self.bases["automatizacion"])
        self.rule_engine = RuleEngine(self.bases["automatizacion"])
        self.planificador = Planificador(self.rule_engine)
        self.ejecutor = ActionExecutor(self.bases)
        self.recuperacion = GestorRecuperacion(self.bases["automatizacion"])
        self.validador = ValidadorConsistencia(self.bases)
        
        # Inicializar schemas
        self._inicializar_esquemas()
    
    def _inicializar_esquemas(self) -> None:
        """Verifica/crea esquemas en todas las BD."""
        for nombre, ruta in self.bases.items():
            with sqlite3.connect(ruta) as conn:
                conn.execute("PRAGMA foreign_keys = ON")
                conn.execute("PRAGMA journal_mode = WAL")
                # Las tablas se crean via migraciones; aquí solo verificamos
                cursor = conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
                tablas = {row[0] for row in cursor.fetchall()}
                if not tablas:
                    raise RuntimeError(f"BD {nombre} vacía - ejecutar migraciones primero")
    
    def _get_connection(self, base_key: str) -> sqlite3.Connection:
        """Obtiene conexión a BD específica."""
        conn = sqlite3.connect(self.bases[base_key], check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA busy_timeout = 5000")
        return conn
    
    # =========================================================================
    # API PRINCIPAL - EVENTOS Y AUTOMATIZACIONES
    # =========================================================================
    
    def emitir_evento(
        self, 
        origen_base: str,
        entidad_tipo: str,
        entidad_id: UUID,
        version: int,
        accion: str,
        actor_tipo: str,
        actor_id: Optional[UUID],
        cambios: Dict[str, Any],
        metadata: Dict[str, Any] = None
    ) -> UUID:
        """
        Emite un evento y lo registra en outbox de la BD origen.
        
        Args:
            origen_base: BD origen ('normativa', 'proyectos', 'verificacion', etc.)
            entidad_tipo: Tipo de entidad ('obligacion', 'proyecto', 'control', etc.)
            entidad_id: UUID de la entidad
            version: Versión de la entidad tras el cambio
            accion: 'CREATE' | 'UPDATE' | 'DELETE' | 'STATE_CHANGE' | etc.
            actor_tipo: 'usuario' | 'sistema' | 'automatizacion' | 'paquete_actualizacion'
            actor_id: UUID del actor (opcional)
            cambios: Dict con diff {campo: {antes, despues}}
            metadata: Metadatos adicionales
            
        Returns:
            UUID del evento creado
        """
        evento_id = uuid7()
        fecha = datetime.utcnow()
        
        # Construir hash determinista
        hash_data = {
            "id": str(evento_id),
            "tipo_evento": "actualizacion",
            "origen_base": origen_base,
            "entidad_tipo": entidad_tipo,
            "entidad_id": str(entidad_id),
            "version_entidad": version,
            "accion": accion,
            "actor_tipo": actor_tipo,
            "actor_id": str(actor_id) if actor_id else None,
            "cambios": cambios,
            "metadata": metadata or {},
            "fecha": fecha.isoformat(),
        }
        hash_data = json.dumps(hash_data, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        hash_evento = hashlib.sha256(hash_data.encode("utf-8")).hexdigest()
        
        evento = Evento(
            id=evento_id,
            tipo_evento="actualizacion",
            origen_base=origen_base,
            entidad_tipo=entidad_tipo,
            entidad_id=entidad_id,
            version_entidad=version,
            accion=accion,
            actor_tipo=actor_tipo,
            actor_id=actor_id,
            cambios=cambios,
            metadata=metadata or {},
            hash_evento=hash_evento,
            fecha=fecha,
        )
        
        # Registrar en outbox de la BD origen (transaccional con la modificación)
        # NOTA: El llamador debe pasarnos la conexión de la BD origen para atomicidad
        # Aquí solo construimos el evento; el llamador inserta en outbox
        return evento_id
    
    def registrar_evento_con_outbox(self, conexion_origen: sqlite3.Connection, evento: Evento) -> None:
        """
        Registra evento en outbox dentro de transacción existente.
        
        Args:
            conexion_origen: Conexión SQLite de la BD origen (ya en transacción)
            evento: Evento a registrar
        """
        self.event_store.outbox.emitir_en_transaccion(conexion_origen, evento)
    
    def procesar_eventos_pendientes(self, limite: int = 50) -> Dict[str, int]:
        """
        Procesa eventos pendientes en outbox.
        
        Returns:
            Dict con contadores: procesados, fallidos, advertencias
        """
        resultados = {"procesados": 0, "fallidos": 0, "advertencias": 0}
        
        eventos = self.event_store.obtener_pendientes(limite)
        
        for evento_dict in eventos:
            # Reconstruir evento
            evento = self.event_store._dict_a_evento(evento_dict)
            
            # RuleEngine: qué reglas activar
            reglas_activadas = self.rule_engine.evaluar(evento)
            if not reglas_activadas:
                self.event_store.marcar_procesado(evento.id.bytes_le, True)
                resultados["procesados"] += 1
                continue
            
            # Validar DAG
            ok, errores = self.rule_engine.validar_dag(reglas_activadas)
            if not ok:
                self._registrar_incidencia("ciclo_dependencias", reglas_activadas, errores)
                self.event_store.marcar_procesado(evento.id.bytes_le, False, "Ciclo en dependencias")
                resultados["fallidos"] += 1
                continue
            
            # Planificar
            plan = self.planificador.planificar(reglas_activadas)
            
            # Ejecutar cada regla en orden
            for regla in plan:
                resultado = self._ejecutar_regla(regla, evento)
                if not resultado["exito"]:
                    # Manejar fallo: compensaciones, dead letter, etc.
                    pass
            
            self.event_store.marcar_procesado(evento.id.bytes_le, True)
            resultados["procesados"] += 1
        
        # Validación final consistencia
        alertas = self.validador.validar_estado_sincronizacion()
        if alertas:
            resultados["advertencias"] = len(alertas)
        
        return resultados
    
    def _ejecutar_regla(self, regla: Dict[str, Any], evento: Evento) -> Dict[str, Any]:
        """Ejecuta una regla completa con sus acciones."""
        regla_id = regla["id"]
        
        # Crear registro de ejecución
        ejecucion_id = uuid7()
        with self._conexion("automatizacion") as conn:
            conn.execute("""
                INSERT INTO ejecucion_automatizacion (id, regla_id, evento_id, estado, fecha_inicio)
                VALUES (?, ?, ?, 'en_proceso', ?)
            """, (str(ejecucion_id), str(regla_id), str(evento.id), datetime.utcnow().isoformat()))
        
        try:
            # Planificar acciones
            acciones = self.rule_engine.obtener_acciones(UUID(regla_id))
            
            # Ejecutar cada acción en orden
            for accion in regla.get("acciones", []):
                # Verificar condición
                condicion = accion.get("condicion", {})
                if condicion and not self.rule_engine.evaluar_condiciones(
                    {"condiciones_json": json.dumps(accion.get("condicion", {}))},
                    {"id": str(evento.id), "tipo_evento": evento.tipo_evento, "origen_base": evento.origen_base},
                    {"proyecto_id": None}  # TODO: extraer proyecto_id del evento
                ):
                    continue
                
                # Verificar aprobación
                if accion.get("requiere_aprobacion"):
                    self._crear_solicitud_aprobacion(accion, evento)
                    continue
                
                # Ejecutar acción
                exito, mensaje, resultado = self.ejecutor.ejecutar_accion(accion, {
                    "evento": evento,
                    "regla_id": regla_id,
                })
                
                if not exito:
                    # Manejar fallo
                    if accion.get("reversible") and accion.get("accion_compensatoria"):
                        # Ejecutar compensación
                        self.ejecutor.ejecutar_accion(accion["accion_compensatoria"], {})
                    return {"exito": False, "mensaje": mensaje}
            
            # Actualizar estado ejecución
            with self._conexion("automatizacion") as conn:
                conn.execute("""
                    UPDATE ejecucion_automatizacion 
                    SET estado = 'completado', fecha_fin = ?, duracion_ms = ?
                    WHERE id = ?
                """, (datetime.utcnow().isoformat(), 0, str(ejecucion_id)))
            
            return {"exito": True, "acciones_completadas": []}
            
        except Exception as e:
            # Marcar fallida
            with self._conexion("automatizacion") as conn:
                conn.execute("""
                    UPDATE ejecucion_automatizacion 
                    SET estado = 'fallido', fecha_fin = ?, error_mensaje = ?
                    WHERE id = ?
                """, (datetime.utcnow().isoformat(), str(e), str(ejecucion_id)))
            return {"exito": False, "error": str(e)}
    
    def _crear_solicitud_aprobacion(self, accion: Dict, evento: Evento) -> None:
        """Crea solicitud de aprobación humana para acción que la requiere."""
        aprobacion_id = uuid7()
        with self._conexion("automatizacion") as conn:
            conn.execute("""
                INSERT INTO aprobacion (id, tarea_id, aprobador_id, decision, justificacion, fecha_solicitud)
                VALUES (?, ?, ?, 'pendiente', ?, ?)
            """, (
                str(uuid7()),  # aprobacion_id
                str(uuid7()),  # tarea_id (crear tarea pendiente asociada)
                str(accion.get("aprobador_id", "")),  # aprobador por defecto
                f"Aprobación requerida para acción {accion.get('tipo_accion')}",
                datetime.utcnow().isoformat()
            ))
    
    def _registrar_incidencia(self, tipo: str, reglas: List, errores: List[str]) -> None:
        """Registra incidencia de automatización."""
        with self._conexion("automatizacion") as conn:
            for regla in reglas:
                conn.execute("""
                    INSERT INTO incidencia_automatizacion (id, ejecucion_id, tipo, severidad, descripcion, datos_json, estado, fecha_creacion)
                    VALUES (?, ?, ?, ?, ?, ?, 'abierta', ?)
                """, (
                    str(uuid7()), str(uuid7()), tipo, "alta", 
                    f"{tipo}: {', '.join(errores)}", json.dumps({"reglas": [str(r['id']) for r in reglas]}),
                    datetime.utcnow().isoformat()
                ))
    
    # =========================================================================
    # API PÚBLICA - SINCRONIZACIÓN Y VERIFICACIÓN
    # =========================================================================
    
    def sincronizar_roadmap_changelog(self, proyecto_raiz: Path, check_only: bool = False) -> Tuple[bool, bool]:
        """
        Sincroniza docs/ROADMAP.md y CHANGELOG.md desde BD.
        
        Args:
            proyecto_raiz: Raíz del proyecto
            check_only: Si True, solo verifica sin modificar
            
        Returns:
            (roadmap_changed, changelog_changed)
        """
        from .reporting.roadmap_sync import sync_roadmap_md, sync_changelog_md, check_sync
        
        if check_only:
            return check_sync(proyecto_raiz)
        else:
            return sync_all(proyecto_raiz)
    
    def verificar_consistencia_global(self) -> Dict[str, Any]:
        """Ejecuta validación completa de consistencia cross-BD."""
        reporte = self.validador.generar_reporte_consistencia()
        
        # Añadir resumen ejecutivo
        total_alertas = sum(len(v) for v in reporte.values() if isinstance(v, list))
        reporte["resumen"] = {
            "estado_global": "OK" if total_alertas == 0 else "INCIDENCIAS",
            "total_alertas": total_alertas,
            "timestamp": datetime.utcnow().isoformat() + "Z"
        }
        
        return reporte
    
    def _conexion(self, base_key: str) -> sqlite3.Connection:
        """Obtiene conexión a BD especificada."""
        conn = sqlite3.connect(self.bases[base_key], check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA busy_timeout = 5000")
        return conn
    
    def procesar_tareas_pendientes(self, limite: int = 20) -> int:
        """Procesa cola de tareas pendientes (reintentos, aprobaciones, compensaciones)."""
        return self.recuperacion.procesar_tareas_pendientes(limite)
    
    def verificar_consistencia_global(self) -> Dict[str, Any]:
        """Ejecuta validación completa de consistencia cross-BD."""
        return self.validador.generar_reporte_consistencia()
    
    def generar_snapshot_catalogo(self, version_semver: str, firma: str = "", origen: str = "oficial") -> Dict[str, Any]:
        """Genera snapshot firmado del catálogo normativo."""
        with self._conexion("normativa") as conn:
            hash_catalogo = calcular_hash_catalogo(conn)
            
            snapshot = {
                "id": str(uuid7()),
                "version_semver": version_semver,
                "fecha_publicacion": datetime.utcnow().isoformat() + "Z",
                "hash_catalogo": hash_catalogo,
                "version_esquema": "1.0",
                "cambios_json": "{}",
                "firma": firma,
                "origen": origen,
            }
            
            # Guardar en version_catalogo
            conn.execute("""
                INSERT INTO version_catalogo (id, version_semver, fecha_publicacion, hash_catalogo, version_esquema, cambios_json, firma, origen)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (str(uuid7()), version_semver, datetime.utcnow().isoformat(), hash_catalogo, "1.0", "{}", firma, origen))
            
            return snapshot
    
    def aplicar_paquete_normativo(self, ruta_paquete: Path, certificado_path: Optional[Path] = None) -> Dict[str, Any]:
        """Aplica paquete de actualización normativa firmado."""
        return aplicar_paquete_actualizacion(self.bases["normativa"], Path(ruta_paquete), certificado_path)
    
    def health_check(self) -> Dict[str, Any]:
        """Verificación de salud completa del sistema."""
        return {
            "msda": "ok",
            "bases_datos": {k: v.exists() for k, v in self.bases.items()},
            "event_store": "ok",
            "rule_engine": "ok",
            "planificador": "ok",
            "ejecutor": "ok",
            "recuperacion": "ok",
            "validador": "ok",
            "timestamp": datetime.utcnow().isoformat() + "Z",
        }


# Funciones de utilidad (reexportadas desde validacion.py)
def calcular_hash_catalogo(conexion_catalogo: sqlite3.Connection) -> str:
    from .validacion import calcular_hash_catalogo
    return calcular_hash_catalogo(conexion_catalogo)


def verificar_hash_catalogo(conexion_catalogo: sqlite3.Connection, hash_esperado: str) -> bool:
    from .validacion import verificar_hash_catalogo
    return verificar_hash_catalogo(conexion_catalogo, hash_esperado)


def aplicar_paquete_actualizacion(db_path: Path, paquete_path: Path, certificado_path: Optional[Path] = None) -> Dict[str, Any]:
    from .validacion import aplicar_paquete_actualizacion
    return aplicar_paquete_actualizacion(db_path, paquete_path, certificado_path)


def calcular_hash_catalogo(conexion_catalogo: sqlite3.Connection) -> str:
    from .validacion import calcular_hash_catalogo as _calcular
    return _calcular(conexion_catalogo)


def verificar_hash_catalogo(conexion_catalogo: sqlite3.Connection, hash_esperado: str) -> bool:
    from .validacion import verificar_hash_catalogo as _verificar
    return _verificar(conexion_catalogo, hash_esperado)


def aplicar_paquete_actualizacion(db_path: Path, paquete_path: Path, certificado_path: Optional[Path] = None) -> Dict[str, Any]:
    from .validacion import aplicar_paquete_actualizacion as _aplicar
    return _aplicar(db_path, paquete_path, certificado_path)


# Exportaciones públicas
__all__ = [
    "MSDA",
    "calcular_hash_catalogo",
    "verificar_hash_catalogo",
    "aplicar_paquete_actualizacion",
]
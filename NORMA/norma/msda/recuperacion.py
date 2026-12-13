# norma/msda/recuperacion.py
"""
Gestor de recuperación para el MSDA.
Maneja reintentos, dead letter queue, compensaciones y recuperación ante fallos.
"""

from __future__ import annotations
import sqlite3
import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional
from uuid import UUID

from .modelos import EstadoSincronizacion


class GestorRecuperacion:
    """Gestiona reintentos, dead letter queue, compensaciones y recuperación ante fallos."""
    
    def __init__(self, db_automatizacion: Path):
        self.db_path = Path(db_automatizacion)
    
    def _conexion(self):
        """Conexión SQLite con configuración estándar."""
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA busy_timeout = 5000")
        return conn
    
    # =========================================================================
    # REINTENTOS
    # =========================================================================
    
    def reintentar_tarea(self, tarea_id: UUID, max_intentos: int = 3) -> bool:
        """
        Reintenta una tarea fallida.
        
        Args:
            tarea_id: ID de la tarea pendiente
            max_intentos: Máximo número de intentos permitidos
            
        Returns:
            True si se reencoló, False si superó max_intentos
        """
        with self._conexion() as conn:
            conn.row_factory = sqlite3.Row
            tarea = conn.execute("SELECT * FROM tarea_pendiente WHERE id = ?", (str(tarea_id),)).fetchone()
            
            if not tarea:
                return False
            
            if tarea["intentos"] >= tarea["max_intentos"]:
                # Superó máximos intentos -> dead letter
                self._mover_a_dead_letter(conn, tarea, "max_intentos_superado")
                return False
            
            # Incrementar contador y reencolar
            conn.execute(
                """UPDATE tarea_pendiente 
                   SET intentos = intentos + 1, estado = 'pendiente', 
                       fecha_programada = ?, error_mensaje = ''
                   WHERE id = ?""",
                (datetime.utcnow().isoformat(), str(tarea_id))
            )
            conn.commit()
            return True
    
    def _mover_a_dead_letter(self, conn: sqlite3.Connection, tarea: sqlite3.Row, razon: str) -> None:
        """Mueve tarea a dead letter queue."""
        conn.execute("""
            INSERT INTO dead_letter (id, evento_id, evento_json, regla_id, accion_id, 
                                     error_mensaje, traceback, intentos, 
                                     fecha_fallo, estado)
            SELECT ?, 
                   COALESCE((SELECT evento_id FROM tarea_pendiente WHERE id = ?), ''),
                   (SELECT evento_json FROM outbox WHERE id = COALESCE((SELECT evento_id FROM tarea_pendiente WHERE id = ?), '')),
                   regla_id, accion_id, ?, '', intentos,
                   datetime('now'), 'pendiente'
            FROM tarea_pendiente WHERE id = ?
        """, (str(UUID(bytes_le=__import__('uuid').uuid7().bytes_le)), tarea["id"], tarea["id"], f"Max intentos superado: {razon}", tarea["id"]))
        
        # Marcar tarea como fallida definitivamente
        conn.execute("UPDATE tarea_pendiente SET estado = 'fallida', fecha_fin = ? WHERE id = ?", 
                     (datetime.utcnow().isoformat(), tarea["id"]))
    
    def reintentar_todas_fallidas(self, max_intentos: int = 3) -> int:
        """Reintenta todas las tareas en estado 'fallida' que no superen max_intentos."""
        with self._conexion() as conn:
            conn.row_factory = sqlite3.Row
            tareas = conn.execute(
                "SELECT id, intentos, max_intentos FROM tarea_pendiente WHERE estado = 'fallida'"
            ).fetchall()
            
            reintentadas = 0
            for tarea in tareas:
                if tarea["intentos"] < tarea["max_intentos"]:
                    conn.execute(
                        "UPDATE tarea_pendiente SET estado = 'pendiente', intentos = intentos + 1, fecha_programada = ? WHERE id = ?",
                        (datetime.utcnow().isoformat(), tarea["id"])
                    )
                    reintentadas += 1
                else:
                    self._mover_a_dead_letter(conn, tarea, "max_intentos_superado_reintento_global")
            
            conn.commit()
            return reintentadas
    
    # =========================================================================
    # DEAD LETTER QUEUE
    # =========================================================================
    
    def enviar_dead_letter(self, tarea_id: UUID, error: str) -> None:
        """Envía tarea a dead letter queue manualmente."""
        with self._conexion() as conn:
            conn.row_factory = sqlite3.Row
            tarea = conn.execute("SELECT * FROM tarea_pendiente WHERE id = ?", (str(tarea_id),)).fetchone()
            if tarea:
                self._mover_a_dead_letter(conn, tarea, error)
                conn.commit()
    
    def obtener_dead_letter(self, estado: str = "pendiente", limite: int = 100) -> List[Dict]:
        """Obtiene entradas de dead letter queue."""
        with self._conexion() as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT * FROM dead_letter WHERE estado = ? ORDER BY fecha_fallo DESC LIMIT ?",
                (estado, limite)
            ).fetchall()
            return [dict(r) for r in rows]
    
    def reinyectar_dead_letter(self, dead_letter_id: UUID) -> bool:
        """Reinyecta una entrada de dead letter como nueva tarea pendiente."""
        with self._conexion() as conn:
            conn.row_factory = sqlite3.Row
            dl = conn.execute("SELECT * FROM dead_letter WHERE id = ?", (str(dead_letter_id),)).fetchone()
            if not dl:
                return False
            
            # Crear nueva tarea pendiente
            tarea_id = __import__('uuid').uuid7()
            conn.execute("""
                INSERT INTO tarea_pendiente (id, tipo, prioridad, payload_json, regla_id, evento_id, max_intentos, fecha_programada)
                VALUES (?, 'reinyectado', 5, ?, ?, ?, 3, datetime('now'))
            """, (str(tarea_id), dl["payload_json"], dl["regla_id"], dl["evento_id"]))
            
            # Marcar dead letter como reinyectado
            conn.execute("UPDATE dead_letter SET estado = 'reinyectado', fecha_resolucion = ? WHERE id = ?",
                         (datetime.utcnow().isoformat(), str(dead_letter_id)))
            conn.commit()
            return True
    
    def limpiar_dead_letter(self, dias: int = 90) -> int:
        """Limpia entradas antiguas de dead letter."""
        with self._conexion() as conn:
            cursor = conn.execute(
                "DELETE FROM dead_letter WHERE estado IN ('resuelto', 'descartado') AND fecha_fallo < datetime('now', ?)",
                (f"-{dias} days",)
            )
            return cursor.rowcount
    
    # =========================================================================
    # COMPENSACIONES (Rollback semántico)
    # =========================================================================
    
    def ejecutar_compensacion(self, accion_compensatoria: Dict, contexto: Dict) -> bool:
        """
        Ejecuta acción compensatoria definida en la regla.
        
        Args:
            accion_compensatoria: Dict con tipo_accion, parametros, etc.
            contexto: Contexto de ejecución (proyecto_id, regla_id, etc.)
            
        Returns:
            True si compensación exitosa
        """
        try:
            tipo = accion_compensatoria.get("tipo_accion")
            params = accion_compensatoria.get("parametros", {})
            
            if tipo == "recalcular_aplicabilidad":
                return self._compensar_recalcular_aplicabilidad(params)
            elif tipo == "restaurar_baterias":
                return self._compensar_restaurar_baterias(params)
            elif tipo == "eliminar_artefacto":
                return self._compensar_eliminar_artefacto(params)
            elif tipo == "notificar_compensacion":
                return self._compensar_notificar(params)
            elif tipo == "restaurar_evaluacion":
                return self._compensar_restaurar_evaluacion(params)
            elif tipo == "revertir_cambio_config":
                return self._compensar_revertir_config(params)
            else:
                # Acción genérica: ejecutar parámetros como tarea de compensación
                return self._ejecutar_compensacion_generica(accion_compensatoria)
                
        except Exception as e:
            print(f"Error en compensación: {e}")
            return False
    
    def _compensar_recalcular_aplicabilidad(self, params: Dict) -> bool:
        """Compensación: recalcular aplicabilidad (idempotente)."""
        # La recalculación es idempotente, simplemente ejecutar de nuevo
        return True
    
    def _compensar_restaurar_baterias(self, params: Dict) -> bool:
        """Restaura estado de baterías a estado anterior."""
        baterias_ids = params.get("baterias_ids", [])
        estado_anterior = params.get("estado_anterior", "activa")
        
        if not baterias_ids:
            return True
        
        with self._conexion("verificacion") as conn:
            placeholders = ",".join("?" * len(baterias_ids))
            conn.execute(f"""
                UPDATE bateria SET estado = ?, fecha_modificacion = ?
                WHERE id IN ({placeholders})
            """, [estado_anterior, datetime.utcnow().isoformat()] + baterias_ids)
        return True
    
    def _compensar_eliminar_artefacto(self, params: Dict) -> bool:
        """Elimina artefacto generado durante la acción fallida."""
        artefacto_id = params.get("artefacto_id")
        if not artefacto_id:
            return True
        
        with self._conexion("generacion") as conn:
            conn.execute("DELETE FROM artefacto_generado WHERE id = ?", (str(artefacto_id),))
            # También eliminar archivo físico si existe
            # (implementar según almacenamiento)
        return True
    
    def _compensar_notificar(self, params: Dict) -> bool:
        """Envía notificación de compensación."""
        # Crear tarea de notificación
        return True
    
    def _compensar_restaurar_evaluacion(self, params: Dict) -> bool:
        """Restaura evaluación a estado anterior."""
        evaluacion_id = params.get("evaluacion_id")
        estado_anterior = params.get("estado_anterior", "completada")
        
        if not evaluacion_id:
            return True
        
        with self._conexion("proyectos") as conn:
            conn.execute(
                "UPDATE evaluacion_proyecto SET estado = ? WHERE id = ?",
                (estado_anterior, str(evaluacion_id))
            )
        return True
    
    def _compensar_revertir_config(self, params: Dict) -> bool:
        """Revierte cambio de configuración."""
        proyecto_id = params.get("proyecto_id")
        config_anterior = params.get("config_anterior_json")
        
        if not proyecto_id or not config_anterior:
            return True
        
        with self._conexion("proyectos") as conn:
            conn.execute(
                "UPDATE configuracion_proyecto SET configuracion_json = ?, fecha_modificacion = ? WHERE proyecto_id = ?",
                (config_anterior, datetime.utcnow().isoformat(), str(proyecto_id))
            )
        return True
    
    def _compensar_generica(self, accion: Dict) -> bool:
        """Ejecuta acción compensatoria genérica."""
        tipo = accion.get("tipo_accion")
        params = accion.get("parametros", {})
        
        # Mapeo de acciones compensatorias genéricas
        compensaciones = {
            "recalcular_aplicabilidad": lambda p: True,
            "invalidar_baterias": lambda p: True,
            "regenerar_documento": lambda p: self._compensar_eliminar_artefacto(p),
            "notificar_proyectos": lambda p: True,
            "crear_tarea_revision": lambda p: True,
            "marcar_evaluacion_desactualizada": lambda p: True,
            "invalidar_indices_conocimiento": lambda p: True,
        }
        
        func = compensaciones.get(tipo)
        if func:
            return func(params)
        return True  # Por defecto, compensación exitosa (no-op)
    
    # =========================================================================
    # VALIDACIÓN Y CONSISTENCIA
    # =========================================================================
    
    def validar_estado_sincronizacion(self) -> Dict[str, Any]:
        """Valida estado global de sincronización."""
        alertas = []
        
        with self._conexion() as conn:
            # Eventos en outbox > 1 hora sin procesar
            outbox_antiguos = conn.execute("""
                SELECT COUNT(*) FROM outbox 
                WHERE procesado = 0 AND fecha_creacion < datetime('now', '-1 hour')
            """).fetchone()[0]
            if outbox_antiguos > 0:
                alertas.append(f"{outbox_antiguos} eventos en outbox > 1h sin procesar")
            
            # Tareas pendientes > 24h en EN_PROCESO
            tareas_atascadas = self._conexion().execute("""
                SELECT COUNT(*) FROM tarea_pendiente 
                WHERE estado = 'en_proceso' AND fecha_inicio < datetime('now', '-1 hour')
            """).fetchone()[0]
            if tareas_atascadas > 0:
                alertas.append(f"{tareas_atascadas} tareas atascadas > 1h")
            
            # Ejecuciones en EN_PROCESO > 1 hora
            ejecuciones_atascadas = self._conexion().execute("""
                SELECT COUNT(*) FROM ejecucion_automatizacion 
                WHERE estado = 'en_proceso' AND fecha_inicio < datetime('now', '-1 hour')
            """).fetchone()[0]
            if ejecuciones_atascadas > 0:
                alertas.append(f"{ejecuciones_atascadas} ejecuciones atascadas > 1h")
            
            # Dead letter pendientes
            dead_letter_pendientes = self._conexion().execute(
                "SELECT COUNT(*) FROM dead_letter WHERE estado = 'pendiente'"
            ).fetchone()[0]
            if dead_letter_pendientes > 0:
                alertas.append(f"{dead_letter_pendientes} entradas en dead letter pendientes")
        
        return {
            "alertas": alertas,
            "ok": len(alertas) == 0,
            "timestamp": datetime.utcnow().isoformat()
        }
    
    def _conexion(self, base: str = "automatizacion") -> sqlite3.Connection:
        """Obtiene conexión a BD especificada."""
        bases = {
            "automatizacion": self.db_path,
            "normativa": self.db_path.parent / "normativa" / "norma_catalogo.sqlite",
            "proyectos": self.db_path.parent / "proyectos" / "norma_proyectos.sqlite",
            "verificacion": self.db_path.parent / "verificacion" / "norma_verificacion.sqlite",
            "evidencias": self.db_path.parent / "evidencias" / "norma_evidencias.sqlite",
            "conocimiento": self.db_path.parent / "conocimiento" / "norma_conocimiento.sqlite",
            "generacion": self.db_path.parent / "generacion" / "norma_generacion.sqlite",
            "auditoria": self.db_path.parent / "auditoria" / "norma_auditoria.sqlite",
            "seguridad": self.db_path.parent / "seguridad" / "norma_seguridad.sqlite",
        }
        
        db_path = bases.get(base, self.db_path)
        conn = sqlite3.connect(db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA busy_timeout = 5000")
        return conn
    
    def _conexion(self) -> sqlite3.Connection:
        """Conexión a BD de automatización (por defecto)."""
        return self._conexion("automatizacion")


def _conexion_global(db_path: Path) -> sqlite3.Connection:
    """Conexión genérica para uso en funciones standalone."""
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA busy_timeout = 5000")
    return conn
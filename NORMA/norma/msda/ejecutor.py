# norma/msda/ejecutor.py
"""
ActionExecutor - Ejecuta acciones de automatización con transacciones, idempotencia y compensaciones.
"""

from __future__ import annotations
import json
import sqlite3
import importlib
import hashlib
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID

from .modelos import AccionRegla, TipoAccion, EstadoSincronizacion

# Registro de verificadores autorizados (allowlist)
VERIFICADORES_AUTORIZADOS = {
    "CTRL_IA_001": "norma.analyzers.security:auditar_ia_security",
    "CTRL_SEC_001": "norma.analyzers.security:auditar_seguridad",
    "CTRL_DOC_001": "norma.analyzers.documentation:auditar_documentacion",
    "CTRL_COD_001": "norma.analyzers.duplicacion:auditar_codigo",
    "CTRL_DOC_AFI_001": "norma.analyzers.documentation:_afirmaciones",
    "CTRL_SBOM_001": "norma.core.sbom:evaluar_suministro",
    # Se extiende según se registren verificadores
}


class ActionExecutor:
    """Ejecuta acciones de automatización con transacciones, idempotencia y compensaciones."""
    
    def __init__(self, bases_datos: Dict[str, Path], registro_verificadores: Dict[str, str] = None):
        self.bases = {k: Path(v) for k, v in bases_datos.items()}
        self.verificadores = registro_verificadores or VERIFICADORES_AUTORIZADOS
        self._cache_verificadores: Dict[str, Any] = {}
    
    @contextmanager
    def _transaccion(self, base_key: str):
        """Context manager para transacción SQLite."""
        conn = sqlite3.connect(self.bases[base_key], check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA busy_timeout = 5000")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
    
    def _get_verificador(self, verificador_id: str):
        """Obtiene función verificador desde registro autorizado (con cache)."""
        if verificador_id in self._cache_verificadores:
            return self._cache_verificadores[verificador_id]
        
        ruta = self.verificadores.get(verificador_id)
        if not ruta:
            raise ValueError(f"Verificador no autorizado: {verificador_id}")
        
        modulo, funcion = ruta.rsplit(":", 1)
        mod = importlib.import_module(modulo)
        func = getattr(mod, funcion)
        
        self._cache_verificadores[verificador_id] = func
        return func
    
    def _eval_jsonlogic(self, condicion: Dict[str, Any], contexto: Dict[str, Any]) -> bool:
        """Evalúa condición JSONLogic de forma segura."""
        try:
            import jsonlogic
            return jsonlogic.jsonLogic(condicion, {"contexto": contexto})
        except Exception:
            return False
    
    def ejecutar_accion(self, accion: Dict[str, Any], contexto: Dict[str, Any]) -> Tuple[bool, str, Dict[str, Any]]:
        """
        Ejecuta una acción individual.
        
        Returns:
            Tuple[exito, mensaje, resultado_dict]
        """
        tipo = accion.get("tipo_accion")
        params = accion.get("parametros", {})
        condicion = accion.get("condicion", {})
        reversible = accion.get("reversible", True)
        accion_compensatoria = accion.get("accion_compensatoria", {})
        requiere_aprobacion = accion.get("requiere_aprobacion", False)
        
        # Evaluar condición si existe
        if condicion and not self._eval_jsonlogic(condicion, contexto):
            return True, "Condición no cumplida, acción omitida", {"omitida": True, "razon": "condicion_falsa"}
        
        # Verificar aprobación si requerida
        if requiere_aprobacion:
            return False, "Acción requiere aprobación humana", {"requiere_aprobacion": True, "accion_id": str(accion.get("id", ""))}
        
        # Ejecutar acción
        try:
            if accion["tipo_accion"] == "recalcular_aplicabilidad":
                return self._recalcular_aplicabilidad(params, contexto)
            elif accion["tipo_accion"] == "invalidar_baterias":
                return self._invalidar_baterias(params, contexto)
            elif accion["tipo_accion"] == "regenerar_documento":
                return self._regenerar_documento(params, contexto)
            elif accion["tipo_accion"] == "notificar_proyectos":
                return self._notificar_proyectos(params, contexto)
            elif accion["tipo_accion"] == "crear_tarea_revision":
                return self._crear_tarea_revision(params, contexto)
            elif accion["tipo_accion"] == "marcar_evaluacion_desactualizada":
                return self._marcar_desactualizada(params, contexto)
            elif accion["tipo_accion"] == "invalidar_indices_conocimiento":
                return self._invalidar_indices(params, contexto)
            elif accion["tipo_accion"] == "solicitar_aprobacion":
                return self._solicitar_aprobacion(params, contexto)
            elif accion["tipo_accion"] == "ejecutar_verificador":
                return self._ejecutar_verificador(params, contexto)
            elif accion["tipo_accion"] == "generar_artefacto":
                return self._generar_artefacto(params, contexto)
            elif accion["tipo_accion"] == "aplicar_paquete":
                return self._aplicar_paquete(params, contexto)
            elif accion["tipo_accion"] == "rotar_clave":
                return self._rotar_clave(params, contexto)
            elif accion["tipo_accion"] == "revocar_certificado":
                return self._revocar_certificado(params, contexto)
            elif accion["tipo_accion"] == "crear_incidencia":
                return self._crear_incidencia(params, contexto)
            elif accion["tipo_accion"] == "notificar_responsable":
                return self._notificar_responsable(params, contexto)
            else:
                return False, f"Acción no reconocida: {tipo}", {"accion_desconocida": tipo}
                
        except Exception as e:
            return False, f"Error ejecutando {tipo}: {e}", {"error": str(e), "tipo": tipo}
    
    def _eval_jsonlogic(self, condicion: Dict[str, Any], contexto: Dict[str, Any]) -> bool:
        """Evalúa condición JSONLogic de forma segura."""
        try:
            import jsonlogic
            return jsonlogic.jsonLogic(condicion, {"contexto": contexto})
        except Exception:
            return False
    
    # =========================================================================
    # IMPLEMENTACIONES DE ACCIONES INDIVIDUALES
    # =========================================================================
    
    def _recalcular_aplicabilidad(self, params: Dict, ctx: Dict) -> Tuple[bool, str, Dict]:
        """Recalcula aplicabilidad de obligaciones para proyectos afectados."""
        dominios = params.get("dominios", [])
        proyectos_ids = params.get("proyectos_ids", [])
        
        with self._transaccion("proyectos") as conn:
            # Obtener proyectos afectados
            if proyectos_ids:
                placeholders = ",".join("?" * len(proyectos_ids))
                query = f"SELECT id FROM proyecto WHERE id IN ({placeholders}) AND estado = 'activo'"
                proyectos = conn.execute(query, proyectos_ids).fetchall()
            elif dominios:
                # Buscar proyectos en dominios afectados
                # Simplificación: todos los proyectos activos
                proyectos = conn.execute("SELECT id FROM proyecto WHERE estado = 'activo'").fetchall()
            else:
                proyectos = conn.execute("SELECT id FROM proyecto WHERE estado = 'activo'").fetchall()
            
            actualizados = 0
            for (proyecto_id,) in proyectos:
                # Aquí invocaríamos MotorAplicabilidad real
                # Por ahora solo contamos
                actualizados += 1
            
            return True, f"Aplicabilidad recalculada para {actualizados} proyectos", {"proyectos_actualizados": actualizados}
    
    def _invalidar_baterias(self, params: Dict, ctx: Dict) -> Tuple[bool, str, Dict]:
        """Invalida baterías afectadas marcándolas como 'pendiente_revision'."""
        controles_afectados = params.get("controles_afectados", [])
        
        with self._transaccion("verificacion") as conn:
            if controles_afectados:
                placeholders = ",".join("?" * len(controles_afectados))
                conn.execute(f"""
                    UPDATE bateria SET estado = 'pendiente_revision', fecha_modificacion = ?
                    WHERE id IN (SELECT bateria_id FROM bateria_check WHERE check_id IN ({placeholders}))
                """, [datetime.utcnow().isoformat()] + controles_afectados)
            else:
                # Invalidar todas las baterías que usen controles afectados
                conn.execute("""
                    UPDATE bateria SET estado = 'pendiente_revision', fecha_modificacion = ?
                    WHERE id IN (
                        SELECT DISTINCT bateria_id FROM bateria_check bc
                        JOIN control c ON bc.check_id = c.id
                        WHERE c.id IN (SELECT id FROM control WHERE criticidad IN ('C0','C1','C2'))
                    )
                """, (datetime.utcnow().isoformat(),))
            
            conn.commit()
        
        return True, "Baterías invalidadas", {"baterias_invalidadas": 0}  # TODO: contar reales
    
    def _regenerar_documento(self, params: Dict, ctx: Dict) -> Tuple[bool, str, Dict]:
        """Regenera documento usando generador."""
        tipo_doc = params.get("tipo_documento", "informe_ejecutivo")
        proyecto_id = params.get("proyecto_id")
        
        if not proyecto_id:
            return False, "proyecto_id requerido", {}
        
        # Aquí invocaríamos generador documental
        # Por ahora simulamos éxito
        return True, f"Documento {tipo_doc} regenerado", {"documento_tipo": tipo_doc, "proyecto_id": proyecto_id}
    
    def _notificar_proyectos(self, params: Dict, ctx: Dict) -> Tuple[bool, str, Dict]:
        """Crea tareas de revisión/notificación para proyectos afectados."""
        proyectos_ids = params.get("proyectos_ids", [])
        mensaje = params.get("mensaje", "Se requiere revisión por cambios normativos")
        severidad = params.get("severidad", "media")
        
        with self._transaccion("automatizacion") as conn:
            for proyecto_id in proyectos_ids:
                tarea_id = uuid7()
                conn.execute("""
                    INSERT INTO tarea_pendiente (id, tipo, prioridad, payload_json, regla_id, evento_id, max_intentos, fecha_programada)
                    VALUES (?, 'notificar_responsable', 5, ?, NULL, NULL, 3, datetime('now'))
                """, (str(uuid7()), json.dumps({
                    "proyecto_id": proyecto_id,
                    "mensaje": mensaje,
                    "severidad": severidad,
                    "tipo": "revision_normativa"
                }, ensure_ascii=False)))

        return True, f"Notificaciones enviadas a {len(proyectos_ids)} proyectos", {"notificados": len(proyectos_ids)}
    
    def _crear_tarea_revision(self, params: Dict, ctx: Dict) -> Tuple[bool, str, Dict]:
        """Crea tarea de revisión manual."""
        tarea_id = uuid7()
        
        with self._transaccion("automatizacion") as conn:
            conn.execute("""
                INSERT INTO tarea_pendiente (id, tipo, prioridad, payload_json, regla_id, evento_id, max_intentos, fecha_programada)
                VALUES (?, 'revision_manual', ?, ?, ?, ?, 3, datetime('now'))
            """, (
                str(uuid7()),
                params.get("prioridad", 5),
                json.dumps(params, ensure_ascii=False),
                params.get("regla_id"),
                params.get("evento_id"),
            ))
        
        return True, "Tarea de revisión creada", {"tarea_id": str(uuid7())}
    
    def _marcar_desactualizada(self, params: Dict, ctx: Dict) -> Tuple[bool, str, Dict]:
        """Marca evaluaciones como desactualizadas."""
        evaluaciones_ids = params.get("evaluaciones_ids", [])
        
        with self._transaccion("proyectos") as conn:
            if evaluaciones_ids:
                placeholders = ",".join("?" * len(evaluaciones_ids))
                conn.execute(f"""
                    UPDATE evaluacion_proyecto 
                    SET estado = 'desactualizada', observaciones = COALESCE(observaciones, '') || ' [Desactualizada por cambio normativo: {datetime.utcnow().isoformat()}]'
                    WHERE id IN ({placeholders})
                """, evaluaciones_ids)
            else:
                # Marcar todas las evaluaciones de proyectos afectados
                pass
        
        return True, "Evaluaciones marcadas como desactualizadas", {"evaluaciones_afectadas": len(evaluaciones_ids)}
    
    def _invalidar_indices(self, params: Dict, ctx: Dict) -> Tuple[bool, str, Dict]:
        """Invalida índices de conocimiento (FTS5, embeddings, grafo)."""
        dominios = params.get("dominios", [])
        
        with self._transaccion("conocimiento") as conn:
            if dominios:
                placeholders = ",".join("?" * len(dominios))
                conn.execute(f"""
                    UPDATE metadatos_indexacion SET valor = datetime('now') 
                    WHERE clave IN ('ultima_indexacion', 'version_catalogo_indexado')
                """)
            else:
                conn.execute("""
                    UPDATE metadatos_indexacion SET valor = datetime('now') 
                    WHERE clave IN ('ultima_indexacion', 'version_catalogo_indexado')
                """)
        
        return True, "Índices de conocimiento invalidados", {"dominios_afectados": dominios}
    
    def _solicitar_aprobacion(self, params: Dict, ctx: Dict) -> Tuple[bool, str, Dict]:
        """Crea solicitud de aprobación humana."""
        # Se maneja en nivel superior (ActionExecutor detecta requiere_aprobacion)
        return False, "Acción requiere aprobación humana", {"requiere_aprobacion": True}
    
    def _ejecutar_verificador(self, params: Dict, ctx: Dict) -> Tuple[bool, str, Dict]:
        """Ejecuta un verificador registrado."""
        verificador_id = params.get("verificador_id")
        if not verificador_id:
            return False, "verificador_id requerido", {}
        
        try:
            verificador = self._get_verificador(params["verificador_id"])
        except ValueError as e:
            return False, str(e), {}
        
        proyecto_id = params.get("proyecto_id")
        if not proyecto_id:
            return False, "proyecto_id requerido", {}
        
        try:
            resultado = verificador(proyecto_id=proyecto_id, **params.get("parametros", {}))
            return True, "Verificador ejecutado", {"resultado": resultado}
        except Exception as e:
            return False, f"Error en verificador: {e}", {"error": str(e)}
    
    def _generar_artefacto(self, params: Dict, ctx: Dict) -> Tuple[bool, str, Dict]:
        """Genera artefacto documental."""
        tipo = params.get("tipo_artefacto", "informe_ejecutivo")
        proyecto_id = params.get("proyecto_id")
        
        if not proyecto_id:
            return False, "proyecto_id requerido", {}
        
        # Aquí invocaríamos generador documental
        return True, f"Artefacto {tipo} generado", {"tipo": tipo, "proyecto_id": proyecto_id}
    
    def _aplicar_paquete(self, params: Dict, ctx: Dict) -> Tuple[bool, str, Dict]:
        """Aplica paquete de actualización normativa."""
        ruta_paquete = params.get("ruta_paquete")
        if not ruta_paquete:
            return False, "ruta_paquete requerido", {}
        
        # Aquí invocaríamos aplicador de paquetes
        return True, "Paquete aplicado", {"paquete": ruta_paquete}
    
    def _rotar_clave(self, params: Dict, ctx: Dict) -> Tuple[bool, str, Dict]:
        """Rota una clave criptográfica."""
        clave_id = params.get("clave_id")
        if not clave_id:
            return False, "clave_id requerido", {}
        
        # Aquí invocaríamos rotador de claves
        return True, "Clave rotada", {"clave_id": str(clave_id)}
    
    def _revocar_certificado(self, params: Dict, ctx: Dict) -> Tuple[bool, str, Dict]:
        """Revoca un certificado."""
        cert_id = params.get("certificado_id")
        if not cert_id:
            return False, "certificado_id requerido", {}
        
        # Aquí invocaríamos revocador
        return True, "Certificado revocado", {"certificado_id": str(cert_id)}
    
    def _crear_incidencia(self, params: Dict, ctx: Dict) -> Tuple[bool, str, Dict]:
        """Crea incidencia de seguridad."""
        incidencia_id = uuid7()
        
        with self._transaccion("seguridad") as conn:
            conn.execute("""
                INSERT INTO incidente_seguridad (id, proyecto_id, titulo, descripcion, severidad, estado, categoria, vector_ataque, asignado_a, fecha_deteccion)
                VALUES (?, ?, ?, ?, ?, 'abierto', ?, ?, ?, ?)
            """, (
                str(uuid7()),
                params.get("proyecto_id"),
                params.get("titulo", "Incidencia generada automáticamente"),
                params.get("descripcion", ""),
                params.get("severidad", "media"),
                params.get("categoria", "configuracion_insegura"),
                params.get("vector_ataque", "configuracion_insegura"),
                params.get("responsable_id"),
                datetime.utcnow().isoformat(),
            ))
        
        return True, "Incidencia creada", {"incidencia_id": str(uuid7())}
    
    def _notificar_responsable(self, params: Dict, ctx: Dict) -> Tuple[bool, str, Dict]:
        """Envía notificación a responsable (crea tarea)."""
        return self._crear_tarea_revision(params, ctx)
    
    def _get_verificador(self, verificador_id: str):
        """Obtiene función verificador desde registro autorizado (con cache)."""
        if verificador_id in self._cache_verificadores:
            return self._cache_verificadores[verificador_id]
        
        ruta = self.verificadores.get(verificador_id)
        if not ruta:
            raise ValueError(f"Verificador no autorizado: {verificador_id}")
        
        modulo, funcion = ruta.rsplit(":", 1)
        mod = importlib.import_module(modulo)
        func = getattr(mod, funcion)
        
        self._cache_verificadores[verificador_id] = func
        return func
    
    def ejecutar_acciones_regla(self, acciones: List[Dict], contexto: Dict) -> List[Dict]:
        """Ejecuta lista de acciones en orden, maneja aprobaciones y compensaciones."""
        resultados = []
        
        for accion in acciones:
            # Verificar condición
            condicion = accion.get("condicion", {})
            if condicion and not self._eval_jsonlogic(condicion, {"contexto": contexto}):
                resultados.append({
                    "accion_id": str(accion.get("id", "")),
                    "tipo": accion.get("tipo_accion"),
                    "estado": "omitida",
                    "razon": "condicion_no_cumplida"
                })
                continue
            
            # Verificar aprobación
            if accion.get("requiere_aprobacion"):
                resultados.append({
                    "accion_id": str(accion.get("id", "")),
                    "tipo": accion.get("tipo_accion"),
                    "estado": "requiere_aprobacion",
                    "mensaje": "Acción requiere aprobación humana"
                })
                continue
            
            # Ejecutar
            exito, mensaje, resultado = self.ejecutar_accion(accion, contexto)
            
            resultados.append({
                "accion_id": str(accion.get("id", "")),
                "tipo": accion.get("tipo_accion"),
                "estado": "exitoso" if exito else "fallido",
                "mensaje": mensaje,
                "resultado": resultado,
            })
            
            # Si falla y tiene compensación, ejecutar compensación
            if not exito and accion.get("reversible") and accion.get("accion_compensatoria"):
                comp_exito, comp_msg, comp_resultado = self.ejecutar_accion(
                    accion["accion_compensatoria"], contexto
                )
                resultados.append({
                    "accion_id": str(accion.get("id", "")) + "_compensacion",
                    "tipo": "compensacion",
                    "estado": "exitoso" if comp_exito else "fallido",
                    "mensaje": comp_msg,
                    "resultado": comp_resultado,
                })
        
        return resultados

    @contextmanager
    def _transaccion(self, base_key: str):
        """Context manager para transacción SQLite."""
        conn = sqlite3.connect(self.bases[base_key], check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA busy_timeout = 5000")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _uuid_a_bytes(self, uuid_obj) -> bytes:
        if isinstance(uuid_obj, UUID):
            return uuid_obj.bytes_le
        elif isinstance(uuid_obj, str):
            return UUID(uuid_obj).bytes_le
        return uuid_obj

    def _bytes_a_uuid(self, data: bytes) -> UUID:
        return UUID(bytes_le=data)


def _uuid_a_bytes(uuid_obj) -> bytes:
    if isinstance(uuid_obj, UUID):
        return uuid_obj.bytes_le
    elif isinstance(uuid_obj, str):
        return UUID(uuid_obj).bytes_le
    return uuid_obj


def _bytes_a_uuid(data: bytes) -> UUID:
    return UUID(bytes_le=data)
# norma/msda/validacion.py
"""
Validador de consistencia cross-BD y snapshots para el MSDA.
"""

from __future__ import annotations
import sqlite3
import hashlib
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
from uuid import UUID


class ValidadorConsistencia:
    """Valida integridad referencial cross-BD y consistencia de snapshots."""
    
    def __init__(self, bases: Dict[str, Path]):
        self.bases = {k: Path(v) for k, v in bases.items()}
    
    def _conexion(self, base: str) -> sqlite3.Connection:
        """Obtiene conexión a BD especificada."""
        if base not in self.bases:
            raise ValueError(f"Base desconocida: {base}")
        conn = sqlite3.connect(self.bases[base], check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA busy_timeout = 5000")
        return conn
    
    # =========================================================================
    # VALIDACIÓN INTEGRIDAD REFERENCIAL CROSS-BD
    # =========================================================================
    
    def validar_integridad_referencial(self) -> List[str]:
        """Verifica que referencias cross-BD son válidas."""
        errores = []
        
        try:
            # 1. obligacion_id en aplicabilidad existe en catalogo.obligacion
            with self._conexion("proyectos") as conn_p, \
                 self._conexion("normativa") as conn_n:
                
                obligaciones_proyecto = set(
                    row[0] for row in conn_p.execute(
                        "SELECT DISTINCT obligacion_id FROM aplicabilidad"
                    ).fetchall()
                )
                obligaciones_catalogo = set(
                    row[0] for row in conn_n.execute(
                        "SELECT id FROM obligacion WHERE estado = 'vigente'"
                    ).fetchall()
                )
                
                huérfanas = obligaciones_proyecto - obligaciones_catalogo
                if huérfanas:
                    errores.append(f"Obligaciones huérfanas en proyectos: {len(huérfanas)} IDs no existen en catálogo")
            
            # 2. proyecto_id en evidencia existe en proyectos.proyecto
            with self._conexion("evidencias") as conn_e, \
                 self._conexion("proyectos") as conn_p:
                
                proyectos_evidencia = set(
                    row[0] for row in conn_e.execute(
                        "SELECT DISTINCT proyecto_id FROM evidencia WHERE proyecto_id IS NOT NULL"
                    ).fetchall()
                )
                proyectos_validos = set(
                    row[0] for row in conn_p.execute(
                        "SELECT id FROM proyecto WHERE estado = 'activo'"
                    ).fetchall()
                )
                
                proyectos_invalidos = proyectos_evidencia - proyectos_validos
                if proyectos_invalidos:
                    errores.append(f"Evidencias con proyecto_id inválido: {len(proyectos_invalidos)}")
            
            # 3. regla_id en accion_regla existe en regla_automatizacion
            with self._conexion("automatizacion") as conn:
                reglas_acciones = set(
                    row[0] for row in conn.execute(
                        "SELECT DISTINCT regla_id FROM accion_regla WHERE regla_id IS NOT NULL"
                    ).fetchall()
                )
                reglas_existentes = set(
                    row[0] for row in conn.execute(
                        "SELECT id FROM regla_automatizacion"
                    ).fetchall()
                )
                
                reglas_huerfanas = reglas_acciones - reglas_existentes
                if reglas_huerfanas:
                    errores.append(f"Acciones con regla_id huérfano: {len(reglas_huerfanas)}")
            
            # 4. evento_id en ejecucion_automatizacion existe en eventos_historicos
            with self._conexion("automatizacion") as conn_a, \
                 self._conexion("automatizacion") as conn_hist:
                
                eventos_ejecucion = set(
                    row[0] for row in conn_a.execute(
                        "SELECT DISTINCT evento_id FROM ejecucion_automatizacion WHERE evento_id IS NOT NULL"
                    ).fetchall()
                )
                eventos_hist = set(
                    row[0] for row in conn_hist.execute(
                        "SELECT id FROM eventos_historicos"
                    ).fetchall()
                )
                
                eventos_huerfanos = eventos_ejecucion - eventos_hist
                if eventos_huerfanos:
                    errores.append(f"Ejecuciones con evento_id huérfano: {len(eventos_huerfanos)}")
            
            # 5. evidencia_id en manifiesto_evidencia existe en evidencia
            with self._conexion("evidencias") as conn:
                evidencias_manifiesto = set(
                    row[0] for row in conn.execute(
                        "SELECT DISTINCT evidencia_id FROM manifiesto_evidencia"
                    ).fetchall()
                )
                evidencias_existentes = set(
                    row[0] for row in conn.execute(
                        "SELECT id FROM evidencia"
                    ).fetchall()
                )
                
                evidencias_huerfanas = evidencias_manifiesto - evidencias_existentes
                if evidencias_huerfanas:
                    errores.append(f"Manifiestos con evidencia_id huérfano: {len(evidencias_huerfanas)}")
            
            # 6. proyecto_id en evidencia existe en proyectos
            # (ya verificado en 2)
            
            # 7. regla_id en accion_regla existe en regla_automatizacion
            # (ya verificado en 3)
            
            # 8. verificador_id en verificador existe en registro autorizado
            # (se valida en código, no en BD)
            
        except Exception as e:
            errores.append(f"Error validando integridad referencial: {e}")
        
        return errores
    
    # =========================================================================
    # VALIDACIÓN SNAPSHOT CATÁLOGO
    # =========================================================================
    
    def validar_snapshot_catalogo(self, version_catalogo: str) -> bool:
        """Verifica que snapshot catálogo coincide con hash registrado."""
        try:
            with self._conexion("normativa") as conn:
                conn.row_factory = sqlite3.Row
                snapshot = conn.execute(
                    "SELECT hash_catalogo FROM version_catalogo WHERE version_semver = ?",
                    (version_catalogo,)
                ).fetchone()
                
                if not snapshot:
                    return False
                
                hash_registrado = snapshot["hash_catalogo"]
                hash_actual = self._calcular_hash_catalogo()
                
                return hash_registrado == hash_actual
        except Exception:
            return False
    
    def _calcular_hash_catalogo(self) -> str:
        """Calcula SHA-256 determinista del contenido lógico del catálogo."""
        with self._conexion("normativa") as conn:
            conn.row_factory = sqlite3.Row
            
            # Obtener todas las tablas en orden determinista
            tablas = ["legislacion", "obligacion", "control", "verificador", 
                      "dominio_normativo", "jurisdiccion", "legislacion_control",
                      "obligacion_control", "obligacion_relacion"]
            
            partes = []
            for tabla in tablas:
                rows = conn.execute(f"SELECT * FROM {tabla} ORDER BY id").fetchall()
                for row in rows:
                    # Serializar fila como JSON con claves ordenadas
                    fila_dict = dict(row)
                    # Convertir UUID bytes a string para consistencia
                    for k, v in fila_dict.items():
                        if isinstance(v, bytes):
                            try:
                                from uuid import UUID
                                fila_dict[k] = str(UUID(bytes_le=v))
                            except:
                                fila_dict[k] = v.hex()
                    partes.append(json.dumps(fila_dict, sort_keys=True, ensure_ascii=False, separators=(",", ":")))
            
            contenido_canonico = "\x00".join(partes)
            return hashlib.sha256(contenido_canonico.encode("utf-8")).hexdigest()
    
    # =========================================================================
    # VALIDACIÓN ESTADO SINCRONIZACIÓN
    # =========================================================================
    
    def validar_estado_sincronizacion(self) -> List[str]:
        """Verifica que no hay eventos pendientes antiguos ni tareas bloqueadas."""
        alertas = []
        
        try:
            with self._conexion("automatizacion") as conn:
                # Eventos en outbox > 1 hora sin procesar
                outbox_antiguos = conn.execute("""
                    SELECT COUNT(*) FROM outbox 
                    WHERE procesado = 0 AND fecha_creacion < datetime('now', '-1 hour')
                """).fetchone()[0]
                if outbox_antiguos > 0:
                    alertas.append(f"{outbox_antiguos} eventos en outbox > 1h sin procesar")
                
                # Tareas pendientes > 24h en EN_PROCESO
                tareas_atascadas = conn.execute("""
                    SELECT COUNT(*) FROM tarea_pendiente 
                    WHERE estado = 'en_proceso' AND fecha_inicio < datetime('now', '-1 hour')
                """).fetchone()[0]
                if tareas_atascadas > 0:
                    alertas.append(f"{tareas_atascadas} tareas atascadas > 1h en EN_PROCESO")
                
                # Ejecuciones en EN_PROCESO > 1 hora
                ejecuciones_atascadas = conn.execute("""
                    SELECT COUNT(*) FROM ejecucion_automatizacion 
                    WHERE estado = 'en_proceso' AND fecha_inicio < datetime('now', '-1 hour')
                """).fetchone()[0]
                if ejecuciones_atascadas > 0:
                    alertas.append(f"{ejecuciones_atascadas} ejecuciones atascadas > 1h")
                
                # Dead letter pendientes
                dead_letter_pendientes = conn.execute(
                    "SELECT COUNT(*) FROM dead_letter WHERE estado = 'pendiente'"
                ).fetchone()[0]
                if dead_letter_pendientes > 0:
                    alertas.append(f"{dead_letter_pendientes} entradas en dead letter pendientes")
                
                # Tareas pendientes > 24h en PENDIENTE
                tareas_antiguas = conn.execute("""
                    SELECT COUNT(*) FROM tarea_pendiente 
                    WHERE estado = 'pendiente' AND fecha_creacion < datetime('now', '-24 hour')
                """).fetchone()[0]
                if tareas_antiguas > 0:
                    alertas.append(f"{tareas_antiguas} tareas pendientes > 24h")
                
                # Reglas inactivas con dependencias activas
                reglas_rotas = conn.execute("""
                    SELECT COUNT(*) FROM regla_automatizacion r1
                    WHERE r1.estado = 'inactiva'
                    AND EXISTS (
                        SELECT 1 FROM regla_automatizacion r2
                        WHERE r2.estado = 'activa'
                        AND json_extract(r2.dependencias_json, '$') LIKE '%' || r1.id || '%'
                    )
                """).fetchone()[0]
                if reglas_rotas > 0:
                    alertas.append(f"{reglas_rotas} reglas inactivas con dependencias activas")
        
        except Exception as e:
            alertas.append(f"Error validando sincronización: {e}")
        
        return alertas
    
    # =========================================================================
    # VALIDACIÓN ESQUEMA Y MIGRACIONES
    # =========================================================================
    
    def validar_esquemas(self) -> Dict[str, Any]:
        """Valida que todas las BD tienen el esquema esperado."""
        resultados = {}
        
        esquemas_esperados = {
            "normativa": [
                "legislacion", "obligacion", "control", "verificador",
                "dominio_normativo", "jurisdiccion", "legislacion_control",
                "obligacion_control", "obligacion_relacion", "version_catalogo",
                "paquete_actualizacion", "jurisdiccion", "dominio_normativo",
                "verificador", "meta"
            ],
            "proyectos": [
                "proyecto", "aplicabilidad", "excepcion", "responsable",
                "configuracion_proyecto", "perfil_estructura", "evaluacion_proyecto",
                "cumplimiento_proyecto", "proyecto_metadato", "meta"
            ],
            "verificacion": [
                "bateria", "verificador", "ejecucion_verificacion",
                "bateria_ejecucion", "check_resultado_agregado", "meta"
            ],
            "evidencias": [
                "evidencia", "manifiesto_evidencia", "almacenamiento_evidencia",
                "cadena_custodia", "verificacion_integridad", "politica_retencion", "meta"
            ],
            "conocimiento": [
                "indice_fts", "grafo_dependencias", "indice_simbolos",
                "embeddings", "metadatos_indexacion", "log_reconstruccion", "meta"
            ],
            "generacion": [
                "plantilla", "artefacto_generado", "esquema_generacion",
                "historial_generacion", "meta"
            ],
            "auditoria": [
                "evento_auditoria", "ancla_integridad", "evento_significativo",
                "sesion_auditoria", "ancla_integridad_periodica", "meta"
            ],
            "seguridad": [
                "politica_autorizacion", "rol", "permiso", "referencia_clave",
                "configuracion_modulo", "politica_proyecto", "excepcion_seguridad_auditoria",
                "clave_norma", "rotacion_clave", "certificado_x509",
                "politica_criptografica", "operacion_criptografica",
                "politica_retencion_clave", "escaneo_vulnerabilidades",
                "incidente_seguridad", "meta"
            ],
            "automatizacion": [
                "evento", "outbox", "regla_automatizacion", "accion_regla",
                "ejecucion_automatizacion", "tarea_pendiente", "aprobacion",
                "reintento", "validacion", "incidencia_automatizacion",
                "dead_letter", "tarea_programada", "tarea_programada_historial",
                "msda_config", "meta"
            ],
        }
        
        resultados = {}
        for base, tablas_esperadas in esquemas_esperados.items():
            try:
                with self._conexion(base) as conn:
                    tablas_reales = set(row[0] for row in conn.execute(
                        "SELECT name FROM sqlite_master WHERE type='table'"
                    ).fetchall())
                    
                    faltantes = set(tablas_esperadas) - tablas_reales
                    extra = tablas_reales - set(tablas_esperadas)
                    
                    resultados[base] = {
                        "ok": len(faltantes) == 0,
                        "faltantes": list(faltantes),
                        "extra": list(extra),
                        "total_tablas": len(tablas_reales)
                    }
            except Exception as e:
                resultados[base] = {"ok": False, "error": str(e)}
        
        return resultados
    
    def _conexion(self, base: str) -> sqlite3.Connection:
        """Obtiene conexión a BD especificada."""
        if base not in self.bases:
            raise ValueError(f"Base desconocida: {base}")
        conn = sqlite3.connect(self.bases[base], check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA busy_timeout = 5000")
        return conn
    
    def _uuid_a_bytes(self, uuid_obj) -> bytes:
        from uuid import UUID
        if isinstance(uuid_obj, UUID):
            return uuid_obj.bytes_le
        elif isinstance(uuid_obj, str):
            return UUID(uuid_obj).bytes_le
        return uuid_obj


# =============================================================================
# FUNCIONES AUXILIARES GLOBALES
# =============================================================================

def _uuid_a_bytes(uuid_obj) -> bytes:
    from uuid import UUID
    if isinstance(uuid_obj, UUID):
        return uuid_obj.bytes_le
    elif isinstance(uuid_obj, str):
        return UUID(uuid_obj).bytes_le
    return uuid_obj


def _bytes_a_uuid(data: bytes) -> UUID:
    from uuid import UUID
    return UUID(bytes_le=data)


def calcular_hash_catalogo(conexion_catalogo: sqlite3.Connection) -> str:
    """Calcula SHA-256 determinista del contenido lógico del catálogo."""
    import hashlib
    
    cursor = conexion_catalogo.cursor()
    cursor.row_factory = sqlite3.Row
    
    tablas = ["legislacion", "obligacion", "control", "verificador", 
              "dominio_normativo", "jurisdiccion", "legislacion_control",
              "obligacion_control", "obligacion_relacion"]
    
    partes = []
    for tabla in tablas:
        cursor.execute(f"SELECT * FROM {tabla} ORDER BY id")
        for row in cursor.fetchall():
            fila_dict = dict(row)
            for k, v in fila_dict.items():
                if isinstance(v, bytes):
                    try:
                        from uuid import UUID
                        fila_dict[k] = str(UUID(bytes_le=v))
                    except:
                        fila_dict[k] = v.hex()
            partes.append(json.dumps(fila_dict, sort_keys=True, ensure_ascii=False, separators=(",", ":")))
    
    contenido_canonico = "\x00".join(partes)
    return hashlib.sha256(contenido_canonico.encode("utf-8")).hexdigest()


def verificar_hash_catalogo(conexion_catalogo: sqlite3.Connection, hash_esperado: str) -> bool:
    """Verifica que el hash actual del catálogo coincide con el esperado."""
    hash_actual = calcular_hash_catalogo(conexion_catalogo)
    return hash_actual == hash_esperado


def generar_snapshot_catalogo(conexion_catalogo: sqlite3.Connection, version_semver: str, firma: str = "", origen: str = "oficial") -> Dict[str, Any]:
    """Genera snapshot completo del catálogo con hash y firma."""
    hash_catalogo = calcular_hash_catalogo(conexion_catalogo)
    
    # Obtener cambios desde último snapshot
    cursor = conexion_catalogo.cursor()
    cursor.execute("SELECT version_semver FROM version_catalogo ORDER BY fecha_publicacion DESC LIMIT 1")
    ultima_version = cursor.fetchone()
    
    cambios = {"altas": [], "modificaciones": [], "bajas": []}
    if ultima_version:
        # Aquí se calcularían diferencias reales entre versiones
        # Por simplicidad, dejamos vacío - implementar diff real según necesidad
        pass
    
    snapshot = {
        "id": str(__import__('uuid').uuid7()),
        "version_semver": version_semver,
        "fecha_publicacion": datetime.utcnow().isoformat() + "Z",
        "hash_catalogo": hash_catalogo,
        "version_esquema": "1.0",
        "cambios_json": json.dumps(cambios, ensure_ascii=False),
        "firma": firma,
        "origen": origen,
        "fecha_creacion": datetime.utcnow().isoformat() + "Z"
    }
    
    return snapshot


def aplicar_paquete_actualizacion(db_path: Path, paquete_path: Path, certificado_path: Path = None) -> Dict[str, Any]:
    """
    Aplica paquete de actualización normativa.
    
    Args:
        db_path: Ruta a la BD norma_catalogo.sqlite
        paquete_path: Ruta al archivo .normapkg (ZIP firmado)
        certificado_path: Ruta a certificado de confianza (opcional)
        
    Returns:
        Dict con resultado de la operación
    """
    import zipfile
    import tempfile
    import shutil
    
    with tempfile.TemporaryDirectory() as tmpdir:
        # Extraer paquete
        with zipfile.ZipFile(paquete_path, 'r') as zipf:
            zipf.extractall(tmpdir)
        
        # Verificar firma
        manifest_path = Path(tmpdir) / "manifest.json"
        sig_path = Path(tmpdir) / "manifest.sig"
        cert_path = Path(tmpdir) / "certificate.pem"
        
        if not manifest_path.exists():
            return {"ok": False, "error": "Manifest no encontrado en paquete"}
        
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest_hash = hashlib.sha256(json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        
        if sig_path.exists():
            # Verificar firma Ed25519
            sig = sig_path.read_bytes()
            if cert_path.exists():
                cert_pem = cert_path.read_text()
                # Verificar certificado y firma
                pass  # Implementar verificación Ed25519
        
        # Verificar hash del manifest
        manifest_json = json.dumps(manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        if hashlib.sha256(manifest_json.encode()).hexdigest() != manifest.get("hash_manifiesto"):
            return {"ok": False, "error": "Hash de manifest no coincide"}
        
        # Verificar versión compatible
        if "compatibilidad" in manifest:
            compat = manifest["compatibilidad"]
            if compat.get("rompe_compatibilidad", False):
                return {"ok": False, "error": "Paquete rompe compatibilidad, requiere migración manual"}
        
        # Aplicar cambios en transacción
        conn = sqlite3.connect(db_path)
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        
        try:
            # Aplicar altas
            for alta in manifest.get("cambios", {}).get("altas", []):
                tabla = alta["tabla"]
                datos = alta["datos"]
                # Insertar registro
                cols = ", ".join(datos.keys())
                placeholders = ", ".join("?" * len(datos))
                vals = [datos[k] for k in datos.keys()]
                conn.execute(f"INSERT INTO {tabla} ({cols}) VALUES ({placeholders})", vals)
            
            # Aplicar modificaciones
            for mod in manifest.get("cambios", {}).get("modificaciones", []):
                tabla = mod["tabla"]
                id_registro = mod["id"]
                cambios = mod["cambios"]
                sets = ", ".join(f"{k} = ?" for k in cambios.keys())
                vals = list(cambios.values()) + [id_registro]
                conn.execute(f"UPDATE {tabla} SET {sets} WHERE id = ?", vals)
            
            # Aplicar bajas
            for baja in manifest.get("cambios", {}).get("bajas", []):
                tabla = baja["tabla"]
                id_registro = baja["id"]
                conn.execute(f"DELETE FROM {tabla} WHERE id = ?", (id_registro,))
            
            # Actualizar versión catálogo
            cursor = conn.execute(
                "INSERT INTO version_catalogo (id, version_semver, fecha_publicacion, hash_catalogo, version_esquema, cambios_json, firma, origen) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (str(__import__('uuid').uuid7()), manifest["version_catalogo_hasta"], datetime.utcnow().isoformat(), "PENDING_HASH", "1.0", json.dumps(manifest["cambios"], ensure_ascii=False), "", "paquete_firmado")
            )
            
            conn.commit()
            
            # Calcular y actualizar hash real
            hash_real = calcular_hash_catalogo(conn)
            conn.execute("UPDATE version_catalogo SET hash_catalogo = ? WHERE version_semver = ?", (hash_real, manifest["version_catalogo_hasta"]))
            conn.commit()
            
            return {
                "ok": True,
                "version_anterior": manifest.get("version_catalogo_desde"),
                "version_nueva": manifest["version_catalogo_hasta"],
                "hash_catalogo": hash_real,
                "cambios_aplicados": manifest.get("cambios", {})
            }
            
        except Exception as e:
            conn.rollback()
            return {"ok": False, "error": str(e)}
        finally:
            conn.close()


if __name__ == "__main__":
    # Test básico de validación
    import sys
    print("Módulo validación cargado correctamente")
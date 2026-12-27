# norma/msda/outbox.py
"""
Transactional Outbox helper para el MSDA.
Implementa el patrón Transactional Outbox para garantizar atomicidad
entre modificaciones de datos y emisión de eventos.
"""

from __future__ import annotations
import sqlite3
import json
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from uuid import UUID

from .modelos import Evento, uuid7


class TransactionalOutbox:
    """
    Implementación del patrón Transactional Outbox para SQLite.
    
    Garantiza que la escritura del evento en el outbox y la modificación
    de datos en la base de datos origen ocurran en la MISMA transacción.
    """
    
    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)
        self._lock = threading.RLock()
        self._init_schema()
    
    def _init_schema(self) -> None:
        """Crea tabla outbox si no existe."""
        with self._conexion() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS outbox (
                    id BLOB PRIMARY KEY,                          -- UUIDv7 binario (mismo que evento.id)
                    evento_json TEXT NOT NULL,                    -- Evento serializado JSON
                    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
                    procesado BOOLEAN DEFAULT 0,
                    fecha_procesado DATETIME,
                    intentos INTEGER DEFAULT 0,
                    max_intentos INTEGER DEFAULT 5,
                    error_mensaje TEXT
                )
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_outbox_procesado ON outbox(procesado)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_outbox_fecha ON outbox(fecha_creacion)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_outbox_intentos ON outbox(intentos)")
            conn.commit()
    
    @contextmanager
    def _conexion(self):
        """Context manager para conexiones SQLite thread-safe."""
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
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
    
    def emitir_en_transaccion(self, conn: sqlite3.Connection, evento: "Evento") -> None:
        """
        Inserta evento en outbox DENTRO de una transacción existente.
        
        DEBE llamarse dentro de la misma transacción que modifica los datos
        en la base de datos origen.
        
        Args:
            conn: Conexión SQLite YA ABIERTA y en transacción
            evento: Evento a registrar en outbox
        """
        conn.execute("""
            INSERT INTO outbox (id, evento_json, fecha_creacion)
            VALUES (?, ?, ?)
        """, (
            self._uuid_a_bytes(evento.id),
            self._evento_a_json(evento),
            evento.fecha.isoformat()
        ))
    
    def emitir(self, evento: "Evento") -> None:
        """
        Emite un evento creando su propia transacción.
        Útil para eventos que no modifican otra tabla (ej. eventos de timer).
        """
        with self._conexion() as conn:
            self.emitir_en_transaccion(conn, evento)
    
    def _uuid_a_bytes(self, uuid_obj: UUID) -> bytes:
        """Convierte UUID a bytes little-endian para almacenamiento BLOB."""
        return uuid_obj.bytes_le
    
    def _bytes_a_uuid(self, data: bytes) -> UUID:
        """Convierte bytes little-endian a UUID."""
        return UUID(bytes_le=data)
    
    def _evento_a_json(self, evento: "Evento") -> str:
        """Serializa evento a JSON determinista."""
        return json.dumps({
            "id": str(evento.id),
            "tipo_evento": evento.tipo_evento,
            "origen_base": evento.origen_base,
            "entidad_tipo": evento.entidad_tipo,
            "entidad_id": str(evento.entidad_id),
            "version_entidad": evento.version_entidad,
            "accion": evento.accion,
            "actor_tipo": evento.actor_tipo,
            "actor_id": str(evento.actor_id) if evento.actor_id else None,
            "cambios": evento.cambios,
            "metadata": evento.metadata,
            "hash_evento": evento.hash_evento,
            "fecha": evento.fecha.isoformat(),
        }, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    
    def _json_a_evento(self, data: dict) -> "Evento":
        """Deserializa evento desde JSON."""
        from uuid import UUID
        from datetime import datetime
        from .modelos import Evento
        
        return Evento(
            id=UUID(data["id"]),
            tipo_evento=data["tipo_evento"],
            origen_base=data["origen_base"],
            entidad_tipo=data["entidad_tipo"],
            entidad_id=UUID(data["entidad_id"]),
            version_entidad=data["version_entidad"],
            accion=data["accion"],
            actor_tipo=data["actor_tipo"],
            actor_id=UUID(data["actor_id"]) if data.get("actor_id") else None,
            cambios=data["cambios"],
            metadata=data["metadata"],
            hash_evento=data["hash_evento"],
            fecha=datetime.fromisoformat(data["fecha"]),
            procesado=data.get("procesado", False),
            fecha_procesado=datetime.fromisoformat(data["fecha_procesado"]) if data.get("fecha_procesado") else None,
            intentos=data.get("intentos", 0),
            max_intentos=data.get("max_intentos", 5),
            error_mensaje=data.get("error_mensaje"),
        )
    
    def obtener_pendientes(self, limite: int = 100) -> List["Evento"]:
        """Obtiene eventos pendientes de procesar (FIFO)."""
        with self._conexion() as conn:
            rows = conn.execute(
                "SELECT evento_json FROM outbox WHERE procesado = 0 ORDER BY fecha_creacion LIMIT ?",
                (limite,)
            ).fetchall()
            return [self._json_a_evento(json.loads(r["evento_json"])) for r in rows]
    
    def marcar_procesado(self, evento_id: bytes, exito: bool, error: str = "") -> None:
        """Marca evento como procesado o fallido."""
        with self._conexion() as conn:
            if exito:
                conn.execute(
                    "UPDATE outbox SET procesado = 1, fecha_procesado = ? WHERE id = ?",
                    (datetime.now(timezone.utc).isoformat(), evento_id)
                )
            else:
                conn.execute(
                    "UPDATE outbox SET intentos = intentos + 1, error_mensaje = ? WHERE id = ?",
                    (error, evento_id)
                )
            conn.commit()
    
    def reintentar_fallidos(self, max_intentos: int = None) -> int:
        """Reencola eventos fallidos que no han superado max_intentos."""
        with self._conexion() as conn:
            if max_intentos is None:
                cursor = conn.execute(
                    "UPDATE outbox SET procesado = 0, intentos = 0, error_mensaje = '' WHERE procesado = 0 AND intentos > 0"
                )
            else:
                cursor = conn.execute(
                    "UPDATE outbox SET procesado = 0, intentos = 0, error_mensaje = '' WHERE procesado = 0 AND intentos < ?",
                    (max_intentos,)
                )
            conn.commit()
            return cursor.rowcount
    
    def limpiar_procesados(self, dias: int = 30) -> int:
        """Elimina eventos procesados antiguos."""
        with self._conexion() as conn:
            cursor = conn.execute(
                "DELETE FROM outbox WHERE procesado = 1 AND fecha_procesado < datetime('now', ?)",
                (f"-{dias} days",)
            )
            conn.commit()
            return cursor.rowcount
    
    def obtener_estadisticas(self) -> dict:
        """Estadísticas del outbox."""
        with self._conexion() as conn:
            total = conn.execute("SELECT COUNT(*) FROM outbox").fetchone()[0]
            pendientes = conn.execute("SELECT COUNT(*) FROM outbox WHERE procesado = 0").fetchone()[0]
            fallidos = conn.execute("SELECT COUNT(*) FROM outbox WHERE procesado = 0 AND intentos >= max_intentos").fetchone()[0]
            return {
                "total": total,
                "pendientes": pendientes,
                "fallidos_definitivos": fallidos,
                "procesados": total - pendientes,
            }
    
    @contextmanager
    def _conexion(self):
        """Context manager para conexiones SQLite thread-safe."""
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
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
    
    def _uuid_a_bytes(self, uuid_obj: UUID) -> bytes:
        """Convierte UUID a bytes little-endian para almacenamiento BLOB."""
        return uuid_obj.bytes_le
    
    def _bytes_a_uuid(self, data: bytes) -> UUID:
        return UUID(bytes_le=data)
    
    def _evento_a_json(self, evento: "Evento") -> str:
        """Serializa evento a JSON determinista."""
        return json.dumps({
            "id": str(evento.id),
            "tipo_evento": evento.tipo_evento,
            "origen_base": evento.origen_base,
            "entidad_tipo": evento.entidad_tipo,
            "entidad_id": str(evento.entidad_id),
            "version_entidad": evento.version_entidad,
            "accion": evento.accion,
            "actor_tipo": evento.actor_tipo,
            "actor_id": str(evento.actor_id) if evento.actor_id else None,
            "cambios": evento.cambios,
            "metadata": evento.metadata,
            "hash_evento": evento.hash_evento,
            "fecha": evento.fecha.isoformat(),
        }, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    
    def _json_a_evento(self, data: dict) -> "Evento":
        """Deserializa evento desde JSON."""
        from uuid import UUID
        from datetime import datetime
        from .modelos import Evento
        
        return Evento(
            id=UUID(data["id"]),
            tipo_evento=data["tipo_evento"],
            origen_base=data["origen_base"],
            entidad_tipo=data["entidad_tipo"],
            entidad_id=UUID(data["entidad_id"]),
            version_entidad=data["version_entidad"],
            accion=data["accion"],
            actor_tipo=data["actor_tipo"],
            actor_id=UUID(data["actor_id"]) if data.get("actor_id") else None,
            cambios=data["cambios"],
            metadata=data["metadata"],
            hash_evento=data["hash_evento"],
            fecha=datetime.fromisoformat(data["fecha"]),
            procesado=data.get("procesado", False),
            fecha_procesado=datetime.fromisoformat(data["fecha_procesado"]) if data.get("fecha_procesado") else None,
            intentos=data.get("intentos", 0),
            max_intentos=data.get("max_intentos", 5),
            error_mensaje=data.get("error_mensaje"),
        )


class EventStore:
    """
    Almacén de eventos de alto nivel.
    Combina TransactionalOutbox con consulta de eventos históricos.
    """
    
    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)
        self.outbox = TransactionalOutbox(db_path)
        self._init_schema()
    
    def _init_schema(self) -> None:
        """Crea tabla de eventos históricos si no existe."""
        with sqlite3.connect(self.db_path, check_same_thread=False) as conn:
            conn.execute("PRAGMA foreign_keys = ON")
            conn.execute("PRAGMA journal_mode = WAL")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS eventos_historicos (
                    id BLOB PRIMARY KEY,
                    tipo_evento TEXT NOT NULL,
                    origen_base TEXT NOT NULL,
                    entidad_tipo TEXT NOT NULL,
                    entidad_id BLOB NOT NULL,
                    version_entidad INTEGER,
                    accion TEXT NOT NULL,
                    actor_tipo TEXT NOT NULL,
                    actor_id BLOB,
                    cambios_json TEXT,
                    metadata_json TEXT,
                    hash_evento TEXT NOT NULL,
                    fecha DATETIME NOT NULL,
                    procesado BOOLEAN DEFAULT 1
                )
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_eventos_fecha ON eventos_historicos(fecha)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_eventos_entidad ON eventos_historicos(entidad_tipo, entidad_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_eventos_tipo ON eventos_historicos(tipo_evento)")
            conn.commit()
    
    def registrar(self, evento: "Evento", conexion_origen: sqlite3.Connection = None) -> None:
        """
        Registra evento en outbox (transaccional) y opcionalmente en histórico.
        
        Args:
            evento: Evento a registrar
            conexion_origen: Conexión SQLite de la BD origen (para transacción atómica).
                           Si None, usa transacción propia.
        """
        if conexion_origen is not None:
            # Transacción compartida con BD origen - SOLO outbox
            self.outbox.emitir_en_transaccion(conexion_origen, evento)
        else:
            # Transacción propia - outbox + histórico
            with sqlite3.connect(self.db_path, check_same_thread=False) as conn:
                conn.execute("PRAGMA foreign_keys = ON")
                conn.execute("PRAGMA journal_mode = WAL")
                self.outbox.emitir_en_transaccion(conn, evento)
                # También guardar en histórico
                conn.execute("""
                    INSERT INTO eventos_historicos 
                    (id, tipo_evento, origen_base, entidad_tipo, entidad_id, version_entidad,
                     accion, actor_tipo, actor_id, cambios_json, metadata_json, hash_evento, fecha, procesado)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
                """, (
                    self._uuid_a_bytes(evento.id),
                    evento.tipo_evento,
                    evento.origen_base,
                    evento.entidad_tipo,
                    self._uuid_a_bytes(evento.entidad_id),
                    evento.version_entidad,
                    evento.accion,
                    evento.actor_tipo,
                    self._uuid_a_bytes(evento.actor_id) if evento.actor_id else None,
                    json.dumps(evento.cambios, ensure_ascii=False),
                    json.dumps(evento.metadata, ensure_ascii=False),
                    evento.hash_evento,
                    evento.fecha.isoformat(),
                ))
                conn.commit()
    
    def obtener_pendientes(self, limite: int = 100) -> List["Evento"]:
        """Obtiene eventos pendientes de procesar (FIFO)."""
        return self.outbox.obtener_pendientes(limite)
    
    def marcar_procesado(self, evento_id: bytes, exito: bool, error: str = "") -> None:
        """Marca evento como procesado o fallido."""
        self.outbox.marcar_procesado(evento_id, exito, error)
    
    def obtener_historico(self, entidad_tipo: str = None, entidad_id: UUID = None, 
                          limite: int = 100) -> List["Evento"]:
        """Consulta eventos históricos con filtros opcionales."""
        with sqlite3.connect(self.db_path, check_same_thread=False) as conn:
            conn.row_factory = sqlite3.Row
            query = "SELECT * FROM eventos_historicos WHERE 1=1"
            params = []
            
            if entidad_tipo:
                query += " AND entidad_tipo = ?"
                params.append(entidad_tipo)
            if entidad_id:
                query += " AND entidad_id = ?"
                params.append(self._uuid_a_bytes(entidad_id))
            
            query += " ORDER BY fecha DESC LIMIT ?"
            params.append(limite)
            
            rows = conn.execute(query, params).fetchall()
            return [self._row_a_evento(r) for r in rows]
    
    def _uuid_a_bytes(self, uuid_obj: UUID) -> bytes:
        return uuid_obj.bytes_le
    
    def _bytes_a_uuid(self, data: bytes) -> UUID:
        return UUID(bytes_le=data)
    
    def _row_a_evento(self, row) -> "Evento":
        from uuid import UUID
        from datetime import datetime
        from .modelos import Evento
        
        return Evento(
            id=UUID(bytes_le=row["id"]),
            tipo_evento=row["tipo_evento"],
            origen_base=row["origen_base"],
            entidad_tipo=row["entidad_tipo"],
            entidad_id=UUID(bytes_le=row["entidad_id"]),
            version_entidad=row["version_entidad"],
            accion=row["accion"],
            actor_tipo=row["actor_tipo"],
            actor_id=UUID(bytes_le=row["actor_id"]) if row["actor_id"] else None,
            cambios=json.loads(row["cambios_json"]),
            metadata=json.loads(row["metadata_json"]),
            hash_evento=row["hash_evento"],
            fecha=datetime.fromisoformat(row["fecha"]),
            procesado=bool(row["procesado"]),
        )


def crear_evento(
    origen_base: str,
    entidad_tipo: str,
    entidad_id: UUID,
    version_entidad: int,
    accion: str,
    actor_tipo: str,
    actor_id: Optional[UUID],
    cambios: Dict[str, Any],
    metadata: Dict[str, Any] = None
) -> "Evento":
    """Factory para crear eventos con hash encadenado automático."""
    import hashlib
    
    evento_id = uuid7()
    fecha = datetime.now(timezone.utc)
    
    # Construir datos para hash
    hash_data = {
        "id": str(evento_id),
        "tipo_evento": "actualizacion",
        "origen_base": origen_base,
        "entidad_tipo": entidad_tipo,
        "entidad_id": str(entidad_id),
        "version_entidad": version_entidad,
        "accion": accion,
        "actor_tipo": actor_tipo,
        "actor_id": str(actor_id) if actor_id else None,
        "cambios": cambios,
        "metadata": metadata or {},
        "fecha": fecha.isoformat(),
    }
    
    hash_data = json.dumps(hash_data, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    hash_evento = hashlib.sha256(hash_data.encode("utf-8")).hexdigest()
    
    return Evento(
        id=uuid7(),
        tipo_evento="actualizacion",
        origen_base=origen_base,
        entidad_tipo=entidad_tipo,
        entidad_id=entidad_id,
        version_entidad=version_entidad,
        accion=accion,
        actor_tipo=actor_tipo,
        actor_id=actor_id,
        cambios=cambios,
        metadata=metadata or {},
        hash_evento=hash_evento,
        fecha=fecha,
    )
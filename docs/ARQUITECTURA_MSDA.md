# Arquitectura — Anexo: Motor MSDA (Especificación de implementación)

> Anexo extraído de [ARQUITECTURA.md](ARQUITECTURA.md) (sección 15) para mantener
> ambos documentos cohesivos y navegables.

## 15. Motor MSDA — Especificación de implementación

### 15.1 `norma/msda/modelos.py` — Dataclasses tipadas

```python
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Optional
from uuid import UUID

class TipoEvento(str, Enum):
    CREACION = "creacion"
    ACTUALIZACION = "actualizacion"
    ELIMINACION = "eliminacion"
    CAMBIO_ESTADO = "cambio_estado"
    EVALUACION = "evaluacion"
    APROBACION = "aprobacion"
    PAQUETE_APLICADO = "paquete_aplicado"

class EstadoSincronizacion(str, Enum):
    PENDIENTE = "pendiente"
    EN_PROCESO = "en_proceso"
    COMPLETADO = "completado"
    COMPLETADO_CON_ADVERTENCIAS = "completado_con_advertencias"
    REQUIERE_APROBACION = "requiere_aprobacion"
    FALLIDO = "fallido"
    BLOQUEADO = "bloqueado"

class TipoAccion(str, Enum):
    RECALCULAR_APLICABILIDAD = "recalcular_aplicabilidad"
    INVALIDAR_BATERIAS = "invalidar_baterias"
    REGENERAR_DOCUMENTO = "regenerar_documento"
    NOTIFICAR_PROYECTOS = "notificar_proyectos"
    CREAR_TAREA_REVISION = "crear_tarea_revision"
    MARCAR_EVALUACION_DESACTUALIZADA = "marcar_evaluacion_desactualizada"
    INVALIDAR_INDICES_CONOCIMIENTO = "invalidar_indices_conocimiento"
    SOLICITAR_APROBACION = "solicitar_aprobacion"

@dataclass
class Evento:
    id: UUID
    tipo_evento: str
    origen_base: str
    entidad_tipo: str
    entidad_id: UUID
    version_entidad: int
    accion: str
    actor_tipo: str
    actor_id: Optional[UUID]
    cambios: dict
    metadata: dict
    hash_evento: str
    fecha: datetime
    procesado: bool = False
    fecha_procesado: Optional[datetime] = None

@dataclass
class ReglaAutomatizacion:
    id: UUID
    identificador: str
    version: int
    nombre: str
    descripcion: str
    evento_origen: str
    condiciones: dict  # JSONLogic
    dependencias: list[UUID]
    acciones: list[dict]
    prioridad: int
    criticidad: str
    reversible: bool
    requiere_aprobacion: bool
    validacion: dict
    estado: str
    version_regla: int

@dataclass
class AccionRegla:
    id: UUID
    regla_id: UUID
    orden: int
    tipo_accion: TipoAccion
    parametros: dict
    condicion: dict
    reversible: bool
    accion_compensatoria: Optional[dict]
    requiere_aprobacion: bool
    timeout_segundos: int
    estado: str

@dataclass
class EjecucionAutomatizacion:
    id: UUID
    regla_id: UUID
    evento_id: UUID
    estado: str
    accion_actual_id: Optional[UUID]
    acciones_completadas: list[UUID]
    advertencias: list[str]
    error_mensaje: Optional[str]
    fecha_inicio: datetime
    fecha_fin: Optional[datetime] = None
    duracion_ms: Optional[int] = None

@dataclass
class TareaPendiente:
    id: UUID
    tipo: str
    prioridad: int
    payload: dict
    regla_id: Optional[UUID]
    evento_id: Optional[UUID]
    intentos: int
    max_intentos: int
    estado: str
    fecha_creacion: datetime
    fecha_programada: Optional[datetime] = None
    fecha_inicio: Optional[datetime] = None
    fecha_fin: Optional[datetime] = None
    error_mensaje: Optional[str] = None
```

### 6.2 `eventos.py` — EventStore + TransactionalOutbox

```python
# norma/msda/eventos.py
from __future__ import annotations
import json
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Optional
from uuid import UUID, uuid7

from .modelos import Evento, TipoEvento, EstadoSincronizacion

class EventStore:
    """Gestión de eventos y Transactional Outbox por base de datos."""
    
    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)
        self._lock = threading.RLock()
        self._init_schema()
    
    def _init_schema(self):
        """Crea tabla outbox si no existe."""
        with self._conexion() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS outbox (
                    id BLOB PRIMARY KEY,
                    evento_json TEXT NOT NULL,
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
            conn.commit()
    
    @contextmanager
    def _conexion(self):
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
    
    def emitir(self, evento: Evento) -> None:
        """Inserta evento en outbox dentro de transacción del llamador."""
        # El llamador debe pasarnos su conexión activa
        raise NotImplementedError("Usar emitir_en_transaccion(conexion, evento)")
    
    def emitir_en_transaccion(self, conn: sqlite3.Connection, evento: Evento) -> None:
        """Inserta en outbox dentro de transacción existente."""
        conn.execute("""
            INSERT INTO outbox (id, evento_json, fecha_creacion)
            VALUES (?, ?, ?)
        """, (
            evento.id.bytes_le,
            json.dumps(self._evento_a_dict(evento), ensure_ascii=False),
            evento.fecha.isoformat()
        ))
    
    def _evento_a_dict(self, e: Evento) -> dict:
        return {
            "id": str(e.id),
            "tipo_evento": e.tipo_evento,
            "origen_base": e.origen_base,
            "entidad_tipo": e.entidad_tipo,
            "entidad_id": str(e.entidad_id),
            "version_entidad": e.version_entidad,
            "accion": e.accion,
            "actor_tipo": e.actor_tipo,
            "actor_id": str(e.actor_id) if e.actor_id else None,
            "cambios": e.cambios,
            "metadata": e.metadata,
            "hash_evento": e.hash_evento,
            "fecha": e.fecha.isoformat()
        }
    
    def obtener_pendientes(self, limite: int = 100) -> list[Evento]:
        with self._conexion() as conn:
            rows = conn.execute(
                "SELECT evento_json FROM outbox WHERE procesado = 0 ORDER BY fecha_creacion LIMIT ?",
                (limite,)
            ).fetchall()
            return [json.loads(r["evento_json"]) for r in rows]
    
    def marcar_procesado(self, evento_id: bytes, exito: bool, error: str = "") -> None:
        with self._conexion() as conn:
            if exito:
                conn.execute(
                    "UPDATE outbox SET procesado = 1, fecha_procesado = ? WHERE id = ?",
                    (datetime.utcnow().isoformat(), evento_id)
                )
            else:
                conn.execute(
                    "UPDATE outbox SET intentos = intentos + 1, error_mensaje = ? WHERE id = ?",
                    (str(e), evento_id)
                )
            conn.commit()
    
    def limpiar_procesados(self, dias: int = 30) -> int:
        with self._conexion() as conn:
            cursor = conn.execute(
                "DELETE FROM outbox WHERE procesado = 1 AND fecha_procesado < datetime('now', ?)",
                (f"-{dias} days",)
            )
            return cursor.rowcount
```

### 6.3 `reglas.py` — RuleEngine + DAG Validation

```python
# norma/msda/reglas.py
from __future__ import annotations
import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional
from uuid import UUID
import jsonlogic

from .modelos import ReglaAutomatizacion, AccionRegla, TipoAccion

class RuleEngine:
    """Motor de reglas: evalúa condiciones, resuelve dependencias, detecta ciclos."""
    
    def __init__(self, db_automatizacion: Path):
        self.db_path = Path(db_automatizacion)
        self._init_schema()
    
    def _init_schema(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("PRAGMA foreign_keys = ON")
            # Tablas ya creadas por migración 09_automatizacion.sql
    
    def cargar_reglas_activas(self) -> list[dict]:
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
            return [dict(r) for r in rows]
    
    def evaluar_condiciones(self, regla: dict, evento: dict, contexto: dict) -> bool:
        """Evalúa JSONLogic condiciones contra evento + contexto."""
        condiciones = regla.get("condiciones_json")
        if not condiciones:
            return True
        try:
            ctx = {"evento": evento, "contexto": contexto}
            return jsonlogic.jsonLogic(json.loads(condiciones), ctx)
        except Exception:
            return False
    
    def obtener_acciones(self, regla_id: UUID) -> list[AccionRegla]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("""
                SELECT * FROM accion_regla WHERE regla_id = ? ORDER BY orden
            """, (str(regla_id),)).fetchall()
            return [self._row_a_accion(r) for r in rows]
    
    def _row_a_accion(self, row) -> dict:
        return {
            "id": UUID(bytes_le=row["id"]),
            "orden": row["orden"],
            "tipo_accion": row["tipo_accion"],
            "parametros": json.loads(row["parametros_json"] or "{}"),
            "condicion": json.loads(row["condicion_json"] or "{}"),
            "reversible": bool(row["reversible"]),
            "compensacion": json.loads(row["accion_compensatoria_json"] or "{}"),
            "requiere_aprobacion": bool(row["requiere_aprobacion"]),
            "timeout_segundos": row["timeout_segundos"]
        }
    
    def validar_dag(self, reglas: list[dict]) -> tuple[bool, list[str]]:
        """Valida que el grafo de dependencias no tiene ciclos."""
        # Kahn's algorithm
        grafo = {r["id"]: set(json.loads(r["dependencias_json"] or "[]")) for r in reglas}
        indegree = {nid: 0 for nid in grafo}
        for nid, deps in grafo.items():
            for dep in deps:
                if dep in indegree:
                    indegree[dep] += 1
        
        cola = [nid for nid, deg in indegree.items() if deg == 0]
        ordenados = []
        
        while cola:
            nid = cola.pop()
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
```

### 6.3 `planificador.py` — Planificador topológico

```python
# norma/msda/planificador.py
from __future__ import annotations
from dataclasses import dataclass
from typing import Any
from uuid import UUID

@dataclass
class PlanEjecucion:
    regla_id: str
    acciones: list[dict]  # Acciones en orden de ejecución
    dependencias_resueltas: list[str]  # IDs reglas precedentes completadas

class Planificador:
    """Calcula orden de ejecución respetando dependencias y prioridades."""
    
    def __init__(self, rule_engine):
        self.rule_engine = rule_engine
    
    def planificar(self, reglas_activadas: list[dict]) -> list[dict]:
        """Devuelve lista de reglas en orden de ejecución."""
        # Ya vienen ordenadas por prioridad del RuleEngine
        # Aquí resolvemos dependencias entre las activadas
        ids_activados = {r["id"] for r in reglas_activadas}
        
        # Filtrar dependencias solo a reglas también activadas
        for r in reglas_activadas:
            deps = json.loads(r.get("dependencias_json", "[]"))
            r["_deps_filtradas"] = [d for d in deps if d in ids_activados]
        
        # Kahn's algorithm
        grafo = {r["id"]: set(r["_deps_filtradas"]) for r in reglas_activadas}
        indegree = {nid: len(deps) for nid, deps in grafo.items()}
        
        cola = [nid for nid, deg in indegree.items() if deg == 0]
        resultado = []
        
        while cola:
            # Prioridad: menor número = mayor prioridad
            cola.sort(key=lambda nid: next(r["prioridad"] for r in reglas_activadas if r["id"] == nid))
            nid = cola.pop(0)
            regla = next(r for r in reglas_activadas if r["id"] == nid)
            resultado.append(regla)
            
            for otro, deps in grafo.items():
                if nid in deps:
                    indegree[otro] -= 1
                    if indegree[otro] == 0:
                        cola.append(otro)
        
        if len(resultado) != len(reglas_activadas):
            # Ciclo (no debería pasar si RuleEngine validó)
            raise RuntimeError("Ciclo detectado en planificación")
        
        return resultado
```

### 6.4 `ejecutor.py` — ActionExecutor

```python
# norma/msda/ejecutor.py
from __future__ import annotations
import sqlite3
import json
import importlib
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Optional
from uuid import UUID

from .modelos import EjecucionAutomatizacion, AccionRegla, TipoAccion, EstadoSincronizacion

VERIFICADORES_AUTORIZADOS = {
    "CTRL_IA_001": "norma.analyzers.security:auditar_ia_security",
    "CTRL_SEC_001": "norma.analyzers.security:auditar_seguridad",
    "CTRL_DOC_001": "norma.analyzers.documentation:auditar_documentacion",
    "CTRL_COD_001": "norma.analyzers.duplicacion:auditar_codigo",
    "CTRL_DOC_AFI_001": "norma.analyzers.documentation:_afirmaciones",
    # ... más verificadores según se registren
}

class ActionExecutor:
    """Ejecuta acciones de automatización con transacciones, idempotencia y compensaciones."""
    
    def __init__(self, bases_datos: dict[str, Path], registro_verificadores: dict[str, str] = None):
        self.bases = {k: Path(v) for k, v in bases_datos.items()}
        self.verificadores = registro_verificadores or VERIFICADORES_AUTORIZADOS
    
    @contextmanager
    def _transaccion(self, base_key: str):
        conn = sqlite3.connect(self.bases[base_key], check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
    
    def ejecutar_accion(self, accion: dict, contexto: dict) -> tuple[bool, str, dict]:
        """Ejecuta una acción individual. Retorna (exito, mensaje, resultado)."""
        tipo = accion["tipo_accion"]
        params = accion.get("parametros", {})
        condicion = accion.get("condicion", {})
        
        # Evaluar condición si existe
        if condicion and not self._eval_jsonlogic(condicion, contexto):
            return True, "Condición no cumplida, acción omitida", {"omitida": True}
        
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
            else:
                return False, f"Acción no reconocida: {tipo}", {}
        except Exception as e:
            return False, f"Error ejecutando {tipo}: {e}", {"error": str(e)}
    
    def _eval_jsonlogic(self, condicion: dict, contexto: dict) -> bool:
        import jsonlogic
        try:
            return jsonlogic.jsonLogic(condicion, {"contexto": contexto})
        except Exception:
            return False
    
    def _recalcular_aplicabilidad(self, params: dict, ctx: dict) -> tuple[bool, str, dict]:
        # Implementación: invoca MotorAplicabilidad para proyectos afectados
        return True, "Aplicabilidad recalculada", {"proyectos_actualizados": 0}
    
    def _invalidar_baterias(self, params: dict, ctx: dict) -> tuple[bool, str, dict]:
        # Marca baterías afectadas como 'obsoleta' o 'pendiente_revision'
        return True, "Baterías invalidadas", {"baterias_invalidadas": 0}
    
    def _regenerar_documento(self, params: dict, ctx: dict) -> tuple[bool, str, dict]:
        # Invoca generador documental
        return True, "Documento regenerado", {}
    
    def _notificar_proyectos(self, params: dict, ctx: dict) -> tuple[bool, str, dict]:
        # Crea tareas de revisión en proyectos afectados
        return True, "Notificaciones enviadas", {"proyectos_notificados": 0}
    
    def _crear_tarea_revision(self, params: dict, ctx: dict) -> tuple[bool, str, dict]:
        # Inserta en tarea_pendiente tipo 'revision'
        return True, "Tarea de revisión creada", {"tarea_id": "uuid"}
    
    def _marcar_desactualizada(self, params: dict, ctx: dict) -> tuple[bool, str, dict]:
        # Marca evaluaciones como desactualizadas
        return True, "Evaluaciones marcadas", {"evaluaciones_marcadas": 0}
    
    def _invalidar_indices(self, params: dict, ctx: dict) -> tuple[bool, str, dict]:
        # Marca índices conocimiento como obsoletos
        return True, "Índices invalidados", {"indices_invalidadados": 0}
    
    def _solicitar_aprobacion(self, params: dict, ctx: dict) -> tuple[bool, str, dict]:
        # Crea registro en tabla aprobacion, cambia estado a REQUIERE_APROBACION
        return True, "Aprobación solicitada", {"aprobacion_id": "uuid"}
```

### 6.5 `recuperacion.py` — Retry + Compensaciones

```python
# norma/msda/recuperacion.py
from __future__ import annotations
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

class GestorRecuperacion:
    """Gestiona reintentos, dead letter, compensaciones y dead letter queue."""
    
    def __init__(self, db_automatizacion: Path):
        self.db_path = Path(db_automatizacion)
    
    def reintentar_tarea(self, tarea_id: str, max_intentos: int = 3) -> bool:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            tarea = conn.execute("SELECT * FROM tarea_pendiente WHERE id = ?", (tarea_id,)).fetchone()
            if not tarea or tarea["intentos"] >= tarea["max_intentos"]:
                return False
            
            # Incrementar contador y reencolar
            conn.execute(
                "UPDATE tarea_pendiente SET intentos = intentos + 1, estado = 'pendiente', fecha_programada = ? WHERE id = ?",
                (datetime.utcnow().isoformat(), tarea["id"])
            )
            conn.commit()
            return True
    
    def enviar_dead_letter(self, tarea_id: str, error: str) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "UPDATE tarea_pendiente SET estado = 'fallida', error_mensaje = ? WHERE id = ?",
                (error, tarea_id)
            )
            # Registrar en dead letter log
            conn.execute("""
                INSERT INTO dead_letter (tarea_id, error, fecha, payload_json)
                SELECT id, ?, ?, payload_json FROM tarea_pendiente WHERE id = ?
            """, (error, datetime.utcnow().isoformat(), tarea_id))
    
    def ejecutar_compensacion(self, accion_compensatoria: dict, contexto: dict) -> bool:
        """Ejecuta acción compensatoria definida en la regla."""
        # Similar a ActionExecutor pero para acción compensatoria
        # Retorna True si compensación exitosa
        return True
    
    def limpiar_dead_letter(self, dias: int = 90) -> int:
        # Limpia entradas antiguas de dead letter
        pass
```

### 6.6 `validacion.py` — Validador consistencia cross-BD

```python
# norma/msda/validacion.py
from __future__ import annotations
import sqlite3
from pathlib import Path
from typing import Any
from uuid import UUID

class ValidadorConsistencia:
    """Valida integridad referencial cross-BD y consistencia de snapshots."""
    
    def __init__(self, bases: dict[str, Path]):
        self.bases = {k: Path(v) for k, v in bases.items()}
    
    def validar_integridad_referencial(self) -> list[str]:
        """Verifica que referencias cross-BD son válidas."""
        errores = []
        # Ejemplos:
        # - obligacion_id en aplicabilidad existe en catalogo.obligacion
        # - proyecto_id en evidencia existe en proyectos.proyecto
        # - regla_id en accion_regla existe en regla_automatizacion
        return errores
    
    def validar_snapshot_catalogo(self, version_catalogo: str) -> bool:
        """Verifica que snapshot catálogo coincide con hash registrado."""
        pass
    
    def validar_estado_sincronizacion(self) -> list[str]:
        """Verifica que no hay eventos pendientes antiguos ni tareas bloqueadas."""
        alertas = []
        # Eventos en outbox > 1 hora sin procesar
        # Tareas pendientes > 24h en EN_PROCESO
        # Ejecuciones en EN_PROCESO > 1 hora
        return alertas
    
    def generar_reporte_consistencia(self) -> dict:
        return {
            "errores_integridad": self.validar_integridad_referencial(),
            "alertas_sincronizacion": self.validar_estado_sincronizacion(),
            "timestamp": datetime.utcnow().isoformat()
        }
```

### 6.7 `motor.py` — Fachada MSDA

```python
# norma/msda/motor.py
from __future__ import annotations
from datetime import datetime
from pathlib import Path
from typing import Any, Optional
from uuid import UUID, uuid7

from .eventos import EventStore
from .reglas import RuleEngine
from .planificador import Planificador
from .ejecutor import ActionExecutor
from .recuperacion import GestorRecuperacion
from .validacion import ValidadorConsistencia
from .modelos import Evento, Evento, EstadoSincronizacion, TipoEvento

class MSDA:
    """Motor de Sincronización, Dependencias y Automatización — Fachada principal."""
    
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
        
        # Componentes
        self.event_store = EventStore(self.bases["automatizacion"])
        self.rule_engine = RuleEngine(self.bases["automatizacion"])
        self.planificador = Planificador(self.rule_engine)
        self.ejecutor = ActionExecutor(self.bases)
        self.recuperacion = GestorRecuperacion(self.bases["automatizacion"])
        self.validador = ValidadorConsistencia(self.bases)
        
        # Inicializar schemas
        for store in [self.event_store]:
            # Tablas outbox ya creadas en EventStore.__init__
            pass
    
    def emitir_evento(self, origen_base: str, entidad_tipo: str, entidad_id: str,
                      version: int, accion: str, actor_tipo: str,
                      actor_id: str, cambios: dict, metadata: dict = None) -> str:
        """Crea y emite evento, registra en outbox de BD origen."""
        evento_id = uuid7()
        hash_evento = self._hash_evento(evento_id, accion, datetime.utcnow().isoformat())
        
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
            fecha=datetime.utcnow()
        )
        
        # Escribir en outbox de la BD origen (misma transacción que modificación)
        # NOTA: El llamador debe pasarnos la conexión de la BD origen
        # Aquí solo construimos el evento; el llamador inserta en outbox
        return str(evento_id)
    
    def _hash_evento(self, evento_id: UUID, accion: str, timestamp: str) -> str:
        import hashlib
        data = f"{evento_id}{accion}{timestamp}".encode()
        return hashlib.sha256(data).hexdigest()
    
    def procesar_eventos_pendientes(self, limite: int = 50) -> dict:
        """Procesa eventos pendientes en outbox de automatización."""
        eventos = self.event_store.obtener_pendientes(limite)
        resultados = {"procesados": 0, "fallidos": 0, "advertencias": 0}
        
        for evento_dict in eventos:
            # Reconstruir evento
            evento = self._dict_a_evento(evento_dict)
            
            # RuleEngine: qué reglas activar
            reglas_activadas = self.rule_engine.evaluar(evento)
            if not reglas_activadas:
                self.event_store.marcar_procesado(evento.id.bytes_le, True)
                resultados["procesados"] += 1
                continue
            
            # Validar DAG
            ok, errores = self.rule_engine.validar_dag(reglas_activadas)
            if not ok:
                # Marcar evento fallido, registrar incidencia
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
    
    def _ejecutar_regla(self, regla: dict, evento: Evento) -> dict:
        # Crear registro ejecucion
        # Planificar acciones
        # Ejecutar cada acción via ActionExecutor
        # Manejar aprobaciones, compensaciones, reintentos
        return {"exito": True, "acciones_completadas": []}
    
    def procesar_tareas_pendientes(self, limite: int = 20) -> int:
        """Procesa cola de tareas pendientes (reintentos, aprobaciones, compensaciones)."""
        return 0
    
    def validar_consistencia_global(self) -> dict:
        return self.validador.generar_reporte_consistencia()
    
    def _dict_a_evento(self, d: dict) -> Evento:
        from uuid import UUID
        from datetime import datetime
        return Evento(
            id=UUID(d["id"]),
            tipo_evento=d["tipo_evento"],
            origen_base=d["origen_base"],
            entidad_tipo=d["entidad_tipo"],
            entidad_id=UUID(d["entidad_id"]),
            version_entidad=d["version_entidad"],
            accion=d["accion"],
            actor_tipo=d["actor_tipo"],
            actor_id=UUID(d["actor_id"]) if d.get("actor_id") else None,
            cambios=d["cambios"],
            metadata=d["metadata"],
            hash_evento=d["hash_evento"],
            fecha=datetime.fromisoformat(d["fecha"])
        )
```

---


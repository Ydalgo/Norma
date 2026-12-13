# norma/msda/modelos.py
"""
Modelos de datos tipados para el MSDA (Motor de Sincronización, Dependencias y Automatización).
"""

from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import UUID, uuid4
import json
import os
import time
import struct


def uuid7() -> UUID:
    """Genera UUIDv7 (timestamp + random) compatible con Python 3.12+.
    
    UUIDv7 = timestamp (48 bits) + version (4 bits) + variant (2 bits) + random (74 bits)
    """
    # Timestamp en milisegundos (48 bits)
    ts_ms = int(time.time() * 1000)
    ts_bytes = struct.pack('>Q', ts_ms)[2:]  # 6 bytes (48 bits)
    
    # Version (4 bits) + variant (2 bits) + random (74 bits)
    # Version 7 = 0b0111, Variant 10 = 0b10
    rand_bytes = os.urandom(10)  # 10 bytes = 80 bits
    # Set version (bits 4-7 of byte 6) = 7 (0111)
    # Set variant (bits 6-7 of byte 8) = 10 (RFC 4122)
    rand_bytes = bytearray(os.urandom(10))
    rand_bytes[0] = (rand_bytes[0] & 0x0F) | 0x70  # version 7
    rand_bytes[1] = (rand_bytes[1] & 0x3F) | 0x80  # variant 10
    
    return UUID(bytes=ts_bytes + bytes(rand_bytes))


# Fallback para uuid4 si uuid7 falla
def uuid7_fallback() -> UUID:
    return uuid4()


class TipoEvento(str, Enum):
    """Tipos de eventos que pueden activar automatizaciones."""
    CREACION = "creacion"
    ACTUALIZACION = "actualizacion"
    ELIMINACION = "eliminacion"
    CAMBIO_ESTADO = "cambio_estado"
    EVALUACION = "evaluacion"
    APROBACION = "aprobacion"
    PAQUETE_APLICADO = "paquete_aplicado"
    CONFIGURACION_CAMBIADA = "configuracion_cambiada"
    CLAVE_ROTADA = "clave_rotada"
    CERTIFICADO_EXPIRADO = "certificado_expirado"
    INCIDENCIA_SEGURIDAD = "incidencia_seguridad"
    ACCESO = "acceso"
    GENERACION = "generacion"


class EstadoSincronizacion(str, Enum):
    """Estados de sincronización de eventos y automatizaciones."""
    PENDIENTE = "pendiente"
    EN_PROCESO = "en_proceso"
    COMPLETADO = "completado"
    COMPLETADO_CON_ADVERTENCIAS = "completado_con_advertencias"
    REQUIERE_APROBACION = "requiere_aprobacion"
    FALLIDO = "fallido"
    BLOQUEADO = "bloqueado"


class TipoAccion(str, Enum):
    """Tipos de acciones que puede ejecutar el MSDA."""
    RECALCULAR_APLICABILIDAD = "recalcular_aplicabilidad"
    INVALIDAR_BATERIAS = "invalidar_baterias"
    REGENERAR_DOCUMENTO = "regenerar_documento"
    NOTIFICAR_PROYECTOS = "notificar_proyectos"
    CREAR_TAREA_REVISION = "crear_tarea_revision"
    MARCAR_EVALUACION_DESACTUALIZADA = "marcar_evaluacion_desactualizada"
    INVALIDAR_INDICES_CONOCIMIENTO = "invalidar_indices_conocimiento"
    SOLICITAR_APROBACION = "solicitar_aprobacion"
    EJECUTAR_VERIFICADOR = "ejecutar_verificador"
    GENERAR_ARTEFACTO = "generar_artefacto"
    APLICAR_PAQUETE = "aplicar_paquete"
    ROTAR_CLAVE = "rotar_clave"
    REVOCAR_CERTIFICADO = "revocar_certificado"
    CREAR_INCIDENCIA = "crear_incidencia"
    NOTIFICAR_RESPONSABLE = "notificar_responsable"
    ACTUALIZAR_INDICES = "actualizar_indices"
    LIMPIAR_OUTBOX = "limpiar_outbox"
    VERIFICAR_INTEGRIDAD = "verificar_integridad"


@dataclass
class Evento:
    """Evento del sistema que puede activar automatizaciones."""
    id: UUID
    tipo_evento: str
    origen_base: str
    entidad_tipo: str
    entidad_id: UUID
    version_entidad: int
    accion: str
    actor_tipo: str
    actor_id: Optional[UUID]
    cambios: Dict[str, Any]
    metadata: Dict[str, Any]
    hash_evento: str
    fecha: datetime
    procesado: bool = False
    fecha_procesado: Optional[datetime] = None
    intentos: int = 0
    max_intentos: int = 5
    error_mensaje: Optional[str] = None

    def to_dict(self) -> dict:
        """Convierte a diccionario serializable."""
        return {
            "id": str(self.id),
            "tipo_evento": self.tipo_evento,
            "origen_base": self.origen_base,
            "entidad_tipo": self.entidad_tipo,
            "entidad_id": str(self.entidad_id),
            "version_entidad": self.version_entidad,
            "accion": self.accion,
            "actor_tipo": self.actor_tipo,
            "actor_id": str(self.actor_id) if self.actor_id else None,
            "cambios": self.cambios,
            "metadata": self.metadata,
            "hash_evento": self.hash_evento,
            "fecha": self.fecha.isoformat(),
            "procesado": self.procesado,
            "fecha_procesado": self.fecha_procesado.isoformat() if self.fecha_procesado else None,
            "intentos": self.intentos,
            "max_intentos": self.max_intentos,
            "error_mensaje": self.error_mensaje,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Evento":
        """Crea Evento desde diccionario."""
        from uuid import UUID
        from datetime import datetime
        return cls(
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


@dataclass
class ReglaAutomatizacion:
    """Regla de automatización declarativa."""
    id: UUID
    identificador: str
    version: int
    nombre: str
    descripcion: str
    evento_origen: str
    condiciones: Dict[str, Any]  # JSONLogic
    dependencias: List[UUID]
    acciones: List[Dict[str, Any]]
    prioridad: int
    criticidad: str
    reversible: bool
    requiere_aprobacion: bool
    validacion: Dict[str, Any]
    estado: str
    version_regla: int

    def to_dict(self) -> dict:
        return {
            "id": str(self.id),
            "identificador": self.identificador,
            "version": self.version,
            "nombre": self.nombre,
            "descripcion": self.descripcion,
            "evento_origen": self.evento_origen,
            "condiciones": self.condiciones,
            "dependencias": [str(d) for d in self.dependencias],
            "acciones": self.acciones,
            "prioridad": self.prioridad,
            "criticidad": self.criticidad,
            "reversible": self.reversible,
            "requiere_aprobacion": self.requiere_aprobacion,
            "validacion": self.validacion,
            "estado": self.estado,
            "version_regla": self.version_regla,
        }


@dataclass
class AccionRegla:
    """Acción individual dentro de una regla de automatización."""
    id: UUID
    regla_id: UUID
    orden: int
    tipo_accion: str
    parametros: Dict[str, Any]
    condicion: Dict[str, Any]
    reversible: bool
    accion_compensatoria: Optional[Dict[str, Any]]
    requiere_aprobacion: bool
    timeout_segundos: int
    estado: str

    def to_dict(self) -> dict:
        return {
            "id": str(self.id),
            "regla_id": str(self.regla_id),
            "orden": self.orden,
            "tipo_accion": self.tipo_accion,
            "parametros": self.parametros,
            "condicion": self.condicion,
            "reversible": self.reversible,
            "accion_compensatoria": self.accion_compensatoria,
            "requiere_aprobacion": self.requiere_aprobacion,
            "timeout_segundos": self.timeout_segundos,
            "estado": self.estado,
        }


@dataclass
class EjecucionAutomatizacion:
    """Registro de ejecución de una regla de automatización."""
    id: UUID
    regla_id: UUID
    evento_id: UUID
    estado: str
    accion_actual_id: Optional[UUID]
    acciones_completadas: List[UUID]
    advertencias: List[str]
    error_mensaje: Optional[str]
    fecha_inicio: datetime
    fecha_fin: Optional[datetime] = None
    duracion_ms: Optional[int] = None

    def to_dict(self) -> dict:
        return {
            "id": str(self.id),
            "regla_id": str(self.regla_id),
            "evento_id": str(self.evento_id),
            "estado": self.estado,
            "accion_actual_id": str(self.accion_actual_id) if self.accion_actual_id else None,
            "acciones_completadas": [str(a) for a in self.acciones_completadas],
            "advertencias": self.advertencias,
            "error_mensaje": self.error_mensaje,
            "fecha_inicio": self.fecha_inicio.isoformat(),
            "fecha_fin": self.fecha_fin.isoformat() if self.fecha_fin else None,
            "duracion_ms": self.duracion_ms,
        }


@dataclass
class TareaPendiente:
    """Tarea en cola de trabajo del MSDA."""
    id: UUID
    tipo: str
    prioridad: int
    payload: Dict[str, Any]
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

    def to_dict(self) -> dict:
        return {
            "id": str(self.id),
            "tipo": self.tipo,
            "prioridad": self.prioridad,
            "payload": self.payload,
            "regla_id": str(self.regla_id) if self.regla_id else None,
            "evento_id": str(self.evento_id) if self.evento_id else None,
            "intentos": self.intentos,
            "max_intentos": self.max_intentos,
            "estado": self.estado,
            "fecha_creacion": self.fecha_creacion.isoformat(),
            "fecha_programada": self.fecha_programada.isoformat() if self.fecha_programada else None,
            "fecha_inicio": self.fecha_inicio.isoformat() if self.fecha_inicio else None,
            "fecha_fin": self.fecha_fin.isoformat() if self.fecha_fin else None,
            "error_mensaje": self.error_mensaje,
        }


@dataclass
class Aprobacion:
    """Registro de aprobación humana."""
    id: UUID
    tarea_id: UUID
    aprobador_id: UUID
    decision: str  # 'aprobado' | 'rechazado' | 'solicita_cambios' | 'delegado'
    justificacion: str
    condiciones_json: str
    fecha_solicitud: datetime
    fecha_decision: Optional[datetime] = None
    fecha_expiracion: Optional[datetime] = None
    delegado_a: Optional[UUID] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "id": str(self.id),
            "tarea_id": str(self.tarea_id),
            "aprobador_id": str(self.aprobador_id),
            "decision": self.decision,
            "justificacion": self.justificacion,
            "condiciones_json": self.condiciones_json,
            "fecha_solicitud": self.fecha_solicitud.isoformat(),
            "fecha_decision": self.fecha_decision.isoformat() if self.fecha_decision else None,
            "fecha_expiracion": self.fecha_expiracion.isoformat() if self.fecha_expiracion else None,
            "delegado_a": str(self.delegado_a) if self.delegado_a else None,
            "metadata": self.metadata,
        }


@dataclass
class Validacion:
    """Resultado de validación post-ejecución."""
    id: UUID
    ejecucion_id: UUID
    tipo_validacion: str
    parametros: Dict[str, Any]
    estado: str
    resultado: Dict[str, Any]
    fecha: datetime = field(default_factory=datetime.utcnow)

    def to_dict(self) -> dict:
        return {
            "id": str(self.id),
            "ejecucion_id": str(self.ejecucion_id),
            "tipo_validacion": self.tipo_validacion,
            "parametros": self.parametros,
            "estado": self.estado,
            "resultado": self.resultado,
            "fecha": self.fecha.isoformat(),
        }


@dataclass
class IncidenciaAutomatizacion:
    """Incidencia detectada durante automatización."""
    id: UUID
    ejecucion_id: UUID
    tipo: str
    severidad: str
    descripcion: str
    datos: Dict[str, Any]
    estado: str
    fecha_creacion: datetime = field(default_factory=datetime.utcnow)
    fecha_resolucion: Optional[datetime] = None
    resuelto_por: Optional[UUID] = None
    resolucion: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "id": str(self.id),
            "ejecucion_id": str(self.ejecucion_id),
            "tipo": self.tipo,
            "severidad": self.severidad,
            "descripcion": self.descripcion,
            "datos": self.datos,
            "estado": self.estado,
            "fecha_creacion": self.fecha_creacion.isoformat(),
            "fecha_resolucion": self.fecha_resolucion.isoformat() if self.fecha_resolucion else None,
            "resuelto_por": str(self.resuelto_por) if self.resuelto_por else None,
            "resolucion": self.resolucion,
        }


# Import al final para evitar circularidad
from dataclasses import field
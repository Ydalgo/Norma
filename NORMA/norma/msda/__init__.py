# norma/msda/__init__.py
"""
MSDA - Motor de Sincronización, Dependencias y Automatización
Componente central de la arquitectura NORMA v2.
"""

from .modelos import (
    Evento,
    TipoEvento,
    EstadoSincronizacion,
    TipoAccion,
    ReglaAutomatizacion,
    AccionRegla,
    EjecucionAutomatizacion,
    TareaPendiente,
    Aprobacion,
    Validacion,
    IncidenciaAutomatizacion,
)

from .motor import MSDA
from .eventos import EventStore, TransactionalOutbox, crear_evento
from .reglas import RuleEngine, Planificador
from .ejecutor import ActionExecutor
from .recuperacion import GestorRecuperacion
from .validacion import ValidadorConsistencia
from .outbox import EventStore, TransactionalOutbox, crear_evento

__all__ = [
    # Modelos
    "Evento",
    "TipoEvento",
    "EstadoSincronizacion",
    "TipoAccion",
    "ReglaAutomatizacion",
    "AccionRegla",
    "EjecucionAutomatizacion",
    "TareaPendiente",
    "Aprobacion",
    "Validacion",
    "IncidenciaAutomatizacion",
    # Componentes
    "MSDA",
    "EventStore",
    "TransactionalOutbox",
    "RuleEngine",
    "Planificador",
    "ActionExecutor",
    "GestorRecuperacion",
    "ValidadorConsistencia",
    "EventStore",  # duplicado intencional para compatibilidad
    "TransactionalOutbox",
    "crear_evento",
    # Funciones de utilidad
    "calcular_hash_catalogo",
    "verificar_hash_catalogo",
    "aplicar_paquete_actualizacion",
]

__version__ = "2.0.0"
__author__ = "NORMA Team"
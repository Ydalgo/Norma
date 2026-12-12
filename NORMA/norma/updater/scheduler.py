# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Programador de actualizaciones para las comprobaciones regulatorias periódicas."""

from __future__ import annotations
import threading
import time
import logging
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Optional, Callable
from enum import Enum

from .service import UpdaterService


logger = logging.getLogger(__name__)


class ScheduleFrequency(str, Enum):
    """Frecuencia de las comprobaciones programadas."""
    HOURLY = "hourly"
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    CUSTOM = "custom"


@dataclass
class ScheduledJob:
    """Una comprobación de actualizaciones programada."""
    source_id: str
    frequency: ScheduleFrequency
    custom_interval_hours: Optional[int] = None  # Para la frecuencia CUSTOM
    last_run: Optional[str] = None
    next_run: Optional[str] = None
    enabled: bool = True
    consecutive_failures: int = 0
    max_failures: int = 3

    def calculate_next_run(self, from_time: Optional[datetime] = None) -> datetime:
        """Calcula la próxima ejecución según la frecuencia."""
        base = from_time or datetime.now(timezone.utc)

        if self.frequency == ScheduleFrequency.HOURLY:
            return base + timedelta(hours=1)
        elif self.frequency == ScheduleFrequency.DAILY:
            # Ejecuta a las 3 de la mañana UTC por defecto
            next_run = base.replace(hour=3, minute=0, second=0, microsecond=0)
            if next_run <= base:
                next_run += timedelta(days=1)
            return next_run
        elif self.frequency == ScheduleFrequency.WEEKLY:
            # Ejecuta el lunes a las 3 de la mañana UTC
            days_ahead = (0 - base.weekday()) % 7  # Lunes = 0
            if days_ahead == 0 and base.hour >= 3:
                days_ahead = 7
            next_run = base.replace(hour=3, minute=0, second=0, microsecond=0) + timedelta(days=days_ahead)
            return next_run
        elif self.frequency == ScheduleFrequency.MONTHLY:
            # Ejecuta el día 1 de mes a las 3 de la mañana UTC
            if base.day == 1 and base.hour < 3:
                next_run = base.replace(hour=3, minute=0, second=0, microsecond=0)
            else:
                # Primer día del mes siguiente
                if base.month == 12:
                    next_run = base.replace(year=base.year + 1, month=1, day=1, hour=3, minute=0, second=0, microsecond=0)
                else:
                    next_run = base.replace(month=base.month + 1, day=1, hour=3, minute=0, second=0, microsecond=0)
            return next_run
        elif self.frequency == ScheduleFrequency.CUSTOM:
            hours = self.custom_interval_hours or 24
            return base + timedelta(hours=hours)

        return base + timedelta(days=1)  # Diario por defecto


class UpdateScheduler:
    """Programador de comprobaciones de actualizaciones periódicas."""

    def __init__(self, updater_service: UpdaterService, check_interval_seconds: int = 300):
        self.updater_service = updater_service
        self.check_interval = check_interval_seconds
        self.jobs: Dict[str, ScheduledJob] = {}
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._lock = threading.RLock()
        self._callbacks: List[Callable[[str, dict], None]] = []

    def add_job(
        self,
        source_id: str,
        frequency: ScheduleFrequency = ScheduleFrequency.DAILY,
        custom_interval_hours: Optional[int] = None,
    ) -> ScheduledJob:
        """Añade una tarea programada para una fuente."""
        with self._lock:
            job = ScheduledJob(
                source_id=source_id,
                frequency=frequency,
                custom_interval_hours=custom_interval_hours,
                next_run=datetime.now(timezone.utc).isoformat(),
            )
            self.jobs[source_id] = job
            return job

    def remove_job(self, source_id: str) -> bool:
        """Elimina una tarea programada."""
        with self._lock:
            if source_id in self.jobs:
                del self.jobs[source_id]
                return True
            return False

    def get_job(self, source_id: str) -> Optional[ScheduledJob]:
        """Obtiene la tarea de una fuente."""
        with self._lock:
            return self.jobs.get(source_id)

    def list_jobs(self) -> List[ScheduledJob]:
        """Lista todas las tareas programadas."""
        with self._lock:
            return list(self.jobs.values())

    def enable_job(self, source_id: str) -> bool:
        """Habilita una tarea."""
        with self._lock:
            if source_id in self.jobs:
                self.jobs[source_id].enabled = True
                return True
            return False

    def disable_job(self, source_id: str) -> bool:
        """Deshabilita una tarea."""
        with self._lock:
            if source_id in self.jobs:
                self.jobs[source_id].enabled = False
                return True
            return False

    def add_callback(self, callback: Callable[[str, dict], None]) -> None:
        """Añade una retrollamada para las notificaciones de finalización de tareas."""
        self._callbacks.append(callback)

    def _notify_callbacks(self, source_id: str, result: dict) -> None:
        """Notifica el resultado de la tarea a todas las retrollamadas."""
        for callback in self._callbacks:
            try:
                callback(source_id, result)
            except Exception as e:
                logger.error(f"Error en la retrollamada de {source_id}: {e}")

    def start(self) -> None:
        """Arranca el hilo del programador."""
        if self._thread and self._thread.is_alive():
            return

        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()
        logger.info("Programador de actualizaciones arrancado")

    def stop(self, timeout: float = 10.0) -> None:
        """Detiene el hilo del programador."""
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=timeout)
        logger.info("Programador de actualizaciones detenido")

    def _run_loop(self) -> None:
        """Bucle principal del programador."""
        while not self._stop_event.is_set():
            try:
                self._check_and_run_jobs()
            except Exception as e:
                logger.error(f"Error en el bucle del programador: {e}")

            # Duerme en incrementos pequeños para permitir una parada rápida
            for _ in range(self.check_interval // 5):
                if self._stop_event.is_set():
                    break
                time.sleep(5)

    def _check_and_run_jobs(self) -> None:
        """Comprueba las tareas y ejecuta las que estén vencidas."""
        now = datetime.now(timezone.utc)

        with self._lock:
            due_jobs = [
                (sid, job) for sid, job in self.jobs.items()
                if job.enabled and job.next_run and datetime.fromisoformat(job.next_run) <= now
            ]

        for source_id, job in due_jobs:
            if self._stop_event.is_set():
                break

            try:
                self._run_job(source_id, job)
            except Exception as e:
                logger.error(f"Error en la tarea de {source_id}: {e}")
                job.consecutive_failures += 1
                if job.consecutive_failures >= job.max_failures:
                    logger.warning(f"Se deshabilita la tarea {source_id} tras {job.max_failures} fallos")
                    job.enabled = False

    def _run_job(self, source_id: str, job: ScheduledJob) -> None:
        """Ejecuta una tarea individual."""
        logger.info(f"Ejecutando comprobación de actualizaciones programada para {source_id}")

        try:
            result = self.updater_service.check_source(source_id)

            # Actualiza el estado de la tarea
            job.last_run = datetime.now(timezone.utc).isoformat()
            job.next_run = job.calculate_next_run().isoformat()
            job.consecutive_failures = 0

            # Prepara el resultado para las retrollamadas
            result_dict = {
                "source_id": source_id,
                "checked_at": result.checked_at,
                "has_updates": result.has_updates,
                "new_instruments": result.new_instruments,
                "updated_instruments": result.updated_instruments,
                "error": result.error,
            }

            self._notify_callbacks(source_id, result_dict)

            logger.info(f"Comprobación de actualizaciones de {source_id} completada: {'con actualizaciones' if result.has_updates else 'sin actualizaciones'}")

        except Exception as e:
            job.consecutive_failures += 1
            logger.error(f"Fallo en la tarea de {source_id}: {e}")
            raise

    def run_now(self, source_id: str) -> dict:
        """Lanza manualmente la ejecución de una tarea."""
        with self._lock:
            job = self.jobs.get(source_id)
            if not job:
                return {"error": "Tarea no encontrada"}

        self._run_job(source_id, job)
        return {"status": "triggered", "source_id": source_id}

    def get_next_runs(self) -> List[Dict]:
        """Obtiene las próximas ejecuciones de todas las tareas."""
        with self._lock:
            return [
                {
                    "source_id": sid,
                    "enabled": job.enabled,
                    "next_run": job.next_run,
                    "frequency": job.frequency.value,
                    "consecutive_failures": job.consecutive_failures,
                }
                for sid, job in self.jobs.items()
            ]


def create_default_scheduler(updater_service: UpdaterService) -> UpdateScheduler:
    """Crea el programador con las tareas por defecto de las fuentes estándar."""
    scheduler = UpdateScheduler(updater_service)

    # Programación por defecto: diaria a las 3 de la mañana UTC
    default_sources = [
        ("BOE", ScheduleFrequency.DAILY),
        ("EURLEX", ScheduleFrequency.DAILY),
        ("CCNCERT", ScheduleFrequency.WEEKLY),
        ("AEPD", ScheduleFrequency.WEEKLY),
    ]

    for source_id, freq in default_sources:
        scheduler.add_job(source_id, freq)

    return scheduler

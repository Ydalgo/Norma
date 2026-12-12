# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Conectores para las fuentes regulatorias oficiales."""

from __future__ import annotations
import hashlib
import json
import re
import time
import xml.etree.ElementTree as ET
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any
from urllib.parse import urljoin, urlparse
import urllib.request
import urllib.error

from .models import (
    UpdateSource,
    SourceType,
    UpdateCheckResult,
    InstrumentChange,
    RequirementChange,
    ChangeType,
    ChangeSeverity,
)


@dataclass
class FetchResult:
    """Resultado de obtener contenido de una fuente."""
    success: bool
    content: Optional[str] = None
    content_hash: Optional[str] = None
    headers: Dict[str, str] = None
    error: Optional[str] = None
    status_code: Optional[int] = None

    def __post_init__(self):
        if self.headers is None:
            self.headers = {}


class BaseConnector(ABC):
    """Clase base para los conectores de fuentes."""

    def __init__(self, source: UpdateSource):
        self.source = source
        self.session_headers = {
            "User-Agent": "NORMA-Updater/1.0 (+https://github.com/Ydalgo/Norma)",
            **source.headers,
        }
        self.last_request_time = 0.0

    def _rate_limit(self) -> None:
        """Aplica la limitación de tasa."""
        min_interval = 1.0 / self.source.rate_limit_rps if self.source.rate_limit_rps > 0 else 0
        elapsed = time.time() - self.last_request_time
        if elapsed < min_interval:
            time.sleep(min_interval - elapsed)
        self.last_request_time = time.time()

    def _make_request(self, url: str, method: str = "GET", data: Optional[bytes] = None) -> FetchResult:
        """Realiza una petición HTTP con limitación de tasa y gestión de errores."""
        self._rate_limit()

        req = urllib.request.Request(url, data=data, method=method, headers=self.session_headers)

        try:
            with urllib.request.urlopen(req, timeout=30) as response:
                content = response.read().decode("utf-8", errors="replace")
                headers = dict(response.headers)
                return FetchResult(
                    success=True,
                    content=content,
                    content_hash=hashlib.sha256(content.encode()).hexdigest(),
                    headers=headers,
                    status_code=response.status,
                )
        except urllib.error.HTTPError as e:
            return FetchResult(
                success=False,
                error=f"HTTP {e.code}: {e.reason}",
                status_code=e.code,
            )
        except urllib.error.URLError as e:
            return FetchResult(
                success=False,
                error=f"Error de URL: {e.reason}",
            )
        except Exception as e:
            return FetchResult(
                success=False,
                error=f"Error inesperado: {e}",
            )

    @abstractmethod
    def check_updates(self) -> UpdateCheckResult:
        """Comprueba actualizaciones en la fuente."""
        pass

    @abstractmethod
    def fetch_instrument(self, instrument_id: str) -> Optional[Dict[str, Any]]:
        """Obtiene los datos completos de un instrumento."""
        pass

    def _compute_hash(self, content: str) -> str:
        """Calcula el hash SHA-256 del contenido."""
        return hashlib.sha256(content.encode()).hexdigest()


class BOEConnector(BaseConnector):
    """Conector para el Boletín Oficial del Estado (BOE)."""

    # Endpoints de la API del BOE
    SEARCH_URL = "https://www.boe.es/buscar/actuacion.php"
    DOCUMENT_URL = "https://www.boe.es/diario_boe/txt.php?id={}"
    XML_URL = "https://www.boe.es/diario_boe/xml.php?id={}"

    def check_updates(self) -> UpdateCheckResult:
        """Comprueba en el BOE instrumentos nuevos o actualizados de ciberseguridad, IA y protección de datos."""
        # Esta es una implementación simplificada
        # La implementación real usaría la API de búsqueda del BOE o sus fuentes RSS
        checked_at = datetime.now(timezone.utc).isoformat()

        # Por ahora, devuelve sin actualizaciones (pendiente de implementar)
        # La implementación real:
        # 1. Consultaría la búsqueda del BOE con las palabras clave relevantes (ENS, IA, ciberseguridad, protección de datos)
        # 2. Compararía con los instrumentos conocidos del catálogo
        # 3. Detectaría publicaciones o modificaciones nuevas

        return UpdateCheckResult(
            source_id=self.source.id,
            checked_at=checked_at,
            has_updates=False,
        )

    def fetch_instrument(self, instrument_id: str) -> Optional[Dict[str, Any]]:
        """Obtiene un instrumento del BOE por su identificador (referencia BOE)."""
        # Los identificadores del BOE tienen el formato "BOE-A-2022-7336"
        url = self.DOCUMENT_URL.format(instrument_id)
        result = self._make_request(url)

        if not result.success:
            return None

        # Analiza el contenido de texto del BOE
        # Versión simplificada: un analizador real extraería datos estructurados
        return {
            "source_id": instrument_id,
            "content": result.content,
            "content_hash": result.content_hash,
            "fetched_at": datetime.now(timezone.utc).isoformat(),
        }

    def search_by_keywords(self, keywords: List[str], date_from: Optional[str] = None) -> List[Dict]:
        """Busca en el BOE documentos que coincidan con las palabras clave."""
        # Punto de integración para la búsqueda
        return []


class EURLEXConnector(BaseConnector):
    """Conector para EUR-Lex (base de datos del derecho de la UE)."""

    BASE_URL = "https://eur-lex.europa.eu"
    SEARCH_URL = "https://eur-lex.europa.eu/search.html"
    SPARQL_ENDPOINT = "https://publications.europa.eu/webapi/rdf/sparql"

    def check_updates(self) -> UpdateCheckResult:
        """Comprueba en EUR-Lex actualizaciones de reglamentos y directivas de la UE."""
        checked_at = datetime.now(timezone.utc).isoformat()

        # La implementación real:
        # 1. Usaría el endpoint SPARQL para consultar cambios en los identificadores CELEX seguidos
        # 2. Comprobaría versiones nuevas, corrigenda y derogaciones
        # 3. Vigilaría las áreas políticas concretas (IA, ciberseguridad, protección de datos)

        return UpdateCheckResult(
            source_id=self.source.id,
            checked_at=checked_at,
            has_updates=False,
        )

    def fetch_instrument(self, instrument_id: str) -> Optional[Dict[str, Any]]:
        """Obtiene un instrumento de EUR-Lex por su identificador CELEX."""
        # Formato CELEX: 32024R1689 para el Reglamento 2024/1689
        url = f"{self.BASE_URL}/legal-content/ES/TXT/?uri=CELEX:{instrument_id}"
        result = self._make_request(url)

        if not result.success:
            return None

        return {
            "celex_id": instrument_id,
            "content": result.content,
            "content_hash": result.content_hash,
            "fetched_at": datetime.now(timezone.utc).isoformat(),
        }

    def query_sparql(self, query: str) -> List[Dict]:
        """Ejecuta una consulta SPARQL contra el endpoint de EUR-Lex."""
        # Punto de integración para las consultas SPARQL
        return []


class CCNCERTConnector(BaseConnector):
    """Conector para las guías del CCN-CERT."""

    BASE_URL = "https://www.ccn-cert.cni.es"
    GUIDES_URL = "https://www.ccn-cert.cni.es/es/guia/guia-{}.html"

    def check_updates(self) -> UpdateCheckResult:
        """Comprueba en el CCN-CERT guías nuevas o actualizadas."""
        checked_at = datetime.now(timezone.utc).isoformat()

        # La implementación real:
        # 1. Obtendría (scraping o RSS) la página de guías
        # 2. Comprobaría guías nuevas o versiones actualizadas
        # 3. Se centraría en las guías relacionadas con el ENS (803, 804, etc.)

        return UpdateCheckResult(
            source_id=self.source.id,
            checked_at=checked_at,
            has_updates=False,
        )

    def fetch_instrument(self, instrument_id: str) -> Optional[Dict[str, Any]]:
        """Obtiene una guía del CCN-CERT por su identificador (por ejemplo, '803')."""
        url = self.GUIDES_URL.format(instrument_id)
        result = self._make_request(url)

        if not result.success:
            return None

        return {
            "guide_id": instrument_id,
            "content": result.content,
            "content_hash": result.content_hash,
            "fetched_at": datetime.now(timezone.utc).isoformat(),
        }


class AEPDConnector(BaseConnector):
    """Conector para la AEPD (Agencia Española de Protección de Datos)."""

    BASE_URL = "https://www.aepd.es"
    FAQ_URL = "https://www.aepd.es/preguntas-frecuentes/"

    def check_updates(self) -> UpdateCheckResult:
        """Comprueba en la AEPD directrices o preguntas frecuentes nuevas."""
        checked_at = datetime.now(timezone.utc).isoformat()

        return UpdateCheckResult(
            source_id=self.source.id,
            checked_at=checked_at,
            has_updates=False,
        )

    def fetch_instrument(self, instrument_id: str) -> Optional[Dict[str, Any]]:
        """Obtiene un documento de la AEPD."""
        url = f"{self.BASE_URL}{instrument_id}"
        result = self._make_request(url)

        if not result.success:
            return None

        return {
            "document_id": instrument_id,
            "content": result.content,
            "content_hash": result.content_hash,
            "fetched_at": datetime.now(timezone.utc).isoformat(),
        }


class ConnectorRegistry:
    """Registro de conectores disponibles."""

    _connectors = {
        SourceType.BOE: BOEConnector,
        SourceType.EURLEX: EURLEXConnector,
        SourceType.CCNCERT: CCNCERTConnector,
        SourceType.AEPD: AEPDConnector,
    }

    @classmethod
    def get_connector(cls, source_type: SourceType) -> type:
        """Obtiene la clase de conector para un tipo de fuente."""
        return cls._connectors.get(source_type, BaseConnector)

    @classmethod
    def create_connector(cls, source: UpdateSource) -> BaseConnector:
        """Crea una instancia de conector para una fuente."""
        connector_class = cls.get_connector(source.type)
        return connector_class(source)

    @classmethod
    def register(cls, source_type: SourceType, connector_class: type) -> None:
        """Registra un conector personalizado."""
        cls._connectors[source_type] = connector_class

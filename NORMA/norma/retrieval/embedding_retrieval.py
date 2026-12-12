# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Recuperación basada en embeddings para NORMA: búsqueda semántica con similitud vectorial."""

from __future__ import annotations
import hashlib
import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, List as TypingList
from enum import Enum
import time

from norma.persistence.connection import ProjectDatabase, GlobalDatabase, EphemeralDatabase


class EmbeddingModel(str, Enum):
    """Modelos de embeddings admitidos."""
    SENTENCE_TRANSFORMERS = "sentence_transformers"
    ONNX = "onnx"
    LOCAL = "local"
    NONE = "none"


@dataclass
class EmbeddingRetrieverConfig:
    """Configuración del recuperador de embeddings."""
    project_db: Optional[object] = None
    global_db: Optional[object] = None
    ephemeral_db: Optional[object] = None
    max_results: int = 50
    model_name: str = "paraphrase-multilingual-MiniLM-L12-v2"
    model_type: EmbeddingModel = EmbeddingModel.NONE
    device: str = "cpu"
    batch_size: int = 32
    similarity_threshold: float = 0.7
    max_tokens: int = 512
    cache_dir: Optional[Path] = None


@dataclass
class EmbeddingResult:
    """Resultado de una búsqueda por embeddings."""
    query: str
    results: List[Dict[str, Any]]
    total_count: int
    execution_time_ms: float
    model_used: str


class EmbeddingRetriever:
    """
    Recuperador de búsqueda semántica basado en embeddings.

    Usa modelos sentence transformers u ONNX para la similitud semántica.
    Siempre opcional: nunca es necesario para la funcionalidad principal.
    """

    def __init__(self, config: EmbeddingRetrieverConfig):
        self.config = config
        self._model = None
        self._model_loaded = False
        self._embedding_dim = 0

    def _load_model(self) -> bool:
        """Carga el modelo de embeddings de forma perezosa."""
        if self._model_loaded:
            return self._model is not None

        if self.config.model_type == EmbeddingModel.NONE:
            self._model_loaded = True
            return False

        try:
            if self.config.model_type == EmbeddingModel.SENTENCE_TRANSFORMERS:
                from sentence_transformers import SentenceTransformer
                self._model = SentenceTransformer(
                    self.config.model_name,
                    device=self.config.device,
                    cache_folder=str(self.config.cache_dir) if self.config.cache_dir else None
                )
                self._embedding_dim = self._model.get_sentence_embedding_dimension()
                self._model_loaded = True
                return True
            
            elif self.config.model_type == EmbeddingModel.ONNX:
                import onnxruntime as ort
                # Carga el modelo ONNX
                model_path = self.config.cache_dir / f"{self.config.model_name}.onnx" if self.config.cache_dir else self.config.model_name
                self._model = ort.InferenceSession(str(model_path))
                self._embedding_dim = 384  # Por defecto para MiniLM
                self._model_loaded = True
                return True

        except ImportError:
            self._model_loaded = True
            return False
        except Exception:
            self._model_loaded = True
            return False

        return False

    def is_available(self) -> bool:
        """Comprueba si el modelo de embeddings está disponible."""
        if self._model is not None:
            return True
        return self._load_model()

    def encode(self, texts: List[str], batch_size: Optional[int] = None) -> List[List[float]]:
        """Codifica textos a embeddings."""
        if not self._load_model():
            return []

        batch_size = batch_size or self.config.batch_size
        embeddings = []

        try:
            if self.config.model_type == EmbeddingModel.SENTENCE_TRANSFORMERS:
                embeddings = self._model.encode(
                    texts,
                    batch_size=batch_size,
                    convert_to_numpy=True,
                    normalize_embeddings=True,
                    show_progress_bar=False
                )
                return embeddings.tolist()
            
            elif self.config.model_type == EmbeddingModel.ONNX:
                # Codificación ONNX: necesitaría un tokenizador
                pass

        except Exception:
            pass

        return []

    def encode_single(self, text: str) -> List[float]:
        """Codifica un único texto a embedding."""
        embeddings = self.encode([text])
        return embeddings[0] if embeddings else []

    def search(
        self,
        query: str,
        scope: str = "project",
        entity_types: Optional[List[str]] = None,
        limit: int = 50,
        threshold: Optional[float] = None
    ) -> Dict[str, Any]:
        """
        Búsqueda semántica con embeddings.

        Argumentos:
            query: Consulta de búsqueda
            scope: "global" o "project"
            entity_types: Tipos de entidad que buscar
            limit: Número máximo de resultados
            threshold: Puntuación mínima de similitud (anula la configuración)

        Devuelve:
            Diccionario con resultados, recuento y tiempos
        """
        start = time.perf_counter()

        if not self.is_available():
            return {
                "results": [],
                "count": 0,
                "time_ms": 0,
                "model": "none",
                "message": "Modelo de embeddings no disponible"
            }

        query_embedding = self.encode_single(query)
        if not query_embedding:
            return {
                "results": [],
                "count": 0,
                "time_ms": 0,
                "error": "Fallo al codificar la consulta"
            }

        # Busca en la base de datos efímera (donde se almacenan los embeddings)
        results = self._search_embeddings(
            query_embedding,
            scope,
            entity_types,
            limit,
            threshold or self.config.similarity_threshold
        )

        execution_time = (time.perf_counter() - start) * 1000

        return {
            "results": results,
            "count": len(results),
            "time_ms": (time.perf_counter() - start) * 1000,
            "model": self.config.model_name,
            "embedding_dim": self._embedding_dim
        }

    def _search_embeddings(
        self,
        query_embedding: List[float],
        scope: str,
        entity_types: Optional[List[str]],
        limit: int,
        threshold: float
    ) -> List[Dict[str, Any]]:
        """Busca embeddings en la base de datos efímera."""
        if not self.config.ephemeral_db:
            return []

        ephemeral = self.config.ephemeral_db

        # Busca entre los tipos de entidad
        all_results = []
        types = entity_types or ["requirement", "finding", "decision", "task", "evidence", "document", "code"]

        for entity_type in entity_types:
            try:
                embeddings = ephemeral.get_embeddings_for_source(
                    source_type=entity_type,
                    source_id=""  # Haría falta un identificador concreto
                )
                # Calcula la similitud coseno
                for emb_data in embeddings:
                    sim = self._cosine_similarity(query_embedding, emb_data["embedding"])
                    if sim >= (self.config.similarity_threshold or 0.7):
                        all_results.append({
                            "entity_type": entity_type,
                            "source_id": emb_data["source_id"],
                            "similarity": sim,
                            "model": emb_data["model_name"],
                            "dimensions": emb_data["dimensions"],
                        })
            except Exception:
                continue

        # Ordena por similitud descendente
        all_results.sort(key=lambda x: x["similarity"], reverse=True)
        return all_results[:50]

    def _cosine_similarity(self, a: List[float], b: List[float]) -> float:
        """Calcula la similitud coseno entre dos vectores."""
        if len(a) != len(b):
            return 0.0
        
        dot = sum(a[i] * b[i] for i in range(len(a)))
        norm_a = sum(x * x for x in a) ** 0.5
        norm_b = sum(x * x for x in b) ** 0.5
        
        if norm_a == 0 or norm_b == 0:
            return 0.0
        
        return dot / (norm_a * norm_b)

    def index_entity(
        self,
        entity_type: str,
        entity_id: str,
        content: str,
        metadata: Optional[Dict] = None
    ) -> bool:
        """Indexa el contenido de una entidad como embedding."""
        if not self.is_available():
            return False

        embedding = self.encode_single(content)
        if not embedding:
            return False

        if not self.config.ephemeral_db:
            return False

        try:
            self.config.ephemeral_db.store_embedding(
                source_type=entity_type,
                source_id=entity_id,
                model_name=self.config.model_name,
                embedding=embedding,
                content_hash=hashlib.sha256(content.encode()).hexdigest(),
                ttl_seconds=86400 * 30  # 30 días
            )
            return True
        except Exception:
            return False

    def batch_index(
        self,
        items: List[Tuple[str, str, str, Optional[Dict]]],  # (tipo_entidad, id_entidad, contenido, metadatos)
        batch_size: Optional[int] = None
    ) -> Dict[str, int]:
        """Indexa varias entidades por lotes."""
        if not self.is_available():
            return {"indexed": 0, "failed": len(items)}

        batch_size = batch_size or self.config.batch_size
        indexed = 0
        failed = 0

        for i in range(0, len(items), batch_size):
            batch = items[i:i + batch_size]
            
            texts = [item[2] for item in batch]
            embeddings = self.encode(texts)
            
            for j, (entity_type, entity_id, content, metadata) in enumerate(batch):
                if j < len(embeddings) and embeddings[j]:
                    try:
                        self.config.ephemeral_db.store_embedding(
                            source_type=entity_type,
                            source_id=entity_id,
                            model_name=self.config.model_name,
                            embedding=embeddings[j],
                            content_hash=hashlib.sha256(content.encode()).hexdigest(),
                            ttl_seconds=86400 * 30
                        )
                        indexed += 1
                    except Exception:
                        failed += 1
                else:
                    failed += 1

        return {"indexed": indexed, "failed": failed}

    def get_stats(self) -> Dict[str, Any]:
        """Obtiene las estadísticas del recuperador."""
        return {
            "available": self.is_available(),
            "model": self.config.model_name if self.is_available() else "none",
            "model_type": self.config.model_type.value,
            "embedding_dim": self._embedding_dim,
            "device": self.config.device,
            "similarity_threshold": self.config.similarity_threshold,
        }

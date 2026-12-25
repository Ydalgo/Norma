# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Módulo de recuperación híbrida para NORMA: SQL, FTS5, grafo, AST y embeddings."""

from .sql_retrieval import SQLRetriever, SQLRetrieverConfig
from .fts_retrieval import FTSRetriever, FTSRetrieverConfig
from .graph_retrieval import GraphRetriever, GraphRetrieverConfig
from .ast_retrieval import ASTRetriever, ASTRetrieverConfig
from .embedding_retrieval import EmbeddingRetriever, EmbeddingRetrieverConfig
from .hybrid import HybridRetriever, HybridRetrieverConfig, RetrievalMode

__all__ = [
    "SQLRetriever",
    "SQLRetrieverConfig",
    "FTSRetriever",
    "FTSRetrieverConfig",
    "GraphRetriever",
    "GraphRetrieverConfig",
    "ASTRetriever",
    "ASTRetrieverConfig",
    "EmbeddingRetriever",
    "EmbeddingRetrieverConfig",
    "HybridRetriever",
    "HybridRetrieverConfig",
    "RetrievalMode",
]
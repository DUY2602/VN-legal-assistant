"""
Vietnam Legal Assistant - LlamaIndex RAG Module
Hierarchical Legal Chunking, Hybrid Retrieval (BGE-M3 + BM25), Citation & Query Engine.
"""

from .config import (
    BASE_DIR,
    METADATA_CSV,
    RAW_TEXT_DIR,
    LLAMAINDEX_STORAGE_DIR
)

__all__ = [
    "BASE_DIR",
    "METADATA_CSV",
    "RAW_TEXT_DIR",
    "LLAMAINDEX_STORAGE_DIR"
]

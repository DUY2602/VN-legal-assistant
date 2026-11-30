import os
import sys
import pickle
from pathlib import Path
from typing import List, Tuple, Optional
from llama_index.core import (
    VectorStoreIndex,
    StorageContext,
    load_index_from_storage,
    Settings
)
from llama_index.core.schema import TextNode
from llama_index.retrievers.bm25 import BM25Retriever

from .config import LLAMAINDEX_STORAGE_DIR
from .embeddings import BGEM3LegalEmbedding
from .llm import GeminiGenAILLM
from .parser import UniversalDocumentParser

BM25_PICKLE_PATH = LLAMAINDEX_STORAGE_DIR / "bm25_retriever.pkl"

def log(msg: str):
    """Ghi log ra stderr để không làm vỡ giao thức JSON-RPC của MCP stdio."""
    print(msg, file=sys.stderr, flush=True)

class LegalIndexer:
    """
    Quản lý việc lập chỉ mục (VectorStoreIndex + BM25Retriever) và lưu trữ bền vững (Persistence).
    """
    def __init__(self, storage_dir: Path = LLAMAINDEX_STORAGE_DIR):
        self.storage_dir = storage_dir
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.embed_model = BGEM3LegalEmbedding()
        self.llm = GeminiGenAILLM()
        
        # Cấu hình Global Settings
        Settings.embed_model = self.embed_model
        Settings.llm = self.llm

    def is_indexed(self) -> bool:
        docstore_file = self.storage_dir / "docstore.json"
        vector_store_file = self.storage_dir / "default__vector_store.json"
        return docstore_file.exists() and vector_store_file.exists()

    def build_indexes(self, nodes: Optional[List[TextNode]] = None) -> Tuple[VectorStoreIndex, BM25Retriever]:
        if nodes is None:
            parser = UniversalDocumentParser()
            nodes = parser.parse_all()

        log(f"Bắt đầu xây dựng VectorStoreIndex cho {len(nodes)} nodes với BGE-M3...")
        storage_context = StorageContext.from_defaults()
        storage_context.docstore.add_documents(nodes)
        
        vector_index = VectorStoreIndex(
            nodes,
            storage_context=storage_context,
            embed_model=self.embed_model,
            show_progress=False
        )

        log(f"Lưu VectorStoreIndex vào {self.storage_dir}...")
        storage_context.persist(persist_dir=str(self.storage_dir))

        log(f"Bắt đầu xây dựng BM25Retriever cho {len(nodes)} nodes...")
        bm25_retriever = BM25Retriever.from_defaults(nodes=nodes, similarity_top_k=10)
        log("Đã khởi tạo BM25Retriever thành công!")

        return vector_index, bm25_retriever

    def load_or_build(self, force_rebuild: bool = False) -> Tuple[VectorStoreIndex, BM25Retriever]:
        if not force_rebuild and self.is_indexed():
            log(f"Tải chỉ mục đã lưu từ {self.storage_dir}...")
            storage_context = StorageContext.from_defaults(persist_dir=str(self.storage_dir))
            vector_index = load_index_from_storage(storage_context, embed_model=self.embed_model)

            nodes = list(storage_context.docstore.docs.values())
            log(f"Khởi tạo BM25Retriever từ {len(nodes)} nodes trong docstore...")
            bm25_retriever = BM25Retriever.from_defaults(nodes=nodes, similarity_top_k=10)

            log("Tải chỉ mục và BM25 thành công!")
            return vector_index, bm25_retriever
        else:
            return self.build_indexes()

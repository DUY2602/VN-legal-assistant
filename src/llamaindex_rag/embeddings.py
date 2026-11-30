import os
import torch
import numpy as np
from typing import List, Any
from llama_index.core.base.embeddings.base import BaseEmbedding
from pydantic import PrivateAttr
from .config import EMBEDDING_MODEL_NAME

class BGEM3LegalEmbedding(BaseEmbedding):
    """
    Tích hợp mô hình BGE-M3 (BAAI/bge-m3) chạy local với GPU (FP16) vào LlamaIndex.
    Tối ưu tốc độ cao và hỗ trợ độ dài ngữ cảnh lên đến 8192 tokens.
    """
    _model: Any = PrivateAttr()

    def __init__(self, model_name: str = EMBEDDING_MODEL_NAME, device: str = None, **kwargs):
        super().__init__(model_name=model_name, **kwargs)
        os.environ.setdefault("USE_TF", "0")
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        from FlagEmbedding import BGEM3FlagModel
        
        if device is None:
            device = "cuda" if torch.cuda.is_available() else "cpu"
        use_cuda = device.startswith("cuda")
        self._model = BGEM3FlagModel(model_name, use_fp16=use_cuda, devices=device)

    @classmethod
    def class_name(cls) -> str:
        return "BGEM3LegalEmbedding"

    def _get_query_embedding(self, query: str) -> List[float]:
        res = self._model.encode([query], return_dense=True, return_sparse=False, return_colbert_vecs=False)
        return res["dense_vecs"][0].tolist()

    async def _aget_query_embedding(self, query: str) -> List[float]:
        return self._get_query_embedding(query)

    def _get_text_embedding(self, text: str) -> List[float]:
        res = self._model.encode([text], return_dense=True, return_sparse=False, return_colbert_vecs=False)
        return res["dense_vecs"][0].tolist()

    async def _aget_text_embedding(self, text: str) -> List[float]:
        return self._get_text_embedding(text)

    def _get_text_embeddings(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []
        res = self._model.encode(
            texts,
            batch_size=min(16, len(texts)),
            max_length=8192,
            return_dense=True,
            return_sparse=False,
            return_colbert_vecs=False
        )
        return res["dense_vecs"].tolist()

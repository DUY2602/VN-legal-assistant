"""Server-side JSON bridge for live hybrid search + reranker + abstention gate.

Reads `.env` on the server side only (never exposes keys to the browser).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

MODEL_ROOT = ROOT.parent / "VN-legal-models" / "BAAI-bge-m3" / "onnx"
EXTERNAL_DEPS = ROOT.parent / "VN-legal-models" / "python-deps-stage5"
if EXTERNAL_DEPS.exists() and str(EXTERNAL_DEPS) not in sys.path:
    sys.path.insert(0, str(EXTERNAL_DEPS))
VENV_SITE = ROOT / ".venv" / "Lib" / "site-packages"
if VENV_SITE.exists() and str(VENV_SITE) not in sys.path:
    sys.path.insert(0, str(VENV_SITE))

import onnxruntime as ort  # noqa: E402
from supabase import create_client  # noqa: E402
from tokenizers import Tokenizer  # noqa: E402

from src.database.vbpl_hybrid_search import (  # noqa: E402
    get_reranker_status,
    search_vbpl_chunks_with_gate,
)

_ENCODER_CACHE: tuple[Tokenizer, ort.InferenceSession, set[str]] | None = None


def _get_encoder() -> tuple[Tokenizer, ort.InferenceSession, set[str]]:
    global _ENCODER_CACHE
    if _ENCODER_CACHE is None:
        tok = Tokenizer.from_file(str(MODEL_ROOT / "tokenizer.json"))
        tok.enable_truncation(max_length=512)
        sess = ort.InferenceSession(str(MODEL_ROOT / "model.onnx"), providers=["CPUExecutionProvider"])
        in_names = {i.name for i in sess.get_inputs()}
        _ENCODER_CACHE = (tok, sess, in_names)
    return _ENCODER_CACHE


def encode_query(text: str) -> list[float]:
    return encode_queries_batch([text])[0]


def encode_queries_batch(texts: list[str]) -> list[list[float]]:
    """Encode one or more queries in a single ONNX forward pass (avoids CPU thread contention)."""
    if not texts:
        return []
    tok, sess, in_names = _get_encoder()
    encs = [tok.encode(t) for t in texts]
    max_len = max(len(e.ids) for e in encs)
    ids = np.array([e.ids + [0] * (max_len - len(e.ids)) for e in encs], dtype=np.int64)
    mask = np.array([e.attention_mask + [0] * (max_len - len(e.attention_mask)) for e in encs], dtype=np.int64)
    feeds: dict[str, Any] = {"input_ids": ids, "attention_mask": mask}
    if "token_type_ids" in in_names:
        feeds["token_type_ids"] = np.zeros_like(ids)
    out = sess.run(None, feeds)[0]
    vecs: list[list[float]] = []
    for i in range(len(texts)):
        vec = out[i, 0] if out.ndim == 3 else out[i]
        norm = float(np.linalg.norm(vec))
        if norm > 0:
            vec = vec / norm
        vecs.append(vec.astype(float).tolist())
    return vecs


def run_live_search(
    query: str,
    *,
    top_k: int = 12,
    domain: str | None = None,
    effective_status: str | None = None,
    corpus_as_of: str = "2026-12-13",
) -> dict[str, Any]:
    t0 = time.perf_counter()
    load_dotenv(ROOT / ".env")
    sb = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"])
    reranker_status = get_reranker_status()
    te0 = time.perf_counter()
    emb = encode_query(query)
    embed_ms = round((time.perf_counter() - te0) * 1000.0, 1)
    ts0 = time.perf_counter()
    decision = search_vbpl_chunks_with_gate(
        sb,
        query,
        emb,
        corpus_as_of=corpus_as_of,
        top_k=top_k,
        domain=domain,
        effective_status=effective_status,
    )
    search_gate_ms = round((time.perf_counter() - ts0) * 1000.0, 1)
    results = decision.get("results") or []
    total_ms = round((time.perf_counter() - t0) * 1000.0, 1)
    return {
        "query": query,
        "top5": results[:5],
        "pack12": results[:12],
        "reranker_status": reranker_status,
        "reranker_warning": reranker_status.get("warning"),
        "gate_decision": {
            "abstained": bool(decision.get("abstained")),
            "confidence": decision.get("confidence"),
            "reason": decision.get("reason"),
        },
        "stage_timings": {
            "embed_ms": embed_ms,
            "search_gate_ms": search_gate_ms,
            "total_ms": total_ms,
        },
        "latency_ms": total_ms,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Live hybrid search JSON bridge")
    parser.add_argument("--query", required=True)
    parser.add_argument("--top-k", type=int, default=12)
    parser.add_argument("--domain", default=None)
    parser.add_argument("--effective-status", default=None)
    args = parser.parse_args()
    payload = run_live_search(
        args.query,
        top_k=args.top_k,
        domain=args.domain or None,
        effective_status=args.effective_status or None,
    )
    print(json.dumps(payload, ensure_ascii=False))


if __name__ == "__main__":
    main()

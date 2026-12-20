"""Wrapper for local Qwen3-4B Q4_K_M GGUF via llama-cpp-python with safe fallback."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

MODEL_PATH = Path(__file__).resolve().parents[3] / "VN-legal-models" / "Qwen3-4B-Q4_K_M.gguf"

DEFAULT_CONFIG: dict[str, Any] = {
    "enable_thinking": False,
    "max_tokens": 120,
    "n_ctx": 2048,
    "n_gpu_layers": int(os.getenv("QWEN_N_GPU_LAYERS", "0")),
    "temperature": 0.0,
}


def build_prompt(question: str, evidences: list[str], enable_thinking: bool = False) -> str:
    """Build a concise Vietnamese legal RAG prompt with up to 3 short evidences."""
    ev_block = "\n".join(evidences[:3])
    think_flag = "" if enable_thinking else "/no_think\n"
    return (
        f"{think_flag}"
        "Bạn là trợ lý pháp lý Việt Nam. Chỉ dựa trên các bằng chứng sau để trả lời ngắn gọn, chính xác, "
        "không suy đoán ngoài bằng chứng.\n\n"
        f"Bằng chứng:\n{ev_block}\n\n"
        f"Câu hỏi: {question}\n"
        "Trả lời:"
    )


def generate_with_fallback(
    question: str,
    evidences: list[str],
    fallback_text: str,
    model_path: Path | None = None,
    enable_thinking: bool = False,
    max_tokens: int = 120,
    n_ctx: int = 2048,
) -> dict[str, Any]:
    """Generate a grounded answer with Qwen3-4B GGUF, or fall back to evidence listing on error."""
    mp = model_path or MODEL_PATH
    if not mp.exists():
        return {"used_fallback": True, "text": fallback_text, "reason": f"Missing model file: {mp}"}
    try:
        from llama_cpp import Llama
    except Exception as exc:
        return {"used_fallback": True, "text": fallback_text, "reason": f"llama_cpp unavailable: {exc}"}
    try:
        llm = Llama(model_path=str(mp), n_ctx=n_ctx, n_gpu_layers=DEFAULT_CONFIG["n_gpu_layers"], verbose=False)
        prompt = build_prompt(question, evidences, enable_thinking=enable_thinking)
        out = llm(prompt, max_tokens=max_tokens, temperature=0.0, echo=False)
        text = str(out["choices"][0]["text"] or "").strip()
        if not text:
            return {"used_fallback": True, "text": fallback_text, "reason": "Empty LLM output"}
        return {"used_fallback": False, "text": text, "reason": None}
    except Exception as exc:
        return {"used_fallback": True, "text": fallback_text, "reason": f"LLM error: {exc}"}

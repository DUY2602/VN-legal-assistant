"""Benchmark local Qwen3-4B-Q4_K_M.gguf via llama-cpp-python (CPU wheel)."""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.llm.local_qwen import MODEL_PATH, build_prompt

QUESTION = "Doanh nghiệp phần mềm phải làm gì để bảo đảm an toàn thông tin cho hệ thống xử lý dữ liệu cá nhân?"
EVIDENCES = [
    "1. Điều 32 (356/2025/NĐ-CP): Cơ quan, tổ chức, doanh nghiệp và cá nhân tham gia nghiên cứu, phát triển, ứng dụng các giải pháp bảo vệ dữ liệu cá nhân, bao gồm: Xây dựng hệ thống phần mềm, trang thiết bị bảo vệ dữ liệu cá nhân.",
    "2. Điều 12 (356/2025/NĐ-CP): Các cơ quan, tổ chức, cá nhân có liên quan phải áp dụng các biện pháp kỹ thuật và tổ chức để ngăn chặn dữ liệu cá nhân bị truy cập trái phép khi triển khai dịch vụ điện toán đám mây.",
    "3. Điều 9 (356/2025/NĐ-CP): Áp dụng các biện pháp bảo đảm an ninh mạng, bảo mật dữ liệu, phòng chống thất thoát dữ liệu cá nhân trong quá trình lưu trữ, xử lý, truyền tải dữ liệu cá nhân.",
]


def _split_think_answer(text: str) -> tuple[str, str]:
    m = re.search(r"<think>(.*?)</think>", text, flags=re.S)
    if m:
        think = m.group(1).strip()
        ans = (text[: m.start()] + text[m.end() :]).strip()
        return think, ans
    if "<think>" in text:
        idx = text.index("<think>")
        return text[idx + 7 :].strip(), text[:idx].strip()
    return "", text.strip()


def _sha256_fast(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    from llama_cpp import Llama

    size_bytes = MODEL_PATH.stat().st_size
    sha256 = _sha256_fast(MODEL_PATH)
    n_ctx = 2048

    t0 = time.perf_counter()
    llm = Llama(model_path=str(MODEL_PATH), n_ctx=n_ctx, n_gpu_layers=0, verbose=False)
    load_ms = round((time.perf_counter() - t0) * 1000, 1)

    # Warm-up (1 token)
    llm("Chào", max_tokens=4, temperature=0.0, echo=False)

    results = []
    for enable_thinking in (False, True):
        prompt = build_prompt(QUESTION, EVIDENCES, enable_thinking=enable_thinking)
        prompt_tokens = len(llm.tokenize(prompt.encode("utf-8")))
        for max_tok in (80, 120, 180):
            ts = time.perf_counter()
            ttft_ms = None
            chunks = []
            gen_toks = 0
            finish_reason = None
            for part in llm(prompt, max_tokens=max_tok, temperature=0.0, stream=True, echo=False):
                if ttft_ms is None:
                    ttft_ms = (time.perf_counter() - ts) * 1000
                ch = part["choices"][0]
                txt = ch.get("text") or ""
                if txt:
                    chunks.append(txt)
                    gen_toks += 1
                if ch.get("finish_reason"):
                    finish_reason = ch["finish_reason"]
            total_ms = (time.perf_counter() - ts) * 1000
            full_out = "".join(chunks)
            think_txt, ans_txt = _split_think_answer(full_out)
            think_toks = len(llm.tokenize(think_txt.encode("utf-8"))) if think_txt else 0
            ans_toks = len(llm.tokenize(ans_txt.encode("utf-8"))) if ans_txt else 0
            decode_s = max((total_ms - (ttft_ms or 0.0)) / 1000.0, 1e-6)
            tok_per_s = round(gen_toks / decode_s, 2)
            row = {
                "enable_thinking": enable_thinking,
                "max_tokens": max_tok,
                "n_ctx": n_ctx,
                "prompt_tokens": prompt_tokens,
                "ttft_ms": round(ttft_ms or 0.0, 1),
                "total_gen_ms": round(total_ms, 1),
                "tok_per_s": tok_per_s,
                "gen_chunks": gen_toks,
                "think_tokens": think_toks,
                "answer_tokens": ans_toks,
                "truncated": finish_reason == "length",
                "finish_reason": finish_reason,
                "answer_preview": ans_txt[:140],
            }
            results.append(row)
            print(json.dumps(row, ensure_ascii=False), flush=True)

    payload = {
        "repo": "Qwen/Qwen3-4B-GGUF",
        "filename": MODEL_PATH.name,
        "size_bytes": size_bytes,
        "size_gb": round(size_bytes / (1024 ** 3), 2),
        "sha256": sha256,
        "runtime": "llama-cpp-python 0.3.38 (CPU wheel, n_gpu_layers=0)",
        "n_ctx": n_ctx,
        "load_ms": load_ms,
        "results": results,
    }
    out_path = ROOT / "reports/qwen3_4b_q4km_bench.json"
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print("SAVED:", out_path, "LOAD_MS:", load_ms)


if __name__ == "__main__":
    main()

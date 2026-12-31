"""Benchmark official llama.cpp (b5046 CUDA) with Qwen3-4B-Q4_K_M.gguf."""
from __future__ import annotations

import json
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.llm.local_qwen import MODEL_PATH, build_prompt

LLAMA_SERVER = Path(__file__).resolve().parents[2] / "VN-legal-models" / "llama-cpp" / "llama-server.exe"
QUESTION = "Doanh nghiệp phần mềm phải làm gì để bảo đảm an toàn thông tin cho hệ thống xử lý dữ liệu cá nhân?"
EVIDENCES = [
    "1. Điều 32 (356/2025/NĐ-CP): Cơ quan, tổ chức, doanh nghiệp và cá nhân tham gia nghiên cứu, phát triển, ứng dụng các giải pháp bảo vệ dữ liệu cá nhân, bao gồm: Xây dựng hệ thống phần mềm, trang thiết bị bảo vệ dữ liệu cá nhân.",
    "2. Điều 12 (356/2025/NĐ-CP): Các cơ quan, tổ chức, cá nhân có liên quan phải áp dụng các biện pháp kỹ thuật và tổ chức để ngăn chặn dữ liệu cá nhân bị truy cập trái phép khi triển khai dịch vụ điện toán đám mây.",
    "3. Điều 9 (356/2025/NĐ-CP): Áp dụng các biện pháp bảo đảm an ninh mạng, bảo mật dữ liệu, phòng chống thất thoát dữ liệu cá nhân trong quá trình lưu trữ, xử lý, truyền tải dữ liệu cá nhân.",
]


def _split_think_answer(text: str) -> tuple[str, str]:
    m = re.search(r"<think>(.*?)</think>", text, flags=re.S)
    if m:
        return m.group(1).strip(), (text[: m.start()] + text[m.end() :]).strip()
    if "<think>" in text:
        idx = text.index("<think>")
        return text[idx + 7 :].strip(), text[:idx].strip()
    return "", text.strip()


def _count_tokens(port: int, text: str) -> int:
    if not text:
        return 0
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/tokenize",
        data=json.dumps({"content": text}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=15) as r:
        return len(json.loads(r.read().decode("utf-8")).get("tokens", []))


def _nvidia_mem() -> str:
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=memory.used,memory.free,memory.total", "--format=csv,noheader,nounits"],
            text=True,
        ).strip()
        return out
    except Exception:
        return "unknown"


def _wait_ready(port: int, timeout_s: float = 90.0) -> float:
    t0 = time.perf_counter()
    while time.perf_counter() - t0 < timeout_s:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2) as r:
                if r.status == 200:
                    return round((time.perf_counter() - t0) * 1000, 1)
        except Exception:
            time.sleep(0.4)
    raise TimeoutError("llama-server did not become ready")


def _run_completion(port: int, prompt: str, max_tokens: int) -> dict:
    payload = {"prompt": prompt, "n_predict": max_tokens, "temperature": 0.0, "stream": False}
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/completion",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=120) as r:
        data = json.loads(r.read().decode("utf-8"))
    wall_ms = round((time.perf_counter() - t0) * 1000, 1)
    timings = data.get("timings", {})
    content = str(data.get("content") or "")
    think_txt, ans_txt = _split_think_answer(content)
    return {
        "wall_ms": wall_ms,
        "prompt_tokens": data.get("tokens_evaluated", 0),
        "gen_tokens": data.get("tokens_predicted", 0),
        "prompt_ms": round(timings.get("prompt_ms", 0.0), 1),
        "predicted_ms": round(timings.get("predicted_ms", 0.0), 1),
        "tok_per_s": round(timings.get("predicted_per_second", 0.0), 2),
        "think_tokens": _count_tokens(port, think_txt),
        "answer_tokens": _count_tokens(port, ans_txt),
        "truncated": bool(data.get("truncated") or data.get("stop_type") == "limit"),
        "stop_type": data.get("stop_type"),
        "answer_preview": ans_txt[:120],
    }


def main() -> None:
    port = 18089
    n_ctx = 2048
    n_gpu_layers = 99
    proc = subprocess.Popen(
        [
            str(LLAMA_SERVER),
            "-m", str(MODEL_PATH),
            "-c", str(n_ctx),
            "-ngl", str(n_gpu_layers),
            "--port", str(port),
            "--host", "127.0.0.1",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        load_ms = _wait_ready(port)
        vram = _nvidia_mem()
        # Warm-up
        _run_completion(port, "Chào", 4)
        rows = []
        for enable_thinking in (False, True):
            prompt = build_prompt(QUESTION, EVIDENCES, enable_thinking=enable_thinking)
            for max_tok in (80, 120, 180):
                res = _run_completion(port, prompt, max_tok)
                res["enable_thinking"] = enable_thinking
                res["max_tokens"] = max_tok
                res["n_gpu_layers"] = n_gpu_layers
                res["n_ctx"] = n_ctx
                rows.append(res)
                print(json.dumps(res, ensure_ascii=False), flush=True)
        out = {
            "runtime": "ggml-org/llama.cpp b5046 (CUDA 12.4, RTX 2050 4GB)",
            "model": "Qwen/Qwen3-4B-GGUF / Qwen3-4B-Q4_K_M.gguf",
            "n_ctx": n_ctx,
            "n_gpu_layers": n_gpu_layers,
            "load_ms": load_ms,
            "vram_used_free_total_mb": vram,
            "results": rows,
        }
        out_path = ROOT / "reports/qwen3_4b_b5046_cuda_bench.json"
        out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
        print("SAVED:", out_path, "LOAD_MS:", load_ms, "VRAM_MB:", vram)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()


if __name__ == "__main__":
    main()

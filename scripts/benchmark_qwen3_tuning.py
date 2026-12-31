"""Tune Qwen3-4B Q4_K_M on llama.cpp b5300 CUDA (RTX 2050 4GB) for VRAM headroom & speed."""
from __future__ import annotations

import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.llm.local_qwen import LLAMA_SERVER_BIN, MODEL_PATH, build_prompt, has_required_citation, strip_thinking

QUESTION = "Doanh nghiệp phần mềm phải làm gì để bảo đảm an toàn thông tin cho hệ thống xử lý dữ liệu cá nhân?"
EVIDENCES = [
    "1. Điều 32 (356/2025/NĐ-CP): Doanh nghiệp tham gia nghiên cứu, phát triển, ứng dụng giải pháp bảo vệ dữ liệu cá nhân, xây dựng hệ thống phần mềm bảo vệ dữ liệu.",
    "2. Điều 12 (356/2025/NĐ-CP): Áp dụng biện pháp kỹ thuật và tổ chức để ngăn chặn truy cập trái phép khi triển khai điện toán đám mây.",
    "3. Điều 9 (356/2025/NĐ-CP): Bảo đảm an ninh mạng, bảo mật dữ liệu, phòng chống thất thoát trong lưu trữ, xử lý, truyền tải.",
]
PHASE1_EST_MS = 7600.0


def _nvidia_mem() -> dict[str, int | str]:
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=memory.used,memory.free,memory.total", "--format=csv,noheader,nounits"],
            text=True,
        ).strip()
        used, free, total = [int(x.strip()) for x in out.split(",")]
        return {"used_mb": used, "free_mb": free, "total_mb": total}
    except Exception as exc:
        return {"error": str(exc)}


def _wait_ready(port: int, timeout_s: float = 90.0) -> float:
    t0 = time.perf_counter()
    while time.perf_counter() - t0 < timeout_s:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2) as r:
                if r.status == 200:
                    return round((time.perf_counter() - t0) * 1000, 1)
        except Exception:
            time.sleep(0.3)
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
    cleaned = strip_thinking(str(data.get("content") or ""))
    return {
        "wall_ms": wall_ms,
        "ttft_ms": round(float(timings.get("prompt_ms", 0.0)), 1),
        "gen_ms": round(float(timings.get("predicted_ms", 0.0)), 1),
        "tok_per_s": round(float(timings.get("predicted_per_second", 0.0)), 2),
        "gen_tokens": int(data.get("tokens_predicted", 0)),
        "prompt_tokens": int(data.get("tokens_evaluated", 0)),
        "has_citation": has_required_citation(cleaned, EVIDENCES),
        "total_2phase_est_ms": round(PHASE1_EST_MS + wall_ms, 1),
        "preview": cleaned[:100],
    }


def main() -> None:
    port = 18090
    n_ctx = 1024
    prompt = build_prompt(QUESTION, EVIDENCES, enable_thinking=False)
    configs = [20, 24, 28]
    summary = []

    for ngl in configs:
        proc = subprocess.Popen(
            [
                str(LLAMA_SERVER_BIN),
                "-m", str(MODEL_PATH),
                "-c", str(n_ctx),
                "-ngl", str(ngl),
                "--port", str(port),
                "--host", "127.0.0.1",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            load_ms = _wait_ready(port)
            vram = _nvidia_mem()
            _run_completion(port, "Chào", 4)  # warmup
            runs = []
            for run_idx in (1, 2):
                r = _run_completion(port, prompt, 120)
                r["run"] = run_idx
                runs.append(r)
            avg_ttft = round(sum(x["ttft_ms"] for x in runs) / len(runs), 1)
            avg_tps = round(sum(x["tok_per_s"] for x in runs) / len(runs), 2)
            avg_wall = round(sum(x["wall_ms"] for x in runs) / len(runs), 1)
            entry = {
                "n_ctx": n_ctx,
                "n_gpu_layers": ngl,
                "load_ms": load_ms,
                "vram_mb": vram,
                "avg_ttft_ms": avg_ttft,
                "avg_tok_per_s": avg_tps,
                "avg_phase2_ms": avg_wall,
                "phase1_est_ms": PHASE1_EST_MS,
                "total_2phase_est_ms": round(PHASE1_EST_MS + avg_wall, 1),
                "runs": runs,
            }
            summary.append(entry)
            print(json.dumps(entry, ensure_ascii=False), flush=True)
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except Exception:
                proc.kill()
            time.sleep(1.0)

    out_path = ROOT / "reports/qwen3_4b_b5300_tuning_bench.json"
    out_path.write_text(
        json.dumps(
            {
                "runtime": "ggml-org/llama.cpp b5300 (CUDA 12.4, RTX 2050 4GB)",
                "model": "Qwen3-4B-Q4_K_M.gguf",
                "n_ctx": n_ctx,
                "configs_tested": configs,
                "results": summary,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print("SAVED:", out_path, flush=True)


if __name__ == "__main__":
    main()

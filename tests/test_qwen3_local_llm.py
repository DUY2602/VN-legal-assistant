"""TDD tests for local Qwen3-4B GGUF wrapper defaults, token limits, and fallback."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.llm.local_qwen import DEFAULT_CONFIG, generate_with_fallback


def test_default_disables_thinking_and_bounds_tokens() -> None:
    assert DEFAULT_CONFIG["enable_thinking"] is False
    assert DEFAULT_CONFIG["max_tokens"] in (80, 120, 180)
    assert DEFAULT_CONFIG["n_ctx"] >= 1024


def test_fallback_returns_evidence_when_model_unavailable(monkeypatch) -> None:
    evidences = [
        "1. Điều 32. Nghiên cứu, phát triển các giải pháp bảo vệ dữ liệu cá nhân.",
        "2. Điều 12. Bảo vệ dữ liệu cá nhân trong điện toán đám mây.",
    ]
    res = generate_with_fallback(
        question="Doanh nghiệp phần mềm phải làm gì?",
        evidences=evidences,
        fallback_text="\n".join(evidences),
        model_path=Path("nonexistent_qwen3.gguf"),
    )
    assert res["used_fallback"] is True
    assert res["text"] == "\n".join(evidences)
    assert "reason" in res

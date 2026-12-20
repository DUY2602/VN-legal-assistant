"""TDD tests for local Qwen3-4B GGUF wrapper, citation gate, fallback, and 2-phase SlackBot."""
from __future__ import annotations

import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.llm.local_qwen import (
    DEFAULT_CONFIG,
    generate_with_fallback,
    has_required_citation,
    strip_thinking,
    synthesize_answer,
)


EVIDENCES = [
    "1. Điều 32 (356/2025/NĐ-CP): Nghiên cứu, phát triển các giải pháp bảo vệ dữ liệu cá nhân.",
    "2. Điều 12 (356/2025/NĐ-CP): Áp dụng biện pháp kỹ thuật ngăn truy cập trái phép trên đám mây.",
]


def test_default_disables_thinking_and_bounds_tokens() -> None:
    assert DEFAULT_CONFIG["enable_thinking"] is False
    assert DEFAULT_CONFIG["max_tokens"] <= 120
    assert DEFAULT_CONFIG["n_ctx"] >= 512


def test_strip_thinking_removes_closed_and_unclosed_blocks() -> None:
    assert strip_thinking("<think>suy nghĩ dài</think>Theo Điều 32 (356/2025/NĐ-CP).") == (
        "Theo Điều 32 (356/2025/NĐ-CP)."
    )
    assert strip_thinking("Theo Điều 12.<think>còn dang dở") == "Theo Điều 12."
    assert strip_thinking("  Theo Điều 9.  ") == "Theo Điều 9."


def test_has_required_citation() -> None:
    assert has_required_citation("Doanh nghiệp phải bảo mật theo Điều 32.", EVIDENCES) is True
    assert has_required_citation("Áp dụng theo 356/2025/NĐ-CP.", EVIDENCES) is True
    assert has_required_citation("Doanh nghiệp cần tuân thủ quy định chung.", EVIDENCES) is False


def test_abstention_gate_skips_llm_call() -> None:
    called = False

    def fake_caller(prompt: str, max_tokens: int) -> str:
        nonlocal called
        called = True
        return "Không được gọi"

    res = synthesize_answer(
        question="Câu hỏi ngoài phạm vi",
        evidences=EVIDENCES,
        abstained=True,
        caller=fake_caller,
    )
    assert called is False
    assert res["skipped"] is True
    assert res["used_fallback"] is True


def test_synthesize_caps_tokens_at_120_and_strips_thinking() -> None:
    seen: dict[str, Any] = {}

    def fake_caller(prompt: str, max_tokens: int) -> str:
        seen["max_tokens"] = max_tokens
        return "<think>nháp nội bộ</think>Theo Điều 32 (356/2025/NĐ-CP), doanh nghiệp phát triển giải pháp bảo vệ dữ liệu."

    res = synthesize_answer(
        question="Doanh nghiệp phần mềm phải làm gì?",
        evidences=EVIDENCES,
        abstained=False,
        max_tokens=300,  # caller asks for more; wrapper must cap at 120
        caller=fake_caller,
    )
    assert seen["max_tokens"] == 120
    assert res["used_fallback"] is False
    assert "<think>" not in res["text"]
    assert "Điều 32" in res["text"]


def test_synthesize_falls_back_when_citation_missing() -> None:
    def fake_caller(prompt: str, max_tokens: int) -> str:
        return "Doanh nghiệp nên cẩn thận với dữ liệu cá nhân."

    res = synthesize_answer(
        question="Doanh nghiệp phần mềm phải làm gì?",
        evidences=EVIDENCES,
        abstained=False,
        caller=fake_caller,
    )
    assert res["used_fallback"] is True
    assert "citation" in (res["reason"] or "").lower()


def test_fallback_returns_evidence_when_model_unavailable() -> None:
    res = generate_with_fallback(
        question="Doanh nghiệp phần mềm phải làm gì?",
        evidences=EVIDENCES,
        fallback_text="\n".join(EVIDENCES),
        model_path=Path("nonexistent_qwen3.gguf"),
    )
    assert res["used_fallback"] is True
    assert res["text"] == "\n".join(EVIDENCES)
    assert "reason" in res


def test_synthesize_falls_back_on_llm_error_or_timeout() -> None:
    def broken_caller(prompt: str, max_tokens: int) -> str:
        raise TimeoutError("CUDA out of memory / timeout")

    res = synthesize_answer(
        question="Doanh nghiệp phần mềm phải làm gì?",
        evidences=EVIDENCES,
        abstained=False,
        caller=broken_caller,
    )
    assert res["used_fallback"] is True
    assert "timeout" in (res["reason"] or "").lower() or "memory" in (res["reason"] or "").lower()


def test_slack_phase1_does_not_wait_for_llm(monkeypatch) -> None:
    import src.bot.slack_bot as sb

    sb.clear_reply_cache()
    llm_started = threading.Event()
    llm_release = threading.Event()
    updates: list[str] = []
    posts: list[str] = []

    class FakeClient:
        def chat_postMessage(self, channel: str, text: str, thread_ts: str | None = None) -> dict[str, str]:
            posts.append(text)
            return {"ts": "123.456"}

        def chat_update(self, channel: str, ts: str, text: str) -> dict[str, str]:
            updates.append(text)
            return {"ts": ts}

    fake_res = {
        "query": "bảo vệ dữ liệu",
        "abstained": False,
        "pack12": [
            {
                "vbpl_id": "176657",
                "so_ky_hieu": "356/2025/NĐ-CP",
                "article_number": "32",
                "content": "Nghiên cứu, phát triển các giải pháp bảo vệ dữ liệu cá nhân.",
                "source_document_url": "https://example.com",
            }
        ],
    }

    def slow_synthesize(**kwargs: Any) -> dict[str, Any]:
        llm_started.set()
        llm_release.wait(timeout=3.0)
        return {"used_fallback": False, "skipped": False, "text": "Theo Điều 32 (356/2025/NĐ-CP).", "reason": None}

    monkeypatch.setenv("ENABLE_LOCAL_LLM", "1")
    monkeypatch.setattr(sb, "handle_query", lambda q, top_k=12: fake_res)
    monkeypatch.setattr(sb, "synthesize_answer", slow_synthesize)

    t0 = time.perf_counter()
    sb.reply_with_ack(FakeClient(), "C1", "bảo vệ dữ liệu")
    elapsed = time.perf_counter() - t0

    assert elapsed < 1.0, f"Phase 1 blocked on slow LLM ({elapsed:.2f}s)"
    assert updates, "Phase 1 search result was not sent via chat_update"
    assert "356/2025/NĐ-CP" in updates[0]
    assert llm_started.wait(timeout=1.0), "Phase 2 background synthesis never started"
    llm_release.set()
    time.sleep(0.1)


def test_strip_thinking_cuts_leaked_followup_question() -> None:
    raw = (
        "Doanh nghiệp phải áp dụng biện pháp kỹ thuật (Điều 12). "
        "Câu hỏi: Doanh nghiệp có trách nhiệm gì? Trả lời: Lặp lại..."
    )
    cleaned = strip_thinking(raw)
    assert "Câu hỏi:" not in cleaned
    assert "Điều 12" in cleaned


def test_startup_info_reports_llm_config_without_secrets(monkeypatch) -> None:
    import src.bot.slack_bot as sb

    monkeypatch.setenv("ENABLE_LOCAL_LLM", "1")
    monkeypatch.setenv("SLACK_BOT_TOKEN", "xoxb-secret-should-not-appear")
    info = sb.get_startup_info()
    assert info["enable_local_llm"] == "1"
    assert "model_exists" in info
    assert "server_bin_exists" in info
    assert "n_ctx" in info
    assert "n_gpu_layers" in info
    assert "max_tokens" in info
    assert "xoxb-secret" not in str(info)


def test_default_ngl_is_28_for_faster_phase2() -> None:
    assert DEFAULT_CONFIG["n_gpu_layers"] == 28
    assert DEFAULT_CONFIG["n_ctx"] == 1024
    assert DEFAULT_CONFIG["max_tokens"] <= 120


def test_live_search_returns_stage_timings(monkeypatch) -> None:
    import scripts.live_search_api as lsa

    monkeypatch.setattr(lsa, "create_client", lambda url, key: object())
    monkeypatch.setattr(lsa, "get_reranker_status", lambda: {"enabled": True})
    monkeypatch.setattr(lsa, "encode_query", lambda q: [0.1, 0.2])
    monkeypatch.setattr(
        lsa,
        "search_vbpl_chunks_with_gate",
        lambda *a, **kw: {"abstained": False, "results": []},
    )
    out = lsa.run_live_search("test query")
    st = out.get("stage_timings")
    assert isinstance(st, dict)
    assert "embed_ms" in st and "search_gate_ms" in st and "total_ms" in st



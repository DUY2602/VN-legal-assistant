"""TDD tests for Qwen3-4B GGUF answer-first SlackBot flow, citation gate, and fallback."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.llm.local_qwen import (
    DEFAULT_CONFIG,
    build_prompt,
    generate_with_fallback,
    has_required_citation,
    strip_thinking,
    synthesize_answer,
)

EVIDENCES = [
    "1. Điều 32 (356/2025/NĐ-CP): Nghiên cứu, phát triển các giải pháp bảo vệ dữ liệu cá nhân.",
    "2. Điều 12 (356/2025/NĐ-CP): Áp dụng biện pháp kỹ thuật ngăn truy cập trái phép trên đám mây.",
]


def test_default_config_matches_20_gpu_layers_1024_ctx_no_think() -> None:
    assert DEFAULT_CONFIG["enable_thinking"] is False
    assert DEFAULT_CONFIG["n_ctx"] == 2048
    assert DEFAULT_CONFIG["n_gpu_layers"] == 24
    assert DEFAULT_CONFIG["max_tokens"] == 380


def test_strip_thinking_preserves_bullet_newlines() -> None:
    raw = (
        "<think>suy nghĩ nội bộ</think>"
        "Có, doanh nghiệp được phép nhưng phải đáp ứng các điều kiện sau:\n"
        "- Lập hồ sơ đánh giá tác động (Điều 25).\n"
        "- Bảo đảm an ninh mạng khi truyền tải (Điều 9)."
    )
    cleaned = strip_thinking(raw)
    lines = cleaned.splitlines()
    assert len(lines) == 3
    assert lines[1].startswith("• ")
    assert lines[2].startswith("• ")
    assert "<think>" not in cleaned


def test_strip_thinking_removes_blocks_and_leaked_turns() -> None:
    assert strip_thinking("<think>suy nghĩ dài</think>Theo Điều 32 (356/2025/NĐ-CP).") == (
        "Theo Điều 32 (356/2025/NĐ-CP)."
    )
    assert strip_thinking("Theo Điều 12.<think>còn dang dở") == "Theo Điều 12."
    assert "Câu hỏi:" not in strip_thinking("Theo Điều 12. Câu hỏi: lặp lại? Trả lời: abc")


def test_strip_thinking_removes_answer_labels_and_repeats() -> None:
    raw = (
        "Answer: Có, doanh nghiệp phải áp dụng các biện pháp sau:\n"
        "- Bảo mật dữ liệu khi lưu trữ (Điều 9).\n"
        "Answer: Lặp lại lần hai...\n"
        "Answer: Lặp lại lần ba..."
    )
    cleaned = strip_thinking(raw)
    assert "Answer" not in cleaned
    assert cleaned.startswith("Có, doanh nghiệp phải áp dụng")
    lines = cleaned.splitlines()
    assert len(lines) == 2
    assert lines[1].startswith("• Bảo mật dữ liệu")


def test_strip_thinking_strips_can_cu_truc_tiep_prefix() -> None:
    cleaned = strip_thinking("Căn cứ trực tiếp: Có, cần lập hồ sơ (Điều 25).")
    assert not cleaned.startswith("Căn cứ trực tiếp")
    assert cleaned.startswith("Có, cần lập hồ sơ")


def test_strip_thinking_trims_incomplete_trailing_sentence() -> None:
    raw = (
        "Doanh nghiệp phải bảo vệ dữ liệu cá nhân theo các biện pháp sau:\n"
        "- Bảo mật khi lưu trữ (Điều 9).\n"
        "- Ngăn chặn truy cập trái phép và phải thực hiện thêm việc kiểm"
    )
    cleaned = strip_thinking(raw)
    assert cleaned.endswith("(Điều 9).")
    assert "việc kiểm" not in cleaned


def test_stop_sequences_are_newline_anchored() -> None:
    import inspect
    import src.llm.local_qwen as lq

    src = inspect.getsource(lq._call_llama_server)
    assert '"Câu hỏi:"' not in src.replace('"\\nCâu hỏi:"', "")
    assert '"Answer:"' not in src.replace('"\\nAnswer:"', "")
    assert '"Question:"' not in src.replace('"\\nQuestion:"', "")


def test_strip_thinking_splits_inline_bullets_and_dedupes() -> None:
    raw = (
        "Doanh nghiệp cần đáp ứng các yêu cầu sau: "
        "- Bảo mật dữ liệu khi lưu trữ (Điều 7). "
        "- Bảo mật dữ liệu khi lưu trữ (Điều 7). "
        "- Thông báo sự cố lộ lọt dữ liệu (Điều 23)."
    )
    cleaned = strip_thinking(raw)
    lines = cleaned.splitlines()
    assert len(lines) == 3
    assert lines[0] == "Doanh nghiệp cần đáp ứng các yêu cầu sau:"
    assert lines[1] == "• Bảo mật dữ liệu khi lưu trữ (Điều 7)."
    assert lines[2] == "• Thông báo sự cố lộ lọt dữ liệu (Điều 23)."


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


def test_build_prompt_includes_all_evidences_and_strict_grounding() -> None:
    p = build_prompt("Hỏi gì?", EVIDENCES + ["3. Điều 9 (356/2025/NĐ-CP): Bảo mật.", "4. Điều 5 (356/2025/NĐ-CP): Nguyên tắc."])
    assert "Điều 32" in p
    assert "Điều 12" in p
    assert "Điều 9" in p
    assert "Điều 5" in p
    assert "bằng chứng" in p.lower()
    assert "*1. Tên nhóm*" not in p
    assert "*Tiêu đề ngắn:*" not in p


def test_strip_thinking_removes_trailing_can_cu_sections_and_placeholder() -> None:
    raw = (
        "Doanh nghiệp cần kết hợp các biện pháp kỹ thuật và quản trị.\n"
        "*1. Bảo vệ khi lưu trữ*\n"
        "- *Tiêu đề ngắn:* Áp dụng mã hóa (Điều 9, 356/2025/NĐ-CP).\n"
        "Căn cứ trực tiếp: Điều 9\n"
        "Căn cứ gián tiếp: không\n"
        "Căn cứ không có: không"
    )
    cleaned = strip_thinking(raw)
    assert "Tiêu đề ngắn" not in cleaned
    assert "Căn cứ trực tiếp" not in cleaned
    assert "Căn cứ gián tiếp" not in cleaned
    assert "Căn cứ không có" not in cleaned
    assert "Điều 9, 356/2025/NĐ-CP" in cleaned


def test_strip_thinking_converts_markdown_headings_and_bold_to_slack_mrkdwn() -> None:
    raw = (
        "Doanh nghiệp cần áp dụng đồng bộ các biện pháp.\n"
        "### 1. Trong lưu trữ\n"
        "- **Mã hóa dữ liệu:** Bảo vệ bằng `AES-GCM` (Điều 9, 356/2025/NĐ-CP).\n"
        "---"
    )
    cleaned = strip_thinking(raw)
    assert "###" not in cleaned
    assert "**" not in cleaned
    assert "---" not in cleaned
    assert "*1. Trong lưu trữ*" in cleaned
    assert "*Mã hóa dữ liệu:*" in cleaned
    assert "`AES-GCM`" in cleaned


def test_strip_thinking_removes_meta_labels_and_fixes_typo() -> None:
    raw = (
        "1. MỞ ĐẦU\n"
        "Doanh nghiệp cần bảo vệ dữ liệu cá nhân.\n"
        "2. THÂN BÀI\n"
        "*2. NGHĨA VỤ TUÂN THỤ*\n"
        "- *Nhãn ý chính:* Bảo mật khi lưu trữ (Điều 9, 356/2025/NĐ-CP)."
    )
    cleaned = strip_thinking(raw)
    assert "MỞ ĐẦU" not in cleaned
    assert "THÂN BÀI" not in cleaned
    assert "Nhãn ý chính" not in cleaned
    assert "TUÂN THỤ" not in cleaned
    assert "TUÂN THỦ" in cleaned


def test_format_sources_block_filters_only_cited_articles() -> None:
    import src.bot.slack_bot as sb

    items = [
        {"vbpl_id": "1", "so_ky_hieu": "356/2025/NĐ-CP", "article_number": "9"},
        {"vbpl_id": "2", "so_ky_hieu": "356/2025/NĐ-CP", "article_number": "12"},
        {"vbpl_id": "3", "so_ky_hieu": "356/2025/NĐ-CP", "article_number": "23"},
    ]
    block = sb._format_sources_block(items, answer_text="Bảo mật khi lưu trữ (Điều 9, 356/2025/NĐ-CP).")
    assert "Điều 9" in block
    assert "Điều 12" not in block
    assert "Điều 23" not in block


def test_strip_thinking_closes_unpaired_asterisk_renumbers_groups_and_cuts_explanation() -> None:
    raw = (
        "*1. Quyền truy cập*\n"
        "- *Cung cấp thông tin:* Nêu rõ cách xử lý (Điều 4, 91/2025/QH15).\n"
        "*1. Chỉnh sửa dữ liệu\n"
        "- *Cập nhật dữ liệu:* Cho phép sửa (Điều 13, 91/2025/QH15).\n"
        "Lời giải thích:\n"
        "- Lặp lại Điều 4."
    )
    cleaned = strip_thinking(raw)
    assert "*1. Quyền truy cập*" in cleaned
    assert "*2. Chỉnh sửa dữ liệu*" in cleaned
    assert "Lời giải thích" not in cleaned
    assert "Lặp lại Điều 4" not in cleaned


def test_synthesize_strips_thinking_and_requires_citation() -> None:
    def good_caller(prompt: str, max_tokens: int) -> str:
        return "<think>nháp</think>Doanh nghiệp cần bảo mật theo Điều 32 (356/2025/NĐ-CP)."

    ok = synthesize_answer("Hỏi?", EVIDENCES, abstained=False, caller=good_caller)
    assert ok["used_fallback"] is False
    assert "<think>" not in ok["text"]
    assert "Điều 32" in ok["text"]

    bad = synthesize_answer("Hỏi?", EVIDENCES, abstained=False, caller=lambda p, m: "Không có trích dẫn nào.")
    assert bad["used_fallback"] is True
    assert bad["retries"] == 1
    assert "citation" in (bad["reason"] or "").lower()


def test_synthesize_retries_once_when_first_attempt_lacks_citation() -> None:
    calls = 0

    def retry_caller(prompt: str, max_tokens: int) -> str:
        nonlocal calls
        calls += 1
        if calls == 1:
            return "Doanh nghiệp cần bảo mật dữ liệu cá nhân."
        assert "bắt buộc" in prompt.lower() or "điều" in prompt.lower()
        return "Doanh nghiệp cần bảo mật dữ liệu cá nhân (Điều 32, 356/2025/NĐ-CP)."

    res = synthesize_answer("Hỏi?", EVIDENCES, abstained=False, caller=retry_caller)
    assert calls == 2
    assert res["retries"] == 1
    assert res["used_fallback"] is False
    assert "Điều 32" in res["text"]


def test_synthesize_falls_back_on_llm_error_or_timeout() -> None:
    def broken_caller(prompt: str, max_tokens: int) -> str:
        raise TimeoutError("CUDA out of memory / timeout")

    res = synthesize_answer("Hỏi?", EVIDENCES, abstained=False, caller=broken_caller)
    assert res["used_fallback"] is True
    assert "timeout" in (res["reason"] or "").lower() or "memory" in (res["reason"] or "").lower()


def test_fallback_returns_evidence_when_model_unavailable() -> None:
    res = generate_with_fallback(
        question="Hỏi?",
        evidences=EVIDENCES,
        fallback_text="\n".join(EVIDENCES),
        model_path=Path("nonexistent_qwen3.gguf"),
    )
    assert res["used_fallback"] is True
    assert res["text"] == "\n".join(EVIDENCES)


def test_slack_answer_first_then_sources_no_verbatim(monkeypatch) -> None:
    import src.bot.slack_bot as sb

    sb.clear_reply_cache()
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
                "content": "ĐOẠN TRÍCH NGUYÊN VĂN KHÔNG ĐƯỢC HIỆN KHI TỔNG HỢP THÀNH CÔNG.",
                "source_document_url": "https://example.com",
            },
            {
                "vbpl_id": "176657",
                "so_ky_hieu": "356/2025/NĐ-CP",
                "article_number": "12",
                "content": "ĐOẠN TRÍCH THỨ HAI NGUYÊN VĂN.",
                "source_document_url": "https://example.com",
            },
        ],
    }

    monkeypatch.setenv("ENABLE_LOCAL_LLM", "1")
    monkeypatch.setattr(sb, "handle_query", lambda q, top_k=12: fake_res)
    monkeypatch.setattr(
        sb,
        "synthesize_answer",
        lambda **kw: {
            "used_fallback": False,
            "skipped": False,
            "text": "Doanh nghiệp cần áp dụng biện pháp bảo mật theo Điều 32 và Điều 12 (356/2025/NĐ-CP).",
            "reason": None,
        },
    )

    sb.reply_with_ack(FakeClient(), "C1", "bảo vệ dữ liệu")
    assert updates, "Expected final Slack update"
    msg = updates[-1]
    assert "Doanh nghiệp cần áp dụng biện pháp bảo mật" in msg
    assert "Nguồn:" in msg
    assert msg.index("Doanh nghiệp cần áp dụng") < msg.index("Nguồn:")
    assert "ĐOẠN TRÍCH NGUYÊN VĂN" not in msg
    assert "Tóm tắt nhanh:" not in msg


def test_slack_llm_failure_shows_error_and_fallback_sources(monkeypatch) -> None:
    import src.bot.slack_bot as sb

    sb.clear_reply_cache()
    updates: list[str] = []

    class FakeClient:
        def chat_postMessage(self, channel: str, text: str, thread_ts: str | None = None) -> dict[str, str]:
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
                "content": "Nội dung dự phòng nguyên văn khi mô hình lỗi.",
                "source_document_url": "https://example.com",
                "rerank_score": 2.0,
            }
        ],
    }

    monkeypatch.setenv("ENABLE_LOCAL_LLM", "1")
    monkeypatch.setattr(sb, "load_policy_sections", lambda **_kw: [])
    monkeypatch.setattr(sb, "handle_query", lambda q, top_k=12: fake_res)
    monkeypatch.setattr(
        sb,
        "synthesize_answer",
        lambda **kw: {"used_fallback": True, "skipped": False, "text": "", "reason": "timeout"},
    )

    sb.reply_with_ack(FakeClient(), "C1", "bảo vệ dữ liệu")
    assert updates
    msg = updates[-1]
    assert "không chạy được" in msg.lower()
    assert "Nội dung dự phòng nguyên văn" in msg


def test_startup_info_reports_llm_config_without_secrets(monkeypatch) -> None:
    import src.bot.slack_bot as sb

    monkeypatch.setenv("ENABLE_LOCAL_LLM", "1")
    monkeypatch.setenv("SLACK_BOT_TOKEN", "xoxb-secret-should-not-appear")
    info = sb.get_startup_info()
    assert info["enable_local_llm"] == "1"
    assert info["n_gpu_layers"] == "24"
    assert info["n_ctx"] == "2048"
    assert "xoxb-secret" not in str(info)

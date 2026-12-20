"""Unit tests for dynamic [E#] evidence tag expansion and fallback safety."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.llm.local_qwen import expand_evidence_tags, strip_thinking

EV_MAP = {
    "E1": {"so_ky_hieu": "91/2025/QH15", "article_number": "14"},
    "E2": {"so_ky_hieu": "356/2025/NĐ-CP", "article_number": "5"},
}


def test_strip_thinking_preserves_evidence_tags() -> None:
    cleaned = strip_thinking("• Xóa dữ liệu khi có yêu cầu [E1].\n• Thực hiện trong 20 ngày [E2].")
    assert "[E1]" in cleaned
    assert "[E2]" in cleaned


def test_expand_evidence_tags_maps_valid_and_drops_unknown() -> None:
    text = "• Xóa dữ liệu [E1].\n• Thời hạn 20 ngày [E2].\n• Ý thừa [E99]."
    expanded, used = expand_evidence_tags(text, EV_MAP)
    assert "(Điều 14, 91/2025/QH15)" in expanded
    assert "(Điều 5, 356/2025/NĐ-CP)" in expanded
    assert "[E1]" not in expanded
    assert "[E2]" not in expanded
    assert "[E99]" not in expanded
    assert len(used) == 2


def test_expand_evidence_tags_returns_empty_used_when_no_tags() -> None:
    text = "• Xóa dữ liệu (Điều 14, 91/2025/QH15)."
    expanded, used = expand_evidence_tags(text, EV_MAP)
    assert "(Điều 14, 91/2025/QH15)" in expanded
    assert used == []


def test_strip_thinking_cuts_english_leaks_and_filler() -> None:
    raw = (
        "Doanh nghiệp cần bảo vệ dữ liệu [E1].\n"
        "Okay, let's see what else I should add.\n"
        "Có thể bạn quan tâm: thêm nội dung."
    )
    cleaned = strip_thinking(raw)
    assert "Okay, let's see" not in cleaned
    assert "Có thể bạn quan tâm" not in cleaned
    assert "[E1]" in cleaned


def test_strip_thinking_splits_inline_numbered_items() -> None:
    raw = "Doanh nghiệp phải bảo vệ dữ liệu cá nhân. 1. Áp dụng mã hóa [E1]. 2. Xây dựng quy trình [E2]."
    cleaned = strip_thinking(raw)
    assert "1. Áp dụng mã hóa" in cleaned
    assert "2. Xây dựng quy trình" in cleaned
    assert "\n1. Áp dụng" in cleaned
    assert "\n2. Xây dựng" in cleaned


def test_strip_thinking_splits_inline_bullet_and_bold_section() -> None:
    raw = "Mở đầu ngắn gọn. *1. Bảo mật dữ liệu* • Áp dụng mã hóa [E1]. • Phân quyền truy cập [E2]. *2. Thời hạn phản hồi* • Phản hồi trong 20 ngày [E2]."
    cleaned = strip_thinking(raw)
    assert "\n• Áp dụng mã hóa" in cleaned
    assert "\n• Phân quyền truy cập" in cleaned
    assert "\n\n*2. Thời hạn phản hồi*" in cleaned


def test_split_inline_numbered_sections_positive_and_idempotent() -> None:
    from src.llm.local_qwen import _split_inline_numbered_sections

    raw = "Xử lý xong (Điều 5). 2. Đảm bảo an toàn. *3. Ứng phó sự cố*. **4. Lưu trữ hồ sơ**"
    once = _split_inline_numbered_sections(raw)
    twice = _split_inline_numbered_sections(once)
    assert once == twice
    assert "\n\n2. Đảm bảo an toàn." in once
    assert "\n\n*3. Ứng phó sự cố*" in once
    assert "\n\n**4. Lưu trữ hồ sơ**" in once


def test_split_inline_numbered_sections_negative_cases() -> None:
    from src.llm.local_qwen import _split_inline_numbered_sections

    raw = (
        "Áp dụng Điều 2. Quy định chung. Xem Khoản 1. Yêu cầu. "
        "Phiên bản 2.0 và Năm 2025. Tiếp theo.\n"
        "*Nguồn:*\n1. 91/2025/QH15 · Điều 4\n2. 356/2025/NĐ-CP · Điều 5"
    )
    out = _split_inline_numbered_sections(raw)
    assert out == raw


def test_split_inline_numbered_sections_after_evidence_tag() -> None:
    from src.llm.local_qwen import _split_inline_numbered_sections

    raw = "• Thực hiện thông báo [E1] 2. Quy định về trách nhiệm [E2]"
    out = _split_inline_numbered_sections(raw)
    assert "\n\n2. Quy định về trách nhiệm [E2]" in out

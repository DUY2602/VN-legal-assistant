"""Unit tests for query-aware snippet slicing helper."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.database.vbpl_hybrid_search import extract_relevant_snippet


def test_snippet_preserves_late_deadline_clause_past_400_chars() -> None:
    intro = "Quy định chung về nguyên tắc quản lý và trách nhiệm phối hợp giữa các cơ quan có liên quan. " * 6
    target = "Khi nhận được yêu cầu xóa dữ liệu cá nhân, bên kiểm soát phải hoàn thành trong thời hạn 20 ngày."
    content = intro + target
    assert len(intro) > 400
    snip = extract_relevant_snippet(content, "thời hạn xóa dữ liệu cá nhân", max_chars=350)
    assert "20 ngày" in snip
    assert len(snip) <= 350


def test_snippet_fallback_on_empty_query_or_no_overlap() -> None:
    content = "Đoạn mở đầu rất quan trọng. Đoạn thứ hai bổ sung chi tiết về thủ tục hành chính."
    assert extract_relevant_snippet(content, "", max_chars=40)
    assert len(extract_relevant_snippet(content, "", max_chars=40)) <= 40
    assert extract_relevant_snippet(content, "xyz_nonexistent_term", max_chars=40)
    assert len(extract_relevant_snippet(content, "xyz_nonexistent_term", max_chars=40)) <= 40

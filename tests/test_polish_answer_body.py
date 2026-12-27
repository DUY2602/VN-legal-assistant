"""Unit tests for _polish_answer_body (pure, idempotent cosmetic cleanup)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.bot.slack_bot import _polish_answer_body


def test_dedups_adjacent_identical_citations_and_keeps_distinct() -> None:
    s = "Quy định chung (Điều 14, 91/2025/QH15), (Điều 14, 91/2025/QH15)."
    assert _polish_answer_body(s) == "Quy định chung (Điều 14, 91/2025/QH15)."

    triple = "Áp dụng (Điều 5, 356/2025/NĐ-CP), (Điều 5, 356/2025/NĐ-CP), (Điều 5, 356/2025/NĐ-CP)."
    assert _polish_answer_body(triple) == "Áp dụng (Điều 5, 356/2025/NĐ-CP)."

    distinct = "Đối chiếu (Điều 14, 91/2025/QH15), (Điều 5, 356/2025/NĐ-CP)."
    assert _polish_answer_body(distinct) == distinct


def test_strips_single_leading_star_but_keeps_bold_and_bullet() -> None:
    s = "* Nội dung lạc dấu sao.\n**Tiêu đề in đậm**\n• Gạch đầu dòng chuẩn."
    assert _polish_answer_body(s) == "Nội dung lạc dấu sao.\n**Tiêu đề in đậm**\n• Gạch đầu dòng chuẩn."


def test_drops_meta_missing_line_only_when_substantive_body_remains() -> None:
    with_body = "Người lao động có quyền yêu cầu xóa dữ liệu cá nhân.\nNgữ cảnh hiện chưa nêu chi tiết về ý còn thiếu."
    assert _polish_answer_body(with_body) == "Người lao động có quyền yêu cầu xóa dữ liệu cá nhân."

    only_meta = "Ngữ cảnh hiện chưa nêu chi tiết về ý còn thiếu."
    assert _polish_answer_body(only_meta) == only_meta


def test_idempotent_and_preserves_sources_separately() -> None:
    body = "* Tóm tắt (Điều 14, 91/2025/QH15), (Điều 14, 91/2025/QH15).\n**Lưu ý:** giữ nguyên.\nNgữ cảnh hiện chưa nêu chi tiết về ý còn thiếu."
    once = _polish_answer_body(body)
    twice = _polish_answer_body(once)
    assert once == twice
    assert once == "Tóm tắt (Điều 14, 91/2025/QH15).\n**Lưu ý:** giữ nguyên."


def test_cleans_policy_dieu_muc_and_standalone_star() -> None:
    s = "*\nQuy trình onboarding 30 ngày (Điều Mục 1, POL-01)."
    assert _polish_answer_body(s) == "Quy trình onboarding 30 ngày (Mục 1, POL-01)."

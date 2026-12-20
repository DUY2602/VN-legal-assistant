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

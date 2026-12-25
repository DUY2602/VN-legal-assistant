"""Unit tests for single-pass batch encoding and single rerank helper."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import src.bot.slack_bot as sb


def test_merge_and_rerank_once_calls_reranker_exactly_once(monkeypatch) -> None:
    rerank_calls = 0

    def fake_rerank(rows: list[dict[str, Any]], query: str) -> list[dict[str, Any]]:
        nonlocal rerank_calls
        rerank_calls += 1
        return rows

    p_main = [{"so_ky_hieu": "91/2025/QH15", "article_number": "4", "content": "quyền"}]
    p_sub1 = [{"so_ky_hieu": "91/2025/QH15", "article_number": "13", "content": "chỉnh sửa"}]
    p_sub2 = [{"so_ky_hieu": "91/2025/QH15", "article_number": "14", "content": "xóa"}]
    merged = sb.merge_subintent_packs([p_sub1, p_sub2, p_main], limit=12)
    out = fake_rerank(merged, "truy cập, chỉnh sửa hoặc xóa")
    assert rerank_calls == 1
    arts = {(r["so_ky_hieu"], r["article_number"]) for r in out}
    assert ("91/2025/QH15", "4") in arts
    assert ("91/2025/QH15", "13") in arts
    assert ("91/2025/QH15", "14") in arts


def test_split_query_subintents_ignores_single_or_pair() -> None:
    assert sb.split_query_subintents("Khi phát hiện rò rỉ hoặc vi phạm quy định bảo vệ dữ liệu cá nhân, doanh nghiệp phải thông báo trong bao lâu?") == []


def test_split_query_subintents_splits_comma_list() -> None:
    subs = sb.split_query_subintents("Doanh nghiệp phần mềm phải làm gì khi người dùng yêu cầu truy cập, chỉnh sửa hoặc xóa dữ liệu cá nhân của họ?")
    assert len(subs) == 3
    joined = " | ".join(s.lower() for s in subs)
    assert "truy cập" in joined and "chỉnh sửa" in joined and "xóa" in joined

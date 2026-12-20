"""TDD tests for general multi-intent retrieval splitting and round-robin pack merging."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.bot.slack_bot import merge_subintent_packs, split_query_subintents


def test_split_query_subintents_extracts_multiple_actions_generically() -> None:
    q = "Doanh nghiệp phần mềm phải làm gì khi người dùng yêu cầu truy cập, chỉnh sửa hoặc xóa dữ liệu cá nhân của họ?"
    subs = split_query_subintents(q)
    assert len(subs) >= 3
    joined = " | ".join(s.lower() for s in subs)
    assert "truy cập" in joined
    assert "chỉnh sửa" in joined
    assert "xóa" in joined


def test_split_query_subintents_skips_single_intent_query() -> None:
    q = "Thời hạn lưu trữ dữ liệu cá nhân là bao lâu?"
    assert split_query_subintents(q) == []


def test_merge_subintent_packs_dedups_and_interleaves_each_intent() -> None:
    p1 = [
        {"so_ky_hieu": "91/2025/QH15", "article_number": "4", "content": "quyền truy cập"},
        {"so_ky_hieu": "71/2007/NĐ-CP", "article_number": "16", "content": "chung cũ"},
    ]
    p2 = [
        {"so_ky_hieu": "91/2025/QH15", "article_number": "13", "content": "chỉnh sửa dữ liệu"},
        {"so_ky_hieu": "91/2025/QH15", "article_number": "4", "content": "trùng lặp"},
    ]
    p3 = [
        {"so_ky_hieu": "91/2025/QH15", "article_number": "14", "content": "xóa dữ liệu"},
        {"so_ky_hieu": "356/2025/NĐ-CP", "article_number": "5", "content": "thời hạn xóa"},
    ]
    merged = merge_subintent_packs([p1, p2, p3], limit=5)
    arts = [(it["so_ky_hieu"], it["article_number"]) for it in merged]
    assert len(arts) == len(set(arts)), "Duplicate article must not appear twice"
    assert ("91/2025/QH15", "4") in arts
    assert ("91/2025/QH15", "13") in arts
    assert ("91/2025/QH15", "14") in arts
    assert ("356/2025/NĐ-CP", "5") in arts

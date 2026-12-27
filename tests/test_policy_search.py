"""Unit tests for in-memory internal policy section search, caching, and routing."""
from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.database.policy_search import (
    classify_query_route,
    clear_policy_cache,
    load_policy_sections,
    search_policy_sections,
    split_policy_sections,
)

SAMPLE_POLICIES = [
    {
        "id": 1,
        "code": "POL-01",
        "title": "Chính sách Onboarding",
        "category": "People",
        "status": "Approved",
        "scope_status": "in_scope",
        "content_text": (
            "# Onboarding\n"
            "## Mục 1. Thời gian\nQuy trình Onboarding kéo dài 30 ngày đầu.\n"
            "## Mục 2. Hồ sơ\nNộp CCCD và bằng cấp."
        ),
    },
    {
        "id": 2,
        "code": "POL-99",
        "title": "Bản nháp chưa duyệt",
        "category": "Other",
        "status": "Draft",
        "scope_status": "in_scope",
        "content_text": "Nội dung nháp không được phép trả lời.",
    },
    {
        "id": 3,
        "code": "POL-10",
        "title": "Chính sách nghỉ phép năm (PTO)",
        "category": "Leave",
        "status": "Approved",
        "scope_status": "in_scope",
        "content_text": "Nhân viên chính thức được 15 ngày phép năm có hưởng lương.",
    },
]


def test_split_sections_and_fallback() -> None:
    secs = split_policy_sections(SAMPLE_POLICIES[0])
    assert len(secs) == 2
    assert secs[0]["so_ky_hieu"] == "POL-01"
    assert secs[0]["domain"] == "internal_policy"
    assert "Mục 1" in secs[0]["heading_path"]
    assert secs[0]["source_document_url"] == "internal://POL-01"

    fb = split_policy_sections(SAMPLE_POLICIES[2])
    assert len(fb) == 1
    assert fb[0]["so_ky_hieu"] == "POL-10"
    assert "15 ngày phép" in fb[0]["content"]


def test_pol_code_match_and_cache_ttl_and_fail_safe() -> None:
    clear_policy_cache()
    calls = 0

    def _fetch():
        nonlocal calls
        calls += 1
        return SAMPLE_POLICIES

    secs1 = load_policy_sections(_fetch, ttl_seconds=0.2, kb_version=1)
    assert len(secs1) == 3  # Draft POL-99 filtered out
    assert calls == 1

    # Cache hit
    load_policy_sections(_fetch, ttl_seconds=0.2, kb_version=1)
    assert calls == 1

    # kb_version change invalidates cache
    load_policy_sections(_fetch, ttl_seconds=60.0, kb_version=2)
    assert calls == 2

    # TTL expiry invalidates cache
    load_policy_sections(_fetch, ttl_seconds=0.05, kb_version=2)
    time.sleep(0.06)
    load_policy_sections(_fetch, ttl_seconds=0.05, kb_version=2)
    assert calls >= 3

    # Explicit POL-01 filters strictly to POL-01 when present
    hits = search_policy_sections("Theo POL-01, Onboarding kéo dài bao lâu?", secs1, limit=3)
    assert hits and all(h["so_ky_hieu"] == "POL-01" for h in hits)

    # Non-existent POL-999 must return [] (never fall back to unrelated policies)
    assert search_policy_sections("Theo POL-999, làm việc từ xa ra sao?", secs1, limit=3) == []

    # Fail-safe when Supabase raises
    clear_policy_cache()
    def _boom():
        raise RuntimeError("supabase down")
    assert load_policy_sections(_boom, kb_version=99) == []


def test_classify_query_route() -> None:
    assert classify_query_route("Theo chính sách nội bộ POL-01, Onboarding kéo dài bao lâu?") == "internal_policy"
    assert classify_query_route("Quy định nội bộ về nghỉ phép năm?") == "internal_policy"
    assert classify_query_route("Chính sách dùng thiết bị cá nhân và xác thực đa yếu tố quy định thế nào?") == "internal_policy"
    assert classify_query_route("Chính sách pháp luật về bảo vệ dữ liệu cá nhân quy định nguyên tắc xử lý dữ liệu thế nào?") == "legal"
    assert classify_query_route("Điều 38 của 91/2025/QH15 quy định gì?") == "legal"
    assert classify_query_route("So sánh Điều 5 356/2025/NĐ-CP?") == "legal"
    assert classify_query_route("So sánh POL-27 với Điều 14 của 91/2025/QH15") == "hybrid"
    assert classify_query_route("Thời gian nghỉ phép năm (PTO) của công ty là bao nhiêu?") == "hybrid"

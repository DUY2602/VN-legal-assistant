"""Tests that off-corpus internal policy queries abstain instead of matching generic admin words."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.database.vbpl_abstention import assess_hybrid_evidence


def test_internal_leave_policy_abstains_on_generic_word_overlap() -> None:
    question = "Khi nhân viên xin nghỉ phép dài ngày, doanh nghiệp cần lưu hồ sơ những gì?"
    rows = [
        {
            "vbpl_id": "30/2011",
            "so_ky_hieu": "30/2011/TT-BTTTT",
            "article_number": "25",
            "source_document_url": "https://vbpl.vn/30",
            "content": "Điều 25. Lưu trữ hồ sơ của doanh nghiệp và nhân viên ký hợp đồng ngày tháng năm.",
        },
        {
            "vbpl_id": "130/2018",
            "so_ky_hieu": "130/2018/NĐ-CP",
            "article_number": "16",
            "source_document_url": "https://vbpl.vn/130",
            "content": "Điều 16. Quản lý hồ sơ doanh nghiệp lưu trữ theo quy định.",
        },
    ]
    decision = assess_hybrid_evidence(question, rows, corpus_as_of="2026-12-22")
    assert decision["abstained"] is True
    assert decision["status"] == "insufficient_basis"
    assert decision["results"] == []


def test_supported_personal_data_query_passes_gate() -> None:
    question = "Doanh nghiệp phải làm gì khi người dùng yêu cầu xóa dữ liệu cá nhân?"
    rows = [
        {
            "vbpl_id": "179252",
            "so_ky_hieu": "91/2025/QH15",
            "article_number": "14",
            "source_document_url": "https://vbpl.vn/91",
            "content": "Điều 14. Xóa dữ liệu cá nhân. Doanh nghiệp phải xóa dữ liệu cá nhân khi người dùng yêu cầu.",
        },
    ]
    decision = assess_hybrid_evidence(question, rows, corpus_as_of="2026-12-22")
    assert decision["abstained"] is False
    assert decision["status"] == "supported_candidates"
    assert len(decision["results"]) == 1

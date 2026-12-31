"""Tests for balanced abstention threshold and per-row evidence relevance filtering."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.database.vbpl_abstention import assess_hybrid_evidence


def test_internal_leave_policy_abstains_when_coverage_below_floor() -> None:
    question = "Khi nhân viên xin nghỉ phép dài ngày, doanh nghiệp cần lưu hồ sơ những gì?"
    rows = [
        {
            "vbpl_id": "30/2011",
            "so_ky_hieu": "30/2011/TT-BTTTT",
            "article_number": "25",
            "source_document_url": "https://vbpl.vn/30",
            "content": "Điều 25. Lưu trữ thông tin của doanh nghiệp và hợp đồng điện tử.",
        },
        {
            "vbpl_id": "130/2018",
            "so_ky_hieu": "130/2018/NĐ-CP",
            "article_number": "16",
            "source_document_url": "https://vbpl.vn/130",
            "content": "Điều 16. Chứng thư số và chữ ký số trong giao dịch điện tử.",
        },
    ]
    decision = assess_hybrid_evidence(question, rows, corpus_as_of="2026-12-22")
    assert decision["abstained"] is True
    assert decision["status"] == "insufficient_basis"
    assert decision["results"] == []


def test_supported_query_passes_and_filters_out_off_topic_rows() -> None:
    question = "Doanh nghiệp phải xóa dữ liệu cá nhân của người lao động khi nào?"
    good_row = {
        "vbpl_id": "179252",
        "so_ky_hieu": "91/2025/QH15",
        "article_number": "25",
        "source_document_url": "https://vbpl.vn/91",
        "content": "Điều 25. Doanh nghiệp phải xóa dữ liệu cá nhân của người lao động sau khi chấm dứt hợp đồng.",
    }
    bad_row = {
        "vbpl_id": "04/VBHN",
        "so_ky_hieu": "04/VBHN-BKHCN",
        "article_number": "61",
        "source_document_url": "https://vbpl.vn/04",
        "content": "Điều 61. Thủ tục cấp văn bằng bảo hộ sáng chế và kiểu dáng công nghiệp.",
    }
    decision = assess_hybrid_evidence(question, [good_row, bad_row], corpus_as_of="2026-12-22")
    assert decision["abstained"] is False
    assert decision["status"] == "supported_candidates"
    ids = [r["vbpl_id"] for r in decision["results"]]
    assert "179252" in ids
    assert "04/VBHN" not in ids


def test_semantic_rerank_score_rejects_off_topic_high_lexical_overlap() -> None:
    question = "Khi nhân viên xin nghỉ phép dài ngày, doanh nghiệp cần lưu hồ sơ những gì?"
    rows = [
        {
            "vbpl_id": "30/2011",
            "so_ky_hieu": "30/2011/TT-BTTTT",
            "article_number": "25",
            "source_document_url": "https://vbpl.vn/30",
            "content": "Điều 25. Giấy phép và lưu trữ hồ sơ doanh nghiệp nhân viên dài ngày.",
            "rerank_score": -3.8,
        },
        {
            "vbpl_id": "04/VBHN",
            "so_ky_hieu": "04/VBHN-BKHCN",
            "article_number": "61",
            "source_document_url": "https://vbpl.vn/04",
            "content": "Điều 61. Sở hữu công nghiệp, cấp giấy phép và lưu hồ sơ doanh nghiệp.",
            "rerank_score": -4.4,
        },
    ]
    decision = assess_hybrid_evidence(question, rows, corpus_as_of="2026-12-22")
    assert decision["abstained"] is True
    assert "retrieved_evidence_below_semantic_rerank_floor" in decision["reason_codes"]
    assert decision["results"] == []


def test_labor_record_retention_abstains_when_core_topic_missing() -> None:
    question = "Doanh nghiệp phải lưu trữ hồ sơ lao động của nhân viên trong bao lâu?"
    rows = [
        {
            "vbpl_id": "53/2022",
            "so_ky_hieu": "53/2022/NĐ-CP",
            "article_number": "27",
            "source_document_url": "https://vbpl.vn/53",
            "content": "Điều 27. Doanh nghiệp phải lưu trữ dữ liệu an ninh mạng trong thời gian tối thiểu 24 tháng.",
            "rerank_score": -0.5,
        },
        {
            "vbpl_id": "91/2025",
            "so_ky_hieu": "91/2025/QH15",
            "article_number": "25",
            "source_document_url": "https://vbpl.vn/91",
            "content": "Điều 25. Xử lý dữ liệu cá nhân của người lao động khi chấm dứt hợp đồng.",
            "rerank_score": -0.8,
        },
    ]
    decision = assess_hybrid_evidence(question, rows, corpus_as_of="2026-12-22")
    assert decision["abstained"] is True
    assert "retrieved_evidence_missing_core_topic" in decision["reason_codes"]
    assert decision["results"] == []


def test_foreign_scope_expanded_positive_and_negative() -> None:
    from src.database.vbpl_abstention import _FOREIGN_SCOPE, _fold, is_english_query

    assert _FOREIGN_SCOPE.search(_fold("Theo GDPR của EU, doanh nghiệp phải báo vi phạm trong 72 giờ?"))
    assert _FOREIGN_SCOPE.search(_fold("Luật CCPA và HIPAA quy định gì?"))
    assert _FOREIGN_SCOPE.search(_fold("Liên minh châu Âu quy định gì về dữ liệu?"))
    # Negative: valid Vietnamese query without foreign jurisdiction
    assert not _FOREIGN_SCOPE.search(_fold("Doanh nghiệp Việt Nam phải xóa dữ liệu cá nhân khi nào?"))
    assert not _FOREIGN_SCOPE.search(_fold("Người lao động được yêu cầu xem dữ liệu cá nhân không?"))

    # English query detector (general, no hardcoded Civil Code / Q18)
    assert is_english_query("What are the validity requirements under Article 117 of Civil Code?") is True
    assert is_english_query("When must a company delete personal data of employees?") is True
    assert is_english_query("Doanh nghiệp phải xóa dữ liệu cá nhân khi nào?") is False
    assert is_english_query("Nghi dinh 356/2025/ND-CP quy dinh gi?") is False

"""Unit tests for generic (doc_code, article) extraction, dedup merge, and EN->VI translation."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.database.query_helpers import (
    extract_doc_article_pairs,
    merge_exact_chunks,
    preserves_codes_and_articles,
    translate_en_to_vi_local,
)
from src.database.vbpl_abstention import assess_hybrid_evidence


def test_extract_multi_doc_multi_article_pairs() -> None:
    q = "Đối chiếu Điều 4 Luật 91/2025/QH15 và Điều 21, 22 VBHN 39/VBHN-VPQH"
    pairs = extract_doc_article_pairs(q)
    assert ("91/2025/QH15", "4") in pairs
    assert ("39/VBHN-VPQH", "21") in pairs
    assert ("39/VBHN-VPQH", "22") in pairs


def test_merge_exact_chunks_deduplicates_by_chunk_id() -> None:
    base = [{"chunk_id": "c1", "content": "old"}, {"chunk_id": "c2", "content": "keep"}]
    exact = [{"chunk_id": "c1", "content": "exact"}, {"chunk_id": "c3", "content": "new"}]
    merged = merge_exact_chunks(base, exact)
    ids = [r["chunk_id"] for r in merged]
    assert ids == ["c1", "c3", "c2"]


def test_missing_article_still_abstains_strictly() -> None:
    q = "Theo Điều 999 Luật 91/2025/QH15 quy định gì về dữ liệu cá nhân?"
    rows = [
        {
            "vbpl_id": "179252",
            "so_ky_hieu": "91/2025/QH15",
            "article_number": "4",
            "source_document_url": "https://vbpl.vn/91",
            "content": "Điều 4. Quyền và nghĩa vụ về dữ liệu cá nhân.",
            "rerank_score": 1.2,
        }
    ]
    dec = assess_hybrid_evidence(q, rows, corpus_as_of="2026-12-22")
    assert dec["abstained"] is True
    assert "explicit_article_not_found_for_requested_source" in dec["reason_codes"]


def test_en_to_vi_preserves_codes_and_falls_back_on_error() -> None:
    q_vi = "Doanh nghiệp phải xóa dữ liệu cá nhân khi nào?"
    out_vi, flag_vi = translate_en_to_vi_local(q_vi, llm_fn=lambda _p: "SHOULD NOT CALL")
    assert (out_vi, flag_vi) == (q_vi, False)

    q_en = "What are the validity requirements under Article 117 of Law 91/2015/QH13?"
    assert preserves_codes_and_articles(q_en, "Điều kiện có hiệu lực theo Điều 117 Luật 91/2015/QH13 là gì?") is True
    assert preserves_codes_and_articles(q_en, "Điều kiện có hiệu lực là gì?") is False

    out_ok, flag_ok = translate_en_to_vi_local(
        q_en,
        llm_fn=lambda _p: "Điều kiện có hiệu lực theo Điều 117 Luật 91/2015/QH13 là gì?",
    )
    assert flag_ok is True
    assert "91/2015/QH13" in out_ok and "Điều 117" in out_ok

    def _boom(_p: str) -> str:
        raise RuntimeError("llm down")

    out_fb, flag_fb = translate_en_to_vi_local(q_en, llm_fn=_boom)
    assert (out_fb, flag_fb) == (q_en, False)


def test_multi_doc_pair_verification_passes_when_all_present_and_abstains_when_one_missing() -> None:
    q = "Đối chiếu Điều 4 Luật 91/2025/QH15 và Điều 21 VBHN 39/VBHN-VPQH về dữ liệu cá nhân."
    row_a = {
        "vbpl_id": "179252",
        "so_ky_hieu": "91/2025/QH15",
        "article_number": "4",
        "source_document_url": "https://vbpl.vn/91",
        "content": "Điều 4. Quyền của chủ thể dữ liệu cá nhân đối chiếu VBHN.",
        "rerank_score": 1.0,
    }
    row_b = {
        "vbpl_id": "39vbhn",
        "so_ky_hieu": "39/VBHN-VPQH",
        "article_number": "21",
        "source_document_url": "https://vbpl.vn/39",
        "content": "Điều 21. Thu thập và xử lý dữ liệu cá nhân.",
        "rerank_score": 0.9,
    }
    dec_ok = assess_hybrid_evidence(q, [row_a, row_b], corpus_as_of="2026-12-22")
    assert "explicit_article_not_found_for_requested_source" not in dec_ok["reason_codes"]

    q_miss = "Đối chiếu Điều 4 Luật 91/2025/QH15 và Điều 999 VBHN 39/VBHN-VPQH về dữ liệu cá nhân."
    dec_miss = assess_hybrid_evidence(q_miss, [row_a, row_b], corpus_as_of="2026-12-22")
    assert dec_miss["abstained"] is True
    assert "explicit_article_not_found_for_requested_source" in dec_miss["reason_codes"]


def test_multi_pair_comparison_bypasses_single_article_fastpath_and_keeps_both() -> None:
    from src.bot.slack_bot import build_pair_prioritized_pack, is_single_article_fastpath

    q_cmp = "So sánh Điều 38 của 91/2025/QH15 và Điều 5 của 356/2025/NĐ-CP về việc xóa dữ liệu cá nhân."
    pairs_cmp = extract_doc_article_pairs(q_cmp)
    assert len(pairs_cmp) == 2
    assert is_single_article_fastpath(q_cmp, pairs_cmp) is False

    q_single = "Điều 38 của 91/2025/QH15 quy định gì?"
    pairs_single = extract_doc_article_pairs(q_single)
    assert len(pairs_single) == 1
    assert is_single_article_fastpath(q_single, pairs_single) is True

    pack = [
        {"chunk_id": "noise1", "so_ky_hieu": "10/2024/NĐ-CP", "article_number": "1", "content": "noise"},
        {"chunk_id": "noise2", "so_ky_hieu": "11/2024/NĐ-CP", "article_number": "2", "content": "noise"},
        {"chunk_id": "noise3", "so_ky_hieu": "12/2024/NĐ-CP", "article_number": "3", "content": "noise"},
        {"chunk_id": "a38", "so_ky_hieu": "91/2025/QH15", "article_number": "38", "content": "Xóa dữ liệu."},
        {"chunk_id": "b5", "so_ky_hieu": "356/2025/NĐ-CP", "article_number": "5", "content": "Phản hồi 02 ngày."},
    ]
    top_pack = build_pair_prioritized_pack(pack, pairs_cmp, limit=5)
    top_ids = {r["chunk_id"] for r in top_pack}
    assert "a38" in top_ids and "b5" in top_ids
    assert [r["chunk_id"] for r in top_pack[:2]] == ["a38", "b5"]

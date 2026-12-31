"""Unit tests for the shared EvidencePipeline module using pure fake adapters."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.database.evidence_pipeline import run_evidence_pipeline


def _fake_rerank(rows: list[dict[str, Any]], _q: str) -> list[dict[str, Any]]:
    out = []
    for i, r in enumerate(rows):
        copy = dict(r)
        copy.setdefault("rerank_score", 1.5 - i * 0.1)
        out.append(copy)
    return out


def test_english_query_translates_and_attaches_rerank_score() -> None:
    seen_q: list[str] = []

    def _tr(q: str) -> tuple[str, bool]:
        return "Quyền xóa dữ liệu theo Điều 38 Luật 91/2025/QH15 là gì?", True

    def _rpc(q: str) -> list[dict[str, Any]]:
        seen_q.append(q)
        return [
            {
                "chunk_id": "c38",
                "vbpl_id": "91",
                "so_ky_hieu": "91/2025/QH15",
                "article_number": "38",
                "source_document_url": "https://vbpl.vn/91",
                "content": "Điều 38. Quyền xóa dữ liệu cá nhân.",
            }
        ]

    res = run_evidence_pipeline(
        "What does Article 38 of Law 91/2025/QH15 say about deleting personal data?",
        translate_fn=_tr,
        rpc_search_fn=_rpc,
        exact_fetch_fn=lambda _ps: [],
        rerank_fn=_fake_rerank,
    )
    assert res["was_translated"] is True
    assert "91/2025/QH15" in seen_q[0]
    assert res["is_single_article_fastpath"] is True
    assert all("rerank_score" in r for r in res["ranked"])
    assert res["gate_decision"]["abstained"] is False


def test_multi_pair_comparison_bypasses_fastpath_and_keeps_both_pairs() -> None:
    noise = [
        {
            "chunk_id": f"n{i}",
            "vbpl_id": f"n{i}",
            "so_ky_hieu": f"1{i}/2024/NĐ-CP",
            "article_number": str(i),
            "source_document_url": "https://vbpl.vn/n",
            "content": "Nội dung phụ về dữ liệu cá nhân.",
        }
        for i in range(4)
    ]
    exact = [
        {
            "chunk_id": "a38",
            "vbpl_id": "91",
            "so_ky_hieu": "91/2025/QH15",
            "article_number": "38",
            "source_document_url": "https://vbpl.vn/91",
            "content": "Điều 38. Xóa dữ liệu cá nhân.",
        },
        {
            "chunk_id": "b5",
            "vbpl_id": "356",
            "so_ky_hieu": "356/2025/NĐ-CP",
            "article_number": "5",
            "source_document_url": "https://vbpl.vn/356",
            "content": "Điều 5. Phản hồi yêu cầu xóa dữ liệu cá nhân trong 02 ngày.",
        },
    ]

    res = run_evidence_pipeline(
        "So sánh Điều 38 của 91/2025/QH15 và Điều 5 của 356/2025/NĐ-CP về xóa dữ liệu cá nhân.",
        rpc_search_fn=lambda _q: noise,
        exact_fetch_fn=lambda _ps: exact,
        rerank_fn=_fake_rerank,
        top_pack_limit=3,
    )
    assert res["is_single_article_fastpath"] is False
    assert res["is_multi_pair_or_compare"] is True
    assert res["exact_count"] == 2
    top_ids = [r["chunk_id"] for r in res["top_pack"][:2]]
    assert top_ids == ["a38", "b5"]
    assert res["gate_decision"]["abstained"] is False


def test_missing_pair_still_abstains_strictly() -> None:
    res = run_evidence_pipeline(
        "Đối chiếu Điều 38 của 91/2025/QH15 và Điều 999 của 356/2025/NĐ-CP về dữ liệu cá nhân.",
        rpc_search_fn=lambda _q: [
            {
                "chunk_id": "a38",
                "vbpl_id": "91",
                "so_ky_hieu": "91/2025/QH15",
                "article_number": "38",
                "source_document_url": "https://vbpl.vn/91",
                "content": "Điều 38. Quyền xóa dữ liệu cá nhân.",
            }
        ],
        exact_fetch_fn=lambda _ps: [],
        rerank_fn=_fake_rerank,
    )
    assert res["gate_decision"]["abstained"] is True
    assert "explicit_article_not_found_for_requested_source" in res["gate_decision"]["reason_codes"]

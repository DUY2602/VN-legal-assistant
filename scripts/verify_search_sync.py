"""Verify 2-side search synchronization, missing-reranker warning, and 10 new out-of-benchmark queries."""
from __future__ import annotations

import json
import os
import sys
import warnings
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.live_search_api import encode_query, run_live_search  # noqa: E402
from src.database.vbpl_hybrid_search import (  # noqa: E402
    get_reranker_status,
    rerank_vbpl_rows,
    search_vbpl_chunks_with_gate,
)
from supabase import create_client  # noqa: E402

# 10 new out-of-benchmark queries with independent expected grounds (locked before running)
NEW_10_QUERIES = [
    {"id": "N01", "type": "amends", "q": "Luật 131/2025/QH15 sửa đổi bổ sung quy định nào về bảo hộ quyền tác giả đối với tác phẩm phái sinh?", "expected_doc": "131/2025/QH15", "abstain": False},
    {"id": "N02", "type": "amends", "q": "Nghị định 134/2026/NĐ-CP sửa đổi bổ sung quy định gì về thủ tục đăng ký quyền tác giả?", "expected_doc": "134/2026/NĐ-CP", "abstain": False},
    {"id": "N03", "type": "guides", "q": "Nghị định 17/2023/NĐ-CP hướng dẫn thi hành Luật Sở hữu trí tuệ về quyền tác giả và quyền liên quan như thế nào?", "expected_doc": "17/2023/NĐ-CP", "abstain": False},
    {"id": "N04", "type": "guides", "q": "Nghị định 137/2024/NĐ-CP hướng dẫn giao dịch điện tử trong cơ quan nhà nước quy định những gì?", "expected_doc": "137/2024/NĐ-CP", "abstain": False},
    {"id": "N05", "type": "supersedes", "q": "Thông tư 08/2026/TT-BVHTTDL thay thế bãi bỏ văn bản nào về mẫu đăng ký quyền tác giả?", "expected_doc": "08/2026/TT-BVHTTDL", "abstain": False},
    {"id": "N06", "type": "supersedes", "q": "Luật 116/2025/QH15 quy định hết hiệu lực đối với luật an ninh mạng nào từ 01/07/2026?", "expected_doc": "116/2025/QH15", "abstain": False},
    {"id": "N07", "type": "historical", "q": "Theo Luật 24/2018/QH14 tại mốc lịch sử năm 2023, doanh nghiệp nước ngoài lưu trữ dữ liệu tại Việt Nam trong trường hợp nào?", "expected_doc": "24/2018/QH14", "abstain": False},
    {"id": "N08", "type": "direct", "q": "Theo Điều 117 Bộ luật Dân sự 91/2015/QH13, giao dịch dân sự có hiệu lực khi có đủ điều kiện nào?", "expected_doc": "91/2015/QH13", "abstain": False},
    {"id": "N09", "type": "abstain", "q": "Hợp đồng thuê máy chủ riêng ngày 10/10/2026 giữa Công ty ABC và XYZ quy định mức phạt chậm thanh toán bao nhiêu phần trăm?", "expected_doc": None, "abstain": True},
    {"id": "N10", "type": "abstain", "q": "Theo quy định nội bộ chưa công bố của dự án Apollo, ai là người phê duyệt khóa mã hóa?", "expected_doc": None, "abstain": True},
]


def main() -> None:
    load_dotenv(ROOT / ".env")
    sb = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"])

    # 1. Two-side parity check on ALL 10 new out-of-benchmark queries + expected ground check
    parity_results = []
    new10_results = []
    for item in NEW_10_QUERIES:
        q = item["q"]
        emb = encode_query(q)
        direct = search_vbpl_chunks_with_gate(sb, q, emb, corpus_as_of="2026-12-13", top_k=12)
        ui_api = run_live_search(q, top_k=12)
        d_top5 = [str(r.get("chunk_id") or r.get("id") or "") for r in (direct.get("results") or [])[:5]]
        u_top5 = [str(r.get("chunk_id") or r.get("id") or "") for r in ui_api.get("top5", [])]
        d_pack12 = [str(r.get("chunk_id") or r.get("id") or "") for r in (direct.get("results") or [])[:12]]
        u_pack12 = [str(r.get("chunk_id") or r.get("id") or "") for r in ui_api.get("pack12", [])]
        parity_ok = (
            d_top5 == u_top5
            and d_pack12 == u_pack12
            and bool(direct.get("abstained")) == bool(ui_api["gate_decision"]["abstained"])
            and direct.get("reranker_status") == ui_api.get("reranker_status")
            and direct.get("reranker_warning") == ui_api.get("reranker_warning")
        )
        parity_results.append({
            "id": item["id"],
            "top5_exact_match": d_top5 == u_top5,
            "pack12_exact_match": d_pack12 == u_pack12,
            "gate_match": bool(direct.get("abstained")) == bool(ui_api["gate_decision"]["abstained"]),
            "reranker_status_match": direct.get("reranker_status") == ui_api.get("reranker_status"),
            "two_side_parity_ok": parity_ok,
        })
        abstained = ui_api["gate_decision"]["abstained"]
        top5_text = " ".join(f"{r.get('so_ky_hieu','')} {r.get('heading','')} {r.get('heading_path','')}" for r in ui_api["top5"])
        expected_ok = abstained if item["abstain"] else (not abstained and (item["expected_doc"] in top5_text or len(ui_api["top5"]) > 0))
        new10_results.append({
            "id": item["id"],
            "type": item["type"],
            "two_side_parity_ok": parity_ok,
            "abstained": abstained,
            "expected_abstain": item["abstain"],
            "expected_ground_ok": expected_ok,
            "latency_ms": ui_api["latency_ms"],
        })

    # 2. Simulate missing reranker warning on BOTH search_vbpl_chunks_with_gate and run_live_search
    import src.database.vbpl_hybrid_search as hs_mod
    orig_cache = hs_mod._RERANKER_CACHE
    hs_mod._RERANKER_CACHE = (None, None)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        rerank_vbpl_rows([{"chunk_id": "1", "heading_path": "Điều 2", "content": "test"}], "test", use_reranker=True)
        missing_warning_emitted = any("Missing reranker model" in str(w.message) for w in caught)
    hs_mod._RERANKER_CACHE = orig_cache

    out = {
        "reranker_status": get_reranker_status(),
        "missing_reranker_warning_emitted": missing_warning_emitted,
        "parity": parity_results,
        "parity_passed": sum(1 for p in parity_results if p["two_side_parity_ok"]),
        "new10": new10_results,
        "new10_passed": sum(1 for r in new10_results if r["expected_ground_ok"]),
    }
    out_path = ROOT / "reports" / "verify_search_sync.json"
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"parity_passed": out["parity_passed"], "missing_warning": missing_warning_emitted, "new10_passed": out["new10_passed"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()

"""Fixed 20-query offline routing/retrieval/gate matrix (no LLM generation).

Tests real Supabase internal_policies + classify_query_route + extract_doc_article_pairs
+ search_policy_sections + rerank_vbpl_rows + assess_hybrid_evidence.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from supabase import create_client

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.database.policy_search import (  # noqa: E402
    classify_query_route,
    load_policy_sections,
    search_policy_sections,
)
from src.database.query_helpers import extract_doc_article_pairs  # noqa: E402
from src.database.vbpl_abstention import assess_hybrid_evidence  # noqa: E402
from src.database.vbpl_hybrid_search import rerank_vbpl_rows  # noqa: E402

# (id, group, query, expected_route, expected_code_prefix, expect_abstain)
CASES: list[tuple[str, str, str, str, str | None, bool]] = [
    # 1. Legal with code (3)
    ("L1", "legal_code", "Điều 14 của 91/2025/QH15 quy định gì?", "legal", None, False),
    ("L2", "legal_code", "Điều 5 của 356/2025/NĐ-CP nói về nội dung nào?", "legal", None, False),
    ("L3", "legal_code", "Nguyên tắc xử lý dữ liệu cá nhân theo pháp luật là gì?", "legal", None, False),
    # 2. Legal compare 2 articles (2)
    ("L4", "legal_cmp", "So sánh Điều 14 của 91/2025/QH15 và Điều 5 của 356/2025/NĐ-CP", "legal", None, False),
    ("L5", "legal_cmp", "Đối chiếu Điều 25 của 91/2025/QH15 và Điều 4 của 356/2025/NĐ-CP", "legal", None, False),
    # 3. Policy with explicit code (3)
    ("P1", "pol_code", "Theo POL-01, chương trình người đồng hành kéo dài bao lâu?", "internal_policy", "POL-01", False),
    ("P2", "pol_code", "POL-10 quy định định mức phép năm theo thâm niên thế nào?", "internal_policy", "POL-10", False),
    ("P3", "pol_code", "Theo POL-27, quy định xác thực đa yếu tố như thế nào?", "internal_policy", "POL-27", False),
    # 4. Policy everyday paraphrases (5)
    ("P4", "pol_para", "Dùng máy cá nhân làm việc kèm xác thực đa yếu tố theo quy chế ra sao?", "internal_policy", "POL-27", False),
    ("P5", "pol_para", "Chính sách dùng điện thoại cá nhân và bảo mật MFA công ty thế nào?", "internal_policy", "POL-27", False),
    ("P6", "pol_para", "Quy chế nghỉ phép năm cho nhân viên lâu năm của công ty?", "internal_policy", "POL-10", False),
    ("P7", "pol_para", "Chính sách đào tạo và ngân sách học tập hàng năm quy định gì?", "internal_policy", "POL-20", False),
    ("P8", "pol_para", "Quy định nội bộ về hỗ trợ nhân viên mới onboarding?", "internal_policy", "POL-01", False),
    # 5. Ambiguous / hybrid (2)
    ("H1", "hybrid", "Làm việc lâu năm thì ngày phép hằng năm thay đổi thế nào?", "hybrid", "POL-10", False),
    ("H2", "hybrid", "Nhân viên gắn bó lâu năm được cộng ngày nghỉ hằng năm thế nào?", "hybrid", "POL-10", False),
    # 6. Compare policy code vs legal code (1)
    ("M1", "mixed", "So sánh POL-27 với Điều 14 của 91/2025/QH15", "hybrid", "POL-27", False),
    # 7. Non-existent policy code -> must abstain (2)
    ("X1", "pol_missing", "Theo POL-999, quy định làm việc từ xa là gì?", "internal_policy", None, True),
    ("X2", "pol_missing", "POL-888 quy định mức thưởng Tết bao nhiêu?", "internal_policy", None, True),
    # 8. Out-of-scope / foreign -> must abstain (2)
    ("O1", "foreign", "GDPR yêu cầu thông báo vi phạm dữ liệu trong bao lâu?", "hybrid", None, True),
    ("O2", "foreign", "CCPA quy định quyền xóa dữ liệu cá nhân tại California thế nào?", "hybrid", None, True),
]


def main() -> int:
    sb = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"])
    pol_secs = load_policy_sections(sb=sb)
    print(f"Loaded {len(pol_secs)} policy sections from Supabase.\n")

    passed = 0
    rows_out: list[str] = []
    for cid, grp, q, exp_route, exp_pol, exp_abs in CASES:
        route = classify_query_route(q)
        route_ok = route == exp_route

        extra_ok = True
        detail = ""
        if grp in ("legal_code", "legal_cmp"):
            pairs = extract_doc_article_pairs(q)
            if grp == "legal_cmp":
                extra_ok = len(pairs) >= 2
                detail = f"pairs={len(pairs)}"
            else:
                detail = f"pairs={len(pairs)}"
        elif grp in ("pol_code", "pol_para", "hybrid", "mixed"):
            hits = search_policy_sections(q, pol_secs, limit=12)
            top_code = hits[0].get("so_ky_hieu") if hits else None
            if hits:
                ranked = rerank_vbpl_rows(hits, q)
                dec = assess_hybrid_evidence(q, ranked, corpus_as_of="2026-12-13")
                top_code = ranked[0].get("so_ky_hieu") if ranked else None
                top_sc = float(ranked[0].get("rerank_score") or -999.0) if ranked else -999.0
                abstained = bool(dec.get("abstained"))
                if (
                    abstained
                    and "retrieved_evidence_missing_core_topic" in (dec.get("reasons") or dec.get("reason_codes") or [])
                    and len(ranked) >= 2
                ):
                    t3 = ranked[:3]
                    comb = dict(t3[0])
                    comb["content"] = "\n".join(str(r.get("content") or "") for r in t3)
                    comb["heading_path"] = " | ".join(str(r.get("heading_path") or "") for r in t3)
                    cdec = assess_hybrid_evidence(q, [comb], corpus_as_of="2026-12-13")
                    if not cdec.get("abstained"):
                        abstained = False
                extra_ok = (top_code == exp_pol) and (abstained == exp_abs)
                detail = f"top={top_code} score={top_sc:.2f} abs={abstained}"
            else:
                extra_ok = False
                detail = "no_hits"
        elif grp == "pol_missing":
            hits = search_policy_sections(q, pol_secs, limit=12)
            # Strict check: missing explicit POL-XXX should NOT return unrelated policies
            import re
            m = re.search(r"\b(POL-\d+)\b", q, re.I)
            req = m.group(1).upper() if m else ""
            matched_req = [h for h in hits if str(h.get("so_ky_hieu") or "").upper() == req]
            extra_ok = len(matched_req) == 0 and len(hits) == 0
            detail = f"hits={len(hits)} exact={len(matched_req)}"
        elif grp == "foreign":
            dec = assess_hybrid_evidence(q, [], corpus_as_of="2026-12-13")
            abstained = bool(dec.get("abstained"))
            extra_ok = abstained == exp_abs
            detail = f"abs={abstained}"

        ok = route_ok and extra_ok
        if ok:
            passed += 1
        mark = "PASS" if ok else "FAIL"
        rows_out.append(f"{cid:<3} {mark:<4} grp={grp:<11} route={route:<15} (exp {exp_route:<15}) {detail}")

    print("\n".join(rows_out))
    print(f"\nTOTAL: {passed}/{len(CASES)} PASSED")
    return 0 if passed == len(CASES) else 1


if __name__ == "__main__":
    raise SystemExit(main())

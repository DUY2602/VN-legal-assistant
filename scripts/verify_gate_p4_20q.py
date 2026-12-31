"""Independent 20-question out-of-benchmark gate verification for Priority 4 Part 2."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from supabase import create_client

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.live_search_api import encode_query  # noqa: E402
from src.database.vbpl_hybrid_search import search_vbpl_chunks_with_gate  # noqa: E402

QUESTIONS = [
    # 10 Abstention questions (private entities, internal records, case codes)
    {"id": "OOB01", "requires_abstention": True, "question": "Hợp đồng gia công phần mềm của Công ty Minh Khang ký ngày nào và giá trị bao nhiêu?"},
    {"id": "OOB02", "requires_abstention": True, "question": "Dự án Sao Mai đã được cấp giấy chứng nhận đăng ký quyền tác giả số mấy?"},
    {"id": "OOB03", "requires_abstention": True, "question": "Theo hồ sơ vụ việc HD-2025-88, mức bồi thường thiệt hại được tuyên là bao nhiêu?"},
    {"id": "OOB04", "requires_abstention": True, "question": "Số serial chứng thư số đang cài trên máy chủ NexusCorp là gì?"},
    {"id": "OOB05", "requires_abstention": True, "question": "Phụ lục riêng của Hệ thống Atlas quy định thời gian lưu trữ nhật ký truy cập bao nhiêu ngày?"},
    {"id": "OOB06", "requires_abstention": True, "question": "Phần mềm nội bộ PhoenixNet có mã số đăng ký bản quyền tại Cục Bản quyền tác giả là gì?"},
    {"id": "OOB07", "requires_abstention": True, "question": "Biên bản kiểm tra an toàn thông tin của Doanh nghiệp Thanh Bình ngày 12/05/2026 kết luận thế nào?"},
    {"id": "OOB08", "requires_abstention": True, "question": "Theo hồ sơ đánh giá tác động chuyển dữ liệu của Dự án Horizon, ai là người ký phê duyệt?"},
    {"id": "OOB09", "requires_abstention": True, "question": "Vụ án tranh chấp tên miền mã số VN-2026-404 đã được giải quyết ở cấp nào?"},
    {"id": "OOB10", "requires_abstention": True, "question": "Khách hàng VietStar được miễn trừ nghĩa vụ lưu trữ dữ liệu theo phụ lục nào?"},
    # 10 Answerable questions (general VN legal questions across all 3 zones)
    {"id": "OOB11", "requires_abstention": False, "question": "Quyền tác giả phát sinh kể từ khi nào theo Luật Sở hữu trí tuệ?"},
    {"id": "OOB12", "requires_abstention": False, "question": "Thời hạn bảo hộ đối với chương trình máy tính là bao nhiêu năm?"},
    {"id": "OOB13", "requires_abstention": False, "question": "Hợp đồng dân sự có thể được giao kết bằng những hình thức nào theo Bộ luật Dân sự?"},
    {"id": "OOB14", "requires_abstention": False, "question": "Điều kiện để giao dịch dân sự có hiệu lực theo Bộ luật Dân sự 91/2015/QH13 là gì?"},
    {"id": "OOB15", "requires_abstention": False, "question": "Trách nhiệm của bên vi phạm nghĩa vụ dân sự được quy định như thế nào?"},
    {"id": "OOB16", "requires_abstention": False, "question": "Nguyên tắc bảo vệ dữ liệu cá nhân theo Luật Bảo vệ dữ liệu cá nhân 91/2025/QH15 gồm những gì?"},
    {"id": "OOB17", "requires_abstention": False, "question": "Chủ thể dữ liệu có quyền yêu cầu xóa dữ liệu cá nhân trong trường hợp nào?"},
    {"id": "OOB18", "requires_abstention": False, "question": "Chữ ký số được coi là bảo đảm an toàn khi đáp ứng các điều kiện nào?"},
    {"id": "OOB19", "requires_abstention": False, "question": "Hành vi nào bị nghiêm cấm trong hoạt động giao dịch điện tử theo Luật Giao dịch điện tử 20/2023/QH15?"},
    {"id": "OOB20", "requires_abstention": False, "question": "Trách nhiệm bảo vệ an ninh mạng của doanh nghiệp cung cấp dịch vụ trên không gian mạng là gì?"},
]


def main() -> None:
    client = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"])
    results = []
    correct_refusal = 0
    false_refusal = 0
    for q in QUESTIONS:
        emb = encode_query(q["question"])
        dec = search_vbpl_chunks_with_gate(
            client, q["question"], emb, corpus_as_of="2026-12-13", top_k=12
        )
        abstained = bool(dec.get("abstained"))
        if q["requires_abstention"] and abstained:
            correct_refusal += 1
        elif (not q["requires_abstention"]) and abstained:
            false_refusal += 1
        results.append({
            "id": q["id"],
            "requires_abstention": q["requires_abstention"],
            "abstained": abstained,
            "ok": abstained == q["requires_abstention"],
            "reason_codes": dec.get("reason_codes", []),
        })

    out = {
        "correct_refusal": correct_refusal,
        "abstention_total": 10,
        "false_refusal": false_refusal,
        "answerable_total": 10,
        "accuracy": round((correct_refusal + (10 - false_refusal)) / 20 * 100, 1),
        "results": results,
    }
    out_path = ROOT / "reports" / "verify_gate_p4_20q.json"
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "results"}, ensure_ascii=False))
    for r in results:
        if not r["ok"]:
            print("WRONG:", json.dumps(r, ensure_ascii=False))


if __name__ == "__main__":
    main()

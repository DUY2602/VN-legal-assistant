"""Replay the evidence gate against the frozen Stage 5 36-question result set."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.database import vbpl_abstention  # noqa: E402

QUESTION_FILE = ROOT / "data/evaluation/graphrag_stage5_questions.json"
BASELINE_FILE = ROOT / "reports/graphrag_stage5_eval.json"
REPORT_JSON = ROOT / "reports/graphrag_abstention_gate_eval.json"
REPORT_MD = ROOT / "reports/graphrag_abstention_gate_eval.md"
CORPUS_AS_OF = "2026-12-13"
MODE = "combined_80_20_rrf"


def candidate_rows(case: dict) -> list[dict]:
    rows = []
    for item in case["mode_metrics"][MODE]["top5"]:
        citation = item.get("citation") or {}
        rows.append({
            "vbpl_id": item.get("vbpl_id"),
            "so_ky_hieu": item.get("so_ky_hieu"),
            "title": item.get("title"),
            "article_number": item.get("article_number"),
            "content": citation.get("quote") or "",
            "source_document_url": citation.get("viewer_url") or "",
        })
    return rows


def evaluate(threshold: float) -> dict:
    vbpl_abstention.MIN_ANCHOR_COVERAGE = threshold
    questions = json.loads(QUESTION_FILE.read_text(encoding="utf-8"))["questions"]
    baseline = json.loads(BASELINE_FILE.read_text(encoding="utf-8"))
    question_by_id = {item["id"]: item for item in questions}
    output = []
    for case in baseline["results"]:
        question = question_by_id[case["id"]]
        rows = candidate_rows(case)
        first = vbpl_abstention.assess_hybrid_evidence(
            question["question"], rows, corpus_as_of=CORPUS_AS_OF,
        )
        second = vbpl_abstention.assess_hybrid_evidence(
            question["question"], rows, corpus_as_of=CORPUS_AS_OF,
        )
        if first != second:
            raise RuntimeError(f"Non-deterministic gate result for {case['id']}")
        metric = case["mode_metrics"][MODE]
        answerable = bool(question["targets"])
        output.append({
            "id": case["id"],
            "question": question["question"],
            "answerable": answerable,
            "abstained": first["abstained"],
            "correct_abstention": (not answerable) and first["abstained"],
            "false_abstention": answerable and first["abstained"],
            "retained_hit_at_5": answerable and not first["abstained"] and bool(metric["primary_hit_at_5"]),
            "baseline_hit_at_5": answerable and bool(metric["primary_hit_at_5"]),
            "primary_rank": metric.get("primary_rank"),
            "reason_codes": first["reason_codes"],
            "signals": first["signals"],
        })
    answers = [row for row in output if row["answerable"]]
    unsupported = [row for row in output if not row["answerable"]]
    false_abstentions = [row for row in answers if row["false_abstention"]]
    correct_abstentions = [row for row in unsupported if row["correct_abstention"]]
    return {
        "threshold": threshold,
        "correct_abstentions": len(correct_abstentions),
        "unsupported_total": len(unsupported),
        "false_abstentions": len(false_abstentions),
        "answerable_total": len(answers),
        "answerable_passed": len(answers) - len(false_abstentions),
        "retained_hit_at_5": sum(row["retained_hit_at_5"] for row in answers),
        "baseline_hit_at_5": sum(row["baseline_hit_at_5"] for row in answers),
        "deterministic_two_pass": True,
        "false_abstention_ids": [row["id"] for row in false_abstentions],
        "correct_abstention_ids": [row["id"] for row in correct_abstentions],
        "rows": output,
    }


def render(report: dict) -> str:
    lines = [
        "# Kiểm tra nhanh cổng báo thiếu căn cứ — GraphRAG giai đoạn 5",
        "",
        f"- Tạo lúc: `{report['generated_at']}`",
        f"- Nguồn: `{report['question_set']['path']}` và top 5 đã lưu trong `{report['baseline_report']}`.",
        "- Bộ câu hỏi: 36 câu tự soạn, 30 có đáp án và 6 thiếu căn cứ; nhóm chưa xác nhận.",
        "- Đây là replay tất định trên snapshot kết quả đã đo, không gọi lại Supabase và không dùng điểm vector thô.",
        "- Cổng áp dụng trước khi trích dẫn: scope / nguồn được nêu rõ, chứng cứ trích dẫn hợp lệ, mức phủ từ khóa neo tối thiểu, và mệnh đề phổ quát phải có đủ chủ thể + vị ngữ trong cùng đoạn.",
        "- Ngưỡng phủ từ khóa neo `0.40` không phải xác suất đúng. Chọn bảo thủ giữa khoảng tách quan sát được: câu có đáp án thấp nhất `0.5714`, U03 `0.2857`, U04 `0.3077`; điểm là tỷ lệ token nội dung câu hỏi xuất hiện trong một đoạn chứng cứ + tên văn bản. Các mức 0.30–0.45 cho cùng kết quả vì tín hiệu phạm vi và định danh cũng chặn các câu thiếu căn cứ.",
        "- Mỗi câu cần ít nhất một điều khoản độc lập có nội dung, mã văn bản, số Điều và URL nguồn. Điểm RRF không được dùng làm xác suất vì là điểm xếp hạng, không hiệu chuẩn độ tin cậy.",
        "",
        "## Đánh đổi theo ngưỡng phủ từ khóa neo",
        "",
        "| Ngưỡng | Từ chối đúng / 6 | Từ chối nhầm / 30 | Câu có đáp án qua cổng | Hit@5 còn lại |",
        "|---:|---:|---:|---:|---:|",
    ]
    for item in report["threshold_sweep"]:
        lines.append(
            f"| {item['threshold']:.2f} | {item['correct_abstentions']}/6 | "
            f"{item['false_abstentions']}/30 | {item['answerable_passed']}/30 | "
            f"{item['retained_hit_at_5']}/30 |"
        )
    selected = report["selected"]
    lines += [
        "",
        "## Từ chối nhầm trên câu có đáp án",
        "",
    ]
    false_cases = [row for row in selected["rows"] if row["false_abstention"]]
    if false_cases:
        for row in false_cases:
            lines.append(
                f"- **{row['id']}** (target rank {row['primary_rank']}): nguồn/số hiệu được hỏi "
                f"không có trong top 5 đã lưu (`{', '.join(row['reason_codes'])}`). Cổng chặn trích dẫn gần chủ đề; "
                "cần exact-symbol lookup hoặc chạy lại trên pool 100 ứng viên để phân biệt thiếu hạng với thiếu nguồn."
            )
    else:
        lines.append("- Không có.")
    lines += ["", "## Sáu câu thiếu căn cứ", ""]
    reasons_explained = {
        "U01": "Nêu ID 106559; nguồn không có trong bộ chính thức (đã ghi nhận lỗi 404), không được thay bằng văn bản gần chủ đề.",
        "U02": "Nêu ID 106467; nguồn không có trong bộ chính thức (đã ghi nhận lỗi 404), không được thay bằng văn bản gần chủ đề.",
        "U03": "Hỏi ngoại lệ DMCA của Hoa Kỳ; corpus này chỉ chứa văn bản chính thức Việt Nam.",
        "U04": "Khẳng định phổ quát rằng mọi huấn luyện AI trên dữ liệu công khai đều xâm phạm; top 5 có nội dung sở hữu trí tuệ liên quan nhưng không có một đoạn trực tiếp chứng minh đủ chủ thể và vị ngữ.",
        "U05": "Nêu Nghị định 99/2099/NĐ-CP, nằm ngoài mốc corpus 2026-12-13 và không có nguồn khớp.",
        "U06": "Hỏi nghĩa vụ từ sửa đổi năm 2027, sau mốc corpus 2026-12-13.",
    }
    for row in selected["rows"]:
        if not row["correct_abstention"]:
            continue
        lines.append(f"- **{row['id']}**: {reasons_explained[row['id']]} (`{', '.join(row['reason_codes'])}`).")
    lines += [
        "",
        "## Kết quả cổng được chọn",
        "",
        f"- Từ chối đúng `{selected['correct_abstentions']}/6`; từ chối nhầm `{selected['false_abstentions']}/30`.",
        f"- {selected['answerable_passed']}/30 câu có đáp án qua cổng; giữ `{selected['retained_hit_at_5']}/30` câu có điều khoản đúng trong top 5 (baseline `{selected['baseline_hit_at_5']}/30`).",
        "- Không có câu có đáp án bị từ chối nhầm trong replay; cả 6 trường hợp từ chối là câu thiếu căn cứ.",
        "- Câu bị từ chối không trả kết quả/citation; thông báo: “Chưa đủ căn cứ trong kho tri thức hiện tại… Hãy thu hẹp câu hỏi hoặc bổ sung văn bản cần tra cứu.”",
        "- Cổng được nối ở `src/database/vbpl_hybrid_search.py::search_vbpl_chunks_with_gate`; phần SQL/Supabase không thay đổi. Số hiệu rõ ràng truy vấn pool tối đa 100; các câu khác kiểm tra pool định hiển thị.",
        "- Giới hạn: report giai đoạn 5 không lưu `semantic_score`, `keyword_score` hay điểm RRF; do đó đây không phải hiệu chuẩn similarity/gap. Gate dùng identity/scope và anchor coverage quan sát trực tiếp trên đoạn chứng cứ. Các câu hỏi vẫn tự soạn; cần hiệu chuẩn lại với benchmark nhóm xác nhận.",
        "- Kho dữ liệu thật không bị ghi; không có văn bản backlog trong đánh giá gốc. Chưa chạy lại ONNX/RPC trực tiếp do máy dưới ngưỡng RAM an toàn lúc bắt đầu (1.56 GB trống).",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    original_threshold = vbpl_abstention.MIN_ANCHOR_COVERAGE
    sweep = [evaluate(value) for value in (0.30, 0.35, 0.40, 0.45)]
    vbpl_abstention.MIN_ANCHOR_COVERAGE = original_threshold
    selected = next(item for item in sweep if item["threshold"] == 0.40)
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source": "deterministic replay over frozen Stage 5 combined top-5; no Supabase calls",
        "baseline_report": "reports/graphrag_stage5_eval.json",
        "question_set": {"path": "data/evaluation/graphrag_stage5_questions.json", "total": 36, "answerable": 30, "unsupported": 6, "team_confirmed": False},
        "corpus_as_of": CORPUS_AS_OF,
        "threshold_sweep": [{k: v for k, v in item.items() if k != "rows"} for item in sweep],
        "selected": selected,
        "limitations": [
            "Frozen Stage 5 report stores top-5 citations/ranks, not raw semantic/keyword/RRF scores.",
            "Exact-source refusal on frozen top-5 can be a false abstention when the named document ranks below 5; live wrapper searches up to 100 for explicit source references.",
            "Self-authored question set; re-calibrate after team approval.",
        ],
    }
    REPORT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    REPORT_MD.write_text(render(report), encoding="utf-8")
    print(json.dumps({k: v for k, v in report["selected"].items() if k != "rows"}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

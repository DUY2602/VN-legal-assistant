"""Offline gray-zone abstention gate ablation on benchmark40 v1.3.

Zero modifications to live SlackBot, build_prompt(), strip_thinking(), or Admin Dashboard.
Runs 100% locally using bge-m3, bge-reranker-v2-m3, Supabase RPC, and local Qwen3-4B llama-server.
"""
from __future__ import annotations

import json
import math
import os
import re
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any

import numpy as np
from dotenv import load_dotenv
from supabase import create_client

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

load_dotenv(ROOT / ".env")

from src.database.vbpl_abstention import assess_hybrid_evidence, _fold, _tokens  # noqa: E402
from scripts.evaluate_benchmark40_live import BgeM3Encoder, MODEL_ROOT  # noqa: E402

BENCHMARK_PATH = ROOT / "data/evaluation/ground_truth_40_v1_3_proposal.json"
OUT_JSON = ROOT / "reports/grayzone_gate_results.json"
OUT_MD = ROOT / "reports/grayzone_gate_report.md"
RERANKER_ROOT = ROOT.parent / "VN-legal-models" / "BAAI-bge-reranker-v2-m3"
LLAMA_URL = os.environ.get("LOCAL_LLM_URL", "http://127.0.0.1:18089")


def call_local_qwen(prompt: str, max_tokens: int = 16) -> tuple[str, float]:
    payload = json.dumps({
        "prompt": prompt,
        "n_predict": max_tokens,
        "temperature": 0.0,
        "stop": ["\n", "<|im_end|>"],
    }).encode("utf-8")
    req = urllib.request.Request(
        f"{LLAMA_URL.rstrip('/')}/completion",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return str(data.get("content") or "").strip(), (time.perf_counter() - t0) * 1000
    except Exception as exc:
        return f"ERR:{type(exc).__name__}", (time.perf_counter() - t0) * 1000


def qwen_binary_verify(question: str, top_rows: list[dict[str, Any]]) -> tuple[bool, str, float]:
    snippets = "\n".join(
        f"- {r.get('so_ky_hieu', '')} Điều {r.get('article_number', '')}: {str(r.get('content') or '')[:220]}"
        for r in top_rows[:3]
    )
    prompt = (
        "/no_think\n"
        "Trả lời DUY NHẤT 1 từ: CO hoặc KHONG.\n"
        "Các đoạn luật sau có quy định TRỰC TIẾP đúng chủ thể, hành động và phạm vi pháp lý của câu hỏi không?\n"
        f"Câu hỏi: {question}\n"
        f"Bằng chứng:\n{snippets}\n"
        "Đáp án:"
    )
    out, ms = call_local_qwen(prompt, max_tokens=12)
    up = out.upper()
    return ("CO" in up and "KHONG" not in up and "KHÔNG" not in up), out, ms


def qwen_rewrite_query(question: str) -> tuple[str, float]:
    prompt = (
        "/no_think\n"
        "Viết lại câu hỏi sau thành 1 câu tra cứu văn bản pháp luật Việt Nam ngắn gọn, tổng quát (dưới 20 từ). Chỉ in câu viết lại.\n"
        f"Câu hỏi: {question}\n"
        "Viết lại:"
    )
    out, ms = call_local_qwen(prompt, max_tokens=36)
    return out.strip().strip('"'), ms


def domain_mismatch_flag(question: str, top_rows: list[dict[str, Any]]) -> bool:
    """Generic check: if all top-3 rows share a domain_label completely disjoint from query tokens."""
    labels = [str(r.get("domain_label") or "").strip() for r in top_rows[:3] if r.get("domain_label")]
    if not labels:
        return False
    q_toks = _tokens(question)
    if not q_toks:
        return False
    for lb in labels:
        lb_toks = _tokens(lb)
        if not lb_toks or (q_toks & lb_toks):
            return False
    # Only flag mismatch when none of the top-3 rows have strong rerank (>= 0.0)
    best_r = max((float(r.get("rerank_score", -99.0)) for r in top_rows[:3]), default=-99.0)
    return best_r < -0.5


def rerank_rows(tok, mod, question: str, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    import torch
    if not rows:
        return []
    cands = rows[:15]
    pairs = [(question, str(r.get("content") or "")[:450]) for r in cands]
    with torch.no_grad():
        enc = tok(pairs, padding=True, truncation=True, max_length=256, return_tensors="pt")
        logits = mod(**enc).logits.view(-1).tolist()
    for r, lg in zip(cands, logits):
        r["rerank_score"] = float(lg)
    ranked = sorted(cands, key=lambda r: float(r.get("rerank_score", -99.0)), reverse=True)
    return ranked + rows[len(cands):]


def metrics(preds: dict[str, bool], qs: list[dict[str, Any]], extra_ms_list: list[float], gray_count: int) -> dict[str, Any]:
    ans_ok = fr = cr = leaked = 0
    for q in qs:
        qid = q["id"]
        ab = preds[qid]
        if q["requires_abstention"]:
            if ab:
                cr += 1
            else:
                leaked += 1
        else:
            if ab:
                fr += 1
            else:
                ans_ok += 1
    acc = round((cr + ans_ok) / len(qs) * 100.0, 1)
    avg_extra = round(float(np.mean(extra_ms_list)) if extra_ms_list else 0.0, 1)
    return {
        "accuracy": acc,
        "correct_refusal": cr,
        "false_refusal": fr,
        "answered": ans_ok,
        "leaked": leaked,
        "gray_count": gray_count,
        "avg_extra_ms": avg_extra,
    }


def _rpc_search_with_retry(sb, vec, qtext: str, match_count: int = 15, retries: int = 3) -> list[dict[str, Any]]:
    for attempt in range(retries):
        try:
            res = sb.rpc("search_vbpl_chunks", {
                "query_embedding": [float(x) for x in vec],
                "query_text": qtext,
                "match_count": match_count,
                "filter_label": None,
                "filter_domain": None,
                "filter_effective_status": None,
            }).execute()
            return list(res.data or [])
        except Exception as exc:
            if attempt + 1 >= retries:
                print(f"[EvalGray] RPC failed after {retries} attempts for {qtext[:40]}: {exc}", flush=True)
                return []
            time.sleep(2.0 * (attempt + 1))
    return []


def main() -> None:
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    sb = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"])
    encoder = BgeM3Encoder(MODEL_ROOT)
    tok = AutoTokenizer.from_pretrained(str(RERANKER_ROOT))
    mod = AutoModelForSequenceClassification.from_pretrained(str(RERANKER_ROOT))
    mod.eval()

    data = json.loads(BENCHMARK_PATH.read_text(encoding="utf-8"))
    qs = data["questions"]
    print(f"[EvalGray] Loaded {len(qs)} questions from {BENCHMARK_PATH.name}", flush=True)

    # Step 1: Collect baseline retrieval + rerank scores for all 40 questions
    records: list[dict[str, Any]] = []
    for q in qs:
        vec = encoder.encode(q["question"])
        rows = rerank_rows(tok, mod, q["question"], _rpc_search_with_retry(sb, vec, q["question"], 15))
        best_rr = max((float(r.get("rerank_score", -99.0)) for r in rows[:5]), default=-99.0)
        dec = assess_hybrid_evidence(q["question"], rows, corpus_as_of="2026-12-13")
        records.append({
            "id": q["id"],
            "question": q["question"],
            "requires_abstention": bool(q["requires_abstention"]),
            "rows": rows,
            "best_rerank": round(best_rr, 4),
            "baseline_abstained": bool(dec["abstained"]),
            "baseline_reasons": dec["reason_codes"],
            "baseline_cov": dec["signals"]["best_anchor_coverage"],
            "top_domain_labels": list(dict.fromkeys(str(r.get("domain_label") or "") for r in rows[:3] if r.get("domain_label"))),
            "top_pack": [(r.get("so_ky_hieu"), r.get("article_number")) for r in rows[:3]],
        })

    # Choose [T_low, T_high] strictly from overall 40-question score distribution (25th–60th percentile)
    all_scores = sorted(r["best_rerank"] for r in records)
    t_low = round(float(np.percentile(all_scores, 25)), 2)
    t_high = round(float(np.percentile(all_scores, 60)), 2)
    print(f"[EvalGray] Overall percentiles: T_low={t_low} (p25), T_high={t_high} (p60)", flush=True)

    gray_ids = {r["id"] for r in records if t_low <= r["best_rerank"] < t_high}
    print(f"[EvalGray] Gray-zone count: {len(gray_ids)}/40", flush=True)

    # Baseline
    pred_base = {r["id"]: r["baseline_abstained"] for r in records}
    m_base = metrics(pred_base, qs, [0.0] * len(qs), 0)

    # Experiment A: 3-zone + Qwen3-4B binary check in gray zone
    pred_a: dict[str, bool] = {}
    ms_a: list[float] = []
    details_a: dict[str, Any] = {}
    for r in records:
        s = r["best_rerank"]
        if s >= t_high:
            pred_a[r["id"]] = r["baseline_abstained"]
            ms_a.append(0.0)
        elif s < t_low:
            pred_a[r["id"]] = True
            ms_a.append(0.0)
        else:
            ok, raw_out, dt = qwen_binary_verify(r["question"], r["rows"])
            pred_a[r["id"]] = not ok
            ms_a.append(dt)
            details_a[r["id"]] = {"ok": ok, "raw": raw_out, "ms": round(dt, 1)}
    m_a = metrics(pred_a, qs, ms_a, len(gray_ids))

    # Experiment B: Query rewriting in gray zone (rerank & gate on ORIGINAL question)
    pred_b: dict[str, bool] = {}
    ms_b: list[float] = []
    for r in records:
        if r["id"] not in gray_ids:
            pred_b[r["id"]] = r["baseline_abstained"]
            ms_b.append(0.0)
            continue
        rw, dt = qwen_rewrite_query(r["question"])
        t_rw0 = time.perf_counter()
        if rw and not rw.startswith("ERR:"):
            vec2 = encoder.encode(rw)
            data2 = _rpc_search_with_retry(sb, vec2, rw, 15)
            seen = {str(x.get("chunk_id") or (x.get("vbpl_id"), x.get("article_number"))) for x in r["rows"]}
            merged = list(r["rows"])
            for x in data2:
                k = str(x.get("chunk_id") or (x.get("vbpl_id"), x.get("article_number")))
                if k not in seen:
                    seen.add(k)
                    merged.append(x)
            merged_rr = rerank_rows(tok, mod, r["question"], merged)
            dec2 = assess_hybrid_evidence(r["question"], merged_rr, corpus_as_of="2026-12-13")
            pred_b[r["id"]] = bool(dec2["abstained"])
        else:
            pred_b[r["id"]] = r["baseline_abstained"]
        ms_b.append(dt + (time.perf_counter() - t_rw0) * 1000)
    m_b = metrics(pred_b, qs, ms_b, len(gray_ids))

    # Experiment C: domain_label cross-check on baseline
    pred_c: dict[str, bool] = {}
    for r in records:
        if not r["baseline_abstained"] and domain_mismatch_flag(r["question"], r["rows"]):
            pred_c[r["id"]] = True
        else:
            pred_c[r["id"]] = r["baseline_abstained"]
    m_c = metrics(pred_c, qs, [0.0] * len(qs), 0)

    # Best combo: A + C (3-zone Qwen verify in gray zone + domain mismatch check)
    pred_ac: dict[str, bool] = {}
    for r in records:
        ab = pred_a[r["id"]]
        if not ab and domain_mismatch_flag(r["question"], r["rows"]):
            ab = True
        pred_ac[r["id"]] = ab
    m_ac = metrics(pred_ac, qs, ms_a, len(gray_ids))

    # Diagnostic table for the 6 historical error questions (Q03, Q18, Q23, Q27, Q32, Q39)
    focus_ids = ["Q03", "Q18", "Q23", "Q27", "Q32", "Q39"]
    rec_map = {r["id"]: r for r in records}
    diag_6 = []
    for qid in focus_ids:
        r = rec_map.get(qid)
        if not r:
            continue
        err_type = "Lọt sai" if r["requires_abstention"] else "Từ chối oan"
        diag_6.append({
            "id": qid,
            "question": r["question"][:60],
            "old_error_type": err_type,
            "best_rerank": r["best_rerank"],
            "top_domain_labels": r["top_domain_labels"],
            "baseline": "ABSTAIN" if pred_base[qid] else "ANSWER",
            "A": "ABSTAIN" if pred_a[qid] else "ANSWER",
            "B": "ABSTAIN" if pred_b[qid] else "ANSWER",
            "C": "ABSTAIN" if pred_c[qid] else "ANSWER",
            "A+C": "ABSTAIN" if pred_ac[qid] else "ANSWER",
        })

    results = {
        "dataset": BENCHMARK_PATH.name,
        "note": "Bộ 40 câu v1.3 còn nhỏ và chưa có sign-off độc lập của Thiên Anh — chỉ dùng chọn hướng thử nghiệm.",
        "thresholds": {"T_low_p25": t_low, "T_high_p60": t_high},
        "summary": {
            "Baseline": m_base,
            "A": m_a,
            "B": m_b,
            "C": m_c,
            "A+C": m_ac,
        },
        "diagnostic_6": diag_6,
        "details_a": details_a,
    }
    OUT_JSON.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")

    md = [
        "# Báo cáo thí nghiệm cổng 3 vùng (Gray-zone Gate)",
        "",
        "> Lưu ý: Bộ 40 câu `v1.3` còn nhỏ và chưa có sign-off độc lập của Thiên Anh — kết quả chỉ mang tính **chọn hướng thử nghiệm**.",
        "",
        f"- Công thức chọn ngưỡng (trên phân bố toàn bộ 40 câu): `T_low = p25 = {t_low}`, `T_high = p60 = {t_high}` (`{len(gray_ids)}/40` câu vào vùng xám).",
        "",
        "## 1. Bảng so sánh phương án",
        "| Phương án | Accuracy (%) | Chặn đúng (/8) | Từ chối oan (/32) | Số câu vùng xám | Avg +ms/câu |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for name, m in results["summary"].items():
        md.append(f"| {name} | {m['accuracy']} | {m['correct_refusal']}/8 | {m['false_refusal']}/32 | {m['gray_count']} | {m['avg_extra_ms']} |")
    md.extend([
        "",
        "## 2. Bảng chi tiết 6 câu lỗi cũ (chỉ đọc chẩn đoán sau khi khóa ngưỡng)",
        "| Câu hỏi | Loại lỗi cũ | Score gốc | Domain top_pack | Baseline | A | B | C | Tổ hợp A+C |",
        "|---|---|---:|---|---|---|---|---|---|",
    ])
    for d in diag_6:
        dom = ", ".join(d["top_domain_labels"]) or "(trống)"
        md.append(f"| {d['id']}: {d['question']} | {d['old_error_type']} | {d['best_rerank']} | {dom} | {d['baseline']} | {d['A']} | {d['B']} | {d['C']} | {d['A+C']} |")

    OUT_MD.write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md), flush=True)


if __name__ == "__main__":
    main()

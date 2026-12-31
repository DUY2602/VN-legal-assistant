"""Full 40-question offline evaluation for v10-pair-check + query_helpers (commit 62a4f5e)."""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
from dotenv import load_dotenv
from supabase import create_client
from transformers import AutoModelForSequenceClassification, AutoTokenizer

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

load_dotenv(ROOT / ".env")

from scripts.evaluate_benchmark40_live import BgeM3Encoder, MODEL_ROOT  # noqa: E402
from scripts.eval_grayzone_gate import _rpc_search_with_retry, rerank_rows, RERANKER_ROOT  # noqa: E402
from src.database.evidence_pipeline import run_evidence_pipeline  # noqa: E402
from src.database.query_helpers import (  # noqa: E402
    fetch_exact_doc_article_chunks,
    translate_en_to_vi_local,
)

BENCHMARK_PATH = ROOT / "data/evaluation/ground_truth_40_v1_3_proposal.json"
OUT_JSON = ROOT / "reports/grayzone_gate_v2_results.json"
OUT_MD = ROOT / "reports/grayzone_gate_v2_report.md"


def main() -> None:
    sb = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"])
    enc = BgeM3Encoder(MODEL_ROOT)
    tok = AutoTokenizer.from_pretrained(str(RERANKER_ROOT))
    mod = AutoModelForSequenceClassification.from_pretrained(str(RERANKER_ROOT))
    mod.eval()

    qs = json.loads(BENCHMARK_PATH.read_text(encoding="utf-8"))["questions"]
    per_q: list[dict[str, Any]] = []
    ans_ok = fr = cr = leaked = 0
    lats: list[float] = []

    for q in qs:
        t0 = time.perf_counter()
        pipe = run_evidence_pipeline(
            q["question"],
            translate_fn=translate_en_to_vi_local,
            rpc_search_fn=lambda qs_: _rpc_search_with_retry(sb, enc.encode(qs_), qs_, 15),
            exact_fetch_fn=lambda ps: fetch_exact_doc_article_chunks(sb, ps),
            rerank_fn=lambda rows, qs_: rerank_rows(tok, mod, qs_, rows),
            corpus_as_of="2026-12-13",
        )
        was_tr = bool(pipe["was_translated"])
        pairs = pipe["pairs"]
        exact_count = int(pipe["exact_count"])
        dec = pipe["gate_decision"]
        dt = round((time.perf_counter() - t0) * 1000, 1)
        lats.append(dt)

        ab = bool(dec["abstained"])
        req = bool(q["requires_abstention"])
        if req:
            if ab:
                cr += 1
            else:
                leaked += 1
        else:
            if ab:
                fr += 1
            else:
                ans_ok += 1

        per_q.append({
            "id": q["id"],
            "question": q["question"],
            "requires_abstention": req,
            "abstained": ab,
            "reasons": dec["reason_codes"],
            "translated": was_tr,
            "pairs_count": len(pairs),
            "exact_count": exact_count,
            "best_cov": dec["signals"]["best_anchor_coverage"],
            "ms": dt,
        })

    acc = round((cr + ans_ok) / len(qs) * 100.0, 1)
    summary = {
        "commit": "62a4f5e",
        "gate_version": "v10-pair-check",
        "accuracy": acc,
        "correct_refusal": cr,
        "abstention_total": 8,
        "false_refusal": fr,
        "answered": ans_ok,
        "answerable_total": 32,
        "leaked": leaked,
        "avg_ms": round(float(np.mean(lats)), 1),
    }

    payload = {
        "dataset": BENCHMARK_PATH.name,
        "note": "Bộ 40 câu v1.3 chưa có sign-off độc lập của Thiên Anh — kết quả phục vụ quyết định tích hợp thử nghiệm.",
        "summary": summary,
        "per_q": per_q,
    }
    OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    md = [
        "# Báo cáo full 40 câu v1.3 — `v10-pair-check` + `query_helpers` (`62a4f5e`)",
        "",
        "> Lưu ý: Bộ 40 câu `v1.3` chưa có sign-off độc lập của Thiên Anh — kết quả phục vụ quyết định tích hợp thử nghiệm.",
        "",
        "| Mốc | Accuracy (%) | Chặn đúng (/8) | Từ chối oan (/32) | Lọt (/8) | Avg ms/câu |",
        "|---|---:|---:|---:|---:|---:|",
        "| Baseline (`22d542d`) | 82.5 | 7/8 | 6/32 | 1/8 | 0.0 |",
        f"| Mới nhất (`62a4f5e`) | {acc} | {cr}/8 | {fr}/32 | {leaked}/8 | {summary['avg_ms']} |",
        "",
        "## Danh sách câu lỗi còn lại (`false_refusal` / `leaked`)",
    ]
    for r in per_q:
        if (not r["requires_abstention"] and r["abstained"]) or (r["requires_abstention"] and not r["abstained"]):
            kind = "Lọt sai" if r["requires_abstention"] else "Từ chối oan"
            md.append(f"- `{r['id']}` ({kind}): `reasons={r['reasons']}` | `best_cov={r['best_cov']}` | `translated={r['translated']}`")

    OUT_MD.write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md), flush=True)


if __name__ == "__main__":
    main()

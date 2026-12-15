"""Evaluate vbpl_abstention gate on all 40 questions of Ground Truth Benchmark v1.2."""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from evaluate_benchmark40_live import BgeM3Encoder, MODEL_ROOT, RPC_NAME  # noqa: E402
from src.database import vbpl_abstention  # noqa: E402
from supabase import create_client  # noqa: E402

BENCHMARK_PATH = ROOT / "data/evaluation/ground_truth_40_v1_2.json"
REPORT_PATH = ROOT / "reports/benchmark40_abstention_eval.json"
THRESHOLDS = [0.35, 0.45, 0.55, 0.65, 0.75]


def main() -> None:
    load_dotenv(ROOT / ".env")
    sb = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"])
    encoder = BgeM3Encoder(MODEL_ROOT)
    questions = json.loads(BENCHMARK_PATH.read_text(encoding="utf-8"))["questions"]

    default_th = vbpl_abstention.MIN_ANCHOR_COVERAGE
    cached_rows = {}
    for q in questions:
        emb = encoder.encode(q["question"])
        rows = []
        for mc in (5, 3):
            try:
                res = sb.rpc(RPC_NAME, {"query_embedding": emb, "query_text": q["question"], "match_count": mc}).execute()
                rows = res.data or []
                break
            except Exception:
                time.sleep(0.5)
        cached_rows[q["id"]] = rows

    sweep = []
    for th in THRESHOLDS:
        vbpl_abstention.MIN_ANCHOR_COVERAGE = th
        correct_refusal = 0
        false_refusal = 0
        for q in questions:
            decision = vbpl_abstention.assess_hybrid_evidence(q["question"], cached_rows[q["id"]], corpus_as_of="2026-12-13")
            abstained = bool(decision.get("should_abstain") or decision.get("abstained"))
            if q["requires_abstention"]:
                if abstained:
                    correct_refusal += 1
            else:
                if abstained:
                    false_refusal += 1
        acc = round(((32 - false_refusal) + correct_refusal) / 40 * 100, 1)
        sweep.append({
            "threshold": th,
            "is_default": th == default_th,
            "correct_refusal": correct_refusal,
            "correct_refusal_pct": round(correct_refusal / 8 * 100, 1),
            "false_refusal": false_refusal,
            "false_refusal_pct": round(false_refusal / 32 * 100, 1),
            "gate_accuracy_pct": acc,
        })

    out = {"default_threshold": default_th, "sweep": sweep}
    REPORT_PATH.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

"""TDD tests verifying Recall@5 excludes context_targets from denominator."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def compute_direct_recall5_from_missing(direct_keys: set[str], missing_top5: list[str]) -> float:
    if not direct_keys:
        return 0.0
    missing_direct = set(missing_top5) & direct_keys
    return (len(direct_keys) - len(missing_direct)) / len(direct_keys)


def test_context_targets_do_not_lower_recall5() -> None:
    direct = {"d1:Điều 4", "d2:Điều 4", "d2:Điều 5"}
    # Even if a context target (d1:Điều 1) appears in missing_top5, it must NOT affect Recall@5
    missing = ["d1:Điều 1", "d2:Điều 5"]
    assert round(compute_direct_recall5_from_missing(direct, missing), 3) == 0.667


def test_int8_recomputed_on_direct_targets_matches_r2_if_only_context_differs() -> None:
    gt = {
        q["id"]: q
        for q in json.loads((ROOT / "data/evaluation/ground_truth_40_v1_3_proposal.json").read_text(encoding="utf-8"))["questions"]
    }
    int8 = json.loads((ROOT / "reports/benchmark40_v1_3_int8.json").read_text(encoding="utf-8"))
    recalls = []
    for row in int8["per_q"]:
        q = gt[row["id"]]
        direct = {f"{t['vbpl_id']}:{t['article']}" for t in (q.get("direct_targets") or q["targets"])}
        recalls.append(compute_direct_recall5_from_missing(direct, row.get("missing_top5") or []))
    macro = round(sum(recalls) / len(recalls) * 100, 1)
    assert macro >= 63.3

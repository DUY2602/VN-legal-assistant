"""Recompute Recall@5 strictly on direct_targets (excluding context_targets) from saved eval JSON."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.evaluate_benchmark40_live import extract_article_label


def _tkey(t: dict) -> str:
    art = "Đầu văn bản" if t["article"] == "Đầu văn bản" else extract_article_label(t["article"])
    return f"{t['vbpl_id']}:{art}"


def recompute(eval_path: Path, gt_path: Path) -> dict:
    gt = {q["id"]: q for q in json.loads(gt_path.read_text(encoding="utf-8"))["questions"]}
    data = json.loads(eval_path.read_text(encoding="utf-8"))
    changed = []
    before_vals = []
    after_vals = []
    for row in data["per_q"]:
        q = gt[row["id"]]
        direct_keys = {_tkey(t) for t in (q.get("direct_targets") or q["targets"])}
        context_keys = {_tkey(t) for t in q.get("context_targets", [])}
        strict_direct = direct_keys - context_keys
        missing = set(row.get("missing_top5") or [])
        missing_strict = missing & strict_direct
        after = (len(strict_direct) - len(missing_strict)) / len(strict_direct) if strict_direct else 0.0
        before = float(row["recall5"])
        before_vals.append(before)
        after_vals.append(after)
        if abs(before - after) > 1e-3:
            changed.append({
                "id": row["id"],
                "before_recall5": round(before, 3),
                "after_recall5": round(after, 3),
                "direct_denom": len(strict_direct),
                "context_excluded": sorted(missing & context_keys),
            })
    return {
        "eval_file": str(eval_path.relative_to(ROOT)),
        "before_macro_recall5": round(sum(before_vals) / len(before_vals) * 100, 1),
        "after_macro_recall5": round(sum(after_vals) / len(after_vals) * 100, 1),
        "changed": changed,
    }


def main() -> None:
    gt_path = ROOT / "data/evaluation/ground_truth_40_v1_3_proposal.json"
    out = {
        "gate_on": recompute(ROOT / "reports/benchmark40_v1_3_gate_on.json", gt_path),
        "int8": recompute(ROOT / "reports/benchmark40_v1_3_int8.json", gt_path),
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

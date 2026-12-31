"""Simulate lower RRF keyword weights from direct top-100 Supabase RPC ranks."""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from evaluate_vbpl_hybrid_search import GOLD, ROOT, encode, get_client, get_model
from evaluate_vbpl_hybrid_search_live import hit

JSON_REPORT = ROOT / "reports/vbpl_search_weight_tuning.json"
MD_REPORT = ROOT / "reports/vbpl_search_weight_tuning.md"
DIRECT_REPORT = ROOT / "reports/vbpl_hybrid_search_live_eval.json"
MODEL_PATH = ROOT.parent / "VN-legal-models/BAAI-bge-m3"
RRF_K = 60
WEIGHTS = (0.0, 0.10, 0.15, 0.30)
TOP_K = 100
CANDIDATE_FIELDS = (
    "chunk_id", "vbpl_id", "so_ky_hieu", "article_number", "clause_number",
    "semantic_rank", "keyword_rank", "gold_hit",
)


def explicit_references(question: str) -> dict[str, set[str]]:
    citations = set(re.findall(r"\b\d{1,4}/\d{4}/[A-Z0-9.-]+\b", question, flags=re.I))
    articles = set(re.findall(r"\bđiều\s+(\d+[a-z]?)\b", question, flags=re.I))
    clauses = set(re.findall(r"\bkhoản\s+(\d+)\b", question, flags=re.I))
    return {"citations": citations, "articles": articles, "clauses": clauses}


def exact_reference_match(question: str, row: dict) -> bool:
    refs = explicit_references(question)
    symbol = re.sub(r"\s+", "", row.get("so_ky_hieu") or "").casefold()
    if any(re.sub(r"\s+", "", cite).casefold() == symbol for cite in refs["citations"]):
        return True
    if str(row.get("article_number") or "").casefold() in refs["articles"]:
        return True
    clause_parts = set(re.findall(r"\d+", row.get("clause_number") or ""))
    return bool(refs["clauses"] & clause_parts)


def provision_key(row: dict) -> tuple | None:
    if row.get("article_number") is None:
        return None
    return (row.get("vbpl_id"), row.get("article_number"), row.get("clause_number") or "")


def rerank(question: str, semantic_rows: list[dict], keyword_rows: list[dict], weight: float, *, exact_gate: bool = False) -> list[dict]:
    by_id: dict[str, dict] = {}
    for row in semantic_rows:
        by_id[row["chunk_id"]] = {**row, "semantic_rank": row.get("semantic_rank")}
    for row in keyword_rows:
        current = by_id.setdefault(row["chunk_id"], dict(row))
        current["keyword_rank"] = row.get("keyword_rank")
        for field in ("vbpl_id", "article_number", "clause_number", "so_ky_hieu", "heading_path"):
            current.setdefault(field, row.get(field))

    candidates = []
    refs = explicit_references(question)
    has_explicit_reference = any(refs.values())
    for row in by_id.values():
        semantic_rank = row.get("semantic_rank")
        keyword_rank = row.get("keyword_rank")
        if semantic_rank is None and keyword_rank is None:
            continue
        exact_match = exact_gate and has_explicit_reference and exact_reference_match(question, row)
        score = 0.0
        if semantic_rank is not None:
            semantic_weight = 0.85 if exact_gate and exact_match else 1.0 if exact_gate else 1.0 - weight
            score += semantic_weight / (RRF_K + semantic_rank)
        if keyword_rank is not None and (not exact_gate or exact_match):
            keyword_weight = 0.15 if exact_gate else weight
            score += keyword_weight / (RRF_K + keyword_rank)
        candidates.append({**row, "simulated_score": score, "exact_boost": exact_match})

    # Exact citation/provision matches are a gated boost: preserve RRF order
    # unless the query explicitly names a symbol, article, or clause.
    candidates.sort(
        key=lambda row: (
            not row.get("exact_boost", False),
            -row["simulated_score"],
            row["chunk_id"],
        )
    )
    output = []
    seen_provisions = set()
    for row in candidates:
        key = provision_key(row)
        if key is not None and key in seen_provisions:
            continue
        if key is not None:
            seen_provisions.add(key)
        output.append(row)
        if len(output) == 5:
            break
    return output


def compact_candidate(row: dict) -> dict:
    return {
        key: row.get(key)
        for key in (
            "chunk_id", "vbpl_id", "so_ky_hieu", "article_number", "clause_number",
            "semantic_rank", "keyword_rank",
        )
    }


def pack_candidate(row: dict, gold: dict) -> list:
    return [row.get(field) for field in CANDIDATE_FIELDS[:-1]] + [hit(gold, row)]


def compact_top(row: dict) -> dict:
    return {key: row.get(key) for key in ("chunk_id", "vbpl_id", "article_number", "clause_number")}


def main() -> None:
    questions = json.loads(GOLD.read_text(encoding="utf-8"))
    client = get_client()
    model = get_model(MODEL_PATH)
    vectors = encode(model, [case["question"] for case in questions])
    results = []
    for case, vector in zip(questions, vectors):
        vector = [float(value) for value in vector]
        modes: dict[str, list[dict]] = {}
        for mode in ("semantic", "keyword"):
            params = {
                "query_embedding": None if mode == "keyword" else vector,
                "query_text": "" if mode == "semantic" else case["question"],
                "match_count": TOP_K,
            }
            response = client.rpc("search_vbpl_chunks", params).execute()
            modes[mode] = response.data or []
        per_weight = {}
        for weight in WEIGHTS:
            top = rerank(case["question"], modes["semantic"], modes["keyword"], weight)
            rank = next((i + 1 for i, row in enumerate(top) if hit(case, row)), None)
            per_weight[f"{int(weight * 100)}%"] = {
                "hit_at_5": rank is not None,
                "rank": rank,
                "top": [compact_top(row) for row in top],
            }
        exact_top = rerank(case["question"], modes["semantic"], modes["keyword"], 0.15, exact_gate=True)
        exact_rank = next((i + 1 for i, row in enumerate(exact_top) if hit(case, row)), None)
        per_weight["exact-gated"] = {
            "hit_at_5": exact_rank is not None,
            "rank": exact_rank,
            "top": [compact_top(row) for row in exact_top],
        }
        refs = explicit_references(case["question"])
        candidate_pool = {
            row["chunk_id"]: {**compact_candidate(row), "gold_hit": hit(case, row)}
            for mode_rows in modes.values()
            for row in mode_rows
        }
        results.append({
            "id": case["id"],
            "question": case["question"],
            "gold": case,
            "explicit_references": {key: sorted(value) for key, value in refs.items()},
            "candidate_pool": [pack_candidate(row, case) for row in candidate_pool.values()],
            "exact_match_available": any(
                exact_reference_match(case["question"], row) for row in candidate_pool.values()
            ),
            "weights": per_weight,
        })

    direct_hybrid = json.loads(DIRECT_REPORT.read_text(encoding="utf-8"))
    direct_30_hits = sum(row["modes"]["hybrid"]["hit_at_5"] for row in direct_hybrid["results"])
    simulated_30_hits = sum(row["weights"]["30%"]["hit_at_5"] for row in results)
    baseline_hits = sum(row["weights"]["0%"]["hit_at_5"] for row in results)
    eligible_weights = [
        weight for weight in WEIGHTS
        if sum(row["weights"][f"{int(weight * 100)}%"]["hit_at_5"] for row in results) >= baseline_hits
    ]
    selected_weight = max(eligible_weights) if eligible_weights else 0.0

    report = {
        "measured_at_utc": datetime.now(timezone.utc).isoformat(),
        "source": "Direct live RPC ranks for semantic-only and keyword-only, top 100 each; gold set is hand-curated in data/evaluation/vbpl_hybrid_search_gold.json.",
        "classification": "quick check; rank-fusion simulation from direct RPC ranks",
        "candidate_limit_per_mode": TOP_K,
        "candidate_pool_limit_note": "Simulation uses the union of the direct semantic-only and keyword-only top-100 lists, then applies the SQL RRF formula and provision deduplication locally.",
        "candidate_pool_fields": list(CANDIDATE_FIELDS),
        "rrf_constant": RRF_K,
        "weights": [int(weight * 100) for weight in WEIGHTS],
        "exact_reference_rule": "If the question contains an exact document symbol or explicit Điều/Khoản number, matching candidates sort ahead of other candidates; RRF breaks ties. No arbitrary bonus score is added.",
        "direct_hybrid_30_hit_at_5": direct_30_hits,
        "simulated_hybrid_30_hit_at_5": simulated_30_hits,
        "simulation_matches_direct_30": direct_30_hits == simulated_30_hits,
        "selected_keyword_weight": int(selected_weight * 100),
        "exact_gated_hit_at_5": sum(row["weights"]["exact-gated"]["hit_at_5"] for row in results),
        "results": results,
    }
    JSON_REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lines = [
        "# VBPL hybrid-search weight quick check",
        "",
        f"- Source: {report['source']}",
        "- This is a quick check, not an official group benchmark.",
        "- Measurement: direct semantic-only and keyword-only RPC calls (top 100 per mode), then local RRF reranking of their union. Duplicate document/article/clause passages are collapsed after scoring. This is a rank-data simulation, not a direct SQL call at each weight.",
        f"- Calibration: simulated 30% result {simulated_30_hits}/10; prior live 30% RPC result {direct_30_hits}/10; match: {direct_30_hits == simulated_30_hits}.",
        "- Exact-reference experiment: with a 15% RRF base, prioritize candidates matching an exact document number or explicit Điều/Khoản; no arbitrary numeric bonus is used.",
        "",
        "| Keyword weight | Hit@5 |",
        "|---:|---:|",
    ]
    for weight in report["weights"]:
        hits = sum(row["weights"][f"{weight}%"]["hit_at_5"] for row in results)
        lines.append(f"| {weight}% | {hits}/{len(results)} |")
    lines.append(f"| Exact-reference gate | {report['exact_gated_hit_at_5']}/{len(results)} |")
    lines.extend(["", "## Misses by weight", "", "| Weight | Query | Gold rank | Top-five reason |", "|---:|---|---:|---|"])
    for weight in report["weights"]:
        for row in results:
            item = row["weights"][f"{weight}%"]
            if item["hit_at_5"]:
                continue
            top_ids = ", ".join(dict.fromkeys(hitrow["vbpl_id"] for hitrow in item["top"] if hitrow.get("vbpl_id")))
            lines.append(f"| {weight}% | {row['id']} | out | Gold passage outside top 5; returned documents: {top_ids or 'none'}. |")
    exact_queries = [row["id"] for row in results if any(row["explicit_references"].values())]
    exact_matches = [row["id"] for row in results if row["exact_match_available"]]
    lines.extend([
        "",
        "## Exact-reference gating",
        "",
        f"Questions containing an explicit citation/article/clause number: {', '.join(exact_queries) or 'none (0/10)' }.",
        f"Questions where an exact match was available in the returned candidates: {', '.join(exact_matches) or 'none (0/10)' }.",
        "With no explicit references in this set, exact-reference gating falls back to semantic-only ranking; this set cannot validate the boost on a query that actually names a provision.",
        "",
        "## Selection",
        "",
        f"Selected configuration: {report['selected_keyword_weight']}% keyword / {100-report['selected_keyword_weight']}% semantic. It is the highest tested keyword weight that did not reduce hit@5 versus the 0% baseline. Reapply `database/08_vbpl_hybrid_search.sql` for this choice to become the live default.",
    ])
    MD_REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({
        f"{weight}%": sum(row["weights"][f"{weight}%"]["hit_at_5"] for row in results)
        for weight in report["weights"]
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()

"""Measure semantic, PostgreSQL keyword, and hybrid modes through the live RPC.

The SQL migration must be applied first. A NULL embedding requests keyword-only
ranking; an empty query_text requests semantic-only ranking. The live report is
deliberately marked as a quick check because the gold set is hand-curated here,
not supplied as an approved team benchmark.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from evaluate_vbpl_hybrid_search import GOLD, ROOT, encode, get_client, get_model

REPORT = ROOT / "reports/vbpl_hybrid_search_live_eval.md"
JSON_REPORT = ROOT / "reports/vbpl_hybrid_search_live_eval.json"
MODEL_PATH = ROOT.parent / "VN-legal-models/BAAI-bge-m3"
MODES = ("semantic", "keyword", "hybrid")


def rpc_params(mode: str, query: str, vector: list[float]) -> dict:
    return {
        "query_embedding": None if mode == "keyword" else vector,
        "query_text": "" if mode == "semantic" else query,
        "match_count": 5,
    }


def hit(expected: dict, row: dict) -> bool:
    if row.get("vbpl_id") != expected["expected_vbpl_id"]:
        return False
    if expected.get("expected_article_number") and row.get("article_number") != expected["expected_article_number"]:
        return False
    if expected.get("expected_clause_number") and row.get("clause_number") != expected["expected_clause_number"]:
        return False
    marker = expected.get("expected_heading_contains")
    if marker and marker.casefold() not in json.dumps(row.get("heading_path") or [], ensure_ascii=False).casefold():
        return False
    return True


def summarize_rows(rows: list[dict]) -> list[dict]:
    return [
        {
            key: row.get(key)
            for key in (
                "vbpl_id", "article_number", "clause_number", "heading_path",
                "source_document_url", "semantic_rank", "keyword_rank",
            )
        }
        for row in rows
    ]


def main() -> None:
    questions = json.loads(GOLD.read_text(encoding="utf-8"))
    client = get_client()
    model = get_model(MODEL_PATH)
    vectors = encode(model, [item["question"] for item in questions])
    records = []
    blocked = None

    for case, vector in zip(questions, vectors):
        vector_list = [float(x) for x in vector]
        modes: dict[str, dict] = {}
        for mode in MODES:
            try:
                rows = client.rpc(
                    "search_vbpl_chunks", rpc_params(mode, case["question"], vector_list)
                ).execute().data or []
            except Exception as exc:  # keep tokens, URLs, and request details out of logs
                blocked = {"mode": mode, "exception_type": type(exc).__name__, "code": getattr(exc, "code", None)}
                break
            rank = next((i + 1 for i, row in enumerate(rows) if hit(case, row)), None)
            modes[mode] = {
                "hit_at_5": rank is not None,
                "rank": rank,
                "top_results": summarize_rows(rows),
            }
        if blocked:
            break
        records.append({"id": case["id"], "question": case["question"], "gold": case, "modes": modes})

    keyword_mode_pure = bool(records) and all(
        row.get("semantic_rank") is None
        for record in records
        for row in record["modes"]["keyword"]["top_results"]
    )
    hybrid_has_keyword_candidates = any(
        row.get("keyword_rank") is not None
        for record in records
        for row in record["modes"]["hybrid"]["top_results"]
    )
    summary = {
        "measured_at_utc": datetime.now(timezone.utc).isoformat(),
        "source": "data/evaluation/vbpl_hybrid_search_gold.json; locally hand-curated, not an approved team benchmark",
        "classification": "quick check",
        "rpc": "public.search_vbpl_chunks",
        "hybrid_formula": "0.70/(60+semantic_rank) + 0.30/(60+keyword_rank)",
        "query_count": len(questions),
        "completed_query_count": len(records),
        "blocked": blocked,
        "keyword_mode_pure": keyword_mode_pure,
        "hybrid_has_keyword_candidates": hybrid_has_keyword_candidates,
        "results": records,
    }
    JSON_REPORT.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# VBPL live hybrid-search quick check",
        "",
        f"- Source: `{summary['source']}`.",
        "- This is a quick check, not an official evaluation: the question/answer set was hand-curated in this repository.",
        "- Modes call the live RPC separately: semantic (empty text), keyword (NULL vector), and hybrid (both).",
        "- Hybrid weighting: 70% semantic RRF + 30% PostgreSQL simple-config `ts_rank_cd`, RRF constant 60.",
        "- The script only calls the live RPC; it does not apply SQL migrations. The migration in `database/08_vbpl_hybrid_search.sql` must match the deployed function.",
        "",
        "| Method | Hit@5 |",
        "|---|---:|",
    ]
    for mode in MODES:
        count = sum(bool(record["modes"][mode]["hit_at_5"]) for record in records)
        if mode == "keyword" and records and not keyword_mode_pure:
            value = "unavailable (RPC still returned semantic ranks)"
        else:
            value = f"{count}/{len(records)}" if records else "unavailable"
        lines.append(f"| {mode} | {value} |")
    misses = [
        (record, mode)
        for record in records for mode in MODES
        if mode != "keyword" or keyword_mode_pure
        if not record["modes"][mode]["hit_at_5"]
    ]
    lines.extend(["", "## Misses", ""])
    if misses:
        lines.extend(["| Query | Method | Gold | Top-5 reason |", "|---|---|---|---|"])
        for record, mode in misses:
            result = record["modes"][mode]
            gold = record["gold"]
            key = f"{gold['expected_vbpl_id']} Điều {gold.get('expected_article_number') or '—'} khoản {gold.get('expected_clause_number') or '—'}"
            no_lexical_rank = mode == "keyword" and all(
                row.get("keyword_rank") is None for row in result["top_results"]
            )
            reason = (
                "No keyword-ranked candidates in the returned top 5 (keyword_rank is NULL)."
                if no_lexical_rank
                else "Gold passage did not rank in the returned top 5."
            )
            lines.append(f"| {record['id']} | {mode} | {key} | {reason} |")
    else:
        lines.append("No completed query misses.")
    if blocked:
        lines.extend([
            "",
            "## Blocker",
            "",
            f"Live RPC stopped at the first failed call (mode `{blocked['mode']}`, {blocked['exception_type']}, code `{blocked.get('code')}`). No hit rate is claimed. Reapply the current SQL migration and rerun this script; do not treat the earlier shadow score as a live result.",
        ])
    if not keyword_mode_pure or not hybrid_has_keyword_candidates:
        lines.extend([
            "",
            "## Live behavior observed",
            "",
            "The live RPC did not demonstrate a valid keyword-only mode: keyword calls still returned semantic ranks. In addition, no hybrid top-5 row had a keyword rank, so the tested hybrid results received no lexical contribution. The working migration makes NULL-vector calls suppress semantic ranking, matches natural-language terms with OR, limits results to the latest version, and caps duplicate chunks per provision. Apply that migration, then rerun this live check before treating the revised function as measured.",
        ])
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({key: summary[key] for key in ("completed_query_count", "blocked", "source")}, ensure_ascii=False))


if __name__ == "__main__":
    main()

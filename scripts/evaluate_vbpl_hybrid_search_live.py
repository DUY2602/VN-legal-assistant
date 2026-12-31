"""Measure semantic, PostgreSQL keyword, and hybrid modes through the live RPC.

The SQL migration must be applied first. A NULL embedding requests keyword-only
ranking; an empty query_text requests semantic-only ranking. The live report is
deliberately marked as a quick check because the gold set is hand-curated here,
not supplied as an approved team benchmark.
"""
from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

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
                "source_document_url", "semantic_rank", "keyword_rank", "chunk_id",
            )
        }
        for row in rows
    ]


def verify_latest_versions(client: Any, records: list[dict]) -> dict:
    rows = [
        (record["id"], mode, row)
        for record in records
        for mode in MODES
        for row in record["modes"][mode]["top_results"]
    ]
    chunk_ids = sorted({row["chunk_id"] for _, _, row in rows if row.get("chunk_id")})
    document_ids = sorted({row["vbpl_id"] for _, _, row in rows if row.get("vbpl_id")})
    if not chunk_ids:
        return {"checked_chunks": 0, "latest_chunks": 0, "outdated_chunks": 0, "error_code": None}
    try:
        chunks = client.table("vbpl_document_chunks").select("chunk_id,vbpl_id,version_id").in_("chunk_id", chunk_ids).execute().data or []
        versions = client.table("vbpl_document_versions").select("version_id,vbpl_id,version_number").in_("vbpl_id", document_ids).execute().data or []
    except Exception as exc:
        return {"checked_chunks": 0, "latest_chunks": 0, "outdated_chunks": 0, "error_code": getattr(exc, "code", None)}
    chunk_by_id = {item["chunk_id"]: item for item in chunks}
    latest_number: dict[str, int] = {}
    for version in versions:
        latest_number[version["vbpl_id"]] = max(latest_number.get(version["vbpl_id"], 0), version["version_number"])
    latest_version_id = {
        version["vbpl_id"]: version["version_id"]
        for version in versions
        if version["version_number"] == latest_number.get(version["vbpl_id"])
    }
    latest = sum(
        chunk_by_id.get(row["chunk_id"], {}).get("version_id") == latest_version_id.get(row["vbpl_id"])
        for _, _, row in rows
    )
    return {
        "checked_chunks": len(rows),
        "latest_chunks": latest,
        "outdated_chunks": len(rows) - latest,
        "error_code": None,
    }


def duplicate_provisions(records: list[dict]) -> list[dict]:
    duplicates = []
    for record in records:
        for mode in MODES:
            counts = Counter(
                (row["vbpl_id"], row["article_number"], row.get("clause_number"))
                for row in record["modes"][mode]["top_results"]
                if row.get("article_number") is not None
            )
            repeated = [key for key, count in counts.items() if count > 1]
            if repeated:
                duplicates.append({"id": record["id"], "mode": mode, "repeated_provisions": repeated})
    return duplicates


def gold_key(gold: dict) -> str:
    value = gold["expected_vbpl_id"]
    if gold.get("expected_article_number"):
        value += f" Điều {gold['expected_article_number']}"
    if gold.get("expected_clause_number"):
        value += f" khoản {gold['expected_clause_number']}"
    if gold.get("expected_heading_contains"):
        value += f" {gold['expected_heading_contains']}"
    return value


def miss_reason(gold: dict, rows: list[dict]) -> str:
    same_document = [row for row in rows if row.get("vbpl_id") == gold["expected_vbpl_id"]]
    if same_document:
        passages = []
        for row in same_document:
            part = f"Điều {row.get('article_number') or '—'} khoản {row.get('clause_number') or '—'}"
            if part not in passages:
                passages.append(part)
        return "Gold document returned, expected provision absent; found " + "; ".join(passages) + "."
    docs = []
    for row in rows:
        doc = row.get("vbpl_id")
        if doc and doc not in docs:
            docs.append(doc)
    return "Gold document absent from top 5; returned document IDs: " + (", ".join(docs) or "no rows") + "."


def render_report(summary: dict) -> str:
    records = summary["results"]
    changed_order = summary.get("questions_order_changed_vs_semantic")
    if changed_order is None:
        changed_order = [
            record["id"] for record in records
            if [row.get("chunk_id") for row in record["modes"]["semantic"]["top_results"]]
            != [row.get("chunk_id") for row in record["modes"]["hybrid"]["top_results"]]
        ]
    changed_gold = summary.get("gold_rank_changed_vs_semantic")
    if changed_gold is None:
        changed_gold = [
            {
                "id": record["id"],
                "semantic_rank": record["modes"]["semantic"]["rank"],
                "hybrid_rank": record["modes"]["hybrid"]["rank"],
            }
            for record in records
            if record["modes"]["semantic"]["rank"] != record["modes"]["hybrid"]["rank"]
        ]
    lines = [
        "# VBPL live hybrid-search quick check",
        "",
        f"- Source: `{summary['source']}`.",
        "- Quick check only: the question/answer set was hand-curated in the repository and is not the team's approved benchmark.",
        "- Scores are direct calls to `public.search_vbpl_chunks`; semantic-only uses empty query text, keyword-only uses a NULL vector, hybrid passes both.",
        "- Current default RRF: 85% semantic rank + 15% PostgreSQL simple-config `ts_rank_cd` keyword rank; constant 60.",
        "",
        "| Mode | Hit@5 |",
        "|---|---:|",
    ]
    for mode in MODES:
        hits = sum(bool(record["modes"][mode]["hit_at_5"]) for record in records)
        lines.append(f"| {mode} | {hits}/{len(records)} |" if records else f"| {mode} | unavailable |")
    lines.extend([
        "",
        f"Hybrid top-5 rows with a keyword rank: {summary['hybrid_keyword_ranked_top5']}/{summary['hybrid_top5_row_count']}.",
        f"Top-5 ordering differed from semantic-only on {len(changed_order)}/{len(records)} questions: {', '.join(changed_order) or 'none'}.",
        f"Gold passage rank changed on {len(changed_gold)}/{len(records)} questions: " + (
            ", ".join(f"{item['id']} {item['semantic_rank'] or 'out'}->{item['hybrid_rank'] or 'out'}" for item in changed_gold) or "none"
        ) + ".",
        "",
        "## Misses",
        "",
    ])
    misses = [
        (record, mode)
        for record in records for mode in MODES
        if not record["modes"][mode]["hit_at_5"]
    ]
    if misses:
        lines.extend(["| Query | Mode | Gold | Reason |", "|---|---|---|---|"])
        for record, mode in misses:
            result = record["modes"][mode]
            lines.append(
                f"| {record['id']} | {mode} | {gold_key(record['gold'])} | "
                f"{miss_reason(record['gold'], result['top_results'])} |"
            )
    else:
        lines.append("No misses.")
    version_check = summary["version_check"]
    lines.extend(["", "## Latest-version and duplication checks", ""])
    if version_check["error_code"]:
        lines.append(f"Version check failed with database code `{version_check['error_code']}`.")
    else:
        lines.append(
            f"Returned rows from latest versions: {version_check['latest_chunks']}/{version_check['checked_chunks']}; "
            f"outdated rows: {version_check['outdated_chunks']}."
        )
    repeated = summary["repeated_provisions"]
    if repeated:
        lines.append(f"Repeated same-document/article/clause keys: {len(repeated)} query/mode lists.")
    elif records:
        lines.append("No repeated same-document/article/clause key in any top-five list.")
    if summary["blocked"]:
        blocked = summary["blocked"]
        lines.extend([
            "",
            "## Blocker",
            "",
            f"Stopped at {blocked['mode']} ({blocked['exception_type']}, code `{blocked.get('code')}`); no hit rate is claimed.",
        ])
    return "\n".join(lines) + "\n"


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
    version_check = verify_latest_versions(client, records) if records else {
        "checked_chunks": 0, "latest_chunks": 0, "outdated_chunks": 0, "error_code": None
    }
    repeated_provisions = duplicate_provisions(records)
    order_changed = []
    gold_rank_changed = []
    for record in records:
        semantic = record["modes"]["semantic"]
        hybrid = record["modes"]["hybrid"]
        semantic_order = [row.get("chunk_id") for row in semantic["top_results"]]
        hybrid_order = [row.get("chunk_id") for row in hybrid["top_results"]]
        if semantic_order != hybrid_order:
            order_changed.append(record["id"])
        if semantic["rank"] != hybrid["rank"]:
            gold_rank_changed.append({
                "id": record["id"],
                "semantic_rank": semantic["rank"],
                "hybrid_rank": hybrid["rank"],
            })
    hybrid_keyword_ranked_top5 = sum(
        row.get("keyword_rank") is not None
        for record in records
        for row in record["modes"]["hybrid"]["top_results"]
    )
    summary = {
        "measured_at_utc": datetime.now(timezone.utc).isoformat(),
        "source": "data/evaluation/vbpl_hybrid_search_gold.json; locally hand-curated, not an approved team benchmark",
        "classification": "quick check",
        "rpc": "public.search_vbpl_chunks",
        "hybrid_formula": "0.85/(60+semantic_rank) + 0.15/(60+keyword_rank)",
        "query_count": len(questions),
        "completed_query_count": len(records),
        "blocked": blocked,
        "keyword_mode_pure": keyword_mode_pure,
        "hybrid_has_keyword_candidates": hybrid_has_keyword_candidates,
        "version_check": version_check,
        "repeated_provisions": repeated_provisions,
        "hybrid_keyword_ranked_top5": hybrid_keyword_ranked_top5,
        "hybrid_top5_row_count": sum(len(record["modes"]["hybrid"]["top_results"]) for record in records),
        "questions_order_changed_vs_semantic": order_changed,
        "gold_rank_changed_vs_semantic": gold_rank_changed,
        "results": records,
    }
    JSON_REPORT.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    REPORT.write_text(render_report(summary), encoding="utf-8")
    print(json.dumps({key: summary[key] for key in ("completed_query_count", "blocked", "source")}, ensure_ascii=False))


if __name__ == "__main__":
    main()

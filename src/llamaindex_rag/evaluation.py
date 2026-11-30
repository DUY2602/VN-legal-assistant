"""Independent evaluation utilities for the existing legal RAG pipeline."""

from __future__ import annotations

import csv
import json
import re
import statistics
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from llama_index.core.schema import QueryBundle

from .config import BASE_DIR, LLM_MODEL
from .indexer import LegalIndexer
from .query_engine import LegalQueryEngine
from .retriever import LegalHybridRetriever, route_query_domain

DATASET_PATH = BASE_DIR / "data" / "evaluation" / "vietnamese_eval_200.json"
RESULTS_DIR = BASE_DIR / "data" / "evaluation" / "results"
GROUPS = {"Legal", "Internal Policy", "Cross-domain", "Multi-hop", "Unsupported", "Conflicting", "Outdated", "Rephrased"}
DOMAINS = {"legal", "internal_policy", "cross_domain", "unsupported"}
DIFFICULTIES = {"easy", "medium", "hard"}
REQUIRED_FIELDS = {"id", "group", "question", "expected_answer", "expected_domain", "expected_source_ids", "expected_citations", "is_answerable", "difficulty"}
SOURCE_ID_ALIASES = {"50_2005_QH11": "50/2005/QH11", "07_2022_QH15": "07/2022/QH15"}


def validate_dataset(path: Path = DATASET_PATH) -> dict[str, Any]:
    records = json.loads(path.read_text(encoding="utf-8"))
    issues: list[dict[str, Any]] = []
    if not isinstance(records, list):
        raise ValueError("Dataset root must be a JSON array")
    ids = [r.get("id") for r in records if isinstance(r, dict)]
    questions = [str(r.get("question", "")).strip().casefold() for r in records if isinstance(r, dict)]
    for i, row in enumerate(records):
        if not isinstance(row, dict):
            issues.append({"record": i, "issue": "record_not_object"})
            continue
        missing = sorted(REQUIRED_FIELDS - row.keys())
        if missing:
            issues.append({"id": row.get("id"), "issue": "missing_fields", "fields": missing})
        if row.get("group") not in GROUPS:
            issues.append({"id": row.get("id"), "issue": "invalid_group", "value": row.get("group")})
        if row.get("expected_domain") not in DOMAINS:
            issues.append({"id": row.get("id"), "issue": "invalid_expected_domain", "value": row.get("expected_domain")})
        if row.get("difficulty") not in DIFFICULTIES:
            issues.append({"id": row.get("id"), "issue": "invalid_difficulty", "value": row.get("difficulty")})
        if not isinstance(row.get("is_answerable"), bool):
            issues.append({"id": row.get("id"), "issue": "is_answerable_not_bool"})
        for key in ("expected_source_ids", "expected_citations"):
            if not isinstance(row.get(key), list) or any(not isinstance(v, str) for v in row.get(key, [])):
                issues.append({"id": row.get("id"), "issue": "invalid_list_field", "field": key})
        if row.get("is_answerable") and (not row.get("expected_source_ids") or not row.get("expected_citations")):
            issues.append({"id": row.get("id"), "issue": "answerable_missing_gold_source_or_citation"})
        if not row.get("is_answerable") and (row.get("expected_source_ids") or row.get("expected_citations")):
            issues.append({"id": row.get("id"), "issue": "unanswerable_has_gold_evidence"})
    duplicate_ids = sorted(k for k, n in Counter(ids).items() if not k or n > 1)
    duplicate_questions = sorted(k for k, n in Counter(questions).items() if not k or n > 1)
    if duplicate_ids:
        issues.append({"issue": "duplicate_ids", "values": duplicate_ids})
    if duplicate_questions:
        issues.append({"issue": "duplicate_questions", "values": duplicate_questions})
    return {
        "dataset_path": str(path),
        "record_count": len(records),
        "id_unique": len(ids) == len(set(ids)),
        "question_unique_casefolded": len(questions) == len(set(questions)),
        "group_counts": dict(Counter(r.get("group") for r in records if isinstance(r, dict))),
        "difficulty_counts": dict(Counter(r.get("difficulty") for r in records if isinstance(r, dict))),
        "answerability_counts": {str(k): v for k, v in Counter(r.get("is_answerable") for r in records if isinstance(r, dict)).items()},
        "issues": issues,
    }


def _source_id(metadata: dict[str, Any]) -> str:
    return str(metadata.get("doc_no") or metadata.get("doc_id") or "")


def _source_matches(expected: str, actual: str) -> bool:
    expected_norm = SOURCE_ID_ALIASES.get(expected, expected).casefold()
    actual_norm = actual.casefold()
    actual_variants = {actual_norm, actual_norm.replace("/", "_")}
    # Legal corpus metadata uses VBPL numeric IDs as doc_id while the dataset
    # uses normalized document numbers; compare against the source metadata's
    # doc_no first (selected by _source_id) and then cautiously match legal code.
    return expected_norm in actual_variants or SOURCE_ID_ALIASES.get(expected, "").casefold() == actual_norm


def _answer_abstains(answer: str) -> bool:
    text = answer.casefold()
    markers = (
        "chưa có quy định",
        "không có quy định",
        "chưa đủ thông tin",
        "không tìm thấy",
        "không có thông tin",
        "không thể xác định",
        "chưa thể kết luận",
        "nằm ngoài phạm vi hỗ trợ",
        "ngoài phạm vi hỗ trợ",
        "tôi xin từ chối",
        "xin từ chối trả lời",
        "xin từ chối đưa ra",
        "thuộc thẩm quyền của bộ phận pháp chế",
    )
    return any(marker in text for marker in markers)


def _extract_answer_citations(answer: str) -> list[str]:
    return re.findall(r"\[(\d+)\]", answer)


def _record_metrics(row: dict[str, Any]) -> dict[str, Any]:
    expected = row["expected_source_ids"]
    actual = row["retrieved_source_ids"]
    covered = sum(any(_source_matches(want, got) for got in actual) for want in expected)
    top1_hit = (
        any(_source_matches(want, actual[0]) for want in expected) if expected and actual else (False if expected else None)
    )
    top3_hit = (
        any(_source_matches(want, got) for want in expected for got in actual[:3]) if expected else None
    )
    reciprocal_rank = None
    if expected:
        reciprocal_rank = 0.0
        for rank_idx, got in enumerate(actual, start=1):
            if any(_source_matches(want, got) for want in expected):
                reciprocal_rank = 1.0 / rank_idx
                break
    route = row.get("detected_domain")
    expected_domain = row["expected_domain"]
    if row.get("domain_routing_available") is False:
        domain_ok = None
    elif expected_domain == "unsupported":
        domain_ok = True if route == "unsupported" else None
    elif isinstance(route, list):
        domain_ok = (expected_domain == "cross_domain" and set(route) >= {"legal", "internal_policy"}) or (expected_domain in route)
    else:
        domain_ok = route == expected_domain
    answerable = row["is_answerable"]
    answer = row.get("generated_answer", "")
    refs = _extract_answer_citations(answer)
    retrieved_refs = {str(c.get("index")) for c in row.get("generated_citations", [])}
    conflict_identified = None
    if row["group"] == "Conflicting" and answer:
        conflict_identified = any(x in answer.casefold() for x in ("mâu thuẫn", "xung đột", "khác nhau", "ưu tiên áp dụng"))
    return {
        "source_coverage": covered / len(expected) if expected else None,
        "all_expected_sources_retrieved": covered == len(expected) if expected else None,
        "top1_hit": top1_hit,
        "top3_hit": top3_hit,
        "mrr": reciprocal_rank,
        "domain_routing_correct": domain_ok,
        "abstained": _answer_abstains(answer),
        "abstention_correct": (_answer_abstains(answer) == (not answerable)) if answer else None,
        "citation_references_valid": all(ref in retrieved_refs for ref in refs),
        "citation_reference_count": len(refs),
        "conflict_identified": conflict_identified,
    }


def _metric_summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    fields = ("source_coverage", "all_expected_sources_retrieved", "top1_hit", "top3_hit", "mrr", "domain_routing_correct", "abstention_correct", "citation_references_valid", "conflict_identified")
    out: dict[str, Any] = {"count": len(rows)}
    for field in fields:
        values = [r["metrics"].get(field) for r in rows if r.get("metrics", {}).get(field) is not None]
        if field in ("source_coverage", "mrr"):
            out[field] = statistics.mean(float(v) for v in values) if values else None
        else:
            out[field] = sum(bool(v) for v in values) / len(values) if values else None
        out[field + "_n"] = len(values)
    for field in ("retrieval_latency_ms", "total_latency_ms"):
        values = [r.get(field) for r in rows if isinstance(r.get(field), (int, float))]
        out[field + "_mean"] = statistics.mean(values) if values else None
        out[field + "_p95"] = sorted(values)[min(len(values)-1, int(len(values)*0.95))] if values else None
    return out


def _paraphrase_consistency(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Compare Rephrased queries against matching canonical Legal/Internal Policy baselines."""
    baselines: dict[tuple[tuple[str, ...], tuple[str, ...]], dict[str, Any]] = {}
    for row in rows:
        if row.get("group") != "Rephrased" and row.get("is_answerable") and row.get("status") != "error":
            key = (tuple(row.get("expected_source_ids", [])), tuple(row.get("expected_citations", [])))
            baselines.setdefault(key, row)
    pairs = []
    for row in rows:
        if row.get("group") != "Rephrased" or row.get("status") == "error":
            continue
        key = (tuple(row.get("expected_source_ids", [])), tuple(row.get("expected_citations", [])))
        base = baselines.get(key)
        if not base:
            continue
        base_ids = set(base.get("retrieved_source_ids", []))
        rep_ids = set(row.get("retrieved_source_ids", []))
        union = base_ids | rep_ids
        same_top1 = (
            bool(base.get("retrieved_source_ids"))
            and bool(row.get("retrieved_source_ids"))
            and base["retrieved_source_ids"][0] == row["retrieved_source_ids"][0]
        )
        pairs.append({
            "rephrased_id": row["id"],
            "baseline_id": base["id"],
            "same_top1_source": same_top1,
            "source_jaccard": round(len(base_ids & rep_ids) / len(union), 4) if union else None,
            "both_covered_expected": bool(row.get("metrics", {}).get("all_expected_sources_retrieved")) and bool(base.get("metrics", {}).get("all_expected_sources_retrieved")),
        })
    return {
        "pair_count": len(pairs),
        "same_top1_rate": round(sum(p["same_top1_source"] for p in pairs) / len(pairs), 4) if pairs else None,
        "mean_source_jaccard": round(statistics.mean(p["source_jaccard"] for p in pairs if p["source_jaccard"] is not None), 4) if pairs else None,
        "pairs": pairs,
    }


def _summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    difficulties: dict[str, list[dict[str, Any]]] = defaultdict(list)
    answerability: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        groups[row["group"]].append(row)
        difficulties[row["difficulty"]].append(row)
        answerability["answerable" if row["is_answerable"] else "unanswerable"].append(row)
    return {
        "overall": _metric_summary(rows),
        "by_group": {k: _metric_summary(v) for k, v in sorted(groups.items())},
        "by_difficulty": {k: _metric_summary(v) for k, v in sorted(difficulties.items())},
        "by_answerability": {k: _metric_summary(v) for k, v in sorted(answerability.items())},
        "consistency": _paraphrase_consistency(rows),
    }


def _ragas_scores(rows: list[dict[str, Any]], evaluator_model: str, embed_model: Any = None) -> dict[str, Any]:
    answerable = [r for r in rows if r["is_answerable"] and r.get("generated_answer") and r.get("retrieved_contexts")]
    unanswerable = [r for r in rows if not r["is_answerable"]]
    try:
        import math
        from datasets import Dataset
        from ragas import evaluate
        from ragas.embeddings import BaseRagasEmbeddings
        from ragas.metrics import AnswerRelevancy, ContextPrecision, ContextRecall, Faithfulness
        from ragas.run_config import RunConfig
    except ImportError as exc:
        return {"status": "unavailable", "reason": f"Optional RAGAS dependency missing: {exc}", "answerable_n": len(answerable), "unanswerable_n": len(unanswerable), "scores": None}
    if not answerable:
        return {"status": "not_run", "reason": "No answerable records with generated answers and contexts", "answerable_n": 0, "unanswerable_n": len(unanswerable), "scores": None}
    try:
        from langchain_openai import ChatOpenAI
        from .config import GEMINI_API_KEY, GEMINI_BASE_URL
        llm = ChatOpenAI(
            model=evaluator_model,
            api_key=GEMINI_API_KEY,
            base_url=GEMINI_BASE_URL,
            temperature=0.0,
            max_retries=6,
            timeout=120,
        )

        ragas_emb = None
        if embed_model is not None:
            class _LocalRagasEmbeddings(BaseRagasEmbeddings):
                def embed_query(self, text: str) -> list[float]:
                    return embed_model.get_query_embedding(text)

                def embed_documents(self, texts: list[str]) -> list[list[float]]:
                    return embed_model.get_text_embedding_batch(texts)

                async def aembed_query(self, text: str) -> list[float]:
                    return self.embed_query(text)

                async def aembed_documents(self, texts: list[str]) -> list[list[float]]:
                    return self.embed_documents(texts)

            ragas_emb = _LocalRagasEmbeddings()

        ds = Dataset.from_list([
            {
                "question": r["question"],
                "answer": r["generated_answer"],
                "contexts": [c["text"] if isinstance(c, dict) else c for c in r.get("retrieved_contexts", [])],
                "ground_truth": r["expected_answer"]
            }
            for r in answerable
        ])
        eval_kwargs = {
            "llm": llm,
            "run_config": RunConfig(max_workers=1, max_retries=6, timeout=180),
        }
        if ragas_emb is not None:
            eval_kwargs["embeddings"] = ragas_emb
        # strictness=1 avoids n>1 multi-candidate requests rejected by Gemini OpenAI compatibility endpoints.
        metrics = [Faithfulness(), AnswerRelevancy(strictness=1), ContextPrecision(), ContextRecall()]
        result = evaluate(ds, metrics=metrics, **eval_kwargs)
        raw_scores = getattr(result, "_repr_dict", None) or dict(result)
        clean_scores = {
            k: (None if isinstance(v, float) and math.isnan(v) else (round(float(v), 4) if isinstance(v, (int, float)) else v))
            for k, v in raw_scores.items()
        }
        return {
            "status": "completed",
            "evaluator_model": evaluator_model,
            "answerable_n": len(answerable),
            "unanswerable_n": len(unanswerable),
            "scores": clean_scores,
        }
    except Exception as exc:
        return {"status": "error", "evaluator_model": evaluator_model, "reason": f"RAGAS evaluation failed: {type(exc).__name__}: {exc}", "answerable_n": len(answerable), "unanswerable_n": len(unanswerable), "scores": None}


def run_evaluation(
    dataset_path: Path = DATASET_PATH,
    selected_ids: set[str] | None = None,
    mode: str = "full",
    top_k: int = 5,
    use_ragas: bool = False,
    evaluator_model: str = LLM_MODEL or "gemini-3.1-flash-lite",
) -> Path:
    validation = validate_dataset(dataset_path)
    records = json.loads(dataset_path.read_text(encoding="utf-8"))
    if selected_ids:
        records = [r for r in records if r["id"] in selected_ids]
        missing = selected_ids - {r["id"] for r in records}
        if missing:
            raise ValueError(f"Unknown selected question IDs: {sorted(missing)}")
    if not records:
        raise ValueError("No evaluation questions selected")
    if mode not in {"full", "retrieval"}:
        raise ValueError("mode must be 'full' or 'retrieval'")

    indexer = LegalIndexer()
    vector_index, bm25 = indexer.load_or_build(force_rebuild=False)
    retriever = LegalHybridRetriever(vector_index=vector_index, bm25_retriever=bm25, similarity_top_k=top_k)
    engine = LegalQueryEngine(retriever=retriever)
    rows: list[dict[str, Any]] = []
    for question in records:
        retrieval_start = time.perf_counter()
        try:
            routed_domain = route_query_domain(question["question"])
            nodes = retriever._retrieve(QueryBundle(query_str=question["question"]))
            retrieval_ms = (time.perf_counter() - retrieval_start) * 1000
            contexts = []
            for rank, n in enumerate(nodes, 1):
                meta = n.node.metadata or {}
                trace = meta.get("_retrieval_trace", {})
                contexts.append({
                    "chunk_id": n.node.node_id,
                    "source_id": _source_id(meta),
                    "text": n.node.text,
                    "dense_score": trace.get("dense_score"),
                    "bm25_score": trace.get("bm25_score"),
                    "rrf_score": trace.get("rrf_score", round(n.score, 6) if n.score is not None else None),
                    "rank": rank,
                })
            sources = [n.node.metadata or {} for n in nodes]
            retrieved_ids = list(dict.fromkeys(_source_id(m) for m in sources if _source_id(m)))
            retrieved_citations = [{"index": i, "doc_id": str((n.node.metadata or {}).get("doc_id") or ""), "doc_no": str((n.node.metadata or {}).get("doc_no") or ""), "article": (n.node.metadata or {}).get("article_number"), "title": (n.node.metadata or {}).get("article_title"), "status": (n.node.metadata or {}).get("status")} for i, n in enumerate(nodes, 1)]
            total_start = time.perf_counter()
            if mode == "full":
                result = engine.query(question["question"], nodes_with_scores=nodes)
                answer = result["answer"]
                generated_citations = result["citations"]
                detected = result.get("detected_domain") or routed_domain
            else:
                answer = ""
                generated_citations = []
                detected = routed_domain
            total_ms = (time.perf_counter() - total_start) * 1000 + retrieval_ms
            row = {
                "question_id": question["id"], "id": question["id"],
                "query": question["question"], "question": question["question"],
                "expected_sources": question["expected_source_ids"], "expected_source_ids": question["expected_source_ids"],
                "expected_answer": question["expected_answer"], "generated_answer": answer,
                "retrieved_contexts": contexts,
                "expected_domain": question["expected_domain"], "detected_domain": detected, "domain_routing_available": True,
                "retrieved_source_ids": retrieved_ids,
                "expected_citations": question["expected_citations"], "generated_citations": generated_citations or retrieved_citations,
                "retrieval_latency_ms": round(retrieval_ms, 3), "total_latency_ms": round(total_ms, 3),
                "group": question["group"], "difficulty": question["difficulty"], "is_answerable": question["is_answerable"],
                "status": "retrieval_only" if mode == "retrieval" else "success", "error": None,
            }
            row["metrics"] = _record_metrics(row)
        except Exception as exc:
            row = {
                "question_id": question["id"], "id": question["id"],
                "query": question["question"], "question": question["question"],
                "expected_sources": question["expected_source_ids"], "expected_source_ids": question["expected_source_ids"],
                "expected_answer": question["expected_answer"], "generated_answer": "",
                "retrieved_contexts": [],
                "expected_domain": question["expected_domain"], "detected_domain": None, "domain_routing_available": True,
                "retrieved_source_ids": [], "expected_citations": question["expected_citations"], "generated_citations": [],
                "retrieval_latency_ms": None, "total_latency_ms": None,
                "group": question["group"], "difficulty": question["difficulty"], "is_answerable": question["is_answerable"],
                "status": "error", "error": f"{type(exc).__name__}: {exc}", "metrics": {}
            }
        rows.append(row)
        print(f"[{len(rows)}/{len(records)}] {question['id']}: {row['status']}", flush=True)

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    output = RESULTS_DIR / f"evaluation_{stamp}"
    summary = _summarize(rows)
    ragas = _ragas_scores(rows, evaluator_model, embed_model=indexer.embed_model) if use_ragas and mode == "full" else {"status": "not_requested" if not use_ragas else "requires_full_mode", "scores": None}
    payload = {"run_id": stamp, "created_at": datetime.now(timezone.utc).isoformat(), "mode": mode, "top_k": top_k, "dataset_validation": validation, "summary": summary, "ragas": ragas, "results": rows}
    (output.with_suffix(".json")).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    flat_fields = ["question_id", "query", "expected_sources", "retrieved_contexts", "generated_answer", "id", "question", "expected_answer", "expected_domain", "detected_domain", "domain_routing_available", "expected_source_ids", "retrieved_source_ids", "expected_citations", "generated_citations", "retrieval_latency_ms", "total_latency_ms", "group", "difficulty", "is_answerable", "status", "error", "metrics"]
    with output.with_suffix(".csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=flat_fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: json.dumps(row.get(k), ensure_ascii=False) if isinstance(row.get(k), (list, dict)) else row.get(k) for k in flat_fields})
    report = [
        "# Vietnamese RAG Evaluation Report",
        "",
        f"Run: `{stamp}` | Mode: `{mode}` | Questions: {len(rows)}",
        "",
        "## Dataset validation",
        "",
        f"Records: {validation['record_count']}; issues: {len(validation['issues'])}.",
        "",
        "## Overall custom metrics",
        "",
        "```json",
        json.dumps(summary["overall"], ensure_ascii=False, indent=2),
        "```",
        "",
        "## Paraphrase consistency",
        "",
        "```json",
        json.dumps(summary["consistency"], ensure_ascii=False, indent=2),
        "```",
        "",
        "## RAGAS",
        "",
        "```json",
        json.dumps(ragas, ensure_ascii=False, indent=2),
        "```",
        "",
        "## Failed questions",
        "",
    ]
    failed = [
        r for r in rows
        if r["status"] == "error"
        or (r.get("metrics", {}).get("abstention_correct") is False)
        or (r.get("metrics", {}).get("all_expected_sources_retrieved") is False)
        or (r.get("metrics", {}).get("citation_references_valid") is False)
    ]
    report.extend([f"- **{r['id']}** ({r['group']}): {r.get('error') or 'custom metric failure'}; sources={r['retrieved_source_ids']}; answer={r['generated_answer'][:300]}" for r in failed] or ["No failures under the implemented mechanical checks."])
    (output.with_suffix(".md")).write_text("\n".join(report) + "\n", encoding="utf-8")
    print(f"Results: {output.with_suffix('.json')} | {output.with_suffix('.csv')} | {output.with_suffix('.md')}")
    return output.with_suffix(".json")


def main() -> None:
    import argparse
    parser = argparse.ArgumentParser(description="Evaluate the existing Vietnamese Legal RAG pipeline")
    parser.add_argument("--dataset", type=Path, default=DATASET_PATH)
    parser.add_argument("--id", action="append", dest="ids", help="Question ID to include; repeat to select multiple")
    parser.add_argument("--mode", choices=("full", "retrieval"), default="full", help="full calls the configured LLM; retrieval only measures retrieval")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--ragas", action="store_true", help="Run optional RAGAS metrics when installed")
    parser.add_argument("--evaluator-model", default=LLM_MODEL or "gemini-3.1-flash-lite")
    parser.add_argument("--validate-only", action="store_true")
    args = parser.parse_args()
    if args.validate_only:
        print(json.dumps(validate_dataset(args.dataset), ensure_ascii=False, indent=2))
        return
    if args.top_k < 1 or args.top_k > 100:
        parser.error("--top-k must be between 1 and 100")
    run_evaluation(args.dataset, set(args.ids) if args.ids else None, args.mode, args.top_k, args.ragas, args.evaluator_model)


if __name__ == "__main__":
    main()

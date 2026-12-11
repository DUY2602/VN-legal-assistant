"""Evaluate hybrid retrieval against a frozen, answer-keyed VBPL question set.

When the SQL RPC is not yet installed, this runs a local shadow implementation
against eligible rows fetched from Supabase. The shadow uses the current weighted
RRF combination (85% vector rank / 15% keyword rank); its lexical term score is
an approximation of PostgreSQL simple-config ts_rank_cd.
"""
from __future__ import annotations

import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from dotenv import load_dotenv
from supabase import create_client

ROOT = Path(__file__).resolve().parents[1]
GOLD = ROOT / "data/evaluation/vbpl_hybrid_search_gold.json"
REPORT = ROOT / "reports/vbpl_hybrid_search_eval.md"
JSON_REPORT = ROOT / "reports/vbpl_hybrid_search_eval.json"
MODEL_DEFAULT = ROOT.parent / "VN-legal-models/BAAI-bge-m3"
PAGE = 400
DIM = 1024
VECTOR_WEIGHT = 0.85
KEYWORD_WEIGHT = 0.15
RRF_K = 60

sys.path.insert(0, str(ROOT / "scripts"))
from embed_official_vbpl_chunks import encode, get_model, parse_vector  # noqa: E402


def get_client():
    load_dotenv(ROOT / ".env")
    from os import environ
    if not environ.get("SUPABASE_URL") or not environ.get("SUPABASE_SERVICE_ROLE_KEY"):
        raise RuntimeError("Supabase service-role connection is not configured")
    return create_client(environ["SUPABASE_URL"], environ["SUPABASE_SERVICE_ROLE_KEY"])


def fetch_all(client, table: str, columns: str, *, filters: list[tuple[str, str, object]] = ()) -> list[dict]:
    count_query = client.table(table).select("*", count="exact").limit(1)
    for op, field, value in filters:
        count_query = count_query.not_.is_(field, value) if op == "not_is" else getattr(count_query, op)(field, value)
    total = count_query.execute().count or 0
    rows = []
    for start in range(0, total, PAGE):
        query = client.table(table).select(columns)
        for op, field, value in filters:
            query = query.not_.is_(field, value) if op == "not_is" else getattr(query, op)(field, value)
        rows.extend(query.range(start, min(start + PAGE - 1, total - 1)).execute().data or [])
    if len(rows) != total:
        raise RuntimeError(f"{table}: paged fetch returned {len(rows)} of {total}")
    return rows


def fetch_eligible_corpus(client) -> list[dict]:
    versions = fetch_all(
        client, "vbpl_document_versions",
        "version_id,vbpl_id,index_eligible,version_number,crawled_at,created_at",
    )
    latest_by_document = {}
    for version in versions:
        key = (version["version_number"], version["crawled_at"], version["created_at"])
        current = latest_by_document.get(version["vbpl_id"])
        if current is None or key > current[0]:
            latest_by_document[version["vbpl_id"]] = (key, version)
    allowed = {
        version["version_id"]
        for _, version in latest_by_document.values()
        if version["index_eligible"] is True
    }
    if len(allowed) != 211 or len(latest_by_document) < len(allowed):
        raise RuntimeError(f"expected 211 eligible latest versions; got {len(allowed)}")
    docs = fetch_all(
        client, "vbpl_documents",
        "vbpl_id,so_ky_hieu,title,domain,domain_label,tinh_trang_hieu_luc,scope_status",
        filters=[("eq", "scope_status", "in_scope")],
    )
    doc_by_id = {r["vbpl_id"]: r for r in docs}
    chunks = fetch_all(
        client, "vbpl_document_chunks",
        "chunk_id,vbpl_id,version_id,chunk_index,heading_path,article_number,clause_number,content,source_document_url,embedding",
        filters=[("not_is", "embedding", "null")],
    )
    records = []
    for row in chunks:
        doc = doc_by_id.get(row["vbpl_id"])
        if row["version_id"] not in allowed or not doc or doc["scope_status"] != "in_scope":
            continue
        vector = parse_vector(row["embedding"])
        records.append({**row, **doc, "vector": vector})
    if len(records) != 10118:
        raise RuntimeError(f"expected 10,118 eligible embedded chunks; got {len(records)}")
    return records


def terms(value: str) -> list[str]:
    return re.findall(r"[^\W_]+", value.casefold(), flags=re.UNICODE)


def lexical_score(question: str, record: dict) -> float:
    query_terms = terms(question)
    corpus = terms(" ".join((record["content"], record.get("title") or "", record.get("so_ky_hieu") or "")))
    counts = Counter(corpus)
    matched = [term for term in query_terms if counts.get(term, 0)]
    if not matched:
        return 0.0
    coverage = len(set(matched)) / max(len(set(query_terms)), 1)
    frequency = sum(math.log1p(counts[t]) for t in set(matched))
    return coverage * frequency


def is_gold_hit(expected: dict, row: dict) -> bool:
    if row["vbpl_id"] != expected["expected_vbpl_id"]:
        return False
    if expected.get("expected_article_number") and row.get("article_number") != expected["expected_article_number"]:
        return False
    if expected.get("expected_clause_number") and row.get("clause_number") != expected["expected_clause_number"]:
        return False
    marker = expected.get("expected_heading_contains")
    if marker and marker.casefold() not in json.dumps(row.get("heading_path") or [], ensure_ascii=False).casefold():
        return False
    return True


def local_shadow_search(model, records: list[dict], matrix: np.ndarray, norms: np.ndarray, question: str, top_k: int = 5) -> list[dict]:
    query_vector = encode(model, [question])[0]
    semantic = matrix @ query_vector / np.maximum(norms * np.linalg.norm(query_vector), 1e-12)
    semantic_order = np.argsort(-semantic)
    semantic_ranks = np.empty(len(records), dtype=np.int32)
    semantic_ranks[semantic_order] = np.arange(1, len(records) + 1)

    keyword = np.asarray([lexical_score(question, row) for row in records], dtype=np.float32)
    positive = np.flatnonzero(keyword > 0)
    keyword_ranks = np.full(len(records), len(records) + 1, dtype=np.int32)
    if len(positive):
        keyword_order = positive[np.lexsort((-
            semantic[positive], -keyword[positive]
        ))]
        keyword_ranks[keyword_order] = np.arange(1, len(keyword_order) + 1)
    combined = VECTOR_WEIGHT / (RRF_K + semantic_ranks)
    has_keyword = keyword > 0
    combined[has_keyword] += KEYWORD_WEIGHT / (RRF_K + keyword_ranks[has_keyword])
    order = np.argsort(-combined)[:top_k]
    output = []
    for i in order:
        row = records[int(i)]
        output.append({
            "vbpl_id": row["vbpl_id"], "so_ky_hieu": row["so_ky_hieu"],
            "title": row["title"], "domain": row["domain"],
            "domain_label": row["domain_label"],
            "tinh_trang_hieu_luc": row["tinh_trang_hieu_luc"],
            "heading_path": row["heading_path"],
            "article_number": row["article_number"], "clause_number": row["clause_number"],
            "source_document_url": row["source_document_url"],
            "semantic_rank": int(semantic_ranks[i]),
            "keyword_rank": int(keyword_ranks[i]) if has_keyword[i] else None,
            "combined_score": float(combined[i]),
            "content": row["content"],
        })
    return output


def reason_for_miss(expected: dict, top: list[dict], all_records: list[dict], question: str) -> str:
    expected_rows = [r for r in all_records if is_gold_hit(expected, r)]
    if not expected_rows:
        return "Gold key không khớp hàng nào trong corpus hiện đủ điều kiện."
    top_passages = "; ".join(
        f"{r['vbpl_id']} Điều {r.get('article_number') or '—'} khoản {r.get('clause_number') or '—'}"
        for r in top
    )
    if any(r["vbpl_id"] == expected["expected_vbpl_id"] for r in top):
        return f"Gold văn bản có trong top 5 nhưng điều khoản gold không vào top 5; các đoạn xếp trước/đi kèm: {top_passages}."
    q_terms = set(terms(question))
    candidate = expected_rows[0]
    text_terms = set(terms(candidate["content"] + " " + candidate.get("title", "")))
    overlap = len(q_terms & text_terms)
    return f"Không lọt top 5; đoạn xếp đầu: {top_passages}; gold có {overlap}/{len(q_terms)} từ truy vấn trùng chính tả trong nội dung."


def main() -> None:
    client = get_client()
    records = fetch_eligible_corpus(client)
    questions = json.loads(GOLD.read_text(encoding="utf-8"))
    model = get_model(ROOT.parent / "VN-legal-models/BAAI-bge-m3")
    matrix = np.vstack([row["vector"] for row in records])
    norms = np.linalg.norm(matrix, axis=1)
    cases = []
    for case in questions:
        hits = local_shadow_search(model, records, matrix, norms, case["question"], 5)
        rank = next((i + 1 for i, hit in enumerate(hits) if is_gold_hit(case, hit)), None)
        cases.append({
            **case, "hit_at_5": rank is not None, "rank": rank, "hits": hits,
            "miss_reason": None if rank else reason_for_miss(case, hits, records, case["question"]),
        })
    summary = {
        "method": "local shadow RRF: 0.85/(60+semantic_rank) + 0.15/(60+keyword_rank); keyword score approximates PostgreSQL simple-config ts_rank_cd",
        "eligible_versions": 211,
        "eligible_chunks": len(records),
        "questions": len(cases),
        "hit_at_5": sum(c["hit_at_5"] for c in cases),
        "hit_at_5_rate": sum(c["hit_at_5"] for c in cases) / len(cases),
        "rpc_installed": False,
        "cases": [
            {
                **{key: value for key, value in case.items() if key not in {"hits"}},
                "top_results": [
                    {
                        "vbpl_id": hit["vbpl_id"],
                        "article_number": hit["article_number"],
                        "clause_number": hit["clause_number"],
                        "heading_path": hit["heading_path"],
                        "source_document_url": hit["source_document_url"],
                    }
                    for hit in case["hits"]
                ],
            }
            for case in cases
        ],
    }
    JSON_REPORT.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lines = [
        "# VBPL hybrid-search gold-set evaluation",
        "",
        "- Shadow evaluation reads only the latest version per document, and only if it has `index_eligible=true`; corpus checked: 211 versions / 10,118 chunks.",
        "- Hybrid score: weighted reciprocal-rank fusion, 85% semantic rank + 15% keyword rank, RRF constant 60. SQL keyword ranking is PostgreSQL `ts_rank_cd` with `simple` text configuration; it is not BM25 or the original keyword ranking algorithm.",
        "- This run evaluates a local shadow implementation because `search_vbpl_chunks` is not yet installed in Supabase. Its token-overlap keyword rank approximates, but does not exactly reproduce, PostgreSQL `ts_rank_cd`.",
        f"- Hit@5: {summary['hit_at_5']}/{summary['questions']} ({summary['hit_at_5_rate']:.1%}).",
        "",
        "## Gold queries",
        "",
        "| ID | Gold key | Rank | Result |",
        "|---|---|---:|---|",
    ]
    for c in cases:
        key = c["expected_vbpl_id"]
        if c.get("expected_article_number"):
            key += f" Điều {c['expected_article_number']}"
        if c.get("expected_clause_number"):
            key += f" khoản {c['expected_clause_number']}"
        if c.get("expected_heading_contains"):
            key += f" {c['expected_heading_contains']}"
        lines.append(f"| {c['id']} | {key} | {c['rank'] or '—'} | {'đạt' if c['hit_at_5'] else 'trượt'} |")
    misses = [c for c in cases if not c["hit_at_5"]]
    lines.extend(["", "## Câu trượt", ""])
    if misses:
        lines.extend(["| ID | Câu hỏi | Gold | Lý do |", "|---|---|---|---|"])
        for c in misses:
            lines.append(f"| {c['id']} | {c['question']} | {c['expected_vbpl_id']} | {c['miss_reason']} |")
    else:
        lines.append("Không có câu trượt trên bộ gold này.")
    lines.extend([
        "",
        "## Giới hạn triển khai",
        "",
        "Migration `database/08_vbpl_hybrid_search.sql` và client RPC đã được chuẩn bị. Máy hiện chỉ có Supabase URL + service-role key; không có quyền thực thi DDL, DB password, Management API token, hoặc RPC SQL executor. Vì vậy migration chưa được áp dụng và hit@5 trên đây là shadow test, chưa phải đo RPC đang chạy trong Supabase.",
    ])
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "cases"}, ensure_ascii=False))


if __name__ == "__main__":
    main()

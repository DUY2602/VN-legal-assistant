"""Shared deep module for retrieval, exact (doc_code, article) lookup, reranking, and abstention gate.

Used by both live SlackBot (`src/bot/slack_bot.py`) and offline evaluation (`scripts/eval_grayzone_gate_v2.py`)
so live and eval always execute the exact same code path with injectable adapters.
"""
from __future__ import annotations

import re
from typing import Any, Callable, Optional

from src.database.policy_search import classify_query_route
from src.database.query_helpers import (
    extract_doc_article_pairs,
    merge_exact_chunks,
    translate_en_to_vi_local,
)
from src.database.vbpl_abstention import assess_hybrid_evidence, is_english_query

_ART_RE = re.compile(r"\b(?:điều|dieu|article)\s+(\d+[a-z]?)\b", re.I)
_COMPARE_RE = re.compile(
    r"\b(so sánh|so sanh|đối chiếu|doi chieu|khác nhau|khac nhau|compare|difference|versus|vs\.?)\b",
    re.I,
)


def is_single_article_fastpath(
    question: str,
    pairs: Optional[list[tuple[str, str]]] = None,
) -> bool:
    """Only use the 1-article verbatim fast-path for a single non-comparison (doc, article) query."""
    q = str(question or "")
    doc_pairs = extract_doc_article_pairs(q) if pairs is None else pairs
    if len(doc_pairs) >= 2 or _COMPARE_RE.search(q):
        return False
    return bool(_ART_RE.search(q))


def is_multi_pair_or_compare(
    question: str,
    pairs: Optional[list[tuple[str, str]]] = None,
) -> bool:
    q = str(question or "")
    doc_pairs = extract_doc_article_pairs(q) if pairs is None else pairs
    return len(doc_pairs) >= 2 or bool(_COMPARE_RE.search(q))


def build_pair_prioritized_pack(
    pack: list[dict[str, Any]],
    pairs: list[tuple[str, str]],
    limit: int = 5,
) -> list[dict[str, Any]]:
    """Keep at least one matching chunk for every requested (so_ky_hieu, article_number) pair first."""
    if not pairs:
        return pack[:limit]
    target_limit = max(limit, len(pairs))
    out: list[dict[str, Any]] = []
    seen: set[str] = set()

    def _row_key(row: dict[str, Any]) -> str:
        cid = str(row.get("chunk_id") or "")
        return (
            cid
            if cid
            else f"{row.get('vbpl_id')}|{row.get('so_ky_hieu')}|{row.get('article_number')}|{row.get('clause_number') or ''}"
        )

    for doc_code, art_num in pairs:
        dc = doc_code.lower()
        an = str(art_num).lower()
        for row in pack:
            r_doc = str(row.get("so_ky_hieu") or "").lower()
            r_art = str(row.get("article_number") or "").lower()
            if dc in r_doc and r_art == an:
                k = _row_key(row)
                if k not in seen:
                    seen.add(k)
                    out.append(row)
                    break

    for row in pack:
        if len(out) >= target_limit:
            break
        k = _row_key(row)
        if k not in seen:
            seen.add(k)
            out.append(row)
    return out[:target_limit]


def run_evidence_pipeline(
    query: str,
    *,
    rpc_search_fn: Callable[[str], list[dict[str, Any]]],
    rerank_fn: Callable[[list[dict[str, Any]], str], list[dict[str, Any]]],
    exact_fetch_fn: Optional[Callable[[list[tuple[str, str]]], list[dict[str, Any]]]] = None,
    policy_search_fn: Optional[Callable[[str], list[dict[str, Any]]]] = None,
    translate_fn: Optional[Callable[[str], tuple[str, bool]]] = None,
    gate_fn: Optional[Callable[..., dict[str, Any]]] = None,
    corpus_as_of: str = "2026-12-13",
    top_pack_limit: int = 5,
    enable_translation: bool = True,
) -> dict[str, Any]:
    """Execute the unified retrieval, optional internal-policy merge, rerank & evidence gate pipeline."""
    q_orig = str(query or "").strip()
    q_search = q_orig
    was_translated = False
    if enable_translation and is_english_query(q_orig):
        tr = translate_fn or translate_en_to_vi_local
        q_search, was_translated = tr(q_orig)

    query_route = classify_query_route(q_search)
    pairs = extract_doc_article_pairs(q_search)
    exact_rows = exact_fetch_fn(pairs) if (pairs and exact_fetch_fn is not None) else []
    policy_rows: list[dict[str, Any]] = []
    if policy_search_fn is not None and query_route in ("internal_policy", "hybrid"):
        policy_rows = policy_search_fn(q_search) or []
    base_rows = [] if (query_route == "internal_policy" and policy_rows) else (rpc_search_fn(q_search) or [])
    merged = merge_exact_chunks(base_rows, exact_rows + policy_rows)

    ranked = rerank_fn(merged, q_search) if merged else []
    for r in ranked:
        if "rerank_score" not in r:
            r["rerank_score"] = None

    gate = gate_fn or assess_hybrid_evidence
    decision = gate(q_search, ranked, corpus_as_of=corpus_as_of)

    multi_or_cmp = is_multi_pair_or_compare(q_search, pairs)
    single_fast = is_single_article_fastpath(q_search, pairs)
    ev_limit = max(top_pack_limit, len(pairs)) if multi_or_cmp else top_pack_limit
    top_pack = (
        build_pair_prioritized_pack(ranked, pairs, limit=ev_limit)
        if (multi_or_cmp and pairs)
        else ranked[:ev_limit]
    )

    return {
        "query_original": q_orig,
        "query_search": q_search,
        "query_route": query_route,
        "was_translated": was_translated,
        "pairs": pairs,
        "exact_count": len(exact_rows),
        "merged_count": len(merged),
        "is_multi_pair_or_compare": multi_or_cmp,
        "is_single_article_fastpath": single_fast,
        "ranked": ranked,
        "top_pack": top_pack,
        "gate_decision": decision,
    }

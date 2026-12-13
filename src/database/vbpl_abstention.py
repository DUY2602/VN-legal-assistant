"""Conservative evidence gate for VBPL hybrid retrieval results.

This gate checks scope, explicit source identity, citation readiness, and a
small lexical evidence floor. It does not treat retrieval scores as legal
confidence or replace legal review.
"""
from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime
from typing import Any, Sequence

MIN_ANCHOR_COVERAGE = 0.40
MIN_INDEPENDENT_PROVISIONS = 1
_STOPWORDS = set("""theo van vbpl so dieu khoan quy dinh tai nao duoc nhung gi khi muon can doc doi chieu hoi ve luat nghi dinh thong tu bo cua va cho trong voi tren den cac mot vao nhu co de biet ca tra cuu xem neu thi la viec phai hoac truong hop moi hoat dong""".split())
_FOREIGN_SCOPE = re.compile(r"\b(dmca|hoa ky|united states|u s law|luat my)\b", re.I)
_VBPL_ID = re.compile(r"\bvbpl\s+(?:id|so)\s+([0-9a-f-]{4,})\b", re.I)
_SOURCE_REF = re.compile(
    r"\bvbpl\s+(?:id|so)\s+([0-9a-f-]{4,})\b|\b(\d{1,4}/\d{4}/[a-zđ0-9-]+)\b", re.I
)
_ARTICLE = re.compile(r"\bdieu\s+([0-9]+[a-zđ]?)\b", re.I)
_FUTURE_YEAR = re.compile(r"\b(?:năm\s+)?(20\d{2})\b", re.I)


def _fold(value: str) -> str:
    value = unicodedata.normalize("NFD", value.casefold())
    value = "".join(ch for ch in value if unicodedata.category(ch) != "Mn")
    return value.replace("đ", "d")


def _tokens(value: str) -> set[str]:
    return {
        token for token in re.findall(r"[a-z0-9]{2,}", _fold(value))
        if token not in _STOPWORDS and len(token) > 2
    }


def _source_identity(row: dict[str, Any]) -> str:
    return _fold(" ".join(str(row.get(k) or "") for k in ("vbpl_id", "so_ky_hieu")))


def _citation_ready(row: dict[str, Any]) -> bool:
    return bool(
        row.get("vbpl_id")
        and row.get("article_number")
        and row.get("source_document_url")
        and row.get("content")
    )


def _universal_claim_unsupported(question: str, rows: Sequence[dict[str, Any]]) -> bool:
    """Require direct textual anchors for an asserted universal legal claim."""
    q = _fold(question)
    match = re.search(r"khang dinh\s+moi\s+(.+?)\s+deu\s+(.+?)(?:\s+(?:o dieu nao|tai dieu nao)|\?|$)", q, re.I)
    if not match:
        return False
    subject, predicate = match.group(1), match.group(2)
    subject_terms = _tokens(subject)
    predicate_terms = _tokens(predicate)
    if not subject_terms or not predicate_terms:
        return True
    for row in rows:
        evidence = _tokens(" ".join(str(row.get(k) or "") for k in ("content", "title")))
        if subject_terms <= evidence and predicate_terms <= evidence:
            return False
    return True


def assess_hybrid_evidence(
    question: str,
    rows: Sequence[dict[str, Any]],
    *,
    corpus_as_of: date | str,
    known_document_ids: set[str] | None = None,
) -> dict[str, Any]:
    """Return an answer/abstention decision and concise, auditable signals.

    A source-specific query is only allowed through when its primary (first
    named) ID or document symbol is present in retrieved evidence. This lets
    an amending instrument cite the amendment provision that names the older
    instrument without requiring a second retrieved chunk. When a frozen list
    of official IDs is supplied, absence from that list is definitive.
    """
    if isinstance(corpus_as_of, str):
        as_of = date.fromisoformat(corpus_as_of[:10])
    elif isinstance(corpus_as_of, datetime):
        as_of = corpus_as_of.date()
    else:
        as_of = corpus_as_of

    reasons: list[str] = []
    q_fold = _fold(question)
    source_rows = list(rows)
    usable = [row for row in source_rows if _citation_ready(row)]
    provisions = {
        (str(row.get("vbpl_id")), str(row.get("article_number")), str(row.get("clause_number") or ""))
        for row in usable
    }
    q_terms = _tokens(question)
    coverage = max(
        (len(q_terms & _tokens(" ".join(str(row.get(k) or "") for k in ("content", "title", "so_ky_hieu")))) / len(q_terms)
         for row in usable),
        default=0.0,
    )

    if _FOREIGN_SCOPE.search(q_fold):
        reasons.append("foreign_jurisdiction_outside_corpus")

    years = [int(year) for year in _FUTURE_YEAR.findall(q_fold)]
    if any(year > as_of.year for year in years):
        reasons.append("requested_year_after_corpus_snapshot")

    source_matches = list(_SOURCE_REF.finditer(q_fold))
    requested_sources = [next(group for group in match.groups() if group) for match in source_matches]
    primary_source = requested_sources[0] if requested_sources else None
    exact_rows: list[dict[str, Any]] = []
    if primary_source:
        exact_rows = [row for row in source_rows if primary_source in _source_identity(row)]
        is_primary_id = bool(_VBPL_ID.search(q_fold) and _VBPL_ID.search(q_fold).group(1) == primary_source)
        if not exact_rows and known_document_ids is not None and is_primary_id:
            if primary_source not in {_fold(x) for x in known_document_ids}:
                reasons.append("explicit_source_not_in_official_corpus")
        if not exact_rows and not reasons:
            reasons.append("primary_explicit_source_not_found_in_retrieved_evidence")
        articles = _ARTICLE.findall(q_fold)
        if articles and exact_rows and not any(
            _fold(str(row.get("article_number") or "")) == articles[-1]
            for row in exact_rows
        ):
            reasons.append("explicit_article_not_found_for_requested_source")

    if _universal_claim_unsupported(question, usable):
        reasons.append("universal_claim_lacks_direct_textual_support")

    if len(provisions) < MIN_INDEPENDENT_PROVISIONS:
        reasons.append("no_citation_ready_independent_provision")
    if usable and coverage < MIN_ANCHOR_COVERAGE:
        reasons.append("retrieved_evidence_below_anchor_coverage_floor")

    reasons = list(dict.fromkeys(reasons))
    abstained = bool(reasons)
    return {
        "status": "insufficient_basis" if abstained else "supported_candidates",
        "abstained": abstained,
        "message": (
            "Chưa đủ căn cứ trong kho tri thức hiện tại để trả lời câu hỏi này. "
            "Hãy thu hẹp câu hỏi hoặc bổ sung văn bản cần tra cứu."
            if abstained else None
        ),
        "reason_codes": reasons,
        "signals": {
            "usable_citations": len(usable),
            "independent_provisions": len(provisions),
            "best_anchor_coverage": round(coverage, 4),
            "anchor_coverage_floor": MIN_ANCHOR_COVERAGE,
            "corpus_as_of": as_of.isoformat(),
        },
        # An abstention intentionally carries no matches/citations.
        "results": [] if abstained else list(exact_rows or source_rows),
    }

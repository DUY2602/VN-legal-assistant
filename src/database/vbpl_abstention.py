"""Conservative evidence gate for VBPL hybrid retrieval results.

This gate checks scope, explicit source identity, citation readiness, and a
small lexical evidence floor. It does not treat retrieval scores as legal
confidence or replace legal review.
"""
from __future__ import annotations

import json
import re
import unicodedata
from datetime import date, datetime
from pathlib import Path
from typing import Any, Sequence

GATE_VERSION = "v10-pair-check"
MIN_ANCHOR_COVERAGE = 0.40
MIN_RERANK_SCORE = -3.0
MIN_INDEPENDENT_PROVISIONS = 1
_GENERIC_ADMIN_WORDS = {
    "doanh", "nghiep", "cong", "nhan", "vien", "nguoi", "dung",
    "luu", "tru", "bao", "lau", "thoi", "han", "gian", "ngay",
    "thang", "nam", "lam", "xem", "xin", "hoi", "muc", "quy",
    "dinh", "truong", "hop", "theo", "phap", "luat", "viec",
    "thuc", "hien", "duoc", "phai", "can", "nhu", "nao", "khi",
}
_STOPWORDS = set("""theo van vbpl so dieu khoan quy dinh tai nao duoc nhung gi khi muon can doc doi chieu hoi ve luat nghi dinh thong tu bo cua va cho trong voi tren den cac mot vao nhu co de biet ca tra cuu xem neu thi la viec phai hoac truong hop moi hoat dong""".split())
_FOREIGN_SCOPE = re.compile(
    r"\b(dmca|gdpr|ccpa|cpra|hipaa|pipeda|eu|european union|lien minh chau au|chau au|"
    r"hoa ky|united states|u s law|us law|luat my|uk law|luat anh|luat nhat|luat trung quoc)\b",
    re.I,
)


def is_english_query(text: str) -> bool:
    """Return True if a query is predominantly English (no Vietnamese diacritics + English function words)."""
    s = str(text or "").strip()
    if not s:
        return False
    has_vi_diacritic = bool(re.search(r"[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]", s, re.I))
    if has_vi_diacritic:
        return False
    en_markers = re.findall(r"\b(what|when|where|which|who|how|under|are|the|for|with|from|does|must|can|about|article|section|law|rights|requirements)\b", s, re.I)
    return len(en_markers) >= 2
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


_STANDARD_LEGAL_CODES = {
    "nd-cp", "tt-btc", "tt-btttt", "tt-bkhcn", "tt-bvhttdl",
    "nq-hdtp", "qd-ttg", "vbhn-vpqh", "ttlt-tandtc", "vksndtc-bvhtt-bkh-btp",
}
_GENERIC_ENTITY_EXCLUSIONS = {
    "viet", "viet nam", "chinh phu", "quoc hoi", "nha nuoc", "bo", "uy ban",
    "toa an", "vien kiem sat", "luat", "nghi dinh", "thong tu", "phap lenh",
    "quyet dinh", "dieu", "khoan", "chuong", "phu luc", "cuc", "so", "ban",
    "hoi dong", "ngan hang", "tong cuc", "ubnd", "tand", "vksnd", "cp", "qh",
    "vn", "civil", "code", "article", "law", "decree", "circular", "vietnam",
    "eu", "gdpr", "dmca", "usa", "wto", "wipo", "asean",
}


def _load_legal_abbreviations() -> set[str]:
    """Load folded standard legal abbreviations from project metadata."""
    path = Path(__file__).resolve().parents[2] / "data" / "metadata" / "legal_abbreviation_map.json"
    if not path.exists():
        return set()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return set()
    entries = data.get("entries", []) if isinstance(data, dict) else []
    if not isinstance(entries, list):
        return set()
    out: set[str] = set()
    for entry in entries:
        if not isinstance(entry, dict) or not entry.get("short"):
            continue
        folded = _fold(str(entry["short"])).strip()
        if folded:
            out.add(folded)
            for tok in re.findall(r"[a-z0-9-]+", folded):
                if len(tok) >= 2:
                    out.add(tok)
    return out


_LEGAL_ABBR_EXCLUSIONS: set[str] | None = None
_PRIVATE_CONTEXT_RE = re.compile(
    r"(?:dự án|du an|project|công ty|cong ty|doanh nghiệp|doanh nghiep|"
    r"khách hàng|khach hang|vụ án|vu an|vụ việc|vu viec|vụ|vu|"
    r"hệ thống|he thong|máy chủ|may chu|phần mềm nội bộ|phan mem noi bo|"
    r"nội bộ|noi bo|hợp đồng|hop dong|phụ lục|phu luc)"
    r"\s+(?:của\s+|cua\s+|riêng\s+của\s+|rieng\s+cua\s+)?"
    r"([A-Z][A-Za-z0-9_-]{2,}(?:\s+[A-Z][A-Za-z0-9_-]{1,})?)"
)
_OF_ENTITY_RE = re.compile(r"\b(?:của|cua)\s+([A-Z][A-Za-z0-9_-]{2,})\b")
_RECORD_CODE_RE = re.compile(r"\b([A-Z]{2,}(?:-[A-Z0-9]{2,})+)\b")


def _extract_named_private_entities(question: str) -> set[str]:
    """Extract named private entities, internal systems, or case/project codes."""
    global _LEGAL_ABBR_EXCLUSIONS
    if _LEGAL_ABBR_EXCLUSIONS is None:
        _LEGAL_ABBR_EXCLUSIONS = _GENERIC_ENTITY_EXCLUSIONS | _load_legal_abbreviations()

    cleaned = _SOURCE_REF.sub(" ", question or "")
    cleaned = _VBPL_ID.sub(" ", cleaned)
    entities: set[str] = set()

    for code in _RECORD_CODE_RE.findall(cleaned):
        folded = _fold(code)
        if folded not in _STANDARD_LEGAL_CODES and folded not in _LEGAL_ABBR_EXCLUSIONS:
            entities.add(folded)

    for raw in _PRIVATE_CONTEXT_RE.findall(cleaned) + _OF_ENTITY_RE.findall(cleaned):
        folded = _fold(raw).strip()
        if len(folded) < 3 or folded in _LEGAL_ABBR_EXCLUSIONS:
            continue
        if any(folded.startswith(prefix + " ") for prefix in ("luat", "nghi dinh", "thong tu", "bo", "uy ban")):
            continue
        entities.add(folded)

    return entities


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
    has_rerank = any(isinstance(r.get("rerank_score"), (int, float)) for r in source_rows)
    if has_rerank:
        sem_rows = [
            r for r in source_rows
            if isinstance(r.get("rerank_score"), (int, float)) and float(r["rerank_score"]) >= MIN_RERANK_SCORE
        ]
        if not sem_rows:
            reasons.append("retrieved_evidence_below_semantic_rerank_floor")
        source_rows = sem_rows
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
        from src.database.query_helpers import extract_doc_article_pairs
        doc_art_pairs = extract_doc_article_pairs(question)
        if doc_art_pairs:
            missing_pair = any(
                not any(
                    _fold(dc) in _source_identity(row)
                    and _fold(str(row.get("article_number") or "")) == _fold(an)
                    for row in source_rows
                )
                for dc, an in doc_art_pairs
            )
            if missing_pair:
                reasons.append("explicit_article_not_found_for_requested_source")
        else:
            articles = _ARTICLE.findall(q_fold)
            if articles and exact_rows and not any(
                _fold(str(row.get("article_number") or "")) == articles[-1]
                for row in exact_rows
            ):
                reasons.append("explicit_article_not_found_for_requested_source")

    if usable:
        private_entities = _extract_named_private_entities(question)
        if private_entities:
            evidence_text = _fold(
                " ".join(
                    " ".join(str(row.get(k) or "") for k in ("content", "title", "so_ky_hieu"))
                    for row in usable
                )
            )
            if any(entity not in evidence_text for entity in private_entities):
                reasons.append("requested_entity_or_private_record_not_in_evidence")

    if _universal_claim_unsupported(question, usable):
        reasons.append("universal_claim_lacks_direct_textual_support")

    if len(provisions) < MIN_INDEPENDENT_PROVISIONS:
        reasons.append("no_citation_ready_independent_provision")
    if usable and coverage < MIN_ANCHOR_COVERAGE:
        reasons.append("retrieved_evidence_below_anchor_coverage_floor")

    q_topic_all = {
        t for t in re.findall(r"[a-z0-9]{2,}", q_fold)
        if t not in _STOPWORDS and t not in _GENERIC_ADMIN_WORDS
    }
    if usable and len(q_topic_all) >= 2:
        min_topic_hits = max(2, int(len(q_topic_all) * 0.60 + 0.999))
        top3_toks: set[str] = set()
        for row in usable[:3]:
            top3_toks |= {
                t for t in re.findall(r"[a-z0-9]{2,}", _fold(" ".join(str(row.get(k) or "") for k in ("content", "title", "so_ky_hieu"))))
                if t not in _STOPWORDS and t not in _GENERIC_ADMIN_WORDS
            }
        if len(q_topic_all & top3_toks) < min_topic_hits:
            reasons.append("retrieved_evidence_missing_core_topic")

    reasons = list(dict.fromkeys(reasons))
    abstained = bool(reasons)
    candidates = list(exact_rows or source_rows)
    if not abstained and q_terms and candidates:
        row_scores = []
        for row in candidates:
            r_toks = _tokens(" ".join(str(row.get(k) or "") for k in ("content", "title", "so_ky_hieu")))
            r_cov = len(q_terms & r_toks) / len(q_terms) if q_terms else 0.0
            row_scores.append((r_cov, row))
        best_cov = max(s for s, _ in row_scores)
        floor = max(MIN_ANCHOR_COVERAGE * 0.75, best_cov * 0.6)
        filtered = [r for s, r in row_scores if s >= floor]
        kept_results = filtered if filtered else [r for s, r in sorted(row_scores, key=lambda x: -x[0])[:1]]
    else:
        kept_results = []

    print(
        f"[AbstentionGate] ver={GATE_VERSION} best_cov={coverage:.3f} floor={MIN_ANCHOR_COVERAGE} "
        f"has_rerank={has_rerank} abstained={abstained} kept={len(kept_results)}/{len(candidates)} "
        f"reasons={reasons}",
        flush=True,
    )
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
        "results": kept_results,
    }

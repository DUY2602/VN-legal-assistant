"""In-memory cached section search over public.internal_policies (no DDL or extra LLM calls).

Filters to live rows verified in Supabase:
  scope_status = 'in_scope' AND status = 'Approved' AND non-empty content_text.
Fail-safe: any Supabase error returns [] so the legal-law RAG pipeline is never broken.
"""
from __future__ import annotations

import json
import re
import threading
import time
import unicodedata
from pathlib import Path
from typing import Any, Callable, Optional

ROOT = Path(__file__).resolve().parents[2]
CACHE_SIGNAL_PATH = ROOT / "data" / "cache_invalidation.json"
DEFAULT_TTL_SECONDS = 60.0

_POL_CODE_RE = re.compile(r"\b(POL-\d+)\b", re.I)
_VBPL_CODE_RE = re.compile(r"\b\d{1,4}/(?:\d{4}/(?:QH|NĐ-CP|TT-|QĐ-)|VBHN-)", re.I)
_INTERNAL_SCOPE_RE = re.compile(
    r"\b(chính sách nội bộ|chinh sach noi bo|quy định nội bộ|quy dinh noi bo|"
    r"chính sách|chinh sach|quy chế|quy che|"
    r"internal policy|công ty mình|cong ty minh|nội bộ|noi bo)\b",
    re.I,
)
_SECTION_SPLIT_RE = re.compile(r"(?m)^##\s+(.+)$")
_GENERIC_POLICY_STOPWORDS = frozenset({
    "chinh", "sach", "quy", "dinh", "noi", "bo", "cong", "ty", "minh",
    "cua", "la", "bao", "nhieu", "gi", "ve", "cho", "trong", "theo",
    "voi", "va", "hoac", "duoc", "co", "cac", "mot", "nhu", "nao",
    "khong", "hay", "tu", "den", "khi", "thi", "nay", "do", "de",
})

_CACHE_LOCK = threading.Lock()
_CACHE_ROWS: list[dict[str, Any]] = []
_CACHE_TS: float = 0.0
_CACHE_KB_VERSION: Optional[int] = None


def _fold(text: str) -> str:
    s = unicodedata.normalize("NFD", str(text or "").lower())
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    return s.replace("đ", "d")


def _read_kb_version() -> Optional[int]:
    try:
        if CACHE_SIGNAL_PATH.exists():
            data = json.loads(CACHE_SIGNAL_PATH.read_text(encoding="utf-8"))
            return int(data.get("kb_version", 0))
    except Exception:
        return None
    return None


_LEGAL_SCOPE_RE = re.compile(
    r"\b(pháp luật|phap luat|nhà nước|nha nuoc|bộ luật|bo luat|nghị định|nghi dinh|thông tư|thong tu|hiến pháp|hien phap)\b",
    re.I,
)
_EXPLICIT_INTERNAL_RE = re.compile(r"\b(nội bộ|noi bo|internal policy|công ty mình|cong ty minh)\b", re.I)


def classify_query_route(query: str) -> str:
    """Rule-based zero-LLM router: 'internal_policy' | 'legal' | 'hybrid'."""
    q = str(query or "")
    has_pol_code = bool(_POL_CODE_RE.search(q))
    has_explicit_internal = bool(_EXPLICIT_INTERNAL_RE.search(q))
    has_pol = has_pol_code or bool(_INTERNAL_SCOPE_RE.search(q))
    has_vbpl = bool(_VBPL_CODE_RE.search(q))
    has_legal_scope = bool(_LEGAL_SCOPE_RE.search(q))
    if has_pol_code and has_vbpl:
        return "hybrid"
    if has_vbpl and not has_pol_code:
        return "legal"
    if has_legal_scope and not has_pol_code and not has_explicit_internal:
        return "legal"
    if has_pol and not has_vbpl:
        return "internal_policy"
    if has_vbpl:
        return "legal"
    return "hybrid"


def split_policy_sections(row: dict[str, Any]) -> list[dict[str, Any]]:
    """Split a policy's content_text on '##' headings; fall back to full text if no '##'."""
    code = str(row.get("code") or "").strip()
    title = str(row.get("title") or "").strip()
    category = str(row.get("category") or "").strip()
    raw_text = str(row.get("content_text") or "").strip()
    if not raw_text:
        return []

    matches = list(_SECTION_SPLIT_RE.finditer(raw_text))
    sections: list[tuple[str, str]] = []
    if not matches:
        sections.append((title or code, raw_text))
    else:
        for idx, m in enumerate(matches):
            heading = m.group(1).strip()
            start = m.start()
            end = matches[idx + 1].start() if idx + 1 < len(matches) else len(raw_text)
            body = raw_text[start:end].strip()
            if body:
                sections.append((heading, body))

    out: list[dict[str, Any]] = []
    for i, (heading, body) in enumerate(sections, 1):
        out.append({
            "chunk_id": f"pol:{code}:sec{i}",
            "vbpl_id": f"pol:{code}",
            "so_ky_hieu": code,
            "title": title,
            "domain": "internal_policy",
            "domain_label": "Chính sách Nội bộ",
            "category": category,
            "article_number": f"Mục {i}",
            "heading_path": f"{code} > {heading}",
            "content": body,
            "source_document_url": f"internal://{code}",
            "tinh_trang_hieu_luc": str(row.get("status") or "Approved"),
        })
    return out


def clear_policy_cache() -> None:
    global _CACHE_ROWS, _CACHE_TS, _CACHE_KB_VERSION
    with _CACHE_LOCK:
        _CACHE_ROWS = []
        _CACHE_TS = 0.0
        _CACHE_KB_VERSION = None


def load_policy_sections(
    fetch_fn: Optional[Callable[[], list[dict[str, Any]]]] = None,
    *,
    sb: Any = None,
    ttl_seconds: float = DEFAULT_TTL_SECONDS,
    kb_version: Optional[int] = None,
) -> list[dict[str, Any]]:
    """Thread-safe RAM cache of policy sections, refreshed on TTL or kb_version change."""
    global _CACHE_ROWS, _CACHE_TS, _CACHE_KB_VERSION
    cur_kb = kb_version if kb_version is not None else _read_kb_version()
    now = time.monotonic()
    with _CACHE_LOCK:
        if (
            _CACHE_ROWS
            and (now - _CACHE_TS) < ttl_seconds
            and _CACHE_KB_VERSION == cur_kb
        ):
            return list(_CACHE_ROWS)

    try:
        if fetch_fn is not None:
            raw_rows = fetch_fn() or []
        elif sb is not None:
            raw_rows = (
                sb.table("internal_policies")
                .select("id,code,title,category,status,scope_status,content_text")
                .eq("scope_status", "in_scope")
                .eq("status", "Approved")
                .execute()
                .data
                or []
            )
        else:
            return []
    except Exception:
        return []

    sections: list[dict[str, Any]] = []
    for r in raw_rows:
        if str(r.get("scope_status") or "in_scope") != "in_scope":
            continue
        if str(r.get("status") or "") != "Approved":
            continue
        if not (r.get("content_text") or "").strip():
            continue
        sections.extend(split_policy_sections(r))

    with _CACHE_LOCK:
        _CACHE_ROWS = sections
        _CACHE_TS = time.monotonic()
        _CACHE_KB_VERSION = cur_kb
    return list(sections)


def search_policy_sections(
    query: str,
    sections: list[dict[str, Any]],
    *,
    limit: int = 6,
) -> list[dict[str, Any]]:
    """Score policy sections by explicit POL-XX code match and folded token overlap."""
    q = str(query or "").strip()
    if not q or not sections:
        return []
    req_codes = {m.group(1).upper() for m in _POL_CODE_RE.finditer(q)}
    raw_tokens = [t for t in re.findall(r"[a-z0-9]+", _fold(q)) if len(t) >= 2]
    tokens = [t for t in raw_tokens if t not in _GENERIC_POLICY_STOPWORDS] or raw_tokens
    if not tokens and not req_codes:
        return []

    pool = (
        [sec for sec in sections if str(sec.get("so_ky_hieu") or "").upper() in req_codes]
        if req_codes
        else sections
    )
    if req_codes and not pool:
        return []

    scored: list[tuple[float, dict[str, Any]]] = []
    for sec in pool:
        code = str(sec.get("so_ky_hieu") or "").upper()
        title_fold = _fold(f"{sec.get('title') or ''} {sec.get('heading_path') or ''}")
        hay = _fold(f"{code} {sec.get('title') or ''} {sec.get('heading_path') or ''} {sec.get('content') or ''}")
        score = 0.0
        if req_codes and code in req_codes:
            score += 10.0
        hits = sum(1 for tok in tokens if tok in hay)
        title_hits = sum(1 for tok in tokens if tok in title_fold)
        if hits > 0:
            score += (hits / max(len(tokens), 1)) + (0.6 * title_hits / max(len(tokens), 1))
        if score > 0:
            scored.append((score, sec))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [dict(sec) for _sc, sec in scored[:limit]]

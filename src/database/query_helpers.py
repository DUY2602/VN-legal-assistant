"""Generic helpers for exact (doc_code, article) extraction and local EN->VI query translation.

Zero hardcoded question IDs or document numbers.
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.request
from typing import Any, Callable

from src.database.vbpl_abstention import is_english_query

_DOC_CODE_RE = re.compile(r"\b(\d{1,4}/(?:\d{4}/[A-ZĐa-zđ0-9\-]+|VBHN-[A-ZĐa-zđ0-9\-]+))\b")
_ART_GROUP_RE = re.compile(
    r"(?:Điều|Article)\s+(\d+[a-zđ]?(?:\s*,\s*\d+[a-zđ]?)*)",
    re.IGNORECASE,
)


def extract_doc_article_pairs(question: str) -> list[tuple[str, str]]:
    """Extract unique (so_ky_hieu, article_num) pairs from multi-doc / multi-article Vietnamese or English queries."""
    s = str(question or "")
    if not s:
        return []
    docs = list(_DOC_CODE_RE.finditer(s))
    if not docs:
        return []
    pairs: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for m_art in _ART_GROUP_RE.finditer(s):
        art_end = m_art.end()
        # Attach to the nearest doc code appearing after this article group (or nearest before if none after)
        after = [d for d in docs if d.start() >= art_end]
        target_doc = after[0] if after else min(docs, key=lambda d: abs(d.start() - m_art.start()))
        doc_code = target_doc.group(1)
        for num in re.findall(r"\d+[a-zđ]?", m_art.group(1), re.IGNORECASE):
            pair = (doc_code, num)
            if pair not in seen:
                seen.add(pair)
                pairs.append(pair)
    return pairs


def merge_exact_chunks(
    base_rows: list[dict[str, Any]],
    exact_rows: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Merge exact-match chunks into base_rows without duplicates."""
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for row in list(exact_rows) + list(base_rows):
        cid = str(row.get("chunk_id") or "")
        key = cid if cid else f"{row.get('vbpl_id')}|{row.get('article_number')}|{row.get('clause_number') or ''}"
        if key in seen:
            continue
        seen.add(key)
        out.append(row)
    return out


def fetch_exact_doc_article_chunks(
    sb: Any,
    pairs: list[tuple[str, str]],
    *,
    retries: int = 3,
) -> list[dict[str, Any]]:
    """Fetch exact matching chunks from Supabase for (so_ky_hieu, article_number) pairs with 57014 retry."""
    if not pairs or sb is None:
        return []
    doc_codes = list(dict.fromkeys(d for d, _ in pairs))
    doc_map: dict[str, dict[str, Any]] = {}
    for attempt in range(retries):
        try:
            dres = (
                sb.table("vbpl_documents")
                .select("vbpl_id, so_ky_hieu, title, domain, domain_label, source_url")
                .in_("so_ky_hieu", doc_codes)
                .execute()
            )
            for d in (dres.data or []):
                doc_map[str(d.get("so_ky_hieu"))] = d
            break
        except Exception:
            if attempt + 1 >= retries:
                return []
            time.sleep(1.5 * (attempt + 1))

    exact_rows: list[dict[str, Any]] = []
    for doc_code, art_num in pairs:
        doc = doc_map.get(doc_code)
        if not doc or not doc.get("vbpl_id"):
            continue
        vid = str(doc["vbpl_id"])
        for attempt in range(retries):
            try:
                cres = (
                    sb.table("vbpl_document_chunks")
                    .select("chunk_id, vbpl_id, article_number, clause_number, heading_path, content")
                    .eq("vbpl_id", vid)
                    .eq("article_number", art_num)
                    .limit(4)
                    .execute()
                )
                for c in (cres.data or []):
                    exact_rows.append({
                        **c,
                        "so_ky_hieu": doc.get("so_ky_hieu") or doc_code,
                        "title": doc.get("title") or "",
                        "domain": doc.get("domain"),
                        "domain_label": doc.get("domain_label"),
                        "source_document_url": doc.get("source_url") or "",
                    })
                break
            except Exception:
                if attempt + 1 >= retries:
                    break
                time.sleep(1.5 * (attempt + 1))
    return exact_rows


def _default_local_llm(prompt: str, max_tokens: int = 80) -> str:
    url = os.environ.get("LOCAL_LLM_URL", "http://127.0.0.1:18089")
    payload = json.dumps({
        "prompt": prompt,
        "n_predict": max_tokens,
        "temperature": 0.0,
        "stop": ["\n", "<|im_end|>"],
    }).encode("utf-8")
    req = urllib.request.Request(
        f"{url.rstrip('/')}/completion",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return str(data.get("content") or "").strip()


def preserves_codes_and_articles(original: str, translated: str) -> bool:
    """Verify every document code and article number in original appears in translated."""
    for m in _DOC_CODE_RE.finditer(original or ""):
        if m.group(1) not in (translated or ""):
            return False
    orig_arts = set(re.findall(r"(?:Article|Điều)\s+(\d+[a-zđ]?)", original or "", re.IGNORECASE))
    for num in orig_arts:
        if not re.search(rf"\b(?:Điều|Article)\s+{re.escape(num)}\b", translated or "", re.IGNORECASE):
            return False
    return True


def translate_en_to_vi_local(
    question: str,
    llm_fn: Callable[[str], str] | None = None,
) -> tuple[str, bool]:
    """Translate an English legal query to Vietnamese locally using Qwen3-4B; return (query, translated_flag)."""
    q = str(question or "").strip()
    if not is_english_query(q):
        return q, False
    prompt = (
        "/no_think\n"
        "Dịch câu hỏi pháp lý tiếng Anh sau sang tiếng Việt chuẩn xác. "
        "GIỮ NGUYÊN tuyệt đối mọi số hiệu văn bản, năm và số Điều/Khoản/Điểm (Article X -> Điều X). "
        "Chỉ in câu tiếng Việt.\n"
        f"Câu gốc: {q}\n"
        "Bản dịch:"
    )
    caller = llm_fn or _default_local_llm
    try:
        out = caller(prompt).strip().strip('"')
        if out and preserves_codes_and_articles(q, out):
            return out, True
        return q, False
    except Exception:
        return q, False

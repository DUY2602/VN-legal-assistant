"""SlackBot Assistant connected to the shared VBPL live hybrid search + reranker + abstention gate."""
from __future__ import annotations

import os
import re
import subprocess
import sys
import threading
import time
from collections import OrderedDict
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from slack_bolt import App
from slack_bolt.adapter.socket_mode import SocketModeHandler
from supabase import create_client

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.live_search_api import encode_queries_batch, run_live_search  # noqa: E402
from src.bot.interaction_logger import log_interaction  # noqa: E402
from src.database.evidence_pipeline import (  # noqa: E402
    build_pair_prioritized_pack,
    is_single_article_fastpath,
    run_evidence_pipeline,
)
from src.database.policy_search import (  # noqa: E402
    classify_query_route,
    load_policy_sections,
    search_policy_sections,
)
from src.database.query_helpers import (  # noqa: E402
    extract_doc_article_pairs,
    fetch_exact_doc_article_chunks,
    merge_exact_chunks,
    translate_en_to_vi_local,
)
from src.database.vbpl_abstention import assess_hybrid_evidence, is_english_query  # noqa: E402
from src.database.vbpl_hybrid_search import extract_relevant_snippet, rerank_vbpl_rows  # noqa: E402
from src.llm.local_qwen import (  # noqa: E402
    DEFAULT_CONFIG as LLM_DEFAULT_CONFIG,
    LLAMA_SERVER_BIN,
    MODEL_PATH,
    ensure_server_started,
    expand_evidence_tags,
    extract_body_citations,
    synthesize_answer,
)

_MENTION_RE = re.compile(r"<@[A-Z0-9]+>\s*")
_ART_RE = re.compile(r"\b(?:điều|dieu|article)\s+(\d+[a-z]?)\b", re.I)
_COMPARE_RE = re.compile(r"\b(so sánh|so sanh|đối chiếu|doi chieu|khác nhau|khac nhau|compare|difference|versus|vs\.?)\b", re.I)
_SYM_RE = re.compile(r"\b(\d{1,4}/\d{4}/[A-ZĐ0-9-]+)\b", re.I)
_LATEST_RE = re.compile(r"\b(mới nhất|moi nhat|hiện hành|hien hanh|mới ban hành|moi ban hanh)\b", re.I)
_YEAR_RE = re.compile(r"/(\d{4})/")
VIEWER_BASE_URL = os.getenv("VIEWER_BASE_URL", "http://localhost:5174").rstrip("/")
_DOC_META_CACHE: dict[str, dict[str, Any]] | None = None
_LLM_LOCK = threading.Lock()


def _get_doc_meta(vbpl_ids: list[str]) -> dict[str, dict[str, Any]]:
    global _DOC_META_CACHE
    if _DOC_META_CACHE is None:
        sb = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"])
        rows = sb.table("vbpl_documents").select("vbpl_id,so_ky_hieu,title,ngay_ban_hanh,tinh_trang_hieu_luc").execute().data or []
        _DOC_META_CACHE = {str(r["vbpl_id"]): r for r in rows}
    return {vid: _DOC_META_CACHE[vid] for vid in vbpl_ids if vid in _DOC_META_CACHE}


def _split_slack_messages(text: str, max_len: int = 3500) -> list[str]:
    """Split long Slack replies at sentence/newline boundaries without cutting mid-sentence."""
    if len(text) <= max_len:
        return [text]
    parts: list[str] = []
    rest = text
    while len(rest) > max_len:
        sub = rest[:max_len]
        cut = max(sub.rfind("\n\n"), sub.rfind("\n"), sub.rfind(". "), sub.rfind(".; "))
        if cut <= max_len // 3:
            cut = max_len
        else:
            cut += 1
        parts.append(rest[:cut].strip())
        rest = rest[cut:].strip()
    if rest:
        parts.append(rest)
    return parts


def _truncate_sentences(text: str, limit: int) -> str:
    clean = re.sub(r"\s+", " ", str(text or "")).strip()
    if len(clean) <= limit:
        return clean
    sub = clean[:limit]
    last_dot = max(sub.rfind(". "), sub.rfind(".; "))
    if last_dot > limit // 3:
        out = sub[: last_dot + 1].strip()
        return re.sub(r"\s+(?:\d{1,3}\.|[a-zđ]\))$", "", out, flags=re.I).strip()
    return _truncate_words(clean, limit)


_DUP_PAREN_CIT_RE = re.compile(r"(\([^()\n]+\))(?:\s*[,;]\s*|\s+)\1(?=$|[\s.,;:!?])")
_STRAY_LEADING_STAR_RE = re.compile(r"(?m)^([ \t]*(?:\d+[.)][ \t]+)?)\*(?!\*)[ \t]*")
_STRAY_TRAILING_STAR_RE = re.compile(r"(?m)(?<!\*)[ \t]*\*[ \t]*$")
_STRAY_ONLY_STAR_RE = re.compile(r"(?m)^[ \t]*\*+[ \t]*$")
_POLICY_DIEU_MUC_RE = re.compile(r"\bĐiều\s+(Mục\s+\d+)\b")
_META_MISSING_LINE_RE = re.compile(
    r"(?im)^[ \t]*(?:[•\-]\s*)?ngữ cảnh hiện chưa nêu chi tiết về ý còn thiếu[.!…\s]*$"
)


def _polish_answer_body(text: str) -> str:
    """Pure, idempotent cosmetic cleanup for answer body BEFORE the Nguồn: block."""
    out = str(text or "")
    if not out.strip():
        return out

    # 1. Collapse adjacent identical parenthetical citations: (A), (A) -> (A)
    while True:
        new_out = _DUP_PAREN_CIT_RE.sub(r"\1", out)
        if new_out == out:
            break
        out = new_out

    # 2. Drop single stray leading/trailing '*' and standalone '*' lines; keep '**bold**' and '•' bullets intact.
    out = _STRAY_ONLY_STAR_RE.sub("", out)
    out = _STRAY_LEADING_STAR_RE.sub(r"\1", out)
    out = _STRAY_TRAILING_STAR_RE.sub("", out)
    out = _POLICY_DIEU_MUC_RE.sub(r"\1", out)

    # 3. Drop standalone meta line only when substantive answer content remains.
    lines = out.splitlines()
    kept = [ln for ln in lines if not _META_MISSING_LINE_RE.match(ln)]
    if len(kept) < len(lines):
        remaining = "\n".join(ln for ln in kept if ln.strip()).strip()
        if len(remaining) >= 15:
            out = "\n".join(kept)

    # Normalize excess blank lines left behind.
    out = re.sub(r"\n{3,}", "\n\n", out).strip()
    return out


def get_startup_info() -> dict[str, str]:
    """Return non-secret runtime metadata for startup diagnostics."""
    def _git(args: list[str]) -> str:
        try:
            out = subprocess.check_output(["git", *args], cwd=ROOT, text=True, stderr=subprocess.DEVNULL)
            return out.strip()
        except Exception:
            return "unknown"

    return {
        "cwd": str(ROOT),
        "branch": _git(["branch", "--show-current"]),
        "commit": _git(["rev-parse", "--short", "HEAD"]),
        "enable_neo4j_graph": os.getenv("ENABLE_NEO4J_GRAPH", "1"),
        "enable_local_llm": os.getenv("ENABLE_LOCAL_LLM", "0"),
        "model_path": str(MODEL_PATH),
        "model_exists": str(MODEL_PATH.exists()),
        "server_bin": str(LLAMA_SERVER_BIN),
        "server_bin_exists": str(LLAMA_SERVER_BIN.exists()),
        "n_ctx": str(LLM_DEFAULT_CONFIG["n_ctx"]),
        "n_gpu_layers": str(LLM_DEFAULT_CONFIG["n_gpu_layers"]),
        "max_tokens": str(LLM_DEFAULT_CONFIG["max_tokens"]),
    }


def warm_up() -> float:
    """Pre-load ONNX & reranker models with an internal warm-up query."""
    t0 = time.perf_counter()
    run_live_search("quyền tác giả", top_k=5)
    ms = round((time.perf_counter() - t0) * 1000, 1)
    print(f"[SlackBot] Models warmed up and ready in {ms} ms", flush=True)
    return ms


def handle_query(query_text: str, top_k: int = 12) -> dict[str, Any]:
    """Run the shared live search pipeline (Pack-12, reranker, abstention gate)."""
    cleaned = _MENTION_RE.sub("", query_text or "").strip()
    if not cleaned:
        return {
            "query": "",
            "abstained": True,
            "status": "insufficient_basis",
            "reason_codes": ["empty_query"],
            "message": "Vui lòng nhập câu hỏi pháp lý cần tra cứu.",
            "top5": [],
            "pack12": [],
        }
    res = run_live_search(cleaned, top_k=top_k)
    res["query"] = cleaned
    return res


def _resolve_article_label(item: dict[str, Any]) -> str:
    art = str(item.get("article_number") or "").strip()
    sym = str(item.get("so_ky_hieu") or "").strip().upper()
    if item.get("domain") == "internal_policy" or sym.startswith("POL-"):
        hp = str(item.get("heading_path") or "").strip()
        sec_title = re.sub(r"^\s*Điều\s+", "", hp.split(">", 1)[1].strip(), flags=re.I) if ">" in hp else ""
        art_clean = re.sub(r"^\s*Điều\s+", "", art, flags=re.I).strip()
        if sec_title:
            if art_clean and not sec_title.lower().startswith(art_clean.lower()):
                return f"{art_clean} · {sec_title}"
            return sec_title
        return art_clean or "Nội dung chính"
    if art and art.lower() not in ("đầu văn bản", "0", "none"):
        return f"Điều {art}"
    for field in (item.get("heading_path"), item.get("content")):
        m = _ART_RE.search(str(field or ""))
        if m:
            return f"Điều {m.group(1)}"
    return "Đầu văn bản"


def _truncate_words(text: str, limit: int) -> str:
    clean = re.sub(r"\s+", " ", str(text or "")).strip()
    if len(clean) <= limit:
        return clean
    cut = clean[:limit].rsplit(" ", 1)[0] if " " in clean[:limit] else clean[:limit]
    return cut + "..."


def _format_source_line(item: dict[str, Any]) -> str:
    sym = item.get("so_ky_hieu") or ""
    art_label = _resolve_article_label(item)
    vid = item.get("vbpl_id") or ""
    s_ch = item.get("source_start_char")
    e_ch = item.get("source_end_char")
    link = (
        f" (<{VIEWER_BASE_URL}/source.html?id={vid}&start={s_ch}&end={e_ch}|Mở bản lưu>)"
        if vid and s_ch is not None and e_ch is not None
        else ""
    )
    return f"Nguồn: *{sym} · {art_label}*{link}"


def format_slack_reply(res: dict[str, Any], query_text: str | None = None) -> str:
    """Format search result or abstention gate decision cleanly for end users."""
    gate = res.get("gate_decision") if isinstance(res.get("gate_decision"), dict) else res
    if gate.get("abstained"):
        return (
            "Chưa đủ căn cứ trong kho tri thức hiện tại để trả lời câu hỏi này. "
            "Bạn vui lòng thu hẹp phạm vi hoặc bổ sung thêm thông tin, văn bản cần tra cứu."
        )

    q = query_text if query_text is not None else str(res.get("query") or "")
    pack = res.get("pack12") or res.get("top5") or []
    art_m = _ART_RE.search(q)
    sym_m = _SYM_RE.search(q)

    if art_m:
        req_art = art_m.group(1).lower()
        req_sym = sym_m.group(1).lower() if sym_m else None
        matches = [
            it for it in pack
            if _resolve_article_label(it).lower() == f"điều {req_art}"
            and (not req_sym or req_sym in str(it.get("so_ky_hieu") or "").lower())
        ]
        if not matches:
            return (
                f"Chưa tìm thấy đúng *Điều {art_m.group(1)}* trong gói bằng chứng hiện tại. "
                "Bạn vui lòng nêu rõ thêm số hiệu văn bản hoặc kiểm tra lại điều khoản."
            )
        matched = matches[0]
        sym = matched.get("so_ky_hieu") or ""
        body = re.sub(r"\s+", " ", str(matched.get("content") or "")).strip()
        distinct_docs = list(dict.fromkeys(str(m.get("so_ky_hieu") or "") for m in matches if m.get("so_ky_hieu")))
        note = (
            f"\n_Lưu ý: có nhiều văn bản có Điều {art_m.group(1)} ({', '.join(distinct_docs[:3])}); đang hiển thị theo *{sym}*._"
            if (not req_sym and len(distinct_docs) > 1)
            else ""
        )
        return f"Theo *Điều {art_m.group(1)} {sym}*:\n\n{body}\n\n{_format_source_line(matched)}{note}"

    if _LATEST_RE.search(q) and pack:
        vids = [str(it.get("vbpl_id") or "") for it in pack if it.get("vbpl_id")]
        meta_map = _get_doc_meta(vids)
        candidates = []
        for it in pack:
            vid = str(it.get("vbpl_id") or "")
            m = meta_map.get(vid)
            if not m:
                continue
            status = str(m.get("tinh_trang_hieu_luc") or "")
            if "hết hiệu lực" in status.lower() and "một phần" not in status.lower():
                continue
            date_str = str(m.get("ngay_ban_hanh") or "")
            ym = _YEAR_RE.search(str(m.get("so_ky_hieu") or ""))
            year = int(ym.group(1)) if ym else 0
            candidates.append((date_str, year, it, m))
        if not candidates:
            return (
                "Kho hiện tại chưa đủ thông tin ngày ban hành hoặc trạng thái hiệu lực để xác định "
                "văn bản mới nhất cho câu hỏi này."
            )
        candidates.sort(key=lambda x: (x[0], x[1]), reverse=True)
        _, _, best_it, best_m = candidates[0]
        body = _truncate_sentences(best_it.get("content") or "", 650)
        ngay = best_m.get("ngay_ban_hanh") or "chưa rõ ngày"
        tt = best_m.get("tinh_trang_hieu_luc") or "Chưa xác định"
        header = f"Văn bản mới nhất hiện có trong kho liên quan tới câu hỏi là *{best_m.get('title')}* (*{best_m.get('so_ky_hieu')}*, ban hành {ngay}, trạng thái: {tt}):"
        return f"{header}\n\n{body}\n\n{_format_source_line(best_it)}"

    is_eff = any(k in q.lower() for k in ("hiệu lực", "hết hiệu lực", "còn hiệu lực", "thay thế", "bãi bỏ", "chuyển tiếp"))
    max_blocks = 4 if is_eff else 3
    seen: set[tuple[str, str]] = set()
    blocks = []
    old_sym = pack[0].get("so_ky_hieu") if pack else None
    new_sym = None
    for item in pack:
        key = (str(item.get("vbpl_id") or item.get("so_ky_hieu") or ""), _resolve_article_label(item))
        if key in seen:
            continue
        seen.add(key)
        raw_content = item.get("content") or ""
        if item.get("char_start") is not None and item.get("article_number"):
            m_h = re.search(rf"(?:^|\n)\s*Điều\s+{re.escape(str(item['article_number']))}\b", raw_content, re.I)
            if m_h:
                raw_content = raw_content[m_h.start():].lstrip()
            if not new_sym and item.get("so_ky_hieu") and item.get("so_ky_hieu") != old_sym:
                new_sym = item.get("so_ky_hieu")
        body = _truncate_sentences(raw_content, 280)
        blocks.append(f"{len(blocks) + 1}. {body}\n   {_format_source_line(item)}")
        if len(blocks) >= max_blocks:
            break
    if not blocks:
        return "Không tìm thấy căn cứ phù hợp."
    out = "\n\n".join(blocks)
    if is_eff and old_sym and new_sym:
        out = f"Văn bản *{old_sym}* đã hết hiệu lực / được thay thế bởi *{new_sym}*:\n\n{out}"
    return out


def _format_timing_log(
    ack_ms: float,
    search_ms: float,
    fmt_ms: float,
    update_ms: float,
    total_ms: float,
    cache_status: str = "MISS",
) -> str:
    return (
        f"[SlackBot] Timing: cache={cache_status} ack_ms={ack_ms:.1f} search_ms={search_ms:.1f} "
        f"fmt_ms={fmt_ms:.1f} update_ms={update_ms:.1f} total_ms={total_ms:.1f}"
    )


CACHE_TTL_S = float(os.getenv("CACHE_TTL_S", "3600"))
CACHE_MAX_SIZE = 128
CACHE_SIGNAL_PATH = ROOT / "data" / "cache_invalidation.json"
_LAST_KB_VERSION = 0
_REPLY_CACHE: OrderedDict[tuple[str, str, str], tuple[float, list[str]]] = OrderedDict()


def get_kb_version() -> int:
    """Read cross-process kb_version bumped by Admin API (returns 0 if absent/unreadable)."""
    if not CACHE_SIGNAL_PATH.exists():
        return 0
    try:
        import json as _json
        return int(_json.loads(CACHE_SIGNAL_PATH.read_text(encoding="utf-8")).get("kb_version", 0))
    except Exception:
        return 0


def clear_reply_cache() -> None:
    """Clear the short-lived SlackBot reply cache (used in tests or after corpus updates)."""
    _REPLY_CACHE.clear()


def _make_cache_key(text: str, scope: str = "default") -> tuple[str, str, str]:
    cleaned = _MENTION_RE.sub("", text or "")
    norm = re.sub(r"\s+", " ", cleaned.lower()).strip()
    corpus_ver = os.getenv("CORPUS_VERSION", "v1")
    from src.database.vbpl_abstention import GATE_VERSION
    return (norm, scope, f"{corpus_ver}:{GATE_VERSION}")


def _get_cached_parts(key: tuple[str, str, str]) -> list[str] | None:
    global _LAST_KB_VERSION
    cur_ver = get_kb_version()
    if cur_ver != _LAST_KB_VERSION:
        _LAST_KB_VERSION = cur_ver
        _REPLY_CACHE.clear()
        return None
    entry = _REPLY_CACHE.get(key)
    if entry is None:
        return None
    expires_at, parts = entry
    if time.monotonic() >= expires_at:
        _REPLY_CACHE.pop(key, None)
        return None
    _REPLY_CACHE.move_to_end(key)
    return parts


def _set_cached_parts(key: tuple[str, str, str], parts: list[str]) -> None:
    _REPLY_CACHE[key] = (time.monotonic() + CACHE_TTL_S, parts)
    _REPLY_CACHE.move_to_end(key)
    while len(_REPLY_CACHE) > CACHE_MAX_SIZE:
        _REPLY_CACHE.popitem(last=False)


def _format_sources_block(items: list[dict[str, Any]], max_sources: int = 5, answer_text: str | None = None) -> str:
    seen: set[tuple[str, str]] = set()
    selected = items
    if answer_text:
        cited_pairs = {(doc.lower(), art) for doc, art in extract_body_citations(answer_text)}
        ans_low = answer_text.lower()
        used = []
        for it in items:
            sym = str(it.get("so_ky_hieu") or "").strip().lower()
            art_label = _resolve_article_label(it)
            art_num = re.sub(r"^\s*Điều\s+", "", art_label, flags=re.I).strip()
            art_hit = bool(re.search(rf"\b{re.escape(art_label.lower())}\b", ans_low))
            pol_hit = False
            if (it.get("domain") == "internal_policy" or sym.startswith("pol-")) and sym:
                sym_in_ans = bool(re.search(rf"\b{re.escape(sym)}\b", ans_low))
                m_sec = re.match(r"^(mục\s+\d+)", art_label.lower())
                if sym_in_ans:
                    pol_hit = True if (not m_sec or not re.search(r"\bmục\s+\d+\b", ans_low)) else bool(
                        re.search(rf"\b{re.escape(m_sec.group(1))}\b", ans_low)
                    )
            if (sym, art_num) in cited_pairs or art_hit or pol_hit:
                used.append(it)
        if used:
            selected = used
    lines: list[str] = []
    for it in selected:
        key = (str(it.get("vbpl_id") or it.get("so_ky_hieu") or ""), _resolve_article_label(it))
        if key in seen:
            continue
        seen.add(key)
        sym = it.get("so_ky_hieu") or ""
        art_label = _resolve_article_label(it)
        vid = it.get("vbpl_id") or ""
        s_ch = it.get("source_start_char")
        e_ch = it.get("source_end_char")
        link = (
            f" (<{VIEWER_BASE_URL}/source.html?id={vid}&start={s_ch}&end={e_ch}|Mở bản lưu>)"
            if vid and s_ch is not None and e_ch is not None
            else ""
        )
        lines.append(f"{len(lines) + 1}. *{sym} · {art_label}*{link}")
        if len(lines) >= max_sources:
            break
    return "*Nguồn:*\n" + "\n".join(lines) if lines else "*Nguồn:* (không có)"


def _get_free_vram_mb() -> str:
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits"],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
        return out.splitlines()[0].strip()
    except Exception:
        return "unknown"


_ACTION_LIST_RE = re.compile(
    r"(?:yêu cầu|quyền|nghĩa vụ|biện pháp|khi|trong việc)\s+([^?.!]+?\s+(?:hoặc|và|hay)\s+[^?.!]+?)(?:\s+dữ liệu cá nhân|\s+thông tin|\s+của|\?|$)",
    flags=re.I,
)


def split_query_subintents(query: str, max_subintents: int = 3) -> list[str]:
    """Generically split multi-action questions (e.g. 'truy cập, chỉnh sửa hoặc xóa ...') into focused sub-queries."""
    cleaned = _MENTION_RE.sub("", str(query or "")).strip(" \"'“”?.!")
    m = _ACTION_LIST_RE.search(cleaned)
    if not m:
        return []
    raw_list = m.group(1)
    if "," not in raw_list:
        return []
    parts = [p.strip(" ,") for p in re.split(r",|\b(?:hoặc|và|hay)\b", raw_list, flags=re.I) if p.strip(" ,")]
    if len(parts) < 2:
        return []
    suffix = "dữ liệu cá nhân" if "dữ liệu cá nhân" in cleaned.lower() else ""
    out: list[str] = []
    for p in parts[:max_subintents]:
        q_sub = f"{p} {suffix}".strip() if suffix and suffix not in p.lower() else p
        out.append(q_sub)
    return out


def merge_subintent_packs(packs: list[list[dict[str, Any]]], limit: int = 5) -> list[dict[str, Any]]:
    """Round-robin merge multiple sub-intent result packs, deduplicating by (so_ky_hieu, article_label)."""
    seen: set[tuple[str, str]] = set()
    merged: list[dict[str, Any]] = []
    max_len = max((len(p) for p in packs), default=0)
    for idx in range(max_len):
        for p in packs:
            if idx >= len(p):
                continue
            it = p[idx]
            key = (str(it.get("so_ky_hieu") or "").strip(), _resolve_article_label(it))
            if key in seen:
                continue
            seen.add(key)
            merged.append(it)
            if len(merged) >= limit:
                return merged
    return merged


def reply_with_ack(
    client: Any,
    channel: str,
    text: str,
    thread_ts: str | None = None,
    scope: str = "default",
) -> None:
    """Post 'searching & synthesizing...' ack, then send answer-first reply with Nguồn below."""
    from concurrent.futures import ThreadPoolExecutor

    t0 = time.perf_counter()
    ack_ms = 0.0
    llm_ms = 0.0
    key = _make_cache_key(text, scope=scope)
    cached = _get_cached_parts(key)
    llm_enabled = os.getenv("ENABLE_LOCAL_LLM", "0") == "1"

    if cached is not None:
        tu0 = time.perf_counter()
        posted = client.chat_postMessage(channel=channel, thread_ts=thread_ts, text=cached[0])
        reply_thread = thread_ts or (posted.get("ts") if isinstance(posted, dict) else None)
        for extra in cached[1:]:
            client.chat_postMessage(channel=channel, thread_ts=reply_thread, text=extra)
        t4 = time.perf_counter()
        print(
            _format_timing_log(
                ack_ms=0.0,
                search_ms=0.0,
                fmt_ms=0.0,
                update_ms=(t4 - tu0) * 1000,
                total_ms=(t4 - t0) * 1000,
                cache_status="HIT",
            ),
            flush=True,
        )
        log_interaction(
            event_id=f"{channel}:{thread_ts or ''}:{t0:.3f}",
            route="standard",
            question=_MENTION_RE.sub("", text or "").strip(),
            evidence_ids=[],
            abstained=False,
            status="ok",
            timings_ms={"cache_hit": (t4 - tu0) * 1000},
            total_ms=(t4 - t0) * 1000,
        )
        return

    ack_text = (
        "Đang tìm trong kho tri thức và tổng hợp câu trả lời..."
        if llm_enabled
        else "Đang tìm trong kho tri thức..."
    )

    def _send_ack() -> dict[str, Any] | None:
        nonlocal ack_ms
        ta = time.perf_counter()
        try:
            return client.chat_postMessage(channel=channel, thread_ts=thread_ts, text=ack_text)
        except Exception as exc:
            print(f"[SlackBot] Ack failed ({exc}); will post final reply directly", flush=True)
            return None
        finally:
            ack_ms = (time.perf_counter() - ta) * 1000

    q_pre = _MENTION_RE.sub("", text or "").strip()
    q_search = q_pre
    was_translated = False
    if llm_enabled and is_english_query(q_pre):
        with _LLM_LOCK:
            q_search, was_translated = translate_en_to_vi_local(q_pre)
        if was_translated:
            print(f"[SlackBot] translated_en_vi={q_search!r}", flush=True)
    exact_pairs = extract_doc_article_pairs(q_search)
    policy_route = classify_query_route(q_search)
    sub_queries = split_query_subintents(q_search) if (llm_enabled and not _ART_RE.search(q_search)) else []

    def _run_batch_multi_search(main_q: str, subs: list[str]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        """Encode main+sub queries in 1 ONNX batch, call Supabase RPC in parallel, rerank ONCE."""
        t_b0 = time.perf_counter()
        all_qs = [main_q] + subs
        embs = encode_queries_batch(all_qs)
        enc_ms = (time.perf_counter() - t_b0) * 1000
        sb = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"])

        rpc_errors = 0

        failed_jobs: list[tuple[str, list[float], int]] = []

        def _rpc_only(pair: tuple[str, list[float], int], track_timeout: bool = True) -> list[dict[str, Any]]:
            nonlocal rpc_errors
            qt, vec, tk = pair
            tq0 = time.perf_counter()
            try:
                r = sb.rpc(
                    "search_vbpl_chunks",
                    {"query_text": qt, "query_embedding": vec, "match_count": tk},
                ).execute()
                rows = list(r.data or [])
                print(f"[SlackBot] rpc_item k={tk} ms={(time.perf_counter() - tq0) * 1000:.1f} rows={len(rows)} q={qt[:50]}", flush=True)
                return rows
            except Exception as exc:
                rpc_errors += 1
                if track_timeout and "57014" in str(exc):
                    failed_jobs.append(pair)
                print(f"[SlackBot] RPC skipped ms={(time.perf_counter() - tq0) * 1000:.1f} ({qt}): {exc}", flush=True)
                return []

        t_r0 = time.perf_counter()
        rpc_jobs = [(main_q, embs[0], 12)] + [(sq, embs[i + 1], 6) for i, sq in enumerate(subs)]
        with ThreadPoolExecutor(max_workers=2) as rpc_pool:
            rpc_results = list(rpc_pool.map(_rpc_only, rpc_jobs))
        if failed_jobs:
            print(f"[SlackBot] Retrying {len(failed_jobs)} timed-out RPC(s) sequentially", flush=True)
            for idx, job in enumerate(rpc_jobs):
                if job in failed_jobs and not rpc_results[idx]:
                    rpc_results[idx] = _rpc_only(job, track_timeout=False)
        rpc_ms = (time.perf_counter() - t_r0) * 1000

        main_rows = rpc_results[0]
        sub_packs = [rows for rows in rpc_results[1:] if rows]
        merged = merge_subintent_packs(sub_packs + [main_rows], limit=12)

        if rpc_errors > 0 and not merged:
            print("[SlackBot] All RPCs failed/timed out; retrying main query once", flush=True)
            main_rows = _rpc_only((main_q, embs[0], 12))
            merged = merge_subintent_packs([main_rows], limit=12)

        if exact_pairs:
            exact_rows = fetch_exact_doc_article_chunks(sb, exact_pairs)
            if exact_rows:
                merged = merge_exact_chunks(merged, exact_rows)
                print(
                    f"[SlackBot] exact_pair_lookup pairs={exact_pairs} fetched={len(exact_rows)} merged={len(merged)}",
                    flush=True,
                )

        if policy_route in ("internal_policy", "hybrid"):
            pol_secs = load_policy_sections(sb=sb)
            pol_hits = search_policy_sections(main_q, pol_secs, limit=12)
            if pol_hits:
                merged = pol_hits if policy_route == "internal_policy" else merge_exact_chunks(merged, pol_hits)
                print(
                    f"[SlackBot] internal_policy_lookup route={policy_route} hits={[h.get('so_ky_hieu') for h in pol_hits[:3]]}",
                    flush=True,
                )

        t_rk0 = time.perf_counter()
        reranked = rerank_vbpl_rows(merged, main_q) if merged else []
        rerank_ms = (time.perf_counter() - t_rk0) * 1000

        print(
            f"[SlackBot] batch_search enc_ms={enc_ms:.1f} rpc_ms={rpc_ms:.1f} rerank_ms={rerank_ms:.1f} merged={len(merged)}",
            flush=True,
        )
        decision = assess_hybrid_evidence(main_q, reranked, corpus_as_of="2026-12-13")
        # Multi-section policy queries (e.g. two topics across sec2 + sec3) may pass
        # core-topic coverage combined even when no single section has both topics.
        if (
            policy_route == "internal_policy"
            and decision.get("abstained")
            and "retrieved_evidence_missing_core_topic" in (decision.get("reasons") or decision.get("reason_codes") or [])
            and len(reranked) >= 2
        ):
            top3 = reranked[:3]
            combined_row = dict(top3[0])
            combined_row["content"] = "\n".join(str(r.get("content") or "") for r in top3)
            combined_row["heading_path"] = " | ".join(str(r.get("heading_path") or "") for r in top3)
            combo_dec = assess_hybrid_evidence(main_q, [combined_row], corpus_as_of="2026-12-13")
            if not combo_dec.get("abstained"):
                decision = combo_dec
                print(
                    f"[SlackBot] policy_combined_topic_pass top3={[r.get('chunk_id') for r in top3]}",
                    flush=True,
                )
        res_obj: dict[str, Any] = {
            "query": main_q,
            "top5": reranked[:5],
            "pack12": reranked[:12],
            "gate_decision": {
                "abstained": bool(decision.get("abstained")),
                "confidence": decision.get("confidence"),
                "reason": decision.get("reason"),
            },
        }
        return res_obj, reranked[:5]

    with ThreadPoolExecutor(max_workers=1) as pool:
        ack_fut = pool.submit(_send_ack)
        ts0 = time.perf_counter()
        res = None
        pre_top_pack: list[dict[str, Any]] | None = None
        last_err: Exception | None = None
        for attempt in range(2):
            try:
                if sub_queries or exact_pairs or was_translated or policy_route == "internal_policy":
                    res, pre_top_pack = _run_batch_multi_search(q_search, sub_queries)
                else:
                    tq_s0 = time.perf_counter()
                    res = handle_query(text)
                    n_rows = len(res.get("pack12") or res.get("top5") or [])
                    print(
                        f"[SlackBot] rpc_single attempt={attempt + 1} retry={attempt > 0} ms={(time.perf_counter() - tq_s0) * 1000:.1f} rows={n_rows}",
                        flush=True,
                    )
                    res_gate = res.get("gate_decision") if isinstance(res.get("gate_decision"), dict) else res
                    legal_pack = list(res.get("pack12") or res.get("top5") or [])
                    if policy_route == "hybrid" and not exact_pairs:
                        try:
                            pol_sb = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"])
                            pol_secs = load_policy_sections(sb=pol_sb)
                            pol_hits = search_policy_sections(q_search, pol_secs, limit=12)
                        except Exception:
                            pol_hits = []
                        if pol_hits:
                            pol_ranked = rerank_vbpl_rows(pol_hits, q_search)
                            best_pol = float((pol_ranked[0].get("rerank_score") if pol_ranked else None) or -999.0)
                            best_leg = float((legal_pack[0].get("rerank_score") if legal_pack else None) or -999.0)
                            legal_abstained = bool(res_gate.get("abstained")) or n_rows == 0
                            winner = "internal_policy" if (legal_abstained or best_pol > best_leg) else "legal"
                            print(
                                f"[SlackBot] hybrid_compare legal_best={best_leg:.3f} pol_best={best_pol:.3f} winner={winner}",
                                flush=True,
                            )
                            if winner == "internal_policy":
                                pol_dec = assess_hybrid_evidence(q_search, pol_ranked, corpus_as_of="2026-12-13")
                                if not pol_dec.get("abstained"):
                                    res = {
                                        "query": q_search,
                                        "top5": pol_ranked[:5],
                                        "pack12": pol_ranked[:12],
                                        "gate_decision": {
                                            "abstained": False,
                                            "confidence": pol_dec.get("confidence"),
                                            "reason": pol_dec.get("reason"),
                                        },
                                    }
                                    pre_top_pack = pol_ranked[:5]
                                    policy_route = "internal_policy"
                                    print(
                                        f"[SlackBot] hybrid_policy_win hits={[h.get('so_ky_hieu') for h in pol_ranked[:3]]}",
                                        flush=True,
                                    )
                last_err = None
                break
            except Exception as exc:
                last_err = exc
                err_s = str(exc).lower()
                if attempt == 0 and ("57014" in err_s or "statement timeout" in err_s or "timed out" in err_s):
                    print(f"[SlackBot] Search timeout, retrying once: {exc}", flush=True)
                    time.sleep(0.3)
                    continue
                break
        search_ms = (time.perf_counter() - ts0) * 1000
        tf0 = time.perf_counter()
        if last_err is not None or res is None:
            print(f"[SlackBot] Search failed: {last_err}", flush=True)
            parts = ["Kho dữ liệu đang phản hồi chậm hoặc tạm quá tải, bạn vui lòng hỏi lại sau vài giây nhé."]
            log_interaction(
                event_id=f"{channel}:{thread_ts or ''}:{t0:.3f}",
                route="standard",
                question=q_pre,
                evidence_ids=[],
                abstained=False,
                status="error",
                timings_ms={"search": search_ms},
                total_ms=(time.perf_counter() - t0) * 1000,
                kb_version=_get_kb_version() if "_get_kb_version" in globals() else None,
            )
        else:
            gate = res.get("gate_decision") if isinstance(res.get("gate_decision"), dict) else res
            q_clean = str(res.get("query") or text)
            q_pairs = extract_doc_article_pairs(q_clean)
            is_multi_pair_or_cmp = len(q_pairs) >= 2 or bool(_COMPARE_RE.search(q_clean))
            is_specific_art = is_single_article_fastpath(q_clean, q_pairs)
            _d5_route = (
                "internal_policy"
                if policy_route == "internal_policy"
                else ("pair_check" if is_multi_pair_or_cmp else ("fastpath" if is_specific_art else "standard"))
            )
            _d5_abstained = bool(gate.get("abstained"))
            _d5_pack = list(res.get("pack12") or res.get("top5") or [])
            _d5_ev_ids = [str(it.get("chunk_id") or it.get("vbpl_id") or "") for it in _d5_pack[:5]]
            if llm_enabled and not gate.get("abstained") and not is_specific_art:
                pack = list(res.get("pack12") or res.get("top5") or [])
                ev_limit = max(5, len(q_pairs)) if (sub_queries or is_multi_pair_or_cmp) else 3
                if is_multi_pair_or_cmp and q_pairs:
                    top_pack = build_pair_prioritized_pack(pack, q_pairs, limit=ev_limit)
                else:
                    top_pack = (pre_top_pack if pre_top_pack else merge_subintent_packs([pack], limit=ev_limit))[:ev_limit]
                print(
                    f"[SlackBot] sub_queries={sub_queries} top_pack={[(str(it.get('so_ky_hieu') or ''), _resolve_article_label(it)) for it in top_pack]}",
                    flush=True,
                )
                ev_map = {f"E{i}": it for i, it in enumerate(top_pack, 1)}
                evidences = [
                    f"[E{i}] {_resolve_article_label(it)} ({it.get('so_ky_hieu') or ''}): {extract_relevant_snippet(it.get('content') or '', q_clean, max_chars=270)}"
                    for i, it in enumerate(top_pack, 1)
                ]
                tl0 = time.perf_counter()
                with _LLM_LOCK:
                    syn = synthesize_answer(question=q_clean, evidences=evidences, abstained=False)
                llm_ms = (time.perf_counter() - tl0) * 1000
                if not syn.get("used_fallback") and syn.get("text"):
                    expanded_text, used_items = expand_evidence_tags(syn["text"], ev_map)
                    expanded_text = _polish_answer_body(expanded_text)
                    sources_block = _format_sources_block(top_pack, max_sources=5, answer_text=expanded_text)
                    if not sources_block and used_items:
                        sources_block = _format_sources_block(used_items, max_sources=5)
                    parts = _split_slack_messages(f"{expanded_text}\n\n{sources_block}")
                    _set_cached_parts(key, parts)
                else:
                    reason = syn.get("reason") or "không rõ nguyên nhân"
                    fallback_body = format_slack_reply(res)
                    parts = _split_slack_messages(
                        f"_Phần tổng hợp nhanh tạm không chạy được ({reason}). Dưới đây là các căn cứ tìm được:_\n\n{fallback_body}"
                    )
            else:
                parts = _split_slack_messages(format_slack_reply(res))
                if not gate.get("abstained"):
                    _set_cached_parts(key, parts)
            log_interaction(
                event_id=f"{channel}:{thread_ts or ''}:{t0:.3f}",
                route=_d5_route,
                question=q_clean,
                evidence_ids=_d5_ev_ids,
                abstained=_d5_abstained,
                status="abstain" if _d5_abstained else "ok",
                timings_ms={"search": search_ms, "llm": llm_ms},
                total_ms=(time.perf_counter() - t0) * 1000,
                kb_version=_get_kb_version() if "_get_kb_version" in globals() else None,
            )
        fmt_ms = (time.perf_counter() - tf0) * 1000
        ack = ack_fut.result()

    tu0 = time.perf_counter()
    if ack and ack.get("ts"):
        client.chat_update(channel=channel, ts=ack["ts"], text=parts[0])
        reply_thread = thread_ts or ack["ts"]
    else:
        posted = client.chat_postMessage(channel=channel, thread_ts=thread_ts, text=parts[0])
        reply_thread = thread_ts or (posted.get("ts") if isinstance(posted, dict) else None)
    for extra in parts[1:]:
        client.chat_postMessage(channel=channel, thread_ts=reply_thread, text=extra)
    t4 = time.perf_counter()
    free_vram = _get_free_vram_mb() if llm_enabled else "n/a"
    print(
        f"{_format_timing_log(ack_ms=ack_ms, search_ms=search_ms, fmt_ms=fmt_ms, update_ms=(t4 - tu0) * 1000, total_ms=(t4 - t0) * 1000, cache_status='MISS')} "
        f"llm_ms={llm_ms:.1f} free_vram_mb={free_vram}",
        flush=True,
    )


def create_app() -> App:
    app = App(token=os.environ["SLACK_BOT_TOKEN"])

    @app.event("app_mention")
    def on_mention(event: dict[str, Any], client: Any) -> None:
        reply_with_ack(client, event["channel"], event.get("text", ""), event.get("thread_ts") or event["ts"])

    @app.event("message")
    def on_dm(event: dict[str, Any], client: Any) -> None:
        if event.get("channel_type") != "im" or event.get("bot_id"):
            return
        reply_with_ack(client, event["channel"], event.get("text", ""))

    return app


def main() -> None:
    from src.database.vbpl_hybrid_search import check_neo4j_health
    info = get_startup_info()
    print(
        f"[SlackBot] Startup: cwd={info['cwd']} branch={info['branch']} "
        f"commit={info['commit']} ENABLE_NEO4J_GRAPH={info['enable_neo4j_graph']} "
        f"ENABLE_LOCAL_LLM={info['enable_local_llm']} model_exists={info['model_exists']} "
        f"server_bin_exists={info['server_bin_exists']} n_ctx={info['n_ctx']} "
        f"n_gpu_layers={info['n_gpu_layers']} max_tokens={info['max_tokens']}",
        flush=True,
    )
    nh = check_neo4j_health()
    print(f"[SlackBot] Neo4j health: status={nh['status']} timeout={nh['connect_timeout_s']}s cooldown={nh['cooldown_s']}s", flush=True)
    warm_up()
    if info["enable_local_llm"] == "1":
        url = ensure_server_started()
        if url:
            print(f"[SlackBot] Local Qwen3 server ready: {url}", flush=True)
        else:
            print(
                f"[SlackBot] Local Qwen3 server FAILED to start "
                f"(model={info['model_path']} exists={info['model_exists']}, "
                f"bin={info['server_bin']} exists={info['server_bin_exists']})",
                flush=True,
            )
    else:
        print("[SlackBot] Local Qwen3 disabled (ENABLE_LOCAL_LLM != 1)", flush=True)
    app = create_app()
    handler = SocketModeHandler(app, os.environ["SLACK_APP_TOKEN"])
    handler.start()


if __name__ == "__main__":
    main()

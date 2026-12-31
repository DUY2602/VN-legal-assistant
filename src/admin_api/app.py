"""FastAPI Admin Backend connected to Supabase + Neo4j (row-level DML only, no ALTER TABLE)."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
from html.parser import HTMLParser
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from src.admin_api.auth_routes import create_auth_dependencies, create_auth_router
from src.admin_api.store import AdminStore, InMemoryAdminStore, SupabaseAdminStore

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

CACHE_SIGNAL_PATH = ROOT / "data" / "cache_invalidation.json"
VERSIONS_DIR = ROOT / "data" / "admin_versions"


def fold_vi(text: str) -> str:
    """Fold Vietnamese accents and lowercase for accent-insensitive search."""
    s = unicodedata.normalize("NFD", str(text or "").lower())
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    return s.replace("đ", "d")


def map_document_row(row: dict[str, Any]) -> dict[str, Any]:
    """Normalize a vbpl_documents row to the Admin Dashboard contract."""
    scope = str(row.get("scope_status") or "in_scope")
    return {
        "id": str(row.get("vbpl_id") or ""),
        "docNo": row.get("so_ky_hieu") or "",
        "title": row.get("title") or "",
        "type": row.get("doc_type") or "Khác",
        "agency": row.get("issuing_agency") or "",
        "status": row.get("tinh_trang_hieu_luc") or "Chưa xác định",
        "domain": row.get("domain") or "",
        "domainLabel": row.get("domain_label") or "",
        "issuedDate": row.get("ngay_ban_hanh") or "",
        "effectiveDate": row.get("ngay_co_hieu_luc") or "",
        "sourceUrl": row.get("source_url") or "",
        "scopeStatus": scope,
        "isDeleted": scope == "removed",
    }


def require_admin_token(
    x_admin_token: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
) -> None:
    """Fail-closed server-side auth for all write endpoints using constant-time comparison."""
    expected = os.getenv("ADMIN_API_TOKEN", "").strip()
    if not expected:
        raise HTTPException(status_code=403, detail="ADMIN_API_TOKEN is not configured (fail-closed)")
    provided = (x_admin_token or "").strip()
    if not provided and authorization and authorization.lower().startswith("bearer "):
        provided = authorization[7:].strip()
    if not provided or not hmac.compare_digest(provided, expected):
        raise HTTPException(status_code=401, detail="Invalid or missing admin token")


def bump_kb_version(doc_id: str) -> dict[str, Any]:
    """Atomically increment data/cache_invalidation.json so SlackBot invalidates stale cache."""
    CACHE_SIGNAL_PATH.parent.mkdir(parents=True, exist_ok=True)
    cur_ver = 0
    if CACHE_SIGNAL_PATH.exists():
        try:
            cur = json.loads(CACHE_SIGNAL_PATH.read_text(encoding="utf-8"))
            cur_ver = int(cur.get("kb_version", 0))
        except Exception:
            cur_ver = 0
    payload = {
        "kb_version": cur_ver + 1,
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "doc_id": str(doc_id),
    }
    tmp = CACHE_SIGNAL_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(CACHE_SIGNAL_PATH)
    return payload


def _record_version_snapshot(doc_id: str, action: str, snapshot: dict[str, Any]) -> None:
    """Append local JSONL version record (no ALTER TABLE)."""
    VERSIONS_DIR.mkdir(parents=True, exist_ok=True)
    entry = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "action": action,
        "reindex_status": "queued",
        "snapshot": snapshot,
    }
    path = VERSIONS_DIR / f"{doc_id}.jsonl"
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def _get_supabase():
    from supabase import create_client
    url = os.getenv("SUPABASE_URL", "")
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_KEY", "")
    if not url or not key:
        raise HTTPException(status_code=503, detail="Supabase credentials not configured in .env")
    return create_client(url, key)


def get_store() -> AdminStore:
    """FastAPI dependency returning the production SupabaseAdminStore adapter."""
    return SupabaseAdminStore(_get_supabase())


_ADMIN_NEO4J_DRIVER: Any = None


def _get_neo4j_config() -> tuple[str, str, str, str]:
    """Return (uri, user, password, database) matching SlackBot's working Neo4j config."""
    uri = os.getenv("NEO4J_URI", "").replace("neo4j+s://", "neo4j+ssc://")
    user = os.getenv("NEO4J_USERNAME") or os.getenv("NEO4J_USER", "neo4j")
    password = os.getenv("NEO4J_PASSWORD", "")
    database = os.getenv("NEO4J_DATABASE", "neo4j")
    return uri, user, password, database


def _get_neo4j_driver() -> Any:
    global _ADMIN_NEO4J_DRIVER
    uri, user, password, _db = _get_neo4j_config()
    if not (uri and user and password):
        raise RuntimeError("neo4j_not_configured")
    if _ADMIN_NEO4J_DRIVER is None:
        from neo4j import GraphDatabase
        _ADMIN_NEO4J_DRIVER = GraphDatabase.driver(
            uri,
            auth=(user, password),
            connection_timeout=2.0,
            max_transaction_retry_time=2.0,
        )
    return _ADMIN_NEO4J_DRIVER


def _query_neo4j_relation_counts(doc_ids: list[str]) -> dict[str, int]:
    """Count distinct 1-hop related Document nodes per vbpl_id in Neo4j."""
    if not doc_ids:
        return {}
    _uri, _user, _pwd, database = _get_neo4j_config()
    driver = _get_neo4j_driver()
    with driver.session(database=database) as session:
        recs = list(
            session.run(
                "MATCH (d:Document)-[r:RELATES_TO]-(n:Document) "
                "WHERE d.vbpl_id IN $ids "
                "RETURN d.vbpl_id AS vid, count(DISTINCT n) AS cnt",
                ids=doc_ids,
            )
        )
    return {str(r["vid"]): int(r["cnt"] or 0) for r in recs if r.get("vid") is not None}


def _get_relation_counts(sb: Any, doc_ids: list[str]) -> tuple[dict[str, int], str, bool]:
    """Return (counts_by_id, source, fallback) preferring Neo4j with Supabase fallback."""
    if not doc_ids:
        return {}, "neo4j", False
    try:
        counts = _query_neo4j_relation_counts(doc_ids)
        return {did: counts.get(did, 0) for did in doc_ids}, "neo4j", False
    except Exception as exc:
        print(f"[AdminAPI] Neo4j relation count unavailable: {str(exc)[:120]}; using Supabase fallback", flush=True)
        id_set = set(doc_ids)
        counts = {did: 0 for did in doc_ids}
        rows = (
            sb.table("vbpl_graph_relations")
            .select("source_vbpl_id, target_vbpl_id")
            .execute()
            .data
            or []
        )
        for r in rows:
            s = str(r.get("source_vbpl_id") or "")
            t = str(r.get("target_vbpl_id") or "")
            if s in id_set:
                counts[s] = counts.get(s, 0) + 1
            if t in id_set and t != s:
                counts[t] = counts.get(t, 0) + 1
        return counts, "supabase_fallback", True


def _query_neo4j_graph(doc_id: str) -> dict[str, Any]:
    """Query 1-hop Document relations from Neo4j using the shared driver and configured database."""
    _uri, _user, _pwd, database = _get_neo4j_config()
    driver = _get_neo4j_driver()
    with driver.session(database=database) as session:
        recs = list(
            session.run(
                "MATCH (d:Document {vbpl_id: $vid})-[r:RELATES_TO]-(n:Document) "
                "RETURN d.vbpl_id AS src, coalesce(r.relation_type, type(r)) AS rel, "
                "r.evidence_text AS evidence, "
                "n.vbpl_id AS dst, n.so_ky_hieu AS dst_sym, n.title AS dst_title LIMIT 500",
                vid=doc_id,
            )
        )
    nodes = {doc_id: {"id": doc_id}}
    edges = []
    for rec in recs:
        dst = str(rec["dst"] or "")
        if dst:
            nodes[dst] = {"id": dst, "docNo": rec["dst_sym"] or "", "title": rec["dst_title"] or ""}
            ev = " ".join(str(rec.get("evidence") or "").split())[:220]
            edges.append({"source": doc_id, "target": dst, "type": rec["rel"], "evidence": ev})
    return {"nodes": list(nodes.values()), "edges": edges}


def _supabase_fallback_graph(sb: Any, doc_id: str) -> dict[str, Any]:
    """Fallback 1-hop relation lookup from Supabase vbpl_graph_relations."""
    out_rows = (
        sb.table("vbpl_graph_relations")
        .select("source_vbpl_id, target_vbpl_id, relation_type")
        .eq("source_vbpl_id", doc_id)
        .limit(30)
        .execute()
    ).data or []
    in_rows = (
        sb.table("vbpl_graph_relations")
        .select("source_vbpl_id, target_vbpl_id, relation_type")
        .eq("target_vbpl_id", doc_id)
        .limit(30)
        .execute()
    ).data or []
    all_rows = out_rows + in_rows
    peer_ids: list[str] = []
    edges: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for r in all_rows:
        src = str(r.get("source_vbpl_id") or "")
        dst = str(r.get("target_vbpl_id") or "")
        rel = str(r.get("relation_type") or "RELATED")
        peer = dst if src == doc_id else src
        if not peer or (peer, rel) in seen:
            continue
        seen.add((peer, rel))
        peer_ids.append(peer)
        edges.append({"source": doc_id, "target": peer, "type": rel})

    peer_meta: dict[str, dict[str, Any]] = {}
    if peer_ids:
        meta_rows = (
            sb.table("vbpl_documents")
            .select("vbpl_id, so_ky_hieu, title")
            .in_("vbpl_id", peer_ids)
            .limit(60)
            .execute()
        ).data or []
        for m in meta_rows:
            peer_meta[str(m.get("vbpl_id"))] = m

    nodes = {doc_id: {"id": doc_id}}
    for pid in peer_ids:
        m = peer_meta.get(pid, {})
        nodes[pid] = {"id": pid, "docNo": m.get("so_ky_hieu") or pid, "title": m.get("title") or ""}
    return {"nodes": list(nodes.values()), "edges": edges}


def _sync_neo4j_node(doc_id: str, doc: Optional[dict[str, Any]], delete: bool = False) -> dict[str, Any]:
    """Best-effort single-node sync to Neo4j. Never fails the request if Neo4j is offline."""
    uri, user, password, database = _get_neo4j_config()
    if not uri or not password:
        return {"available": False, "synced": False, "reason": "neo4j_not_configured"}
    try:
        driver = _get_neo4j_driver()
        with driver.session(database=database) as session:
                if delete:
                    session.run(
                        "MATCH (d:Document {vbpl_id: $vid}) SET d.removed = true",
                        vid=doc_id,
                    )
                else:
                    session.run(
                        "MERGE (d:Document {vbpl_id: $vid}) "
                        "SET d.so_ky_hieu = $sym, d.title = $title, d.doc_type = $dtype, "
                        "d.issuing_agency = $agency, d.tinh_trang_hieu_luc = $status, d.removed = false",
                        vid=doc_id,
                        sym=(doc or {}).get("so_ky_hieu") or "",
                        title=(doc or {}).get("title") or "",
                        dtype=(doc or {}).get("doc_type") or "",
                        agency=(doc or {}).get("issuing_agency") or "",
                        status=(doc or {}).get("tinh_trang_hieu_luc") or "",
                    )
        return {"available": True, "synced": True}
    except Exception as exc:
        return {"available": False, "synced": False, "reason": str(exc)}


def suggest_documents_from_rows(rows: list[dict[str, Any]], q: str, limit: int = 6) -> list[dict[str, Any]]:
    """Accent-insensitive prefix/substring typeahead matcher over active document rows."""
    q_fold = fold_vi(q).strip()
    if not q_fold:
        return []
    scored: list[tuple[int, dict[str, Any]]] = []
    for row in rows:
        if str(row.get("scope_status") or "in_scope") == "removed":
            continue
        doc_no = str(row.get("so_ky_hieu") or "")
        title = str(row.get("title") or "")
        dn_fold = fold_vi(doc_no)
        ti_fold = fold_vi(title)
        rank: Optional[int] = None
        match_field = ""
        if dn_fold.startswith(q_fold):
            rank, match_field = 0, "docNo"
        elif q_fold in dn_fold:
            rank, match_field = 1, "docNo"
        elif ti_fold.startswith(q_fold):
            rank, match_field = 2, "title"
        elif q_fold in ti_fold:
            rank, match_field = 3, "title"
        if rank is not None:
            mapped = map_document_row(row)
            mapped["matchField"] = match_field
            scored.append((rank, mapped))
    scored.sort(key=lambda x: (x[0], x[1]["docNo"]))
    return [item for _, item in scored[: max(1, min(limit, 20))]]


class DocumentCreate(BaseModel):
    vbpl_id: str = Field(..., min_length=1, max_length=64)
    so_ky_hieu: str = Field(..., min_length=1, max_length=128)
    title: str = Field(..., min_length=1)
    doc_type: Optional[str] = "Khác"
    issuing_agency: Optional[str] = ""
    tinh_trang_hieu_luc: Optional[str] = "Chưa xác định"
    ngay_ban_hanh: Optional[str] = None
    ngay_co_hieu_luc: Optional[str] = None
    source_url: Optional[str] = None


class DocumentUpdate(BaseModel):
    so_ky_hieu: Optional[str] = None
    title: Optional[str] = None
    doc_type: Optional[str] = None
    issuing_agency: Optional[str] = None
    tinh_trang_hieu_luc: Optional[str] = None
    ngay_ban_hanh: Optional[str] = None
    ngay_co_hieu_luc: Optional[str] = None
    source_url: Optional[str] = None


_ALLOWED_HTML_TAGS = {"p", "br", "b", "strong", "i", "em", "u", "ul", "ol", "li", "span", "div", "h1", "h2", "h3", "h4"}
_VOID_HTML_TAGS = {"br"}


class _SafeHTMLSanitizer(HTMLParser):
    """Allowlist-only HTML sanitizer stripping scripts, event handlers, and unsafe URLs."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._parts: list[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> None:
        t = tag.lower()
        if t in {"script", "style", "iframe", "object", "embed"}:
            self._skip_depth += 1
            return
        if self._skip_depth > 0 or t not in _ALLOWED_HTML_TAGS:
            return
        safe_attrs: list[str] = []
        for k, v in attrs:
            kl = k.lower()
            if kl.startswith("on") or not v:
                continue
            if kl == "style":
                m = re.search(r"font-size\s*:\s*(\d{1,2}px)", v, re.IGNORECASE)
                if m:
                    safe_attrs.append(f'style="font-size:{m.group(1)}"')
        attr_str = f" {' '.join(safe_attrs)}" if safe_attrs else ""
        self._parts.append(f"<{t}{attr_str}>")

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in {"script", "style", "iframe", "object", "embed"}:
            if self._skip_depth > 0:
                self._skip_depth -= 1
            return
        if self._skip_depth > 0 or t not in _ALLOWED_HTML_TAGS or t in _VOID_HTML_TAGS:
            return
        self._parts.append(f"</{t}>")

    def handle_data(self, data: str) -> None:
        if self._skip_depth > 0:
            return
        escaped = (
            data.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
        )
        self._parts.append(escaped)

    def get_html(self) -> str:
        return "".join(self._parts)


def sanitize_html(raw: str) -> str:
    """Strip unsafe scripts/attributes/tags while preserving basic formatting."""
    parser = _SafeHTMLSanitizer()
    parser.feed(raw or "")
    parser.close()
    return parser.get_html()


def html_to_plain_text(sanitized_html: str) -> str:
    """Convert sanitized HTML to clean plain text for fulltext search, hashing, chunking, and embedding."""
    txt = re.sub(r"<br\s*/?>|</p>|</div>|</li>|</h[1-4]>", "\n", sanitized_html or "", flags=re.IGNORECASE)
    txt = re.sub(r"<[^>]+>", "", txt)
    txt = (
        txt.replace("&nbsp;", " ")
        .replace("&lt;", "<")
        .replace("&gt;", ">")
        .replace("&amp;", "&")
    )
    lines = [" ".join(ln.split()) for ln in txt.splitlines()]
    return "\n".join(ln for ln in lines if ln).strip()


class ContentUpdate(BaseModel):
    content: str = Field(..., min_length=0)
    summary: Optional[str] = "Chỉnh sửa nội dung"
    editor: Optional[str] = "admin"


def map_policy_row(row: dict[str, Any]) -> dict[str, Any]:
    scope = str(row.get("scope_status") or "in_scope")
    return {
        "id": str(row.get("id") or row.get("code") or ""),
        "code": row.get("code") or "",
        "title": row.get("title") or "",
        "category": row.get("category") or "General People Policies",
        "version": row.get("version") or "1.0",
        "jurisdiction": row.get("jurisdiction") or "Toàn công ty",
        "effectiveDate": str(row.get("effective_date") or ""),
        "status": row.get("status") or "Draft",
        "fileName": row.get("file_name") or "",
        "content": row.get("content_html") or "",
        "contentText": row.get("content_text") or "",
        "contentSha256": row.get("content_sha256"),
        "scopeStatus": scope,
        "isDeleted": scope == "removed",
        "createdAt": row.get("created_at") or "",
        "updatedAt": row.get("updated_at") or "",
    }


def map_employee_row(row: dict[str, Any]) -> dict[str, Any]:
    active = bool(row.get("is_active", True))
    return {
        "id": str(row.get("id") or row.get("code") or ""),
        "empCode": row.get("code") or "",
        "name": row.get("full_name") or "",
        "email": row.get("email") or "",
        "role": row.get("role") or "Viewer",
        "accessLevel": row.get("access_level") or "Viewer",
        "department": row.get("department") or "",
        "systemRole": row.get("system_role") or "user",
        "isAuthorised": bool(row.get("is_authorised", False)),
        "isActive": active,
        "status": "Active" if active else "Inactive",
        "createdAt": row.get("created_at") or "",
        "updatedAt": row.get("updated_at") or "",
    }


def _insert_edit_version_row(
    sb: Any,
    doc_id: str,
    content_html: str,
    content_text: str,
    sha256: str,
    summary: str,
    edited_by: str,
) -> Optional[dict[str, Any]]:
    """Insert a new immutable row into public.vbpl_document_edit_versions (next version_number)."""
    existing = (
        sb.table("vbpl_document_edit_versions")
        .select("version_number")
        .eq("vbpl_id", doc_id)
        .order("version_number", desc=True)
        .limit(1)
        .execute()
        .data
        or []
    )
    next_ver = (int(existing[0]["version_number"]) + 1) if existing else 1
    row = {
        "vbpl_id": doc_id,
        "version_number": next_ver,
        "content_html": content_html,
        "content_text": content_text,
        "content_sha256": sha256,
        "summary": summary or "Chỉnh sửa nội dung",
        "edited_by": edited_by or "admin",
    }
    res = sb.table("vbpl_document_edit_versions").insert(row).execute()
    return res.data[0] if res.data else row


class PolicyCreate(BaseModel):
    code: str = Field(..., min_length=1)
    title: str = Field(..., min_length=1)
    category: str = "General People Policies"
    version: str = "1.0"
    jurisdiction: str = "Toàn công ty"
    effectiveDate: Optional[str] = None
    status: str = "Draft"
    content: str = ""


class PolicyUpdate(BaseModel):
    title: Optional[str] = None
    category: Optional[str] = None
    version: Optional[str] = None
    jurisdiction: Optional[str] = None
    effectiveDate: Optional[str] = None
    status: Optional[str] = None
    content: Optional[str] = None


class EmployeeCreate(BaseModel):
    empCode: str = Field(..., min_length=1)
    name: str = Field(..., min_length=1)
    email: str = Field(..., min_length=3)
    role: str = "Viewer"
    accessLevel: str = "Viewer"
    department: str = ""
    status: str = "Active"


class EmployeeUpdate(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    role: Optional[str] = None
    accessLevel: Optional[str] = None
    department: Optional[str] = None
    status: Optional[str] = None


def create_admin_app() -> FastAPI:
    app = FastAPI(title="VN Legal Assistant Admin API", version="1.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    get_current_user, require_user, require_admin = create_auth_dependencies(get_store)
    app.include_router(create_auth_router(get_store, get_current_user, require_admin))

    @app.get("/api/admin/recent-changes", dependencies=[Depends(require_user)])
    def get_recent_changes(limit: int = 20, store: AdminStore = Depends(get_store)) -> dict[str, Any]:
        items = store.list_recent_changes(limit=limit)
        return {"items": items, "total": len(items)}

    @app.get("/api/admin/overview", dependencies=[Depends(require_user)])
    def get_overview(store: AdminStore = Depends(get_store)) -> dict[str, Any]:
        docs = store.list_documents_raw(
            "vbpl_id,so_ky_hieu,title,doc_type,issuing_agency,tinh_trang_hieu_luc,scope_status"
        )
        ft_ids = store.list_fulltext_ids()
        by_type: dict[str, int] = {}
        active = 0
        expired = 0
        deleted_count = 0
        active_docs = 0
        missing_ft: list[dict[str, Any]] = []
        for d in docs:
            if str(d.get("scope_status") or "in_scope") == "removed":
                deleted_count += 1
                continue
            active_docs += 1
            t = d.get("doc_type") or "Khác"
            by_type[t] = by_type.get(t, 0) + 1
            st = str(d.get("tinh_trang_hieu_luc") or "").lower()
            if "hết hiệu lực" in st:
                expired += 1
            elif "còn hiệu lực" in st:
                active += 1
            if str(d.get("vbpl_id")) not in ft_ids:
                missing_ft.append(map_document_row(d))
        policies_count = 0
        policies_approved = 0
        employees_count = 0
        employees_active = 0
        try:
            p_rows = store.list_policies_raw()
            active_p = [r for r in p_rows if str(r.get("scope_status") or "in_scope") != "removed"]
            policies_count = len(active_p)
            policies_approved = sum(1 for r in active_p if str(r.get("status") or "").lower() == "approved")
        except Exception:
            pass
        try:
            e_rows = store.list_employees_raw()
            employees_count = len(e_rows)
            employees_active = sum(1 for r in e_rows if bool(r.get("is_active", True)))
        except Exception:
            pass
        return {
            "total": active_docs,
            "active": active,
            "expired": expired,
            "unknown": active_docs - active - expired,
            "deletedCount": deleted_count,
            "byType": by_type,
            "missingFullTextCount": len(missing_ft),
            "errorFiles": missing_ft[:50],
            "policiesCount": policies_count,
            "policiesApproved": policies_approved,
            "employeesCount": employees_count,
            "employeesActive": employees_active,
        }

    @app.get("/api/admin/documents/suggest", dependencies=[Depends(require_user)])
    def suggest_documents(q: str = Query("", min_length=0), limit: int = Query(6, ge=1, le=20)) -> dict[str, Any]:
        if not q.strip():
            return {"items": []}
        sb = _get_supabase()
        rows = (
            sb.table("vbpl_documents")
            .select("vbpl_id,so_ky_hieu,title,doc_type,issuing_agency,tinh_trang_hieu_luc,scope_status")
            .execute()
            .data
            or []
        )
        items = suggest_documents_from_rows(rows, q=q, limit=limit)
        counts, rel_src, rel_fb = _get_relation_counts(sb, [it["id"] for it in items])
        for it in items:
            it["relationCount"] = counts.get(it["id"], 0)
        return {"items": items, "relationSource": rel_src, "relationFallback": rel_fb}

    @app.get("/api/admin/documents", dependencies=[Depends(require_user)])
    def list_documents(
        q: str = "",
        type: str = "",
        status: str = "",
        agency: str = "",
        include_deleted: bool = False,
        has_relations: bool = False,
        page: int = Query(1, ge=1),
        page_size: int = Query(25, ge=1, le=100),
    ) -> dict[str, Any]:
        sb = _get_supabase()
        rows = (
            sb.table("vbpl_documents")
            .select("vbpl_id,so_ky_hieu,title,doc_type,issuing_agency,tinh_trang_hieu_luc,ngay_ban_hanh,ngay_co_hieu_luc,source_url,domain,domain_label,scope_status")
            .execute()
            .data
            or []
        )
        qf = fold_vi(q).strip()
        tf = type.strip().lower()
        sf = status.strip().lower()
        af = agency.strip().lower()
        filtered = []
        for r in rows:
            if not include_deleted and str(r.get("scope_status") or "in_scope") == "removed":
                continue
            if tf and tf != "all" and str(r.get("doc_type") or "").lower() != tf:
                continue
            if sf and sf != "all" and sf not in str(r.get("tinh_trang_hieu_luc") or "").lower():
                continue
            if af and af != "all" and af not in str(r.get("issuing_agency") or "").lower():
                continue
            if qf and qf not in fold_vi(f"{r.get('so_ky_hieu') or ''} {r.get('title') or ''}"):
                continue
            filtered.append(map_document_row(r))
        counts, rel_src, rel_fb = _get_relation_counts(sb, [it["id"] for it in filtered])
        for it in filtered:
            it["relationCount"] = counts.get(it["id"], 0)
        if has_relations:
            filtered = [it for it in filtered if it.get("relationCount", 0) > 0]
        total = len(filtered)
        start = (page - 1) * page_size
        return {
            "items": filtered[start : start + page_size],
            "total": total,
            "page": page,
            "page_size": page_size,
            "relationSource": rel_src,
            "relationFallback": rel_fb,
        }

    @app.get("/api/admin/documents/{doc_id}", dependencies=[Depends(require_user)])
    def get_document(doc_id: str, store: AdminStore = Depends(get_store)) -> dict[str, Any]:
        doc_row = store.get_document_raw(doc_id)
        if not doc_row:
            raise HTTPException(status_code=404, detail=f"Document {doc_id} not found")
        ft_row = store.get_fulltext_raw(doc_id)
        out = map_document_row(doc_row)
        out["content"] = ft_row.get("normalized_text") if ft_row else ""
        out["contentSha256"] = ft_row.get("normalized_sha256") if ft_row else None
        return out

    @app.put("/api/admin/documents/{doc_id}/content", dependencies=[Depends(require_admin)])
    def update_document_content(
        doc_id: str,
        payload: ContentUpdate,
        store: AdminStore = Depends(get_store),
    ) -> dict[str, Any]:
        """Sanitize edited HTML, record a new version snapshot, update fulltext, sync Neo4j, enqueue reindex, bump kb_version."""
        doc = store.get_document_raw(doc_id)
        if not doc:
            raise HTTPException(status_code=404, detail=f"Document {doc_id} not found")
        clean = sanitize_html(payload.content)
        plain = html_to_plain_text(clean)
        sha = hashlib.sha256(plain.encode("utf-8")).hexdigest()
        _record_version_snapshot(
            doc_id,
            "edit_content",
            {
                "vbpl_id": doc_id,
                "editor": payload.editor or "admin",
                "summary": payload.summary or "Chỉnh sửa nội dung",
                "sha256": sha,
                "content": clean,
                "plain_text": plain,
            },
        )
        version_row = None
        try:
            version_row = store.insert_edit_version(
                doc_id=doc_id,
                content_html=clean,
                content_text=plain,
                sha256=sha,
                summary=payload.summary or "Chỉnh sửa nội dung",
                edited_by=payload.editor or "admin",
            )
        except Exception:
            version_row = None
        store.update_fulltext(doc_id, plain, sha)
        neo = _sync_neo4j_node(doc_id, doc, delete=False)
        sig = bump_kb_version(doc_id)
        try:
            from src.admin_api.reindex_worker import enqueue_reindex_job
            enqueue_reindex_job(doc_id)
        except Exception:
            pass
        return {
            "document": map_document_row(doc),
            "version_recorded": True,
            "version": version_row,
            "sha256": sha,
            "content": clean,
            "plain_text": plain,
            "supabase": True,
            "neo4j": neo,
            "reindex_status": "queued",
            "cache_invalidation": sig,
        }

    @app.get("/api/admin/documents/{doc_id}/versions", dependencies=[Depends(require_admin)])
    def list_document_versions(doc_id: str, store: AdminStore = Depends(get_store)) -> dict[str, Any]:
        rows = store.list_edit_versions(doc_id)
        return {"items": rows, "total": len(rows)}

    @app.get("/api/admin/documents/{doc_id}/graph", dependencies=[Depends(require_user)])
    def get_document_graph(doc_id: str) -> dict[str, Any]:
        sb = _get_supabase()
        exists = (
            sb.table("vbpl_documents")
            .select("vbpl_id")
            .eq("vbpl_id", doc_id)
            .limit(1)
            .execute()
        ).data or []
        if not exists:
            raise HTTPException(status_code=404, detail=f"Document {doc_id} not found")
        try:
            data = _query_neo4j_graph(doc_id)
            return {
                "available": True,
                "source": "neo4j",
                "fallback": False,
                "nodes": data["nodes"],
                "edges": data["edges"],
            }
        except Exception as exc:
            reason = str(exc)[:160]
            print(f"[AdminAPI] Neo4j graph unavailable for {doc_id}: {reason}; using Supabase fallback", flush=True)
            try:
                fb = _supabase_fallback_graph(sb, doc_id)
                return {
                    "available": True,
                    "source": "supabase_fallback",
                    "fallback": True,
                    "reason": reason,
                    "nodes": fb["nodes"],
                    "edges": fb["edges"],
                }
            except Exception as fb_exc:
                return {
                    "available": False,
                    "source": "none",
                    "fallback": False,
                    "nodes": [],
                    "edges": [],
                    "reason": f"{reason} | fallback_err={str(fb_exc)[:120]}",
                }

    @app.post("/api/admin/documents", status_code=201, dependencies=[Depends(require_admin)])
    def create_document(payload: DocumentCreate) -> dict[str, Any]:
        sb = _get_supabase()
        data = {k: v for k, v in payload.model_dump().items() if v is not None}
        data["scope_status"] = "pending_verification"
        res = sb.table("vbpl_documents").insert(data).execute()
        row = res.data[0] if res.data else data
        _record_version_snapshot(payload.vbpl_id, "create", row)
        neo = _sync_neo4j_node(payload.vbpl_id, row, delete=False)
        sig = bump_kb_version(payload.vbpl_id)
        return {
            "document": map_document_row(row),
            "supabase": True,
            "neo4j": neo,
            "reindex_status": "queued",
            "cache_invalidation": sig,
        }

    @app.patch("/api/admin/documents/{doc_id}", dependencies=[Depends(require_admin)])
    def update_document(doc_id: str, payload: DocumentUpdate) -> dict[str, Any]:
        sb = _get_supabase()
        updates = {k: v for k, v in payload.model_dump().items() if v is not None}
        if not updates:
            raise HTTPException(status_code=400, detail="No fields provided to update")
        res = sb.table("vbpl_documents").update(updates).eq("vbpl_id", doc_id).execute()
        if not res.data:
            raise HTTPException(status_code=404, detail=f"Document {doc_id} not found")
        row = res.data[0]
        _record_version_snapshot(doc_id, "update", row)
        neo = _sync_neo4j_node(doc_id, row, delete=False)
        sig = bump_kb_version(doc_id)
        return {
            "document": map_document_row(row),
            "supabase": True,
            "neo4j": neo,
            "reindex_status": "queued",
            "cache_invalidation": sig,
        }

    @app.delete("/api/admin/documents/{doc_id}", dependencies=[Depends(require_admin)])
    def soft_delete_document(doc_id: str) -> dict[str, Any]:
        """Soft-delete via scope_status='removed' (never hard-deletes rows or alters schema)."""
        sb = _get_supabase()
        res = sb.table("vbpl_documents").update({"scope_status": "removed"}).eq("vbpl_id", doc_id).execute()
        if not res.data:
            raise HTTPException(status_code=404, detail=f"Document {doc_id} not found")
        _record_version_snapshot(doc_id, "soft_delete", res.data[0])
        neo = _sync_neo4j_node(doc_id, None, delete=True)
        sig = bump_kb_version(doc_id)
        return {
            "deleted": doc_id,
            "recoverable": True,
            "supabase": True,
            "neo4j": neo,
            "reindex_status": "queued",
            "cache_invalidation": sig,
        }

    @app.post("/api/admin/documents/{doc_id}/restore", dependencies=[Depends(require_admin)])
    def restore_document(doc_id: str) -> dict[str, Any]:
        """Restore a soft-deleted document as pending_verification until re-verified and re-indexed."""
        sb = _get_supabase()
        res = sb.table("vbpl_documents").update({"scope_status": "pending_verification"}).eq("vbpl_id", doc_id).execute()
        if not res.data:
            raise HTTPException(status_code=404, detail=f"Document {doc_id} not found")
        row = res.data[0]
        _record_version_snapshot(doc_id, "restore", row)
        neo = _sync_neo4j_node(doc_id, row, delete=False)
        sig = bump_kb_version(doc_id)
        return {
            "restored": doc_id,
            "document": map_document_row(row),
            "supabase": True,
            "neo4j": neo,
            "reindex_status": "queued",
            "cache_invalidation": sig,
        }

    # ------------------------------------------------------------------
    # Internal Policies (public.internal_policies)
    # ------------------------------------------------------------------
    @app.get("/api/admin/policies", dependencies=[Depends(require_user)])
    def list_policies(
        q: str = "",
        category: str = "",
        status: str = "",
        include_deleted: bool = False,
        store: AdminStore = Depends(get_store),
    ) -> dict[str, Any]:
        rows = store.list_policies_raw()
        qf = fold_vi(q).strip()
        cf = category.strip().lower()
        sf = status.strip().lower()
        items = []
        for r in rows:
            scope = str(r.get("scope_status") or "in_scope")
            if not include_deleted and scope == "removed":
                continue
            if cf and cf != "all" and str(r.get("category") or "").lower() != cf:
                continue
            if sf and sf != "all" and str(r.get("status") or "").lower() != sf:
                continue
            if qf and qf not in fold_vi(f"{r.get('code') or ''} {r.get('title') or ''} {r.get('category') or ''}"):
                continue
            row_mapped = map_policy_row(r)
            row_mapped.pop("content", None)
            row_mapped.pop("contentText", None)
            items.append(row_mapped)
        return {"items": items, "total": len(items)}

    @app.get("/api/admin/policies/{policy_id}", dependencies=[Depends(require_user)])
    def get_policy(policy_id: str, store: AdminStore = Depends(get_store)) -> dict[str, Any]:
        row = store.get_policy_raw(policy_id)
        if not row:
            raise HTTPException(status_code=404, detail=f"Policy {policy_id} not found")
        return map_policy_row(row)

    @app.post("/api/admin/policies", dependencies=[Depends(require_admin)])
    def create_policy(payload: PolicyCreate, store: AdminStore = Depends(get_store)) -> dict[str, Any]:
        clean = sanitize_html(payload.content)
        plain = html_to_plain_text(clean)
        sha = hashlib.sha256(plain.encode("utf-8")).hexdigest() if plain else None
        row = {
            "code": payload.code.strip(),
            "title": payload.title.strip(),
            "category": payload.category.strip(),
            "version": payload.version.strip(),
            "jurisdiction": payload.jurisdiction.strip(),
            "effective_date": payload.effectiveDate or None,
            "status": payload.status if payload.status in ("Draft", "In Review", "Approved", "Archived") else "Draft",
            "content_html": clean,
            "content_text": plain,
            "content_sha256": sha,
            "scope_status": "in_scope",
        }
        return {"policy": map_policy_row(store.insert_policy(row))}

    @app.patch("/api/admin/policies/{policy_id}")
    def update_policy(
        policy_id: str,
        payload: PolicyUpdate,
        actor: dict[str, Any] = Depends(require_admin),
        store: AdminStore = Depends(get_store),
    ) -> dict[str, Any]:
        updates: dict[str, Any] = {}
        if payload.title is not None:
            updates["title"] = payload.title.strip()
        if payload.category is not None:
            updates["category"] = payload.category.strip()
        if payload.version is not None:
            updates["version"] = payload.version.strip()
        if payload.jurisdiction is not None:
            updates["jurisdiction"] = payload.jurisdiction.strip()
        if payload.effectiveDate is not None:
            updates["effective_date"] = payload.effectiveDate or None
        if payload.status is not None and payload.status in ("Draft", "In Review", "Approved", "Archived"):
            updates["status"] = payload.status
        plain_for_ver: Optional[str] = None
        sha_for_ver = ""
        if payload.content is not None:
            clean = sanitize_html(payload.content)
            plain = html_to_plain_text(clean)
            if not plain.strip():
                raise HTTPException(status_code=400, detail="Nội dung chính sách không được để trống.")
            updates["content_html"] = clean
            updates["content_text"] = plain
            sha_for_ver = hashlib.sha256(plain.encode("utf-8")).hexdigest()
            updates["content_sha256"] = sha_for_ver
            plain_for_ver = plain
        if not updates:
            raise HTTPException(status_code=400, detail="No valid fields to update")
        prev_row = store.get_policy_raw(policy_id)
        if not prev_row:
            raise HTTPException(status_code=404, detail=f"Policy {policy_id} not found")
        u = actor.get("user") if isinstance(actor.get("user"), dict) else {}
        editor_code = str(
            u.get("empCode")
            or u.get("employee_code")
            or u.get("code")
            or actor.get("employee_code")
            or actor.get("code")
            or ""
        ).strip()
        if plain_for_ver is not None and not editor_code:
            raise HTTPException(status_code=403, detail="Không xác định được mã nhân viên sửa từ phiên đăng nhập.")
        updated = store.update_policy(policy_id, updates)
        if not updated:
            raise HTTPException(status_code=404, detail=f"Policy {policy_id} not found")
        code_val = str(updated.get("code") or policy_id)
        version_row = None
        if plain_for_ver is not None:
            try:
                existing_vers = store.list_policy_edit_versions(code_val)
                if not existing_vers and (prev_row.get("content_text") or "").strip():
                    orig_plain = str(prev_row.get("content_text") or "")
                    orig_sha = hashlib.sha256(orig_plain.encode("utf-8")).hexdigest()
                    store.insert_policy_edit_version(
                        policy_code=code_val,
                        title=str(prev_row.get("title") or code_val),
                        content_text=orig_plain,
                        sha256=orig_sha,
                        summary="Bản gốc trước lần sửa đầu",
                        edited_by_code=editor_code,
                    )
                version_row = store.insert_policy_edit_version(
                    policy_code=code_val,
                    title=str(updated.get("title") or code_val),
                    content_text=plain_for_ver,
                    sha256=sha_for_ver,
                    summary="Chỉnh sửa nội dung",
                    edited_by_code=editor_code,
                )
            except Exception as exc:
                raise HTTPException(status_code=500, detail=f"Không ghi được lịch sử phiên bản: {exc}") from exc
        sig = bump_kb_version(code_val)
        return {"policy": map_policy_row(updated), "version": version_row, "cache_invalidation": sig}

    @app.get("/api/admin/policies/{policy_id}/versions", dependencies=[Depends(require_admin)])
    def list_policy_versions(policy_id: str, store: AdminStore = Depends(get_store)) -> dict[str, Any]:
        row = store.get_policy_raw(policy_id)
        if not row:
            raise HTTPException(status_code=404, detail=f"Policy {policy_id} not found")
        code = str(row.get("code") or policy_id)
        rows = store.list_policy_edit_versions(code)
        return {"items": rows, "total": len(rows)}

    @app.post("/api/admin/policies/{policy_id}/versions/{version_id}/restore")
    def restore_policy_version(
        policy_id: str,
        version_id: str,
        actor: dict[str, Any] = Depends(require_admin),
        store: AdminStore = Depends(get_store),
    ) -> dict[str, Any]:
        row = store.get_policy_raw(policy_id)
        if not row:
            raise HTTPException(status_code=404, detail=f"Policy {policy_id} not found")
        code = str(row.get("code") or policy_id)
        versions = store.list_policy_edit_versions(code)
        target = next((v for v in versions if str(v.get("version_id")) == str(version_id)), None)
        if not target:
            raise HTTPException(status_code=404, detail=f"Version {version_id} not found")
        plain = str(target.get("content_text") or "")
        clean = sanitize_html(plain)
        sha = hashlib.sha256(plain.encode("utf-8")).hexdigest() if plain else ""
        updated = store.update_policy(code, {
            "title": str(target.get("title") or row.get("title") or code),
            "content_html": clean,
            "content_text": plain,
            "content_sha256": sha or None,
        })
        u = actor.get("user") if isinstance(actor.get("user"), dict) else {}
        editor_code = str(
            u.get("empCode")
            or u.get("employee_code")
            or u.get("code")
            or actor.get("employee_code")
            or actor.get("code")
            or ""
        ).strip()
        if not editor_code:
            raise HTTPException(status_code=403, detail="Không xác định được mã nhân viên khôi phục từ phiên đăng nhập.")
        new_ver = store.insert_policy_edit_version(
            policy_code=code,
            title=str((updated or row).get("title") or code),
            content_text=plain,
            sha256=sha,
            summary=f"Khôi phục từ phiên bản v{target.get('version_number')}",
            edited_by_code=editor_code,
        )
        sig = bump_kb_version(code)
        return {"policy": map_policy_row(updated or row), "version": new_ver, "cache_invalidation": sig}

    @app.delete("/api/admin/policies/{policy_id}", dependencies=[Depends(require_admin)])
    def delete_policy(policy_id: str, store: AdminStore = Depends(get_store)) -> dict[str, Any]:
        """Soft-delete policy by setting scope_status='removed'."""
        updated = store.update_policy(policy_id, {"scope_status": "removed"})
        if not updated:
            raise HTTPException(status_code=404, detail=f"Policy {policy_id} not found")
        sig = bump_kb_version(str(updated.get("code") or policy_id))
        return {"deleted": policy_id, "recoverable": True, "policy": map_policy_row(updated), "cache_invalidation": sig}

    @app.post("/api/admin/policies/{policy_id}/restore", dependencies=[Depends(require_admin)])
    def restore_policy(policy_id: str, store: AdminStore = Depends(get_store)) -> dict[str, Any]:
        updated = store.update_policy(policy_id, {"scope_status": "in_scope"})
        if not updated:
            raise HTTPException(status_code=404, detail=f"Policy {policy_id} not found")
        sig = bump_kb_version(str(updated.get("code") or policy_id))
        return {"restored": policy_id, "policy": map_policy_row(updated), "cache_invalidation": sig}

    # ------------------------------------------------------------------
    # Admin Employees (public.admin_employees — no passwords stored)
    # ------------------------------------------------------------------
    @app.get("/api/admin/employees", dependencies=[Depends(require_admin)])
    def list_employees(
        q: str = "",
        department: str = "",
        role: str = "",
        include_inactive: bool = True,
        store: AdminStore = Depends(get_store),
    ) -> dict[str, Any]:
        rows = store.list_employees_raw()
        qf = fold_vi(q).strip()
        df = department.strip().lower()
        rf = role.strip().lower()
        items = []
        for r in rows:
            if not include_inactive and not bool(r.get("is_active", True)):
                continue
            if df and df != "all" and str(r.get("department") or "").lower() != df:
                continue
            if rf and rf != "all" and rf not in str(r.get("role") or "").lower():
                continue
            if qf and qf not in fold_vi(f"{r.get('code') or ''} {r.get('full_name') or ''} {r.get('email') or ''}"):
                continue
            items.append(map_employee_row(r))
        return {"items": items, "total": len(items)}

    @app.post("/api/admin/employees", dependencies=[Depends(require_admin)])
    def create_employee(payload: EmployeeCreate, store: AdminStore = Depends(get_store)) -> dict[str, Any]:
        row = {
            "code": payload.empCode.strip(),
            "full_name": payload.name.strip(),
            "email": payload.email.strip().lower(),
            "role": payload.role.strip(),
            "access_level": payload.accessLevel if payload.accessLevel in ("Admin", "Editor", "Viewer") else "Viewer",
            "department": payload.department.strip(),
            "is_active": payload.status.strip().lower() == "active",
        }
        return {"employee": map_employee_row(store.insert_employee(row))}

    @app.patch("/api/admin/employees/{emp_id}", dependencies=[Depends(require_admin)])
    def update_employee(
        emp_id: str,
        payload: EmployeeUpdate,
        store: AdminStore = Depends(get_store),
    ) -> dict[str, Any]:
        updates: dict[str, Any] = {}
        if payload.name is not None:
            updates["full_name"] = payload.name.strip()
        if payload.email is not None:
            updates["email"] = payload.email.strip().lower()
        if payload.role is not None:
            updates["role"] = payload.role.strip()
        if payload.accessLevel is not None and payload.accessLevel in ("Admin", "Editor", "Viewer"):
            updates["access_level"] = payload.accessLevel
        if payload.department is not None:
            updates["department"] = payload.department.strip()
        if payload.status is not None:
            updates["is_active"] = payload.status.strip().lower() == "active"
        if not updates:
            raise HTTPException(status_code=400, detail="No valid fields to update")
        if updates.get("is_active") is False:
            all_emps = store.list_employees_raw()
            target = next((e for e in all_emps if str(e.get("id")) == str(emp_id) or str(e.get("code") or "").lower() == str(emp_id).lower()), None)
            if target and target.get("system_role") == "admin" and target.get("is_authorised") and target.get("is_active"):
                active_admins = [e for e in all_emps if e.get("system_role") == "admin" and e.get("is_authorised") and e.get("is_active")]
                if len(active_admins) <= 1:
                    raise HTTPException(status_code=400, detail="Không thể tắt admin hoạt động cuối cùng.")
        updated = store.update_employee(emp_id, updates)
        if not updated:
            raise HTTPException(status_code=404, detail=f"Employee {emp_id} not found")
        return {"employee": map_employee_row(updated)}

    @app.delete("/api/admin/employees/{emp_id}", dependencies=[Depends(require_admin)])
    def deactivate_employee(emp_id: str, store: AdminStore = Depends(get_store)) -> dict[str, Any]:
        """Soft-deactivate employee (is_active=false); never hard-delete; protect last active admin."""
        all_emps = store.list_employees_raw()
        target = next((e for e in all_emps if str(e.get("id")) == str(emp_id) or str(e.get("code") or "").lower() == str(emp_id).lower()), None)
        if target and target.get("system_role") == "admin" and target.get("is_authorised") and target.get("is_active"):
            active_admins = [e for e in all_emps if e.get("system_role") == "admin" and e.get("is_authorised") and e.get("is_active")]
            if len(active_admins) <= 1:
                raise HTTPException(status_code=400, detail="Không thể tắt admin hoạt động cuối cùng.")
        updated = store.update_employee(emp_id, {"is_active": False})
        if not updated:
            raise HTTPException(status_code=404, detail=f"Employee {emp_id} not found")
        return {"deactivated": emp_id, "employee": map_employee_row(updated)}

    return app


app = create_admin_app()

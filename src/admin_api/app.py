"""FastAPI Admin Backend connected to Supabase + Neo4j (row-level DML only, no ALTER TABLE)."""
from __future__ import annotations

import os
import re
import unicodedata
from pathlib import Path
from typing import Any, Optional

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")


def fold_vi(text: str) -> str:
    """Fold Vietnamese accents and lowercase for accent-insensitive search."""
    s = unicodedata.normalize("NFD", str(text or "").lower())
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    return s.replace("đ", "d")


def map_document_row(row: dict[str, Any]) -> dict[str, Any]:
    """Normalize a vbpl_documents row to the Admin Dashboard contract."""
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
        "scopeStatus": row.get("scope_status") or "",
    }


def _get_supabase():
    from supabase import create_client
    url = os.getenv("SUPABASE_URL", "")
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_KEY", "")
    if not url or not key:
        raise HTTPException(status_code=503, detail="Supabase credentials not configured in .env")
    return create_client(url, key)


def _sync_neo4j_node(doc_id: str, doc: Optional[dict[str, Any]], delete: bool = False) -> dict[str, Any]:
    """Best-effort single-node sync to Neo4j. Never fails the request if Neo4j is offline."""
    uri = os.getenv("NEO4J_URI", "")
    user = os.getenv("NEO4J_USER", "neo4j")
    password = os.getenv("NEO4J_PASSWORD", "")
    if not uri or not password:
        return {"available": False, "synced": False, "reason": "neo4j_not_configured"}
    try:
        from neo4j import GraphDatabase
        with GraphDatabase.driver(uri, auth=(user, password), connection_timeout=2.0) as driver:
            with driver.session() as session:
                if delete:
                    session.run(
                        "MATCH (d:LegalDocument {vbpl_id: $vid}) DETACH DELETE d",
                        vid=doc_id,
                    )
                else:
                    session.run(
                        "MERGE (d:LegalDocument {vbpl_id: $vid}) "
                        "SET d.so_ky_hieu = $sym, d.title = $title, d.doc_type = $dtype, "
                        "d.issuing_agency = $agency, d.tinh_trang_hieu_luc = $status",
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


def _invalidate_slack_cache() -> bool:
    """Best-effort SlackBot reply cache clear without altering SlackBot behavior."""
    try:
        from src.bot.slack_bot import clear_reply_cache
        clear_reply_cache()
        return True
    except Exception:
        return False


def suggest_documents_from_rows(rows: list[dict[str, Any]], q: str, limit: int = 6) -> list[dict[str, Any]]:
    """Accent-insensitive prefix/substring typeahead matcher over document rows."""
    q_fold = fold_vi(q).strip()
    if not q_fold:
        return []
    scored: list[tuple[int, dict[str, Any]]] = []
    for row in rows:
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


def create_admin_app() -> FastAPI:
    app = FastAPI(title="VN Legal Assistant Admin API", version="1.0.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/api/admin/overview")
    def get_overview() -> dict[str, Any]:
        sb = _get_supabase()
        docs = (
            sb.table("vbpl_documents")
            .select("vbpl_id,so_ky_hieu,title,doc_type,issuing_agency,tinh_trang_hieu_luc")
            .execute()
            .data
            or []
        )
        ft_ids = {
            str(r["vbpl_id"])
            for r in (sb.table("vbpl_document_fulltexts").select("vbpl_id").execute().data or [])
            if r.get("vbpl_id") is not None
        }
        by_type: dict[str, int] = {}
        active = 0
        expired = 0
        missing_ft: list[dict[str, Any]] = []
        for d in docs:
            t = d.get("doc_type") or "Khác"
            by_type[t] = by_type.get(t, 0) + 1
            st = str(d.get("tinh_trang_hieu_luc") or "").lower()
            if "hết hiệu lực" in st:
                expired += 1
            elif "còn hiệu lực" in st:
                active += 1
            if str(d.get("vbpl_id")) not in ft_ids:
                missing_ft.append(map_document_row(d))
        return {
            "total": len(docs),
            "active": active,
            "expired": expired,
            "unknown": len(docs) - active - expired,
            "byType": by_type,
            "missingFullTextCount": len(missing_ft),
            "errorFiles": missing_ft[:50],
        }

    @app.get("/api/admin/documents/suggest")
    def suggest_documents(q: str = Query("", min_length=0), limit: int = Query(6, ge=1, le=20)) -> dict[str, Any]:
        if not q.strip():
            return {"items": []}
        sb = _get_supabase()
        rows = (
            sb.table("vbpl_documents")
            .select("vbpl_id,so_ky_hieu,title,doc_type,issuing_agency,tinh_trang_hieu_luc")
            .execute()
            .data
            or []
        )
        return {"items": suggest_documents_from_rows(rows, q=q, limit=limit)}

    @app.get("/api/admin/documents")
    def list_documents(
        q: str = "",
        type: str = "",
        status: str = "",
        agency: str = "",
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
            if tf and tf != "all" and str(r.get("doc_type") or "").lower() != tf:
                continue
            if sf and sf != "all" and sf not in str(r.get("tinh_trang_hieu_luc") or "").lower():
                continue
            if af and af != "all" and af not in str(r.get("issuing_agency") or "").lower():
                continue
            if qf and qf not in fold_vi(f"{r.get('so_ky_hieu') or ''} {r.get('title') or ''}"):
                continue
            filtered.append(map_document_row(r))
        total = len(filtered)
        start = (page - 1) * page_size
        return {
            "items": filtered[start : start + page_size],
            "total": total,
            "page": page,
            "page_size": page_size,
        }

    @app.get("/api/admin/documents/{doc_id}")
    def get_document(doc_id: str) -> dict[str, Any]:
        sb = _get_supabase()
        rows = sb.table("vbpl_documents").select("*").eq("vbpl_id", doc_id).limit(1).execute().data or []
        if not rows:
            raise HTTPException(status_code=404, detail=f"Document {doc_id} not found")
        ft_rows = (
            sb.table("vbpl_document_fulltexts")
            .select("normalized_text,normalized_sha256,updated_at")
            .eq("vbpl_id", doc_id)
            .limit(1)
            .execute()
            .data
            or []
        )
        out = map_document_row(rows[0])
        out["content"] = ft_rows[0].get("normalized_text") if ft_rows else ""
        out["contentSha256"] = ft_rows[0].get("normalized_sha256") if ft_rows else None
        return out

    @app.get("/api/admin/documents/{doc_id}/graph")
    def get_document_graph(doc_id: str) -> dict[str, Any]:
        uri = os.getenv("NEO4J_URI", "")
        user = os.getenv("NEO4J_USER", "neo4j")
        password = os.getenv("NEO4J_PASSWORD", "")
        if not uri or not password:
            return {"available": False, "nodes": [], "edges": [], "reason": "neo4j_not_configured"}
        try:
            from neo4j import GraphDatabase
            with GraphDatabase.driver(uri, auth=(user, password), connection_timeout=2.0) as driver:
                with driver.session() as session:
                    recs = list(
                        session.run(
                            "MATCH (d:LegalDocument {vbpl_id: $vid})-[r]-(n) "
                            "RETURN d.vbpl_id AS src, type(r) AS rel, n.vbpl_id AS dst, n.so_ky_hieu AS dst_sym, n.title AS dst_title LIMIT 30",
                            vid=doc_id,
                        )
                    )
            nodes = {doc_id: {"id": doc_id}}
            edges = []
            for rec in recs:
                dst = str(rec["dst"] or "")
                if dst:
                    nodes[dst] = {"id": dst, "docNo": rec["dst_sym"] or "", "title": rec["dst_title"] or ""}
                    edges.append({"source": doc_id, "target": dst, "type": rec["rel"]})
            return {"available": True, "nodes": list(nodes.values()), "edges": edges}
        except Exception as exc:
            return {"available": False, "nodes": [], "edges": [], "reason": str(exc)}

    @app.post("/api/admin/documents", status_code=201)
    def create_document(payload: DocumentCreate) -> dict[str, Any]:
        sb = _get_supabase()
        data = {k: v for k, v in payload.model_dump().items() if v is not None}
        res = sb.table("vbpl_documents").insert(data).execute()
        row = res.data[0] if res.data else data
        neo = _sync_neo4j_node(payload.vbpl_id, row, delete=False)
        cache_ok = _invalidate_slack_cache()
        return {"document": map_document_row(row), "supabase": True, "neo4j": neo, "cache_invalidated": cache_ok}

    @app.patch("/api/admin/documents/{doc_id}")
    def update_document(doc_id: str, payload: DocumentUpdate) -> dict[str, Any]:
        sb = _get_supabase()
        updates = {k: v for k, v in payload.model_dump().items() if v is not None}
        if not updates:
            raise HTTPException(status_code=400, detail="No fields provided to update")
        res = sb.table("vbpl_documents").update(updates).eq("vbpl_id", doc_id).execute()
        if not res.data:
            raise HTTPException(status_code=404, detail=f"Document {doc_id} not found")
        row = res.data[0]
        neo = _sync_neo4j_node(doc_id, row, delete=False)
        cache_ok = _invalidate_slack_cache()
        return {"document": map_document_row(row), "supabase": True, "neo4j": neo, "cache_invalidated": cache_ok}

    @app.delete("/api/admin/documents/{doc_id}")
    def delete_document(doc_id: str) -> dict[str, Any]:
        sb = _get_supabase()
        res = sb.table("vbpl_documents").delete().eq("vbpl_id", doc_id).execute()
        if not res.data:
            raise HTTPException(status_code=404, detail=f"Document {doc_id} not found")
        neo = _sync_neo4j_node(doc_id, None, delete=True)
        cache_ok = _invalidate_slack_cache()
        return {"deleted": doc_id, "supabase": True, "neo4j": neo, "cache_invalidated": cache_ok}

    return app


app = create_admin_app()

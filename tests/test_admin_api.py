"""Unit tests for Phase 1 Admin Backend API (mocked Supabase & Neo4j; zero real DB writes)."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import src.admin_api.app as admin_mod
from src.admin_api.app import create_admin_app, fold_vi, suggest_documents_from_rows


class _FakeQuery:
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self._rows = list(rows)
        self._payload: Any = None
        self._op = "select"

    def select(self, *a: Any, **kw: Any) -> "_FakeQuery":
        self._op = "select"
        return self

    def eq(self, field: str, val: Any) -> "_FakeQuery":
        self._rows = [r for r in self._rows if str(r.get(field)) == str(val)]
        return self

    def in_(self, field: str, vals: list[Any]) -> "_FakeQuery":
        s = {str(v) for v in vals}
        self._rows = [r for r in self._rows if str(r.get(field)) in s]
        return self

    def limit(self, n: int) -> "_FakeQuery":
        self._rows = self._rows[:n]
        return self

    def insert(self, data: dict[str, Any]) -> "_FakeQuery":
        self._op = "insert"
        self._payload = data
        return self

    def update(self, data: dict[str, Any]) -> "_FakeQuery":
        self._op = "update"
        self._payload = data
        return self

    def execute(self) -> Any:
        class _Res:
            def __init__(self, d: list[dict[str, Any]]) -> None:
                self.data = d

        if self._op == "insert":
            return _Res([self._payload])
        if self._op == "update":
            updated = [{**r, **self._payload} for r in self._rows]
            return _Res(updated)
        return _Res(self._rows)


class _FakeSupabase:
    def __init__(self, docs: list[dict[str, Any]], fulltexts: list[dict[str, Any]]) -> None:
        self._docs = docs
        self._fts = fulltexts

    def table(self, name: str) -> _FakeQuery:
        if name == "vbpl_documents":
            return _FakeQuery(self._docs)
        if name == "vbpl_document_fulltexts":
            return _FakeQuery(self._fts)
        return _FakeQuery([])


SAMPLE_DOCS = [
    {
        "vbpl_id": "179252",
        "so_ky_hieu": "91/2025/QH15",
        "title": "Luật Bảo vệ dữ liệu cá nhân",
        "doc_type": "Luật",
        "issuing_agency": "Quốc hội",
        "tinh_trang_hieu_luc": "Còn hiệu lực",
        "scope_status": "in_scope",
    },
    {
        "vbpl_id": "187276",
        "so_ky_hieu": "356/2025/NĐ-CP",
        "title": "Nghị định quy định chi tiết Luật Bảo vệ dữ liệu cá nhân",
        "doc_type": "Nghị định",
        "issuing_agency": "Chính phủ",
        "tinh_trang_hieu_luc": "Còn hiệu lực",
        "scope_status": "removed",
    },
]
SAMPLE_FTS = [{"vbpl_id": "179252", "normalized_text": "Toàn văn Luật 91/2025/QH15", "normalized_sha256": "abc"}]


def test_fold_vi_and_accent_insensitive_suggest_skips_removed() -> None:
    assert fold_vi("Bảo vệ dữ liệu cá nhân") == "bao ve du lieu ca nhan"
    items = suggest_documents_from_rows(SAMPLE_DOCS, "bao ve du lieu", limit=6)
    assert len(items) == 1
    assert items[0]["docNo"] == "91/2025/QH15"
    assert items[0]["matchField"] == "title"


def test_admin_overview_and_include_deleted(monkeypatch) -> None:
    monkeypatch.setenv("ADMIN_API_TOKEN", "test-secret-token")
    monkeypatch.setattr(admin_mod, "_get_supabase", lambda: _FakeSupabase(SAMPLE_DOCS, SAMPLE_FTS))
    client = TestClient(create_admin_app())
    hdr = {"X-Admin-Token": "test-secret-token"}
    ov = client.get("/api/admin/overview", headers=hdr)
    assert ov.status_code == 200
    assert ov.json()["total"] == 1
    assert ov.json()["deletedCount"] == 1

    active_only = client.get("/api/admin/documents?q=bao+ve", headers=hdr)
    assert active_only.json()["total"] == 1
    with_del = client.get("/api/admin/documents?q=bao+ve&include_deleted=true", headers=hdr)
    assert with_del.json()["total"] == 2


def test_admin_auth_fail_closed(monkeypatch) -> None:
    monkeypatch.setattr(admin_mod, "_get_supabase", lambda: _FakeSupabase(SAMPLE_DOCS, SAMPLE_FTS))
    monkeypatch.delenv("ADMIN_API_TOKEN", raising=False)
    client = TestClient(create_admin_app())
    r_unset = client.delete("/api/admin/documents/179252")
    assert r_unset.status_code in (401, 403)

    monkeypatch.setenv("ADMIN_API_TOKEN", "test-secret-token")
    r_missing = client.delete("/api/admin/documents/179252")
    assert r_missing.status_code == 401
    r_wrong = client.delete("/api/admin/documents/179252", headers={"X-Admin-Token": "wrong"})
    assert r_wrong.status_code == 401


def test_admin_soft_delete_restore_and_kb_version(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(admin_mod, "_get_supabase", lambda: _FakeSupabase(SAMPLE_DOCS, SAMPLE_FTS))
    monkeypatch.setattr(admin_mod, "_sync_neo4j_node", lambda doc_id, doc, delete=False: {"available": True, "synced": True})
    monkeypatch.setattr(admin_mod, "CACHE_SIGNAL_PATH", tmp_path / "cache_invalidation.json")
    monkeypatch.setattr(admin_mod, "VERSIONS_DIR", tmp_path / "versions")
    monkeypatch.setenv("ADMIN_API_TOKEN", "test-secret-token")
    client = TestClient(create_admin_app())
    hdrs = {"X-Admin-Token": "test-secret-token"}

    r_del = client.delete("/api/admin/documents/179252", headers=hdrs)
    assert r_del.status_code == 200
    assert r_del.json()["recoverable"] is True
    assert r_del.json()["reindex_status"] == "queued"
    assert r_del.json()["cache_invalidation"]["kb_version"] == 1

    r_res = client.post("/api/admin/documents/179252/restore", headers=hdrs)
    assert r_res.status_code == 200
    assert r_res.json()["restored"] == "179252"
    assert r_res.json()["cache_invalidation"]["kb_version"] == 2

    sig = json.loads((tmp_path / "cache_invalidation.json").read_text(encoding="utf-8"))
    assert sig["kb_version"] == 2


def test_slack_cache_bypasses_and_clears_on_kb_version_change(monkeypatch, tmp_path: Path) -> None:
    import src.bot.slack_bot as sb

    sig_path = tmp_path / "cache_invalidation.json"
    sig_path.write_text(json.dumps({"kb_version": 1}), encoding="utf-8")
    monkeypatch.setattr(sb, "CACHE_SIGNAL_PATH", sig_path)
    monkeypatch.setattr(sb, "_LAST_KB_VERSION", 1)
    sb.clear_reply_cache()
    key = sb._make_cache_key("quyền tác giả")
    sb._set_cached_parts(key, ["cũ"])
    assert sb._get_cached_parts(key) == ["cũ"]

    # Admin API bumps kb_version in another process
    sig_path.write_text(json.dumps({"kb_version": 2}), encoding="utf-8")
    assert sb._get_cached_parts(key) is None


def test_reindex_worker_completed_and_failed_states(tmp_path: Path) -> None:
    from src.admin_api.reindex_worker import enqueue_reindex_job, get_reindex_job, process_reindex_job

    jp = tmp_path / "jobs.json"
    q = enqueue_reindex_job("179252", path=jp)
    assert q["status"] == "queued"

    ok = process_reindex_job(
        "179252",
        "Nội dung mẫu Điều 1.",
        embed_fn=lambda chunks: [[0.1, 0.2] for _ in chunks],
        path=jp,
    )
    assert ok["status"] == "completed"
    assert ok["chunks"] == 1
    assert get_reindex_job("179252", path=jp)["status"] == "completed"

    def _boom(chunks: list[str]) -> list[list[float]]:
        raise RuntimeError("embed service down")

    bad = process_reindex_job("187276", "Nội dung lỗi.", embed_fn=_boom, path=jp)
    assert bad["status"] == "failed"
    assert "embed service down" in (bad["error"] or "")


def test_graph_neo4j_success_fallback_empty_and_not_found(monkeypatch) -> None:
    from src.admin_api import app as admin_app

    docs = [
        {"vbpl_id": "179252", "so_ky_hieu": "91/2025/QH15", "title": "Luật Bảo vệ dữ liệu cá nhân", "doc_type": "Luật"},
        {"vbpl_id": "187276", "so_ky_hieu": "356/2025/NĐ-CP", "title": "Nghị định hướng dẫn", "doc_type": "Nghị định"},
        {"vbpl_id": "999999", "so_ky_hieu": "01/2025/TT-BCT", "title": "Thông tư độc lập", "doc_type": "Thông tư"},
    ]
    rels = [
        {"source_vbpl_id": "187276", "target_vbpl_id": "179252", "relation_type": "guides"},
    ]

    class _GraphFakeSB:
        def table(self, name: str) -> _FakeQuery:
            if name == "vbpl_documents":
                return _FakeQuery(docs)
            if name == "vbpl_graph_relations":
                return _FakeQuery(rels)
            return _FakeQuery([])

    monkeypatch.setattr(admin_mod, "_get_supabase", lambda: _GraphFakeSB())
    client = TestClient(create_admin_app())

    # 1. Neo4j success
    monkeypatch.setattr(
        admin_app,
        "_query_neo4j_graph",
        lambda doc_id: {
            "nodes": [{"id": "179252"}, {"id": "187276", "docNo": "356/2025/NĐ-CP", "title": "Nghị định hướng dẫn"}],
            "edges": [{"source": "179252", "target": "187276", "type": "guides"}],
        },
    )
    monkeypatch.setenv("ADMIN_API_TOKEN", "test-secret-token")
    hdr = {"X-Admin-Token": "test-secret-token"}
    r_ok = client.get("/api/admin/documents/179252/graph", headers=hdr)
    assert r_ok.status_code == 200
    body = r_ok.json()
    assert body["available"] is True
    assert body["source"] == "neo4j"
    assert body["fallback"] is False
    assert len(body["edges"]) == 1

    # 2. Neo4j failure -> Supabase fallback
    def _neo_down(_doc_id: str):
        raise RuntimeError("Unable to retrieve routing information")

    monkeypatch.setattr(admin_app, "_query_neo4j_graph", _neo_down)
    r_fb = client.get("/api/admin/documents/179252/graph", headers=hdr)
    assert r_fb.status_code == 200
    fb = r_fb.json()
    assert fb["available"] is True
    assert fb["source"] == "supabase_fallback"
    assert fb["fallback"] is True
    assert "routing" in (fb.get("reason") or "")
    assert len(fb["edges"]) == 1
    assert fb["edges"][0]["target"] == "187276"

    # 3. Document with no relations
    r_empty = client.get("/api/admin/documents/999999/graph", headers=hdr)
    assert r_empty.status_code == 200
    assert r_empty.json()["edges"] == []

    # 4. Non-existent document
    r_404 = client.get("/api/admin/documents/does-not-exist/graph", headers=hdr)
    assert r_404.status_code == 404


def test_list_and_suggest_include_relation_counts_and_filter(monkeypatch) -> None:
    from src.admin_api import app as admin_app

    docs = [
        {"vbpl_id": "179252", "so_ky_hieu": "91/2025/QH15", "title": "Luật Bảo vệ dữ liệu cá nhân", "doc_type": "Luật"},
        {"vbpl_id": "187276", "so_ky_hieu": "356/2025/NĐ-CP", "title": "Nghị định hướng dẫn", "doc_type": "Nghị định"},
        {"vbpl_id": "999999", "so_ky_hieu": "01/2025/TT-BCT", "title": "Thông tư độc lập", "doc_type": "Thông tư"},
    ]
    rels = [
        {"source_vbpl_id": "187276", "target_vbpl_id": "179252", "relation_type": "guides"},
    ]

    class _RelFakeSB:
        def table(self, name: str) -> _FakeQuery:
            if name == "vbpl_documents":
                return _FakeQuery(docs)
            if name == "vbpl_graph_relations":
                return _FakeQuery(rels)
            return _FakeQuery([])

    monkeypatch.setattr(admin_mod, "_get_supabase", lambda: _RelFakeSB())
    client = TestClient(create_admin_app())

    # Neo4j error -> fallback to Supabase relation counts
    monkeypatch.setattr(admin_app, "_query_neo4j_relation_counts", lambda _ids: (_ for _ in ()).throw(RuntimeError("neo4j down")))

    monkeypatch.setenv("ADMIN_API_TOKEN", "test-secret-token")
    hdr = {"X-Admin-Token": "test-secret-token"}
    r_all = client.get("/api/admin/documents?page_size=10", headers=hdr)
    assert r_all.status_code == 200
    body = r_all.json()
    assert body["relationSource"] == "supabase_fallback"
    assert body["relationFallback"] is True
    by_id = {it["id"]: it["relationCount"] for it in body["items"]}
    assert by_id["179252"] == 1
    assert by_id["187276"] == 1
    assert by_id["999999"] == 0

    # Filter has_relations=true
    r_only = client.get("/api/admin/documents?has_relations=true", headers=hdr)
    assert r_only.status_code == 200
    ids_only = {it["id"] for it in r_only.json()["items"]}
    assert ids_only == {"179252", "187276"}

    # Suggest also includes relationCount
    r_sug = client.get("/api/admin/documents/suggest?q=91/2025", headers=hdr)
    assert r_sug.status_code == 200
    assert r_sug.json()["items"][0]["relationCount"] == 1


def test_sanitize_html_and_versioned_content_update(monkeypatch, tmp_path: Path) -> None:
    from src.admin_api.app import sanitize_html

    dirty = '<p><b>Điều 1</b> <script>alert(1)</script><i onclick="evil()">nghiêng</i></p>'
    cleaned = sanitize_html(dirty)
    assert "<b>Điều 1</b>" in cleaned
    assert "<i>nghiêng</i>" in cleaned
    assert "<script" not in cleaned.lower()
    assert "onclick" not in cleaned.lower()

    docs = [{"vbpl_id": "179252", "so_ky_hieu": "91/2025/QH15", "title": "Luật", "doc_type": "Luật"}]
    fts = [{"vbpl_id": "179252", "normalized_text": "Cũ", "normalized_sha256": "0"}]

    class _ContentFakeSB:
        def table(self, name: str) -> _FakeQuery:
            if name == "vbpl_documents":
                return _FakeQuery(docs)
            if name == "vbpl_document_fulltexts":
                return _FakeQuery(fts)
            return _FakeQuery([])

    monkeypatch.setenv("ADMIN_API_TOKEN", "secret-test-token")
    monkeypatch.setattr(admin_mod, "_get_supabase", lambda: _ContentFakeSB())
    monkeypatch.setattr(admin_mod, "VERSIONS_DIR", tmp_path / "versions")
    monkeypatch.setattr(admin_mod, "CACHE_SIGNAL_PATH", tmp_path / "cache.json")
    monkeypatch.setattr(admin_mod, "_sync_neo4j_node", lambda *_a, **_kw: {"available": True, "synced": True})

    client = TestClient(create_admin_app())
    # Unauthenticated -> 401/403
    r_unauth = client.put("/api/admin/documents/179252/content", json={"content": "<p>Mới</p>"})
    assert r_unauth.status_code in (401, 403)

    # Authenticated -> sanitized + versioned + reindex queued
    r_ok = client.put(
        "/api/admin/documents/179252/content",
        headers={"X-Admin-Token": "secret-test-token"},
        json={"content": dirty, "summary": "Sửa thử"},
    )
    assert r_ok.status_code == 200
    body = r_ok.json()
    assert body["version_recorded"] is True
    assert body["reindex_status"] == "queued"
    assert "<script" not in body["content"].lower()
    assert "<b>" not in body["plain_text"].lower()
    assert "<i>" not in body["plain_text"].lower()
    assert "Điều 1" in body["plain_text"]
    assert "nghiêng" in body["plain_text"]
    assert body["cache_invalidation"]["kb_version"] == 1


def test_fulltext_auth_and_pending_verification_gate(monkeypatch, tmp_path: Path) -> None:
    docs = [{"vbpl_id": "179252", "so_ky_hieu": "91/2025/QH15", "title": "Luật", "doc_type": "Luật", "scope_status": "in_scope"}]

    class _GateFakeSB:
        def table(self, name: str) -> _FakeQuery:
            if name == "vbpl_documents":
                return _FakeQuery(docs)
            return _FakeQuery([])

    monkeypatch.setenv("ADMIN_API_TOKEN", "secret-gate-token")
    monkeypatch.setattr(admin_mod, "_get_supabase", lambda: _GateFakeSB())
    monkeypatch.setattr(admin_mod, "VERSIONS_DIR", tmp_path / "versions")
    monkeypatch.setattr(admin_mod, "CACHE_SIGNAL_PATH", tmp_path / "cache.json")
    monkeypatch.setattr(admin_mod, "_sync_neo4j_node", lambda *_a, **_kw: {"available": True, "synced": True})

    client = TestClient(create_admin_app())
    # 1. GET fulltext requires admin auth
    assert client.get("/api/admin/documents/179252").status_code in (401, 403)
    assert client.get("/api/admin/documents/179252", headers={"X-Admin-Token": "wrong"}).status_code in (401, 403)
    assert client.get("/api/admin/documents/179252", headers={"X-Admin-Token": "secret-gate-token"}).status_code == 200

    # 2. Newly created doc starts in pending_verification (not in_scope)
    r_create = client.post(
        "/api/admin/documents",
        headers={"X-Admin-Token": "secret-gate-token"},
        json={"vbpl_id": "test-gate-01", "so_ky_hieu": "TEST-01", "title": "Văn bản thử"},
    )
    assert r_create.status_code == 201
    assert r_create.json()["document"]["scopeStatus"] == "pending_verification"

    # 3. Restored doc also enters pending_verification until re-verified
    r_res = client.post("/api/admin/documents/179252/restore", headers={"X-Admin-Token": "secret-gate-token"})
    assert r_res.status_code == 200
    assert r_res.json()["document"]["scopeStatus"] == "pending_verification"

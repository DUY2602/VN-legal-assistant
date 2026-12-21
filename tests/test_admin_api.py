"""Unit tests for Phase 1 Admin Backend API (mocked Supabase & Neo4j; zero real DB writes)."""
from __future__ import annotations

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

    def delete(self) -> "_FakeQuery":
        self._op = "delete"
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
        if self._op == "delete":
            return _Res(self._rows)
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
    },
    {
        "vbpl_id": "187276",
        "so_ky_hieu": "356/2025/NĐ-CP",
        "title": "Nghị định quy định chi tiết Luật Bảo vệ dữ liệu cá nhân",
        "doc_type": "Nghị định",
        "issuing_agency": "Chính phủ",
        "tinh_trang_hieu_luc": "Còn hiệu lực",
    },
]
SAMPLE_FTS = [{"vbpl_id": "179252", "normalized_text": "Toàn văn Luật 91/2025/QH15", "normalized_sha256": "abc"}]


def test_fold_vi_and_accent_insensitive_suggest() -> None:
    assert fold_vi("Bảo vệ dữ liệu cá nhân") == "bao ve du lieu ca nhan"
    items = suggest_documents_from_rows(SAMPLE_DOCS, "bao ve du lieu", limit=6)
    assert len(items) == 2
    assert items[0]["matchField"] == "title"
    by_code = suggest_documents_from_rows(SAMPLE_DOCS, "91/2025", limit=6)
    assert by_code[0]["docNo"] == "91/2025/QH15"
    assert by_code[0]["matchField"] == "docNo"


def test_admin_overview_and_documents_list(monkeypatch) -> None:
    monkeypatch.setattr(admin_mod, "_get_supabase", lambda: _FakeSupabase(SAMPLE_DOCS, SAMPLE_FTS))
    client = TestClient(create_admin_app())
    ov = client.get("/api/admin/overview")
    assert ov.status_code == 200
    assert ov.json()["total"] == 2
    assert ov.json()["missingFullTextCount"] == 1

    lst = client.get("/api/admin/documents?q=bao+ve&page=1&page_size=10")
    assert lst.status_code == 200
    assert lst.json()["total"] == 2

    det = client.get("/api/admin/documents/179252")
    assert det.status_code == 200
    assert "Toàn văn" in det.json()["content"]


def test_admin_crud_mocked_supabase_and_neo4j(monkeypatch) -> None:
    monkeypatch.setattr(admin_mod, "_get_supabase", lambda: _FakeSupabase(SAMPLE_DOCS, SAMPLE_FTS))
    monkeypatch.setattr(admin_mod, "_sync_neo4j_node", lambda doc_id, doc, delete=False: {"available": True, "synced": True})
    monkeypatch.setattr(admin_mod, "_invalidate_slack_cache", lambda: True)
    client = TestClient(create_admin_app())

    r_post = client.post(
        "/api/admin/documents",
        json={"vbpl_id": "999999", "so_ky_hieu": "01/2026/TT-TEST", "title": "Thông tư test"},
    )
    assert r_post.status_code == 201
    assert r_post.json()["supabase"] is True
    assert r_post.json()["neo4j"]["synced"] is True
    assert r_post.json()["cache_invalidated"] is True

    r_patch = client.patch("/api/admin/documents/179252", json={"tinh_trang_hieu_luc": "Hết hiệu lực một phần"})
    assert r_patch.status_code == 200
    assert r_patch.json()["document"]["status"] == "Hết hiệu lực một phần"

    r_del = client.delete("/api/admin/documents/179252")
    assert r_del.status_code == 200
    assert r_del.json()["deleted"] == "179252"

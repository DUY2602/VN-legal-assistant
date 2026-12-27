"""Mocked unit tests for Admin Dashboard v2 tables: seed mapping, policies, employees, edit versions, auth."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.seed_admin_v2 import build_employee_rows, build_policy_rows, md_to_safe_html
import src.admin_api.app as admin_app_mod


class _FakeResult:
    def __init__(self, data: list[dict[str, Any]]):
        self.data = data


class _FakeTable:
    def __init__(self, store: dict[str, list[dict[str, Any]]], name: str):
        self._store = store
        self._name = name
        self._filters: list[tuple[str, Any]] = []
        self._op = "select"
        self._payload: Any = None
        self._limit: int | None = None
        self._order_col: str | None = None
        self._order_desc = False

    def select(self, *_args: Any) -> "_FakeTable":
        self._op = "select"
        return self

    def insert(self, payload: dict[str, Any]) -> "_FakeTable":
        self._op = "insert"
        self._payload = dict(payload)
        return self

    def update(self, payload: dict[str, Any]) -> "_FakeTable":
        self._op = "update"
        self._payload = dict(payload)
        return self

    def eq(self, col: str, val: Any) -> "_FakeTable":
        self._filters.append((col, val))
        return self

    def order(self, col: str, desc: bool = False) -> "_FakeTable":
        self._order_col = col
        self._order_desc = desc
        return self

    def limit(self, n: int) -> "_FakeTable":
        self._limit = n
        return self

    def execute(self) -> _FakeResult:
        rows = self._store.setdefault(self._name, [])
        if self._op == "insert":
            rec = {"id": len(rows) + 1, **self._payload}
            rows.append(rec)
            return _FakeResult([rec])
        matched = [
            r for r in rows if all(str(r.get(c)) == str(v) for c, v in self._filters)
        ]
        if self._op == "update":
            for r in matched:
                r.update(self._payload)
            return _FakeResult(list(matched))
        out = list(matched)
        if self._order_col:
            out.sort(key=lambda r: r.get(self._order_col) or "", reverse=self._order_desc)
        if self._limit is not None:
            out = out[: self._limit]
        return _FakeResult(out)


class _FakeSB:
    def __init__(self, store: dict[str, list[dict[str, Any]]]):
        self._store = store

    def table(self, name: str) -> _FakeTable:
        return _FakeTable(self._store, name)


def test_seed_builders_load_50_policies_and_8_employees_safely() -> None:
    policies = build_policy_rows()
    assert len(policies) == 50
    assert all(p["code"] and p["content_text"] and p["content_sha256"] for p in policies)
    assert all(p["scope_status"] == "in_scope" for p in policies)

    html_out = md_to_safe_html("# Title\n<script>alert(1)</script>\n1. Item one")
    assert "<script>" not in html_out
    assert "&lt;script&gt;" in html_out
    assert "<li>Item one</li>" in html_out

    employees = build_employee_rows()
    assert len(employees) == 8
    assert sum(1 for e in employees if e["is_active"]) == 7
    assert all("password" not in e for e in employees)


def test_policies_employees_versions_crud_and_auth(monkeypatch: Any) -> None:
    store: dict[str, list[dict[str, Any]]] = {
        "vbpl_documents": [{"vbpl_id": "d1", "so_ky_hieu": "91/2025/QH15", "title": "Luật", "scope_status": "in_scope"}],
        "vbpl_document_fulltexts": [{"vbpl_id": "d1", "normalized_text": "old", "normalized_sha256": "0" * 64}],
        "vbpl_document_edit_versions": [],
        "internal_policies": [],
        "admin_employees": [],
    }
    monkeypatch.setenv("ADMIN_API_TOKEN", "secret-test-token")
    monkeypatch.setattr(admin_app_mod, "_get_supabase", lambda: _FakeSB(store))
    monkeypatch.setattr(admin_app_mod, "_sync_neo4j_node", lambda *_a, **_kw: {"ok": True})
    monkeypatch.setattr(admin_app_mod, "bump_kb_version", lambda doc_id: {"kb_version": 2, "doc_id": doc_id})

    client = TestClient(admin_app_mod.create_admin_app())
    hdr = {"X-Admin-Token": "secret-test-token"}

    # Auth fail-closed on write endpoints
    assert client.post("/api/admin/policies", json={"code": "POL-99", "title": "X"}).status_code == 401
    assert client.post("/api/admin/employees", json={"empCode": "NV-999", "name": "A", "email": "a@b.com"}).status_code == 401

    # Policies CRUD + soft-delete + restore
    r_p = client.post("/api/admin/policies", json={"code": "POL-99", "title": "Chính sách thử", "status": "Approved", "content": "<p>Safe</p><script>x</script>"}, headers=hdr)
    assert r_p.status_code == 200
    assert "<script>" not in r_p.json()["policy"]["content"]
    assert client.get("/api/admin/policies", headers=hdr).json()["total"] == 1
    assert client.delete("/api/admin/policies/POL-99", headers=hdr).status_code == 200
    assert client.get("/api/admin/policies", headers=hdr).json()["total"] == 0
    assert client.get("/api/admin/policies?include_deleted=true", headers=hdr).json()["total"] == 1
    assert client.post("/api/admin/policies/POL-99/restore", headers=hdr).status_code == 200
    assert client.get("/api/admin/policies", headers=hdr).json()["total"] == 1

    # Employees CRUD + soft-deactivate
    r_e = client.post("/api/admin/employees", json={"empCode": "NV-099", "name": "Test User", "email": "t@k.com", "department": "QA", "accessLevel": "Editor"}, headers=hdr)
    assert r_e.status_code == 200
    assert client.delete("/api/admin/employees/NV-099", headers=hdr).json()["employee"]["status"] == "Inactive"
    assert client.get("/api/admin/employees?include_inactive=false", headers=hdr).json()["total"] == 0
    assert client.get("/api/admin/employees?include_inactive=true", headers=hdr).json()["total"] == 1

    # Version history recorded & listed from vbpl_document_edit_versions
    r_v = client.put("/api/admin/documents/d1/content", json={"content": "<p>Updated text</p>", "summary": "Sửa thử", "editor": "admin"}, headers=hdr)
    assert r_v.status_code == 200
    assert r_v.json()["version"]["version_number"] == 1
    vers = client.get("/api/admin/documents/d1/versions", headers=hdr).json()
    assert vers["total"] == 1
    assert vers["items"][0]["summary"] == "Sửa thử"

    # Overview includes live policies & employees counts
    ov = client.get("/api/admin/overview", headers=hdr).json()
    assert ov["policiesCount"] == 1
    assert ov["policiesApproved"] == 1
    assert ov["employeesCount"] == 1
    assert ov["employeesActive"] == 0

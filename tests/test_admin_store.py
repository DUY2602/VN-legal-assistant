"""Tests for the AdminStore seam using InMemoryAdminStore (zero PostgREST mocking)."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import src.admin_api.app as admin_app_mod
from src.admin_api.store import InMemoryAdminStore


def test_in_memory_admin_store_versions_policies_employees() -> None:
    store = InMemoryAdminStore(
        documents=[{"vbpl_id": "d1", "so_ky_hieu": "91/2025/QH15", "title": "Luật", "scope_status": "in_scope"}],
        fulltexts=[{"vbpl_id": "d1", "normalized_text": "old", "normalized_sha256": "0" * 64}],
    )
    v1 = store.insert_edit_version("d1", "<p>v1</p>", "v1", "a" * 64, "Sửa 1", "admin")
    v2 = store.insert_edit_version("d1", "<p>v2</p>", "v2", "b" * 64, "Sửa 2", "admin")
    assert v1["version_number"] == 1
    assert v2["version_number"] == 2
    assert [v["version_number"] for v in store.list_edit_versions("d1")] == [2, 1]

    store.insert_policy({"code": "POL-1", "title": "Policy 1", "scope_status": "in_scope", "status": "Approved"})
    assert store.get_policy_raw("POL-1")["title"] == "Policy 1"
    store.update_policy("POL-1", {"scope_status": "removed"})
    assert store.get_policy_raw("1")["scope_status"] == "removed"

    store.insert_employee({"code": "NV-1", "full_name": "A", "email": "a@k.com", "is_active": True})
    store.update_employee("NV-1", {"is_active": False})
    assert store.list_employees_raw()[0]["is_active"] is False


def test_app_dependency_override_uses_in_memory_store(monkeypatch: Any) -> None:
    store = InMemoryAdminStore(
        documents=[{"vbpl_id": "d1", "so_ky_hieu": "91/2025/QH15", "title": "Luật", "scope_status": "in_scope"}],
        fulltexts=[{"vbpl_id": "d1", "normalized_text": "toàn văn thử", "normalized_sha256": "0" * 64}],
        policies=[{"id": 1, "code": "POL-1", "title": "Policy 1", "scope_status": "in_scope", "status": "Approved"}],
        employees=[{"id": 1, "code": "NV-1", "full_name": "A", "email": "a@k.com", "is_active": True}],
    )
    monkeypatch.setenv("ADMIN_API_TOKEN", "tok-test")
    app = admin_app_mod.create_admin_app()
    app.dependency_overrides[admin_app_mod.get_store] = lambda: store

    client = TestClient(app)
    hdr = {"X-Admin-Token": "tok-test"}
    assert client.get("/api/admin/overview").status_code == 401
    ov = client.get("/api/admin/overview", headers=hdr).json()
    assert ov["total"] == 1
    assert ov["policiesCount"] == 1
    assert ov["employeesCount"] == 1
    assert ov["employeesActive"] == 1

    assert client.get("/api/admin/documents/d1").status_code == 401
    doc = client.get("/api/admin/documents/d1", headers=hdr).json()
    assert doc["content"] == "toàn văn thử"

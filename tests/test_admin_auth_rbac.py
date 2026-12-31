"""Comprehensive InMemoryAdminStore tests for Login/RBAC backend (Phần 3A)."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import src.admin_api.app as admin_app_mod
from src.admin_api.auth import sha256_hex
from src.admin_api.store import InMemoryAdminStore


def _plan_a_store() -> InMemoryAdminStore:
    return InMemoryAdminStore(
        documents=[{"vbpl_id": "d1", "so_ky_hieu": "91/2025/QH15", "title": "Luật", "scope_status": "in_scope"}],
        fulltexts=[{"vbpl_id": "d1", "normalized_text": "toàn văn", "normalized_sha256": "0" * 64}],
        policies=[{"id": 1, "code": "POL-01", "title": "Policy 1", "scope_status": "in_scope", "status": "Approved"}],
        employees=[
            {"id": 1, "code": "NV-001", "full_name": "Nguyễn Minh Anh", "email": "nv1@k.com", "department": "Legal", "role": "Head", "access_level": "Admin", "system_role": "admin", "is_authorised": True, "is_active": True},
            {"id": 2, "code": "NV-002", "full_name": "Trần Quốc Bảo", "email": "nv2@k.com", "department": "Legal", "role": "Counsel", "access_level": "Editor", "system_role": "admin", "is_authorised": True, "is_active": True},
            {"id": 3, "code": "NV-003", "full_name": "Lê Hoàng Nam", "email": "nv3@k.com", "department": "Engineering", "role": "AI Eng", "access_level": "Admin", "system_role": "user", "is_authorised": True, "is_active": True},
            {"id": 7, "code": "NV-007", "full_name": "Hoàng Gia Huy", "email": "nv7@k.com", "department": "Engineering", "role": "Dev", "access_level": "Viewer", "system_role": "user", "is_authorised": False, "is_active": False},
            {"id": 8, "code": "NV-008", "full_name": "Bùi Thanh Trúc", "email": "nv8@k.com", "department": "HR", "role": "TA", "access_level": "Viewer", "system_role": "user", "is_authorised": False, "is_active": True},
        ],
    )


def _make_client(monkeypatch: Any, store: InMemoryAdminStore, *, dev_mode: str = "0") -> TestClient:
    monkeypatch.setenv("ADMIN_API_TOKEN", "internal-secret-tok")
    monkeypatch.setenv("ADMIN_AUTH_DEV_MODE", dev_mode)
    app = admin_app_mod.create_admin_app()
    app.dependency_overrides[admin_app_mod.get_store] = lambda: store
    return TestClient(app)


def test_register_rules_and_legacy_access_level_ignored(monkeypatch: Any) -> None:
    store = _plan_a_store()
    c = _make_client(monkeypatch, store)

    # Blocked employees & mismatches create NO accounts
    assert c.post("/api/auth/register", json={"code": "NV-007", "email": "nv7@k.com", "password": "Password123!"}).status_code == 400
    assert c.post("/api/auth/register", json={"code": "NV-008", "email": "nv8@k.com", "password": "Password123!"}).status_code == 400
    assert c.post("/api/auth/register", json={"code": "NV-001", "email": "wrong@k.com", "password": "Password123!"}).status_code == 400
    assert len(store.user_accounts) == 0

    # Valid admin registration
    r1 = c.post("/api/auth/register", json={"code": "NV-001", "email": "NV1@K.COM", "password": "Password123!"})
    assert r1.status_code == 200
    assert r1.json()["user"]["systemRole"] == "admin"
    assert "role" not in store.user_accounts[0]

    # Duplicate registration blocked
    assert c.post("/api/auth/register", json={"code": "NV-001", "email": "nv1@k.com", "password": "Password123!"}).status_code == 400

    # NV-003 has legacy access_level='Admin' but system_role='user' -> MUST stay 'user'!
    r3 = c.post("/api/auth/register", json={"code": "NV-003", "email": "nv3@k.com", "password": "Password123!"})
    assert r3.status_code == 200
    assert r3.json()["user"]["systemRole"] == "user"


def test_login_logout_expiry_and_rbac_enforcement(monkeypatch: Any) -> None:
    store = _plan_a_store()
    c = _make_client(monkeypatch, store)
    c.post("/api/auth/register", json={"code": "NV-001", "email": "nv1@k.com", "password": "Password123!"})
    c.post("/api/auth/register", json={"code": "NV-003", "email": "nv3@k.com", "password": "Password123!"})

    # Unauthenticated blocked
    assert c.get("/api/auth/me").status_code == 401
    assert c.get("/api/admin/overview").status_code == 401
    assert c.get("/api/admin/documents").status_code == 401
    assert c.get("/api/admin/employees").status_code == 401

    # Login user (NV-003) and admin (NV-001)
    tok_user = c.post("/api/auth/login", json={"email": "nv3@k.com", "password": "Password123!"}).json()["session_token"]
    tok_admin = c.post("/api/auth/login", json={"email": "nv1@k.com", "password": "Password123!"}).json()["session_token"]
    h_user = {"Authorization": f"Bearer {tok_user}"}
    h_admin = {"Authorization": f"Bearer {tok_admin}"}

    # Raw token is NOT stored in sessions table (only 64-hex SHA-256)
    assert all(s["token_hash"] != tok_user and len(s["token_hash"]) == 64 for s in store.sessions)

    # User can read overview, docs, policies
    assert c.get("/api/admin/overview", headers=h_user).status_code == 200
    assert c.get("/api/admin/documents", headers=h_user).status_code == 200
    assert c.get("/api/admin/policies", headers=h_user).status_code == 200

    # User gets 403 on write, employees, versions, role-audit (even if X-Admin-Token is sent too!)
    h_user_with_tok = {**h_user, "X-Admin-Token": "internal-secret-tok"}
    assert c.post("/api/admin/policies", json={"code": "POL-99", "title": "X"}, headers=h_user_with_tok).status_code == 403
    assert c.get("/api/admin/employees", headers=h_user).status_code == 403
    assert c.get("/api/admin/documents/d1/versions", headers=h_user).status_code == 403
    assert c.get("/api/admin/role-audit", headers=h_user).status_code == 403

    # Admin succeeds on write & sensitive reads
    assert c.post("/api/admin/policies", json={"code": "POL-99", "title": "Admin Policy"}, headers=h_admin).status_code == 200
    assert c.get("/api/admin/employees", headers=h_admin).status_code == 200

    # Immediate revocation: admin revokes NV-003 -> NV-003's existing session fails immediately!
    r_perm = c.put("/api/admin/employees/NV-003/permissions", json={"is_authorised": False}, headers=h_admin)
    assert r_perm.status_code == 200
    assert r_perm.json()["audit"]["actor_employee_id"] == 1
    assert r_perm.json()["audit"]["target_employee_id"] == 3
    assert c.get("/api/admin/documents", headers=h_user).status_code == 403

    # Logout revokes session
    assert c.post("/api/auth/logout", headers=h_admin).status_code == 200
    assert c.get("/api/auth/me", headers=h_admin).status_code == 401

    # Expired session rejected
    tok_exp = c.post("/api/auth/login", json={"email": "nv1@k.com", "password": "Password123!"}).json()["session_token"]
    for s in store.sessions:
        if s["token_hash"] == sha256_hex(tok_exp):
            s["expires_at"] = "2020-01-01T00:00:00+00:00"
    assert c.get("/api/auth/me", headers={"Authorization": f"Bearer {tok_exp}"}).status_code == 401


def test_last_active_admin_protection(monkeypatch: Any) -> None:
    store = _plan_a_store()
    c = _make_client(monkeypatch, store)
    c.post("/api/auth/register", json={"code": "NV-001", "email": "nv1@k.com", "password": "Password123!"})
    tok_admin = c.post("/api/auth/login", json={"email": "nv1@k.com", "password": "Password123!"}).json()["session_token"]
    h_admin = {"Authorization": f"Bearer {tok_admin}"}

    # Demoting NV-002 succeeds (NV-001 remains active admin)
    assert c.put("/api/admin/employees/NV-002/permissions", json={"system_role": "user"}, headers=h_admin).status_code == 200
    # Demoting/deactivating NV-001 (the LAST active admin) is blocked!
    assert c.put("/api/admin/employees/NV-001/permissions", json={"system_role": "user"}, headers=h_admin).status_code == 400
    assert c.put("/api/admin/employees/NV-001/permissions", json={"is_active": False}, headers=h_admin).status_code == 400


def test_forgot_reset_password_dev_mode_and_rate_limit(monkeypatch: Any) -> None:
    store = _plan_a_store()
    # Dev mode OFF -> no reset_code returned
    c_off = _make_client(monkeypatch, store, dev_mode="0")
    c_off.post("/api/auth/register", json={"code": "NV-001", "email": "nv1@k.com", "password": "OldPassword1!"})
    r_off = c_off.post("/api/auth/forgot-password", json={"email": "nv1@k.com"})
    assert r_off.status_code == 200
    assert r_off.json()["dev_mode"] is False
    assert "reset_code" not in r_off.json()

    # Dev mode ON -> returns reset_code; single-use
    c_on = _make_client(monkeypatch, store, dev_mode="1")
    r_on = c_on.post("/api/auth/forgot-password", json={"email": "nv1@k.com"})
    assert r_on.status_code == 200
    assert r_on.json()["dev_mode"] is True
    code = r_on.json()["reset_code"]

    assert c_on.post("/api/auth/reset-password", json={"email": "nv1@k.com", "code": code, "new_password": "NewPassword2!"}).status_code == 200
    # Reuse fails
    assert c_on.post("/api/auth/reset-password", json={"email": "nv1@k.com", "code": code, "new_password": "NewPassword3!"}).status_code == 400
    # New password logs in
    assert c_on.post("/api/auth/login", json={"email": "nv1@k.com", "password": "NewPassword2!"}).status_code == 200

    # Rate limit after repeated failures
    c_rl = _make_client(monkeypatch, store)
    codes = [c_rl.post("/api/auth/login", json={"email": "nv1@k.com", "password": "wrong"}).status_code for _ in range(6)]
    assert 429 in codes


def test_reset_code_invalidated_on_new_request_and_max_wrong_attempts(monkeypatch: Any) -> None:
    store = _plan_a_store()
    c = _make_client(monkeypatch, store, dev_mode="1")
    c.post("/api/auth/register", json={"code": "NV-001", "email": "nv1@k.com", "password": "OldPassword1!"})

    # Request code #1 then code #2 -> code #1 must be invalidated immediately
    code1 = c.post("/api/auth/forgot-password", json={"email": "nv1@k.com"}).json()["reset_code"]
    code2 = c.post("/api/auth/forgot-password", json={"email": "nv1@k.com"}).json()["reset_code"]
    assert c.post("/api/auth/verify-reset-code", json={"email": "nv1@k.com", "code": code1}).status_code == 400
    assert c.post("/api/auth/verify-reset-code", json={"email": "nv1@k.com", "code": code2}).status_code == 200

    # Wrong code attempts >= threshold invalidate code #2 and return 429
    statuses = [c.post("/api/auth/verify-reset-code", json={"email": "nv1@k.com", "code": "00000000"}).status_code for _ in range(6)]
    assert 429 in statuses
    assert c.post("/api/auth/reset-password", json={"email": "nv1@k.com", "code": code2, "new_password": "NewPassword9!"}).status_code in (400, 429)

"""Auth & RBAC routes for Admin Dashboard (Phần 3A).

Single source of truth for authority:
  public.admin_employees.system_role IN ('user', 'admin')
  AND is_active = true
  AND is_authorised = true
Every session request re-fetches admin_employees so revoked/demoted/deactivated
users lose access immediately on their next request.
"""
from __future__ import annotations

import hmac
import os
from typing import Any, Callable, Optional

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field

from src.admin_api.auth import (
    RESET_CODE_TTL_MINUTES,
    SESSION_TTL_HOURS,
    RateLimiter,
    future_iso,
    generate_reset_code,
    generate_token,
    hash_password,
    is_dev_mode,
    is_expired,
    sha256_hex,
    utc_now_iso,
    verify_password,
)
from src.admin_api.store import AdminStore

_GENERIC_REGISTER_ERR = "Không thể đăng ký với thông tin đã cung cấp. Vui lòng kiểm tra mã nhân viên, email hoặc liên hệ Admin."
_GENERIC_LOGIN_ERR = "Email hoặc mật khẩu không đúng, hoặc tài khoản không còn quyền truy cập."
_GENERIC_FORGOT_MSG = "Nếu tài khoản tồn tại và đang hoạt động, mã đặt lại mật khẩu đã được tạo."


class RegisterRequest(BaseModel):
    code: str = Field(..., min_length=1)
    email: str = Field(..., min_length=3)
    password: str = Field(..., min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3)
    password: str = Field(..., min_length=1, max_length=128)


class ForgotPasswordRequest(BaseModel):
    email: str = Field(..., min_length=3)


class VerifyResetCodeRequest(BaseModel):
    email: str = Field(..., min_length=3)
    code: str = Field(..., min_length=4, max_length=32)


class ResetPasswordRequest(BaseModel):
    email: str = Field(..., min_length=3)
    code: str = Field(..., min_length=4, max_length=32)
    new_password: str = Field(..., min_length=8, max_length=128)


class PermissionUpdateRequest(BaseModel):
    system_role: Optional[str] = None
    is_authorised: Optional[bool] = None
    is_active: Optional[bool] = None


def _extract_session_token(
    x_session_token: Optional[str],
    authorization: Optional[str],
) -> str:
    if x_session_token and x_session_token.strip():
        return x_session_token.strip()
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    return ""


def _public_user(emp: dict[str, Any], acc: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    return {
        "employeeId": emp.get("id"),
        "code": emp.get("code") or "",
        "name": emp.get("full_name") or "",
        "email": emp.get("email") or "",
        "department": emp.get("department") or "",
        "systemRole": emp.get("system_role") or "user",
        "isAuthorised": bool(emp.get("is_authorised", False)),
        "isActive": bool(emp.get("is_active", False)),
        "accountId": acc.get("id") if acc else None,
    }


def create_auth_dependencies(get_store_fn: Callable[[], AdminStore]):
    def get_current_user(
        x_session_token: Optional[str] = Header(default=None),
        authorization: Optional[str] = Header(default=None),
        x_admin_token: Optional[str] = Header(default=None),
        store: AdminStore = Depends(get_store_fn),
    ) -> dict[str, Any]:
        # 1. Explicit session token takes precedence (never elevated by X-Admin-Token).
        raw_tok = _extract_session_token(x_session_token, authorization)
        if raw_tok:
            sess = store.get_session_by_token_hash(sha256_hex(raw_tok))
            if not sess or sess.get("revoked_at") or is_expired(sess.get("expires_at")):
                raise HTTPException(status_code=401, detail="Phiên đăng nhập không hợp lệ hoặc đã hết hạn.")
            acc = store.get_user_account_by_id(int(sess["user_account_id"]))
            if not acc or not bool(acc.get("is_active", True)):
                raise HTTPException(status_code=401, detail="Tài khoản không còn hoạt động.")
            # Always re-fetch admin_employees for live RBAC state (no stale role in session).
            emp = store.get_employee_by_id(int(acc["employee_id"]))
            if not emp or not bool(emp.get("is_active", False)) or not bool(emp.get("is_authorised", False)):
                raise HTTPException(status_code=403, detail="Tài khoản đã bị tắt hoặc thu hồi quyền truy cập.")
            role = str(emp.get("system_role") or "user")
            if role not in ("user", "admin"):
                role = "user"
            return {
                "auth_type": "session",
                "employee_id": int(emp["id"]),
                "account_id": int(acc["id"]),
                "token_hash": sha256_hex(raw_tok),
                "system_role": role,
                "user": _public_user(emp, acc),
            }

        # 2. Transitional fallback: internal X-Admin-Token (server-side fail-closed).
        expected = os.getenv("ADMIN_API_TOKEN", "").strip()
        if x_admin_token and expected and hmac.compare_digest(x_admin_token.strip(), expected):
            return {
                "auth_type": "internal_token",
                "employee_id": None,
                "account_id": None,
                "token_hash": None,
                "system_role": "admin",
                "user": {
                    "employeeId": None,
                    "code": "INTERNAL",
                    "name": "Internal Admin Token",
                    "email": "",
                    "department": "System",
                    "systemRole": "admin",
                    "isAuthorised": True,
                    "isActive": True,
                },
            }

        raise HTTPException(status_code=401, detail="Vui lòng đăng nhập để tiếp tục.")

    def require_user(ctx: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
        return ctx

    def require_admin(ctx: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
        if ctx.get("system_role") != "admin":
            raise HTTPException(status_code=403, detail="Bạn không có quyền admin cho thao tác này.")
        return ctx

    return get_current_user, require_user, require_admin


def create_auth_router(
    get_store_fn: Callable[[], AdminStore],
    get_current_user_fn: Callable[..., dict[str, Any]],
    require_admin_fn: Callable[..., dict[str, Any]],
    *,
    login_limiter: Optional[RateLimiter] = None,
    forgot_limiter: Optional[RateLimiter] = None,
) -> APIRouter:
    router = APIRouter()
    l_lim = login_limiter or RateLimiter(max_attempts=5, window_seconds=60)
    f_lim = forgot_limiter or RateLimiter(max_attempts=5, window_seconds=60)
    v_lim = RateLimiter(max_attempts=5, window_seconds=900)

    @router.post("/api/auth/register")
    def register(payload: RegisterRequest, store: AdminStore = Depends(get_store_fn)) -> dict[str, Any]:
        code = payload.code.strip()
        email = payload.email.strip().lower()
        emp = store.get_employee_by_code(code)
        if (
            not emp
            or str(emp.get("email") or "").strip().lower() != email
            or not bool(emp.get("is_active", False))
            or not bool(emp.get("is_authorised", False))
        ):
            raise HTTPException(status_code=400, detail=_GENERIC_REGISTER_ERR)
        if store.get_user_account_by_employee_id(int(emp["id"])) or store.get_user_account_by_email(email):
            raise HTTPException(status_code=400, detail=_GENERIC_REGISTER_ERR)
        acc = store.create_user_account({
            "employee_id": int(emp["id"]),
            "email": email,
            "password_hash": hash_password(payload.password),
            "is_active": True,
        })
        return {"registered": True, "user": _public_user(emp, acc)}

    @router.post("/api/auth/login")
    def login(payload: LoginRequest, store: AdminStore = Depends(get_store_fn)) -> dict[str, Any]:
        email = payload.email.strip().lower()
        if not l_lim.check_and_record(email):
            raise HTTPException(status_code=429, detail="Thử đăng nhập quá nhiều lần. Vui lòng thử lại sau.")
        acc = store.get_user_account_by_email(email)
        if not acc or not bool(acc.get("is_active", True)) or not verify_password(payload.password, str(acc.get("password_hash") or "")):
            raise HTTPException(status_code=401, detail=_GENERIC_LOGIN_ERR)
        emp = store.get_employee_by_id(int(acc["employee_id"]))
        if not emp or not bool(emp.get("is_active", False)) or not bool(emp.get("is_authorised", False)):
            raise HTTPException(status_code=403, detail=_GENERIC_LOGIN_ERR)
        raw_tok = generate_token()
        expires_at = future_iso(hours=SESSION_TTL_HOURS)
        store.create_session({
            "user_account_id": int(acc["id"]),
            "token_hash": sha256_hex(raw_tok),
            "expires_at": expires_at,
        })
        store.update_user_account(int(acc["id"]), {"last_login_at": utc_now_iso()})
        return {
            "session_token": raw_tok,
            "expires_at": expires_at,
            "user": _public_user(emp, acc),
        }

    @router.post("/api/auth/logout")
    def logout(
        ctx: dict[str, Any] = Depends(get_current_user_fn),
        store: AdminStore = Depends(get_store_fn),
    ) -> dict[str, Any]:
        th = ctx.get("token_hash")
        if th:
            store.revoke_session(th, utc_now_iso())
        return {"logged_out": True}

    @router.get("/api/auth/me")
    def me(ctx: dict[str, Any] = Depends(get_current_user_fn)) -> dict[str, Any]:
        return {"user": ctx["user"], "auth_type": ctx["auth_type"]}

    @router.post("/api/auth/forgot-password")
    def forgot_password(payload: ForgotPasswordRequest, store: AdminStore = Depends(get_store_fn)) -> dict[str, Any]:
        email = payload.email.strip().lower()
        if not f_lim.check_and_record(email):
            raise HTTPException(status_code=429, detail="Yêu cầu quá nhiều lần. Vui lòng thử lại sau.")
        resp: dict[str, Any] = {"message": _GENERIC_FORGOT_MSG, "dev_mode": is_dev_mode()}
        acc = store.get_user_account_by_email(email)
        if acc and bool(acc.get("is_active", True)):
            emp = store.get_employee_by_id(int(acc["employee_id"]))
            if emp and bool(emp.get("is_active", False)) and bool(emp.get("is_authorised", False)):
                now_iso = utc_now_iso()
                store.invalidate_user_password_resets(int(acc["id"]), now_iso)
                raw_code = generate_reset_code()
                store.create_password_reset({
                    "user_account_id": int(acc["id"]),
                    "code_hash": sha256_hex(raw_code),
                    "expires_at": future_iso(minutes=RESET_CODE_TTL_MINUTES),
                })
                if is_dev_mode():
                    resp["reset_code"] = raw_code
        return resp

    @router.post("/api/auth/verify-reset-code")
    def verify_reset_code(payload: VerifyResetCodeRequest, store: AdminStore = Depends(get_store_fn)) -> dict[str, Any]:
        email = payload.email.strip().lower()
        acc = store.get_user_account_by_email(email)
        if not acc or not bool(acc.get("is_active", True)):
            raise HTTPException(status_code=400, detail="Mã đặt lại không hợp lệ hoặc đã hết hạn.")
        code_h = sha256_hex(payload.code.strip())
        for r in store.list_open_password_resets(int(acc["id"])):
            if not is_expired(r.get("expires_at")) and hmac.compare_digest(str(r.get("code_hash") or ""), code_h):
                return {"valid": True}
        if not v_lim.check_and_record(email):
            store.invalidate_user_password_resets(int(acc["id"]), utc_now_iso())
            raise HTTPException(
                status_code=429,
                detail="Bạn đã nhập sai mã quá nhiều lần. Mã đặt lại đã hết hiệu lực, vui lòng yêu cầu mã mới.",
            )
        raise HTTPException(status_code=400, detail="Mã đặt lại không hợp lệ hoặc đã hết hạn.")

    @router.post("/api/auth/reset-password")
    def reset_password(payload: ResetPasswordRequest, store: AdminStore = Depends(get_store_fn)) -> dict[str, Any]:
        email = payload.email.strip().lower()
        acc = store.get_user_account_by_email(email)
        if not acc or not bool(acc.get("is_active", True)):
            raise HTTPException(status_code=400, detail="Mã đặt lại không hợp lệ hoặc đã hết hạn.")
        code_h = sha256_hex(payload.code.strip())
        open_resets = store.list_open_password_resets(int(acc["id"]))
        matched = None
        for r in open_resets:
            if not is_expired(r.get("expires_at")) and hmac.compare_digest(str(r.get("code_hash") or ""), code_h):
                matched = r
                break
        if not matched:
            if not v_lim.check_and_record(email):
                store.invalidate_user_password_resets(int(acc["id"]), utc_now_iso())
                raise HTTPException(
                    status_code=429,
                    detail="Bạn đã nhập sai mã quá nhiều lần. Mã đặt lại đã hết hiệu lực, vui lòng yêu cầu mã mới.",
                )
            raise HTTPException(status_code=400, detail="Mã đặt lại không hợp lệ hoặc đã hết hạn.")
        now_iso = utc_now_iso()
        store.mark_password_reset_used(int(matched["id"]), now_iso)
        store.invalidate_user_password_resets(int(acc["id"]), now_iso)
        store.revoke_all_user_sessions(int(acc["id"]), now_iso)
        store.update_user_account(int(acc["id"]), {"password_hash": hash_password(payload.new_password)})
        return {"reset": True}

    @router.put("/api/admin/employees/{emp_id}/permissions")
    def update_employee_permissions(
        emp_id: str,
        payload: PermissionUpdateRequest,
        ctx: dict[str, Any] = Depends(require_admin_fn),
        store: AdminStore = Depends(get_store_fn),
    ) -> dict[str, Any]:
        all_emps = store.list_employees_raw()
        target = next(
            (
                e
                for e in all_emps
                if str(e.get("id")) == str(emp_id) or str(e.get("code") or "").lower() == str(emp_id).strip().lower()
            ),
            None,
        )
        if not target:
            raise HTTPException(status_code=404, detail="Không tìm thấy nhân viên.")

        old_role = str(target.get("system_role") or "user")
        old_auth = bool(target.get("is_authorised", False))
        old_active = bool(target.get("is_active", False))

        new_role = payload.system_role if payload.system_role in ("user", "admin") else old_role
        new_auth = payload.is_authorised if payload.is_authorised is not None else old_auth
        new_active = payload.is_active if payload.is_active is not None else old_active

        # Prevent removing the last active authorised admin (self or via another admin).
        was_active_admin = old_role == "admin" and old_auth and old_active
        will_be_active_admin = new_role == "admin" and new_auth and new_active
        if was_active_admin and not will_be_active_admin:
            active_admins = [
                e
                for e in all_emps
                if str(e.get("system_role") or "user") == "admin"
                and bool(e.get("is_authorised", False))
                and bool(e.get("is_active", False))
            ]
            if len(active_admins) <= 1:
                raise HTTPException(status_code=400, detail="Không thể hạ quyền, thu quyền hoặc tắt admin hoạt động cuối cùng.")

        updated = store.update_employee(
            str(target["id"]),
            {"system_role": new_role, "is_authorised": new_auth, "is_active": new_active},
        )
        actor_id = ctx.get("employee_id") or int(target["id"])
        audit = store.insert_role_audit({
            "actor_employee_id": int(actor_id),
            "target_employee_id": int(target["id"]),
            "old_system_role": old_role,
            "new_system_role": new_role,
            "old_is_authorised": old_auth,
            "new_is_authorised": new_auth,
        })
        return {"employee": updated, "audit": audit}

    @router.get("/api/admin/role-audit")
    def list_role_audit(
        target_employee_id: Optional[int] = None,
        _ctx: dict[str, Any] = Depends(require_admin_fn),
        store: AdminStore = Depends(get_store_fn),
    ) -> dict[str, Any]:
        rows = store.list_role_audit(target_employee_id=target_employee_id)
        return {"items": rows, "total": len(rows)}

    return router

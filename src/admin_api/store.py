"""Admin data-access seam (AdminStore) with Supabase and InMemory adapters.

Centralizes all PostgREST table operations for:
  - public.vbpl_documents & public.vbpl_document_fulltexts
  - public.vbpl_document_edit_versions
  - public.internal_policies
  - public.admin_employees
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional, Protocol


def _id_or_code_col(key: str) -> tuple[str, Any]:
    if str(key).isdigit():
        return "id", int(key)
    return "code", str(key)


class AdminStore(Protocol):
    # Documents & fulltexts
    def list_documents_raw(self, columns: str) -> list[dict[str, Any]]: ...
    def list_fulltext_ids(self) -> set[str]: ...
    def get_document_raw(self, doc_id: str) -> Optional[dict[str, Any]]: ...
    def get_fulltext_raw(self, doc_id: str) -> Optional[dict[str, Any]]: ...
    def update_fulltext(self, doc_id: str, plain_text: str, sha256: str) -> None: ...
    def insert_document(self, row: dict[str, Any]) -> dict[str, Any]: ...
    def update_document(self, doc_id: str, updates: dict[str, Any]) -> Optional[dict[str, Any]]: ...

    # Edit versions
    def insert_edit_version(
        self,
        doc_id: str,
        content_html: str,
        content_text: str,
        sha256: str,
        summary: str,
        edited_by: str,
    ) -> Optional[dict[str, Any]]: ...
    def list_edit_versions(self, doc_id: str) -> list[dict[str, Any]]: ...

    # Internal policies
    def list_policies_raw(self) -> list[dict[str, Any]]: ...
    def get_policy_raw(self, policy_id: str) -> Optional[dict[str, Any]]: ...
    def insert_policy(self, row: dict[str, Any]) -> dict[str, Any]: ...
    def update_policy(self, policy_id: str, updates: dict[str, Any]) -> Optional[dict[str, Any]]: ...
    def insert_policy_edit_version(
        self,
        policy_code: str,
        title: str,
        content_text: str,
        sha256: str,
        summary: str,
        edited_by_code: str,
    ) -> dict[str, Any]: ...
    def list_policy_edit_versions(self, policy_code: str) -> list[dict[str, Any]]: ...
    def list_recent_changes(self, limit: int = 20) -> list[dict[str, Any]]: ...

    # Admin employees
    def list_employees_raw(self) -> list[dict[str, Any]]: ...
    def get_employee_by_id(self, emp_id: int) -> Optional[dict[str, Any]]: ...
    def get_employee_by_code(self, code: str) -> Optional[dict[str, Any]]: ...
    def insert_employee(self, row: dict[str, Any]) -> dict[str, Any]: ...
    def update_employee(self, emp_id: str, updates: dict[str, Any]) -> Optional[dict[str, Any]]: ...

    # Auth accounts, sessions, password resets, role audit
    def get_user_account_by_email(self, email: str) -> Optional[dict[str, Any]]: ...
    def get_user_account_by_employee_id(self, emp_id: int) -> Optional[dict[str, Any]]: ...
    def get_user_account_by_id(self, account_id: int) -> Optional[dict[str, Any]]: ...
    def create_user_account(self, row: dict[str, Any]) -> dict[str, Any]: ...
    def update_user_account(self, account_id: int, updates: dict[str, Any]) -> Optional[dict[str, Any]]: ...
    def create_session(self, row: dict[str, Any]) -> dict[str, Any]: ...
    def get_session_by_token_hash(self, token_hash: str) -> Optional[dict[str, Any]]: ...
    def revoke_session(self, token_hash: str, revoked_at: str) -> Optional[dict[str, Any]]: ...
    def revoke_all_user_sessions(self, user_account_id: int, revoked_at: str) -> None: ...
    def create_password_reset(self, row: dict[str, Any]) -> dict[str, Any]: ...
    def list_open_password_resets(self, user_account_id: int) -> list[dict[str, Any]]: ...
    def mark_password_reset_used(self, reset_id: int, used_at: str) -> Optional[dict[str, Any]]: ...
    def invalidate_user_password_resets(self, user_account_id: int, used_at: str) -> None: ...
    def insert_role_audit(self, row: dict[str, Any]) -> dict[str, Any]: ...
    def list_role_audit(self, target_employee_id: Optional[int] = None) -> list[dict[str, Any]]: ...


class SupabaseAdminStore:
    """Production adapter backed by Supabase PostgREST (service_role client)."""

    def __init__(self, sb: Any):
        self._sb = sb

    # -- Documents & fulltexts --
    def list_documents_raw(self, columns: str) -> list[dict[str, Any]]:
        return self._sb.table("vbpl_documents").select(columns).execute().data or []

    def list_fulltext_ids(self) -> set[str]:
        rows = self._sb.table("vbpl_document_fulltexts").select("vbpl_id").execute().data or []
        return {str(r["vbpl_id"]) for r in rows if r.get("vbpl_id") is not None}

    def get_document_raw(self, doc_id: str) -> Optional[dict[str, Any]]:
        rows = self._sb.table("vbpl_documents").select("*").eq("vbpl_id", doc_id).limit(1).execute().data or []
        return rows[0] if rows else None

    def get_fulltext_raw(self, doc_id: str) -> Optional[dict[str, Any]]:
        rows = (
            self._sb.table("vbpl_document_fulltexts")
            .select("normalized_text,normalized_sha256,updated_at")
            .eq("vbpl_id", doc_id)
            .limit(1)
            .execute()
            .data
            or []
        )
        return rows[0] if rows else None

    def update_fulltext(self, doc_id: str, plain_text: str, sha256: str) -> None:
        self._sb.table("vbpl_document_fulltexts").update(
            {"normalized_text": plain_text, "normalized_sha256": sha256}
        ).eq("vbpl_id", doc_id).execute()

    def insert_document(self, row: dict[str, Any]) -> dict[str, Any]:
        res = self._sb.table("vbpl_documents").insert(row).execute()
        return res.data[0] if res.data else row

    def update_document(self, doc_id: str, updates: dict[str, Any]) -> Optional[dict[str, Any]]:
        res = self._sb.table("vbpl_documents").update(updates).eq("vbpl_id", doc_id).execute()
        return res.data[0] if res.data else None

    # -- Edit versions --
    def insert_edit_version(
        self,
        doc_id: str,
        content_html: str,
        content_text: str,
        sha256: str,
        summary: str,
        edited_by: str,
    ) -> Optional[dict[str, Any]]:
        existing = (
            self._sb.table("vbpl_document_edit_versions")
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
        res = self._sb.table("vbpl_document_edit_versions").insert(row).execute()
        return res.data[0] if res.data else row

    def list_edit_versions(self, doc_id: str) -> list[dict[str, Any]]:
        return (
            self._sb.table("vbpl_document_edit_versions")
            .select("id,vbpl_id,version_number,content_sha256,summary,edited_by,created_at")
            .eq("vbpl_id", doc_id)
            .order("version_number", desc=True)
            .execute()
            .data
            or []
        )

    # -- Internal policies --
    def list_policies_raw(self) -> list[dict[str, Any]]:
        return self._sb.table("internal_policies").select("*").order("code").execute().data or []

    def get_policy_raw(self, policy_id: str) -> Optional[dict[str, Any]]:
        col, val = _id_or_code_col(policy_id)
        rows = self._sb.table("internal_policies").select("*").eq(col, val).limit(1).execute().data or []
        return rows[0] if rows else None

    def insert_policy(self, row: dict[str, Any]) -> dict[str, Any]:
        res = self._sb.table("internal_policies").insert(row).execute()
        return res.data[0] if res.data else row

    def update_policy(self, policy_id: str, updates: dict[str, Any]) -> Optional[dict[str, Any]]:
        col, val = _id_or_code_col(policy_id)
        res = self._sb.table("internal_policies").update(updates).eq(col, val).execute()
        return res.data[0] if res.data else None

    def insert_policy_edit_version(
        self,
        policy_code: str,
        title: str,
        content_text: str,
        sha256: str,
        summary: str,
        edited_by_code: str,
    ) -> dict[str, Any]:
        existing = (
            self._sb.table("internal_policy_edit_versions")
            .select("version_number")
            .eq("policy_code", policy_code)
            .order("version_number", desc=True)
            .limit(1)
            .execute()
            .data
            or []
        )
        next_ver = int(existing[0]["version_number"]) + 1 if existing else 1
        row = {
            "policy_code": policy_code,
            "version_number": next_ver,
            "title": title,
            "content_text": content_text,
            "content_sha256": sha256,
            "summary": summary,
            "edited_by_code": edited_by_code,
        }
        res = self._sb.table("internal_policy_edit_versions").insert(row).execute()
        return res.data[0] if res.data else row

    def list_policy_edit_versions(self, policy_code: str) -> list[dict[str, Any]]:
        return (
            self._sb.table("internal_policy_edit_versions")
            .select("version_id,policy_code,version_number,title,content_text,content_sha256,summary,edited_by_code,created_at")
            .eq("policy_code", policy_code)
            .order("version_number", desc=True)
            .execute()
            .data
            or []
        )

    def list_recent_changes(self, limit: int = 20) -> list[dict[str, Any]]:
        lim = max(1, min(int(limit), 50))
        items: list[dict[str, Any]] = []
        try:
            pol_rows = (
                self._sb.table("internal_policy_edit_versions")
                .select("version_id,policy_code,version_number,title,summary,edited_by_code,created_at")
                .order("created_at", desc=True)
                .limit(lim)
                .execute()
                .data
                or []
            )
            for r in pol_rows:
                summary = str(r.get("summary") or "Chỉnh sửa nội dung")
                action = "restore" if "khôi phục" in summary.lower() else ("add" if "khởi tạo" in summary.lower() else "edit")
                items.append({
                    "id": f"pol-{r.get('version_id') or r.get('policy_code')}-{r.get('version_number')}",
                    "doc_code": str(r.get("policy_code") or ""),
                    "title": str(r.get("title") or ""),
                    "store_type": "policy",
                    "action": action,
                    "change_summary": summary,
                    "actor_code": str(r.get("edited_by_code") or ""),
                    "created_at": str(r.get("created_at") or ""),
                })
        except Exception:
            pass
        try:
            doc_rows = (
                self._sb.table("vbpl_document_edit_versions")
                .select("id,vbpl_id,version_number,summary,edited_by,created_at")
                .order("created_at", desc=True)
                .limit(lim)
                .execute()
                .data
                or []
            )
            for r in doc_rows:
                summary = str(r.get("summary") or "Chỉnh sửa nội dung")
                action = "restore" if "khôi phục" in summary.lower() else ("add" if "thêm" in summary.lower() else "edit")
                items.append({
                    "id": f"vbpl-{r.get('id') or r.get('vbpl_id')}-{r.get('version_number')}",
                    "doc_code": str(r.get("vbpl_id") or ""),
                    "title": "",
                    "store_type": "vbpl",
                    "action": action,
                    "change_summary": summary,
                    "actor_code": str(r.get("edited_by") or ""),
                    "created_at": str(r.get("created_at") or ""),
                })
        except Exception:
            pass
        items.sort(key=lambda x: str(x.get("created_at") or ""), reverse=True)
        return items[:lim]

    # -- Admin employees --
    def list_employees_raw(self) -> list[dict[str, Any]]:
        return self._sb.table("admin_employees").select("*").order("code").execute().data or []

    def get_employee_by_id(self, emp_id: int) -> Optional[dict[str, Any]]:
        rows = self._sb.table("admin_employees").select("*").eq("id", int(emp_id)).limit(1).execute().data or []
        return rows[0] if rows else None

    def get_employee_by_code(self, code: str) -> Optional[dict[str, Any]]:
        rows = self._sb.table("admin_employees").select("*").eq("code", str(code).strip()).limit(1).execute().data or []
        return rows[0] if rows else None

    def insert_employee(self, row: dict[str, Any]) -> dict[str, Any]:
        res = self._sb.table("admin_employees").insert(row).execute()
        return res.data[0] if res.data else row

    def update_employee(self, emp_id: str, updates: dict[str, Any]) -> Optional[dict[str, Any]]:
        col, val = _id_or_code_col(emp_id)
        res = self._sb.table("admin_employees").update(updates).eq(col, val).execute()
        return res.data[0] if res.data else None

    # -- Auth accounts, sessions, password resets, role audit --
    def get_user_account_by_email(self, email: str) -> Optional[dict[str, Any]]:
        rows = self._sb.table("admin_user_accounts").select("*").eq("email", str(email).strip().lower()).limit(1).execute().data or []
        return rows[0] if rows else None

    def get_user_account_by_employee_id(self, emp_id: int) -> Optional[dict[str, Any]]:
        rows = self._sb.table("admin_user_accounts").select("*").eq("employee_id", int(emp_id)).limit(1).execute().data or []
        return rows[0] if rows else None

    def get_user_account_by_id(self, account_id: int) -> Optional[dict[str, Any]]:
        rows = self._sb.table("admin_user_accounts").select("*").eq("id", int(account_id)).limit(1).execute().data or []
        return rows[0] if rows else None

    def create_user_account(self, row: dict[str, Any]) -> dict[str, Any]:
        res = self._sb.table("admin_user_accounts").insert(row).execute()
        return res.data[0] if res.data else row

    def update_user_account(self, account_id: int, updates: dict[str, Any]) -> Optional[dict[str, Any]]:
        res = self._sb.table("admin_user_accounts").update(updates).eq("id", int(account_id)).execute()
        return res.data[0] if res.data else None

    def create_session(self, row: dict[str, Any]) -> dict[str, Any]:
        res = self._sb.table("admin_sessions").insert(row).execute()
        return res.data[0] if res.data else row

    def get_session_by_token_hash(self, token_hash: str) -> Optional[dict[str, Any]]:
        rows = self._sb.table("admin_sessions").select("*").eq("token_hash", token_hash).limit(1).execute().data or []
        return rows[0] if rows else None

    def revoke_session(self, token_hash: str, revoked_at: str) -> Optional[dict[str, Any]]:
        res = self._sb.table("admin_sessions").update({"revoked_at": revoked_at}).eq("token_hash", token_hash).execute()
        return res.data[0] if res.data else None

    def revoke_all_user_sessions(self, user_account_id: int, revoked_at: str) -> None:
        self._sb.table("admin_sessions").update({"revoked_at": revoked_at}).eq("user_account_id", int(user_account_id)).execute()

    def create_password_reset(self, row: dict[str, Any]) -> dict[str, Any]:
        res = self._sb.table("admin_password_resets").insert(row).execute()
        return res.data[0] if res.data else row

    def list_open_password_resets(self, user_account_id: int) -> list[dict[str, Any]]:
        rows = (
            self._sb.table("admin_password_resets")
            .select("*")
            .eq("user_account_id", int(user_account_id))
            .order("created_at", desc=True)
            .execute()
            .data
            or []
        )
        return [r for r in rows if not r.get("used_at")]

    def mark_password_reset_used(self, reset_id: int, used_at: str) -> Optional[dict[str, Any]]:
        res = self._sb.table("admin_password_resets").update({"used_at": used_at}).eq("id", int(reset_id)).execute()
        return res.data[0] if res.data else None

    def invalidate_user_password_resets(self, user_account_id: int, used_at: str) -> None:
        self._sb.table("admin_password_resets").update({"used_at": used_at}).eq("user_account_id", int(user_account_id)).execute()

    def insert_role_audit(self, row: dict[str, Any]) -> dict[str, Any]:
        res = self._sb.table("admin_role_audit").insert(row).execute()
        return res.data[0] if res.data else row

    def list_role_audit(self, target_employee_id: Optional[int] = None) -> list[dict[str, Any]]:
        q = self._sb.table("admin_role_audit").select("*")
        if target_employee_id is not None:
            q = q.eq("target_employee_id", int(target_employee_id))
        return q.order("created_at", desc=True).execute().data or []


class InMemoryAdminStore:
    """Lightweight fake adapter for unit tests (no PostgREST mocking required)."""

    def __init__(
        self,
        *,
        documents: Optional[list[dict[str, Any]]] = None,
        fulltexts: Optional[list[dict[str, Any]]] = None,
        edit_versions: Optional[list[dict[str, Any]]] = None,
        policies: Optional[list[dict[str, Any]]] = None,
        employees: Optional[list[dict[str, Any]]] = None,
    ):
        self.documents: list[dict[str, Any]] = [dict(r) for r in (documents or [])]
        self.fulltexts: list[dict[str, Any]] = [dict(r) for r in (fulltexts or [])]
        self.edit_versions: list[dict[str, Any]] = [dict(r) for r in (edit_versions or [])]
        self.policy_edit_versions: list[dict[str, Any]] = []
        self.policies: list[dict[str, Any]] = [dict(r) for r in (policies or [])]
        self.employees: list[dict[str, Any]] = [dict(r) for r in (employees or [])]
        self.user_accounts: list[dict[str, Any]] = []
        self.sessions: list[dict[str, Any]] = []
        self.password_resets: list[dict[str, Any]] = []
        self.role_audit: list[dict[str, Any]] = []

    def list_documents_raw(self, columns: str) -> list[dict[str, Any]]:
        return [dict(r) for r in self.documents]

    def list_fulltext_ids(self) -> set[str]:
        return {str(r["vbpl_id"]) for r in self.fulltexts if r.get("vbpl_id") is not None}

    def get_document_raw(self, doc_id: str) -> Optional[dict[str, Any]]:
        return next((dict(r) for r in self.documents if str(r.get("vbpl_id")) == str(doc_id)), None)

    def get_fulltext_raw(self, doc_id: str) -> Optional[dict[str, Any]]:
        return next((dict(r) for r in self.fulltexts if str(r.get("vbpl_id")) == str(doc_id)), None)

    def update_fulltext(self, doc_id: str, plain_text: str, sha256: str) -> None:
        for r in self.fulltexts:
            if str(r.get("vbpl_id")) == str(doc_id):
                r["normalized_text"] = plain_text
                r["normalized_sha256"] = sha256

    def insert_document(self, row: dict[str, Any]) -> dict[str, Any]:
        rec = dict(row)
        self.documents.append(rec)
        return dict(rec)

    def update_document(self, doc_id: str, updates: dict[str, Any]) -> Optional[dict[str, Any]]:
        for r in self.documents:
            if str(r.get("vbpl_id")) == str(doc_id):
                r.update(updates)
                return dict(r)
        return None

    def insert_edit_version(
        self,
        doc_id: str,
        content_html: str,
        content_text: str,
        sha256: str,
        summary: str,
        edited_by: str,
    ) -> Optional[dict[str, Any]]:
        vers = [int(r.get("version_number", 0)) for r in self.edit_versions if str(r.get("vbpl_id")) == str(doc_id)]
        next_ver = (max(vers) + 1) if vers else 1
        rec = {
            "id": len(self.edit_versions) + 1,
            "vbpl_id": doc_id,
            "version_number": next_ver,
            "content_html": content_html,
            "content_text": content_text,
            "content_sha256": sha256,
            "summary": summary or "Chỉnh sửa nội dung",
            "edited_by": edited_by or "admin",
        }
        self.edit_versions.append(rec)
        return dict(rec)

    def list_edit_versions(self, doc_id: str) -> list[dict[str, Any]]:
        rows = [dict(r) for r in self.edit_versions if str(r.get("vbpl_id")) == str(doc_id)]
        rows.sort(key=lambda r: int(r.get("version_number", 0)), reverse=True)
        return rows

    def list_policies_raw(self) -> list[dict[str, Any]]:
        return sorted([dict(r) for r in self.policies], key=lambda r: str(r.get("code") or ""))

    def get_policy_raw(self, policy_id: str) -> Optional[dict[str, Any]]:
        col, val = _id_or_code_col(policy_id)
        return next((dict(r) for r in self.policies if str(r.get(col)) == str(val)), None)

    def insert_policy(self, row: dict[str, Any]) -> dict[str, Any]:
        rec = {"id": len(self.policies) + 1, **row}
        self.policies.append(rec)
        return dict(rec)

    def update_policy(self, policy_id: str, updates: dict[str, Any]) -> Optional[dict[str, Any]]:
        col, val = _id_or_code_col(policy_id)
        for r in self.policies:
            if str(r.get(col)) == str(val):
                r.update(updates)
                return dict(r)
        return None

    def insert_policy_edit_version(
        self,
        policy_code: str,
        title: str,
        content_text: str,
        sha256: str,
        summary: str,
        edited_by_code: str,
    ) -> dict[str, Any]:
        vers = [int(r.get("version_number", 0)) for r in self.policy_edit_versions if str(r.get("policy_code")) == str(policy_code)]
        next_ver = (max(vers) + 1) if vers else 1
        rec = {
            "version_id": f"pv-{policy_code}-{next_ver}",
            "policy_code": policy_code,
            "version_number": next_ver,
            "title": title,
            "content_text": content_text,
            "content_sha256": sha256,
            "summary": summary,
            "edited_by_code": edited_by_code,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        self.policy_edit_versions.append(rec)
        return dict(rec)

    def list_policy_edit_versions(self, policy_code: str) -> list[dict[str, Any]]:
        rows = [dict(r) for r in self.policy_edit_versions if str(r.get("policy_code")) == str(policy_code)]
        rows.sort(key=lambda r: int(r.get("version_number", 0)), reverse=True)
        return rows

    def list_recent_changes(self, limit: int = 20) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        for r in self.policy_edit_versions:
            summary = str(r.get("summary") or "Chỉnh sửa nội dung")
            action = "restore" if "khôi phục" in summary.lower() else "edit"
            items.append({
                "id": f"pol-{r.get('version_id')}",
                "doc_code": str(r.get("policy_code") or ""),
                "title": str(r.get("title") or ""),
                "store_type": "policy",
                "action": action,
                "change_summary": summary,
                "actor_code": str(r.get("edited_by_code") or ""),
                "created_at": str(r.get("created_at") or ""),
            })
        for r in self.edit_versions:
            summary = str(r.get("summary") or "Chỉnh sửa nội dung")
            action = "restore" if "khôi phục" in summary.lower() else "edit"
            items.append({
                "id": f"vbpl-{r.get('id')}",
                "doc_code": str(r.get("vbpl_id") or ""),
                "title": "",
                "store_type": "vbpl",
                "action": action,
                "change_summary": summary,
                "actor_code": str(r.get("edited_by") or ""),
                "created_at": str(r.get("created_at") or ""),
            })
        items.sort(key=lambda x: str(x.get("created_at") or ""), reverse=True)
        return items[: max(1, min(int(limit), 50))]

    def list_employees_raw(self) -> list[dict[str, Any]]:
        return sorted([dict(r) for r in self.employees], key=lambda r: str(r.get("code") or ""))

    def get_employee_by_id(self, emp_id: int) -> Optional[dict[str, Any]]:
        return next((dict(r) for r in self.employees if int(r.get("id", -1)) == int(emp_id)), None)

    def get_employee_by_code(self, code: str) -> Optional[dict[str, Any]]:
        return next((dict(r) for r in self.employees if str(r.get("code") or "").strip().lower() == str(code).strip().lower()), None)

    def insert_employee(self, row: dict[str, Any]) -> dict[str, Any]:
        rec = {"id": len(self.employees) + 1, **row}
        self.employees.append(rec)
        return dict(rec)

    def update_employee(self, emp_id: str, updates: dict[str, Any]) -> Optional[dict[str, Any]]:
        col, val = _id_or_code_col(emp_id)
        for r in self.employees:
            if str(r.get(col)) == str(val):
                r.update(updates)
                return dict(r)
        return None

    def get_user_account_by_email(self, email: str) -> Optional[dict[str, Any]]:
        em = str(email).strip().lower()
        return next((dict(r) for r in self.user_accounts if str(r.get("email") or "").lower() == em), None)

    def get_user_account_by_employee_id(self, emp_id: int) -> Optional[dict[str, Any]]:
        return next((dict(r) for r in self.user_accounts if int(r.get("employee_id", -1)) == int(emp_id)), None)

    def get_user_account_by_id(self, account_id: int) -> Optional[dict[str, Any]]:
        return next((dict(r) for r in self.user_accounts if int(r.get("id", -1)) == int(account_id)), None)

    def create_user_account(self, row: dict[str, Any]) -> dict[str, Any]:
        rec = {"id": len(self.user_accounts) + 1, "is_active": True, **row}
        self.user_accounts.append(rec)
        return dict(rec)

    def update_user_account(self, account_id: int, updates: dict[str, Any]) -> Optional[dict[str, Any]]:
        for r in self.user_accounts:
            if int(r.get("id", -1)) == int(account_id):
                r.update(updates)
                return dict(r)
        return None

    def create_session(self, row: dict[str, Any]) -> dict[str, Any]:
        rec = {"id": len(self.sessions) + 1, "revoked_at": None, **row}
        self.sessions.append(rec)
        return dict(rec)

    def get_session_by_token_hash(self, token_hash: str) -> Optional[dict[str, Any]]:
        return next((dict(r) for r in self.sessions if r.get("token_hash") == token_hash), None)

    def revoke_session(self, token_hash: str, revoked_at: str) -> Optional[dict[str, Any]]:
        for r in self.sessions:
            if r.get("token_hash") == token_hash:
                r["revoked_at"] = revoked_at
                return dict(r)
        return None

    def revoke_all_user_sessions(self, user_account_id: int, revoked_at: str) -> None:
        for r in self.sessions:
            if int(r.get("user_account_id", -1)) == int(user_account_id) and not r.get("revoked_at"):
                r["revoked_at"] = revoked_at

    def create_password_reset(self, row: dict[str, Any]) -> dict[str, Any]:
        rec = {"id": len(self.password_resets) + 1, "used_at": None, **row}
        self.password_resets.append(rec)
        return dict(rec)

    def list_open_password_resets(self, user_account_id: int) -> list[dict[str, Any]]:
        return [
            dict(r)
            for r in reversed(self.password_resets)
            if int(r.get("user_account_id", -1)) == int(user_account_id) and not r.get("used_at")
        ]

    def mark_password_reset_used(self, reset_id: int, used_at: str) -> Optional[dict[str, Any]]:
        for r in self.password_resets:
            if int(r.get("id", -1)) == int(reset_id):
                r["used_at"] = used_at
                return dict(r)
        return None

    def invalidate_user_password_resets(self, user_account_id: int, used_at: str) -> None:
        for r in self.password_resets:
            if int(r.get("user_account_id", -1)) == int(user_account_id) and not r.get("used_at"):
                r["used_at"] = used_at

    def insert_role_audit(self, row: dict[str, Any]) -> dict[str, Any]:
        rec = {"id": len(self.role_audit) + 1, **row}
        self.role_audit.append(rec)
        return dict(rec)

    def list_role_audit(self, target_employee_id: Optional[int] = None) -> list[dict[str, Any]]:
        rows = [
            dict(r)
            for r in reversed(self.role_audit)
            if target_employee_id is None or int(r.get("target_employee_id", -1)) == int(target_employee_id)
        ]
        return rows

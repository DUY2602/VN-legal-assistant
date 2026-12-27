"""Admin data-access seam (AdminStore) with Supabase and InMemory adapters.

Centralizes all PostgREST table operations for:
  - public.vbpl_documents & public.vbpl_document_fulltexts
  - public.vbpl_document_edit_versions
  - public.internal_policies
  - public.admin_employees
"""
from __future__ import annotations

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

    # Admin employees
    def list_employees_raw(self) -> list[dict[str, Any]]: ...
    def insert_employee(self, row: dict[str, Any]) -> dict[str, Any]: ...
    def update_employee(self, emp_id: str, updates: dict[str, Any]) -> Optional[dict[str, Any]]: ...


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

    # -- Admin employees --
    def list_employees_raw(self) -> list[dict[str, Any]]:
        return self._sb.table("admin_employees").select("*").order("code").execute().data or []

    def insert_employee(self, row: dict[str, Any]) -> dict[str, Any]:
        res = self._sb.table("admin_employees").insert(row).execute()
        return res.data[0] if res.data else row

    def update_employee(self, emp_id: str, updates: dict[str, Any]) -> Optional[dict[str, Any]]:
        col, val = _id_or_code_col(emp_id)
        res = self._sb.table("admin_employees").update(updates).eq(col, val).execute()
        return res.data[0] if res.data else None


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
        self.policies: list[dict[str, Any]] = [dict(r) for r in (policies or [])]
        self.employees: list[dict[str, Any]] = [dict(r) for r in (employees or [])]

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

    def list_employees_raw(self) -> list[dict[str, Any]]:
        return sorted([dict(r) for r in self.employees], key=lambda r: str(r.get("code") or ""))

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

"""Idempotent seed script for Admin Dashboard v2 tables on Supabase.

Reads:
  - admin-dashboard/src/data/policiesData.json + data/policies/*.md -> public.internal_policies (50 rows)
  - INITIAL_EMPLOYEES in admin-dashboard/src/data/dashboardData.js  -> public.admin_employees (8 rows)

Usage:
  python scripts/seed_admin_v2.py --dry-run   # default: preview counts & sample payload
  python scripts/seed_admin_v2.py --apply     # upsert into Supabase using server-side .env service_role key
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

POLICIES_JSON = ROOT / "admin-dashboard" / "src" / "data" / "policiesData.json"
POLICIES_MD_DIR = ROOT / "data" / "policies"
DASHBOARD_JS = ROOT / "admin-dashboard" / "src" / "data" / "dashboardData.js"

_EMP_OBJ_RE = re.compile(r"\{([^{}]+)\}")
_KV_RE = re.compile(r"(\w+)\s*:\s*'([^']*)'")


def md_to_safe_html(md_text: str) -> str:
    """Convert simple Markdown policy text to escaped, sanitized HTML (no scripts/events)."""
    out: list[str] = []
    in_list = False
    for raw_line in (md_text or "").splitlines():
        line = raw_line.strip()
        if not line:
            if in_list:
                out.append("</ul>")
                in_list = False
            continue
        escaped = html.escape(line)
        if escaped.startswith("## "):
            if in_list:
                out.append("</ul>")
                in_list = False
            out.append(f"<h2>{escaped[3:].strip()}</h2>")
        elif escaped.startswith("# "):
            if in_list:
                out.append("</ul>")
                in_list = False
            out.append(f"<h1>{escaped[2:].strip()}</h1>")
        elif re.match(r"^\d+\.\s+", escaped):
            if not in_list:
                out.append("<ul>")
                in_list = True
            item = re.sub(r"^\d+\.\s+", "", escaped)
            out.append(f"<li>{item}</li>")
        elif escaped.startswith("- "):
            if not in_list:
                out.append("<ul>")
                in_list = True
            out.append(f"<li>{escaped[2:].strip()}</li>")
        else:
            if in_list:
                out.append("</ul>")
                in_list = False
            out.append(f"<p>{escaped}</p>")
    if in_list:
        out.append("</ul>")
    return "\n".join(out)


def build_policy_rows(
    policies_json: Path = POLICIES_JSON,
    md_dir: Path = POLICIES_MD_DIR,
) -> list[dict[str, Any]]:
    raw_items = json.loads(policies_json.read_text(encoding="utf-8"))
    rows: list[dict[str, Any]] = []
    for item in raw_items:
        file_name = str(item.get("fileName") or "").strip()
        md_text = ""
        if file_name:
            md_path = md_dir / file_name
            if md_path.exists():
                md_text = md_path.read_text(encoding="utf-8").strip()
        content_html = md_to_safe_html(md_text)
        sha256 = hashlib.sha256(md_text.encode("utf-8")).hexdigest() if md_text else None
        status = str(item.get("status") or "Draft")
        if status not in ("Draft", "In Review", "Approved", "Archived"):
            status = "Draft"
        rows.append({
            "code": str(item["code"]).strip(),
            "title": str(item["title"]).strip(),
            "category": str(item.get("category") or "General People Policies").strip(),
            "version": str(item.get("version") or "1.0").strip(),
            "jurisdiction": str(item.get("jurisdiction") or "Toàn công ty").strip(),
            "effective_date": item.get("effectiveDate") or None,
            "status": status,
            "file_name": file_name or None,
            "content_html": content_html,
            "content_text": md_text,
            "content_sha256": sha256,
            "scope_status": "in_scope",
        })
    return rows


def build_employee_rows(dashboard_js: Path = DASHBOARD_JS) -> list[dict[str, Any]]:
    src = dashboard_js.read_text(encoding="utf-8")
    m = re.search(r"export const INITIAL_EMPLOYEES\s*=\s*\[(.*?)\];", src, re.S)
    if not m:
        raise ValueError("Could not locate INITIAL_EMPLOYEES in dashboardData.js")
    rows: list[dict[str, Any]] = []
    for obj_m in _EMP_OBJ_RE.finditer(m.group(1)):
        kv = dict(_KV_RE.findall(obj_m.group(1)))
        if not kv.get("empCode") or not kv.get("email"):
            continue
        access = kv.get("accessLevel", "Viewer")
        if access not in ("Admin", "Editor", "Viewer"):
            access = "Viewer"
        rows.append({
            "code": kv["empCode"].strip(),
            "full_name": kv.get("name", "").strip(),
            "email": kv["email"].strip().lower(),
            "role": kv.get("role", "Viewer").strip(),
            "access_level": access,
            "department": kv.get("department", "").strip(),
            "is_active": kv.get("status", "Active").strip().lower() == "active",
        })
    return rows


def _get_supabase():
    from supabase import create_client
    url = os.getenv("SUPABASE_URL", "").strip()
    key = (os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_KEY") or "").strip()
    if not url or not key:
        raise RuntimeError("Missing SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY in .env")
    return create_client(url, key)


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed internal_policies & admin_employees into Supabase.")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--dry-run", action="store_true", help="Preview rows without writing (default).")
    group.add_argument("--apply", action="store_true", help="Upsert rows into Supabase.")
    args = parser.parse_args()
    do_apply = bool(args.apply)

    policy_rows = build_policy_rows()
    employee_rows = build_employee_rows()
    with_md = sum(1 for r in policy_rows if r["content_text"])

    print(f"[seed_admin_v2] mode={'APPLY' if do_apply else 'DRY-RUN'}")
    print(f"[seed_admin_v2] internal_policies: {len(policy_rows)} rows ({with_md} with markdown content)")
    print(f"[seed_admin_v2] admin_employees:   {len(employee_rows)} rows ({sum(1 for r in employee_rows if r['is_active'])} active)")

    if not do_apply:
        print("[seed_admin_v2] Sample policy:", policy_rows[0]["code"], "|", policy_rows[0]["title"][:50])
        print("[seed_admin_v2] Sample employee:", employee_rows[0]["code"], "|", employee_rows[0]["email"])
        return 0

    sb = _get_supabase()
    sb.table("internal_policies").upsert(policy_rows, on_conflict="code").execute()
    sb.table("admin_employees").upsert(employee_rows, on_conflict="code").execute()

    pol_cnt = len(sb.table("internal_policies").select("id").execute().data or [])
    emp_cnt = len(sb.table("admin_employees").select("id").execute().data or [])
    ver_cnt = len(sb.table("vbpl_document_edit_versions").select("id").execute().data or [])
    print(f"[seed_admin_v2] Verified Supabase counts: internal_policies={pol_cnt}, admin_employees={emp_cnt}, vbpl_document_edit_versions={ver_cnt}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

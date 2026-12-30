"""Isolated tests for policy edit version history, restore, and kb_version invalidation."""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.admin_api.store import InMemoryAdminStore
from src.database.policy_search import clear_policy_cache, load_policy_sections, search_policy_sections


def test_policy_edit_version_and_restore_isolated() -> None:
    store = InMemoryAdminStore(
        policies=[
            {
                "id": 1,
                "code": "POL-01",
                "title": "Onboarding",
                "category": "People",
                "status": "Approved",
                "scope_status": "in_scope",
                "content_text": "Bản gốc 30 ngày.",
            }
        ]
    )
    sha1 = hashlib.sha256("Bản gốc 30 ngày.".encode("utf-8")).hexdigest()
    v1 = store.insert_policy_edit_version("POL-01", "Onboarding", "Bản gốc 30 ngày.", sha1, "Khởi tạo", "NV-001")
    sha2 = hashlib.sha256("Bản sửa 45 ngày.".encode("utf-8")).hexdigest()
    v2 = store.insert_policy_edit_version("POL-01", "Onboarding", "Bản sửa 45 ngày.", sha2, "Sửa nội dung", "NV-002")

    assert v1["version_number"] == 1 and v1["edited_by_code"] == "NV-001"
    assert v2["version_number"] == 2 and v2["edited_by_code"] == "NV-002"
    vers = store.list_policy_edit_versions("POL-01")
    assert [v["version_number"] for v in vers] == [2, 1]

    # Restore v1 as v3 (history preserved)
    v3 = store.insert_policy_edit_version("POL-01", "Onboarding", v1["content_text"], sha1, "Khôi phục từ v1", "NV-001")
    assert v3["version_number"] == 3
    assert len(store.list_policy_edit_versions("POL-01")) == 3

    # Soft-hide removes policy from SlackBot cache after kb_version bump
    clear_policy_cache()
    secs_v1 = load_policy_sections(lambda: store.list_policies_raw(), ttl_seconds=60.0, kb_version=1)
    assert search_policy_sections("POL-01", secs_v1)

    store.update_policy("POL-01", {"scope_status": "removed"})
    secs_v2 = load_policy_sections(lambda: store.list_policies_raw(), ttl_seconds=60.0, kb_version=2)
    assert search_policy_sections("POL-01", secs_v2) == []


def test_list_recent_changes_merges_vbpl_and_policy_newest_first() -> None:
    store = InMemoryAdminStore(policies=[], edit_versions=[])
    store.insert_policy_edit_version("POL-01", "Onboarding", "A", "sha1", "Sửa mục 1", "NV-001")
    store.insert_edit_version("vbpl-1", "<p>B</p>", "B", "sha2", "Khôi phục từ v1", "NV-002")
    events = store.list_recent_changes(limit=10)
    assert len(events) == 2
    assert {e["store_type"] for e in events} == {"policy", "vbpl"}
    assert any(e["action"] == "restore" for e in events)

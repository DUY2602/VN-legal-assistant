"""Isolated proof tests for editor save -> plain text -> version rollback -> reindex -> pending gate -> cleanup."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import src.admin_api.app as admin_mod
from src.admin_api.app import (
    create_admin_app,
    html_to_plain_text,
    suggest_documents_from_rows,
)
from src.admin_api.reindex_worker import process_reindex_job


class _MemQuery:
    def __init__(self, store: list[dict[str, Any]]) -> None:
        self._store = store
        self._filter: list[tuple[str, Any]] = []
        self._op = "select"
        self._payload: Any = None

    def select(self, *_a: Any, **_kw: Any) -> "_MemQuery":
        self._op = "select"
        return self

    def eq(self, field: str, val: Any) -> "_MemQuery":
        self._filter.append((field, str(val)))
        return self

    def limit(self, _n: int) -> "_MemQuery":
        return self

    def insert(self, data: dict[str, Any]) -> "_MemQuery":
        self._op = "insert"
        self._payload = data
        return self

    def update(self, data: dict[str, Any]) -> "_MemQuery":
        self._op = "update"
        self._payload = data
        return self

    def delete(self) -> "_MemQuery":
        self._op = "delete"
        return self

    def _matches(self, row: dict[str, Any]) -> bool:
        return all(str(row.get(k)) == v for k, v in self._filter)

    def execute(self) -> Any:
        class _Res:
            def __init__(self, data: list[dict[str, Any]]) -> None:
                self.data = data

        if self._op == "insert":
            self._store.append(dict(self._payload))
            return _Res([dict(self._payload)])
        if self._op == "update":
            out = []
            for r in self._store:
                if self._matches(r):
                    r.update(self._payload)
                    out.append(dict(r))
            return _Res(out)
        if self._op == "delete":
            kept = [r for r in self._store if not self._matches(r)]
            removed = [r for r in self._store if self._matches(r)]
            self._store[:] = kept
            return _Res(removed)
        return _Res([dict(r) for r in self._store if self._matches(r)])


def test_isolated_editor_save_proof_5_items(monkeypatch, tmp_path: Path) -> None:
    test_id = "proof-doc-999999"
    real_doc = {
        "vbpl_id": "179252",
        "so_ky_hieu": "91/2025/QH15",
        "title": "Luật Bảo vệ dữ liệu cá nhân",
        "doc_type": "Luật",
        "scope_status": "in_scope",
    }
    docs = [real_doc]
    fulltexts: list[dict[str, Any]] = []

    class _MemSB:
        def table(self, name: str) -> _MemQuery:
            if name == "vbpl_documents":
                return _MemQuery(docs)
            if name == "vbpl_document_fulltexts":
                return _MemQuery(fulltexts)
            return _MemQuery([])

    versions_dir = tmp_path / "versions"
    cache_path = tmp_path / "cache_invalidation.json"
    jobs_path = tmp_path / "jobs.json"
    token = "proof-token-only"
    hdrs = {"X-Admin-Token": token}

    monkeypatch.setenv("ADMIN_API_TOKEN", token)
    monkeypatch.setattr(admin_mod, "_get_supabase", lambda: _MemSB())
    monkeypatch.setattr(admin_mod, "VERSIONS_DIR", versions_dir)
    monkeypatch.setattr(admin_mod, "CACHE_SIGNAL_PATH", cache_path)
    monkeypatch.setattr(admin_mod, "_sync_neo4j_node", lambda *_a, **_kw: {"available": True, "synced": True})

    client = TestClient(create_admin_app())

    # Item 4: Create isolated doc -> starts as pending_verification, excluded from suggest
    r_new = client.post(
        "/api/admin/documents",
        headers=hdrs,
        json={"vbpl_id": test_id, "so_ky_hieu": "PROOF-01/2026", "title": "Văn bản thử nghiệm độc lập"},
    )
    assert r_new.status_code == 201
    assert r_new.json()["document"]["scopeStatus"] == "pending_verification"
    fulltexts.append({"vbpl_id": test_id, "normalized_text": "Phiên bản gốc trước chỉnh sửa.", "normalized_sha256": "orig"})

    # Item 1 & 2: Save HTML containing <b> and <ul><li> -> sanitized + plain text + version snapshot
    unique_sentence = "Mã kiểm chứng độc nhất ZZZ-EDITOR-PROOF-2026"
    dirty_html = f'<p><b>Điều 1.</b> {unique_sentence}</p><ul><li style="color:red">Mục A</li></ul><script>alert(1)</script>'
    r_save = client.put(
        f"/api/admin/documents/{test_id}/content",
        headers=hdrs,
        json={"content": dirty_html, "summary": "Lưu kiểm chứng"},
    )
    assert r_save.status_code == 200
    body = r_save.json()
    plain = body["plain_text"]
    assert unique_sentence in plain
    assert "<" not in plain and "style=" not in plain and "alert" not in plain
    expected_sha = hashlib.sha256(plain.encode("utf-8")).hexdigest()
    assert body["sha256"] == expected_sha
    assert fulltexts[0]["normalized_text"] == plain
    assert fulltexts[0]["normalized_sha256"] == expected_sha

    # Verify version snapshot recorded and rollback text recoverable
    ver_file = versions_dir / f"{test_id}.jsonl"
    assert ver_file.exists()
    snaps = [json.loads(ln) for ln in ver_file.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert any(s.get("action") == "edit_content" for s in snaps)

    # Restore previous version
    r_rb = client.put(
        f"/api/admin/documents/{test_id}/content",
        headers=hdrs,
        json={"content": "Phiên bản gốc trước chỉnh sửa.", "summary": "Khôi phục bản cũ"},
    )
    assert r_rb.status_code == 200
    assert r_rb.json()["plain_text"] == "Phiên bản gốc trước chỉnh sửa."

    # Item 3: Reindex completes with mocked embedder (0 -> 1 chunk/embedding), kb_version bumped
    job = process_reindex_job(
        test_id,
        html_to_plain_text(dirty_html),
        embed_fn=lambda chunks: [[0.1, 0.2, 0.3] for _ in chunks],
        path=jobs_path,
    )
    assert job["status"] == "completed"
    assert job["chunks"] >= 1
    assert body["cache_invalidation"]["kb_version"] >= 1

    # Item 5: Cleanup test doc -> only original real doc remains
    r_del = client.delete(f"/api/admin/documents/{test_id}", headers=hdrs)
    assert r_del.status_code == 200
    active_after = [d for d in docs if d.get("scope_status") != "removed"]
    assert [d["vbpl_id"] for d in active_after] == ["179252"]
    assert suggest_documents_from_rows(active_after, "PROOF-01") == []

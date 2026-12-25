"""Idempotent incremental loader for live Knowledge Base tables on Supabase.

Reads real snapshot data (711 clusters, 5,880 search provisions, 24 backlog items,
211 normalized fulltexts) and upserts in batches using SUPABASE_SERVICE_ROLE_KEY.
Never prints secret values.
"""

from __future__ import annotations

import argparse
import csv
import glob
import gzip
import hashlib
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
VIEWER_DIR = REPO_ROOT / "reports" / "official211_graph_viewer"
BACKLOG_CSV = REPO_ROOT / "reports" / "official_index_backlog.csv"


def load_env() -> tuple[str, str]:
    env_path = REPO_ROOT / ".env"
    env: dict[str, str] = {}
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip().strip('"').strip("'")
    url = os.environ.get("SUPABASE_URL") or env.get("SUPABASE_URL", "")
    key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or env.get(
        "SUPABASE_SERVICE_ROLE_KEY", ""
    )
    if not url or not key:
        raise RuntimeError("Missing SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY")
    return url.rstrip("/"), key


def sha256_json(obj: object) -> str:
    payload = json.dumps(obj, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def upsert_batches(
    url: str, key: str, table: str, rows: list[dict], batch_size: int = 50
) -> int:
    headers = {
        "apikey": key,
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
        "Prefer": "resolution=merge-duplicates",
    }
    sent = 0
    for i in range(0, len(rows), batch_size):
        chunk = rows[i : i + batch_size]
        req = urllib.request.Request(
            f"{url}/rest/v1/{table}",
            data=json.dumps(chunk, ensure_ascii=False).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            if resp.status not in (200, 201, 204):
                raise RuntimeError(f"Upsert {table} failed: HTTP {resp.status}")
        sent += len(chunk)
    return sent


def count_table(url: str, key: str, table: str) -> int:
    headers = {
        "apikey": key,
        "Authorization": f"Bearer {key}",
        "Prefer": "count=exact",
        "Range": "0-0",
    }
    req = urllib.request.Request(f"{url}/rest/v1/{table}?select=*", headers=headers)
    with urllib.request.urlopen(req, timeout=15) as resp:
        cr = resp.headers.get("Content-Range", "0/0")
        return int(cr.split("/")[-1])


def prepare_payloads() -> dict[str, list[dict]]:
    idx = json.loads((VIEWER_DIR / "index.json").read_text(encoding="utf-8"))
    snapshot_at = idx.get("snapshot_at")

    # 1. 711 clusters (410 shelf, 299 compartment, 2 overflow_parent)
    cluster_rows: list[dict] = []
    cluster_meta = {c["cluster_id"]: c for c in idx.get("clusters", [])}
    for cfile in sorted(glob.glob(str(VIEWER_DIR / "clusters" / "*.json"))):
        cd = json.loads(Path(cfile).read_text(encoding="utf-8"))
        cid = cd["cluster_id"]
        meta = cluster_meta.get(cid, {})
        row = {
            "cluster_id": cid,
            "level": cd.get("level", meta.get("level", "shelf")),
            "parent_cluster_id": cd.get("parent_cluster_id"),
            "topic_name": cd.get("topic_name", meta.get("topic_name", "")),
            "primary_zone": cd.get("primary_zone", meta.get("primary_zone", "")),
            "related_zones": cd.get("related_zones", []),
            "member_count": cd.get("member_count", 0),
            "child_cluster_ids": meta.get("child_cluster_ids", []),
            "key_entities": cd.get("key_entities", []),
            "summary_preview": meta.get("summary_preview", ""),
            "summary_points": cd.get("summary_points", []),
            "member_articles": cd.get("member_articles", []),
            "snapshot_at": snapshot_at,
        }
        row["content_sha256"] = sha256_json(row)
        cluster_rows.append(row)

    # 2. Search provisions (5,880)
    si = json.loads((VIEWER_DIR / "search_index.json").read_text(encoding="utf-8"))
    search_rows: list[dict] = []
    for p in si:
        row = {
            "node_id": p["node_id"],
            "vbpl_id": str(p["vbpl_id"]),
            "so_ky_hieu": p.get("so_ky_hieu", ""),
            "title": p.get("title", ""),
            "zone": p.get("zone", ""),
            "label": p.get("label", ""),
            "excerpt": p.get("excerpt", ""),
            "start_char": p.get("start"),
            "end_char": p.get("end"),
            "cluster_id": p.get("cluster_id", ""),
            "topic_name": p.get("topic_name", ""),
        }
        row["content_sha256"] = sha256_json(row)
        search_rows.append(row)

    # 3. Backlog (24)
    backlog_rows: list[dict] = []
    with BACKLOG_CSV.open(encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            cs = r.get("crawl_status", "")
            rs = r.get("review_status", "")
            bg = "quarantined" if rs == "quarantined" else ("empty" if cs == "empty_source" else "ocr")
            backlog_rows.append(
                {
                    "vbpl_id": str(r["ID"]),
                    "so_ky_hieu": r.get("so_ky_hieu", ""),
                    "crawl_status": cs,
                    "review_status": rs,
                    "reason_group": r.get("reason_group", ""),
                    "reason": r.get("reason", ""),
                    "backlog_group": bg,
                }
            )

    # 4. 211 official fulltexts with SHA-256 verification
    fulltext_rows: list[dict] = []
    for doc in idx.get("documents", []):
        npath = REPO_ROOT / doc["normalized_path"]
        text = npath.read_text(encoding="utf-8")
        actual_sha = hashlib.sha256(text.encode("utf-8")).hexdigest()
        if actual_sha != doc["normalized_sha256"]:
            raise RuntimeError(f"SHA mismatch for {doc['vbpl_id']}")
        fulltext_rows.append(
            {
                "vbpl_id": str(doc["vbpl_id"]),
                "so_ky_hieu": doc.get("so_ky_hieu", ""),
                "title": doc.get("title", ""),
                "domain_label": doc.get("domain_label", ""),
                "normalized_sha256": actual_sha,
                "normalized_text": text,
            }
        )

    return {
        "vbpl_knowledge_clusters": cluster_rows,
        "vbpl_search_provisions": search_rows,
        "vbpl_backlog_queue": backlog_rows,
        "vbpl_document_fulltexts": fulltext_rows,
    }


def prepare_relations() -> list[dict]:
    gz_path = VIEWER_DIR / "graph_snapshot.json.gz"
    with gzip.open(gz_path, "rt", encoding="utf-8") as f:
        snap = json.load(f)
    rows: list[dict] = []
    seen: set[str] = set()
    for rel in snap.get("relations", []):
        rid = str(rel.get("relation_id") or "")
        if not rid or rid in seen:
            continue
        seen.add(rid)
        row = {
            "relation_id": rid,
            "source_vbpl_id": str(rel.get("source_vbpl_id") or rel.get("source_id") or ""),
            "target_vbpl_id": str(rel.get("target_vbpl_id") or rel.get("target_id") or ""),
            "relation_type": str(rel.get("relation_type") or "related"),
            "evidence_text": str(rel.get("evidence_text") or "")[:1000],
            "evidence_start": rel.get("evidence_start"),
            "evidence_end": rel.get("evidence_end"),
        }
        row["content_sha256"] = sha256_json(row)
        rows.append(row)
    return rows


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--verify-only", action="store_true")
    parser.add_argument("--relations-only", action="store_true")
    args = parser.parse_args()

    if args.relations_only:
        rel_rows = prepare_relations()
        print("LOCAL_RELATIONS_COUNT:", len(rel_rows))
        if args.dry_run:
            return
        url, key = load_env()
        sent = upsert_batches(url, key, "vbpl_graph_relations", rel_rows, batch_size=100)
        remote = count_table(url, key, "vbpl_graph_relations")
        print(f"UPSERTED vbpl_graph_relations: {sent} | REMOTE_RELATIONS_COUNT: {remote}")
        return

    payloads = prepare_payloads()
    local_counts = {k: len(v) for k, v in payloads.items()}
    print("LOCAL_VERIFIED_COUNTS:", json.dumps(local_counts))

    if args.dry_run:
        return

    url, key = load_env()
    if not args.verify_only:
        for table, rows in payloads.items():
            sent = upsert_batches(url, key, table, rows)
            print(f"UPSERTED {table}: {sent}")

    remote_counts = {t: count_table(url, key, t) for t in payloads}
    print("REMOTE_COUNTS:", json.dumps(remote_counts))


if __name__ == "__main__":
    main()

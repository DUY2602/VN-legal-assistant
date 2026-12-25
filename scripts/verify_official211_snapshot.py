#!/usr/bin/env python3
"""Verify the compressed Stage 4 official-211 graph snapshot against its report."""
from __future__ import annotations

import gzip
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORT = ROOT / "reports/stage4_official211_report.json"


def main() -> None:
    report = json.loads(REPORT.read_text(encoding="utf-8"))
    artifact = report["snapshot_artifact"]
    snapshot_path = ROOT / artifact["path"]
    compressed = snapshot_path.read_bytes()
    payload = gzip.decompress(compressed)
    compressed_sha = hashlib.sha256(compressed).hexdigest()
    payload_sha = hashlib.sha256(payload).hexdigest()
    if compressed_sha != artifact["compressed_sha256"]:
        raise SystemExit("Compressed snapshot SHA-256 mismatch")
    if payload_sha != artifact["payload_sha256"]:
        raise SystemExit("Decompressed snapshot SHA-256 mismatch")
    snapshot = json.loads(payload.decode("utf-8"))
    if len(snapshot.get("documents", [])) != report["scope"]["official_documents"]:
        raise SystemExit("Snapshot document count differs from report")
    if len(snapshot.get("clusters", [])) != report["counts"]["clusters"]:
        raise SystemExit("Snapshot cluster count differs from report")
    if report["scope"]["backlog_overlap"] != 0:
        raise SystemExit("Report says backlog records overlap the graph")
    print(json.dumps({
        "verified": True,
        "path": artifact["path"],
        "compressed_bytes": len(compressed),
        "payload_bytes": len(payload),
        "compressed_sha256": compressed_sha,
        "payload_sha256": payload_sha,
        "documents": len(snapshot["documents"]),
        "clusters": len(snapshot["clusters"]),
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()

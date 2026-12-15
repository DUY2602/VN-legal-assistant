"""Remap empty source_vbpl_id / target_vbpl_id in vbpl_graph_relations
from independent official 211-doc metadata and verbatim normalized_text.
Default mode is --dry-run (no writes to Supabase).
"""
from __future__ import annotations

import argparse
import json
import os
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

from dotenv import load_dotenv
from supabase import create_client

ROOT = Path(__file__).resolve().parents[1]
INDEX_PATH = ROOT / "reports/official211_graph_viewer/index.json"
DRYRUN_REPORT = ROOT / "reports/relation_remap_dryrun.json"


def fetch_all(sb, table: str, select: str) -> list[dict]:
    rows, offset = [], 0
    while True:
        b = sb.table(table).select(select).range(offset, offset + 999).execute().data or []
        rows.extend(b)
        if len(b) < 1000:
            break
        offset += 1000
    return rows


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", default=False)
    parser.add_argument("--apply", action="store_true", default=False)
    args = parser.parse_args()
    is_dry = not args.apply

    load_dotenv(ROOT / ".env")
    sb = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"])

    idx = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
    docs = idx.get("documents", [])
    by_skh: dict[str, list[str]] = defaultdict(list)
    doc_skh: dict[str, str] = {}
    for d in docs:
        did = str(d["vbpl_id"])
        skh = str(d.get("so_ky_hieu", "")).strip()
        doc_skh[did] = skh
        if skh:
            by_skh[skh.lower()].append(did)

    fulltexts = {
        str(r["vbpl_id"]): r.get("normalized_text") or ""
        for r in fetch_all(sb, "vbpl_document_fulltexts", "vbpl_id,normalized_text")
    }
    rels = fetch_all(sb, "vbpl_graph_relations", "relation_id,relation_type,evidence_text,evidence_start,evidence_end")

    counts = Counter()
    ambiguous_cases = []
    mapped_both_samples = []
    to_apply = []

    for r in rels:
        ev = str(r.get("evidence_text") or "")
        s_off = r.get("evidence_start")
        e_off = r.get("evidence_end")

        # 1. Map source_vbpl_id via exact [start:end] offset match in normalized_text
        src_cands = []
        if ev and isinstance(s_off, int) and isinstance(e_off, int) and 0 <= s_off < e_off:
            for did, txt in fulltexts.items():
                if e_off <= len(txt) and txt[s_off:e_off] == ev:
                    src_cands.append(did)

        src_id = src_cands[0] if len(src_cands) == 1 else ""
        src_amb = len(src_cands) > 1

        # 2. Map target_vbpl_id via explicit so_ky_hieu in evidence_text
        tgt_cands = set()
        for m in re.findall(r"\d+/\d{4}/[A-ZĐ\-]+", ev, flags=re.IGNORECASE):
            for did in by_skh.get(m.lower(), []):
                if did != src_id:
                    tgt_cands.add(did)

        tgt_id = next(iter(tgt_cands)) if len(tgt_cands) == 1 else ""
        tgt_amb = len(tgt_cands) > 1

        if src_amb or tgt_amb:
            counts["ambiguous"] += 1
            if len(ambiguous_cases) < 20:
                ambiguous_cases.append({
                    "relation_id": r["relation_id"],
                    "src_cands": len(src_cands),
                    "tgt_cands": len(tgt_cands),
                    "evidence_text": ev[:120],
                })
        elif src_id and tgt_id:
            counts["mapped_both"] += 1
            to_apply.append({"relation_id": r["relation_id"], "source_vbpl_id": src_id, "target_vbpl_id": tgt_id})
            mapped_both_samples.append({
                "relation_id": r["relation_id"],
                "relation_type": r["relation_type"],
                "source_vbpl_id": src_id,
                "source_skh": doc_skh.get(src_id, ""),
                "target_vbpl_id": tgt_id,
                "target_skh": doc_skh.get(tgt_id, ""),
                "evidence_text": ev[:120],
            })
        elif src_id:
            counts["source_only"] += 1
        elif tgt_id:
            counts["target_only"] += 1
        else:
            counts["unmatched"] += 1

    if not is_dry:
        for item in to_apply:
            sb.table("vbpl_graph_relations").update({
                "source_vbpl_id": item["source_vbpl_id"],
                "target_vbpl_id": item["target_vbpl_id"],
            }).eq("relation_id", item["relation_id"]).execute()

    random.seed(42)
    samples = random.sample(mapped_both_samples, min(5, len(mapped_both_samples)))
    report = {
        "dry_run": is_dry,
        "applied_count": len(to_apply) if not is_dry else 0,
        "total_relations": len(rels),
        "counts": dict(counts),
        "random_samples_mapped_both": samples,
        "ambiguous_cases_sample": ambiguous_cases,
    }
    DRYRUN_REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"total": len(rels), "counts": dict(counts), "samples": len(samples), "ambiguous": counts["ambiguous"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()

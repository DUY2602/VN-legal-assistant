"""Full sync of 4 verified official docs into versions, fulltexts, chunks+vectors, and grounded relations."""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import uuid
from pathlib import Path

from dotenv import load_dotenv
from supabase import create_client

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.live_search_api import encode_query  # noqa: E402

SNAP_TAG = "20261218T091600+0700"
IDS = ["137984", "106969", "176657", "106949"]
ART_RE = re.compile(r"(?m)^(?:\s*)(Điều\s+(\d+[a-z]?)\b[^\n]*)")


def split_articles(text: str) -> list[dict]:
    matches = list(ART_RE.finditer(text))
    if not matches:
        return [{"label": "Đầu văn bản", "art_num": "0", "start": 0, "end": len(text), "text": text[:2000]}]
    out = []
    for i, m in enumerate(matches):
        start = m.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[start:end].strip()
        out.append({
            "label": m.group(1).strip()[:180],
            "art_num": m.group(2).strip(),
            "start": start,
            "end": end,
            "text": body,
        })
    return out


def main() -> None:
    sb = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"])
    all_docs = sb.table("vbpl_documents").select("vbpl_id,so_ky_hieu,title,domain_label,source_url").execute().data or []
    doc_map = {d["vbpl_id"]: d for d in all_docs}
    sym_to_id = {d["so_ky_hieu"]: d["vbpl_id"] for d in all_docs if d.get("so_ky_hieu")}

    total_chunks = 0
    total_rels = 0

    for vid in IDS:
        d = doc_map[vid]
        snap_dir = ROOT / "data" / "crawl_manifests" / vid / SNAP_TAG
        norm_text = (snap_dir / "normalized.txt").read_text(encoding="utf-8")
        sha = hashlib.sha256(norm_text.encode("utf-8")).hexdigest()
        ver_id = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"vnlegal.{vid}.v1"))

        sb.table("vbpl_document_versions").upsert({
            "version_id": ver_id,
            "vbpl_id": vid,
            "version_number": 1,
            "crawled_at": "2026-12-18T09:16:00+07:00",
            "source_manifest_path": f"data/crawl_manifests/{vid}/{SNAP_TAG}/manifest.json",
            "scope_status": "in_scope",
            "crawl_status": "crawled",
            "review_status": "verified",
            "hash_match": True,
            "structure_ok": True,
            "normalized_sha256": sha,
        }, on_conflict="version_id").execute()

        sb.table("vbpl_document_fulltexts").upsert({
            "vbpl_id": vid,
            "so_ky_hieu": d["so_ky_hieu"],
            "title": d["title"],
            "domain_label": d["domain_label"],
            "normalized_text": norm_text,
            "normalized_sha256": sha,
        }, on_conflict="vbpl_id").execute()

        articles = split_articles(norm_text)
        chunk_rows = []
        for idx, art in enumerate(articles):
            content = art["text"][:1800]
            emb = encode_query(content[:1000])
            chunk_rows.append({
                "chunk_id": str(uuid.uuid5(uuid.NAMESPACE_DNS, f"vnlegal.{vid}.v1.c{idx:04d}")),
                "vbpl_id": vid,
                "version_id": ver_id,
                "chunk_index": idx,
                "heading_path": art["label"],
                "article_number": art["art_num"],
                "source_start_char": art["start"],
                "source_end_char": art["end"],
                "source_document_url": d.get("source_url") or "https://congbao.chinhphu.vn/",
                "content": content,
                "content_sha256": hashlib.sha256(content.encode("utf-8")).hexdigest(),
                "embedding": emb,
            })

        for i in range(0, len(chunk_rows), 50):
            sb.table("vbpl_document_chunks").upsert(chunk_rows[i:i+50], on_conflict="chunk_id").execute()
        total_chunks += len(chunk_rows)

        # Grounded relations: only cite known so_ky_hieu actually appearing in norm_text
        rel_rows = []
        for sym, target_id in sym_to_id.items():
            if target_id == vid or not sym or len(sym) < 6:
                continue
            pos = norm_text.find(sym)
            if pos >= 0:
                ev_start = max(0, pos - 40)
                ev_end = min(len(norm_text), pos + len(sym) + 80)
                rel_rows.append({
                    "relation_id": f"p5_{vid}_to_{target_id}",
                    "source_vbpl_id": vid,
                    "target_vbpl_id": target_id,
                    "relation_type": "tham_chieu",
                    "evidence_text": norm_text[ev_start:ev_end],
                    "evidence_start": ev_start,
                    "evidence_end": ev_end,
                    "content_sha256": sha,
                })
        if rel_rows:
            sb.table("vbpl_graph_relations").upsert(rel_rows, on_conflict="relation_id").execute()
        total_rels += len(rel_rows)

    print(json.dumps({"docs": len(IDS), "chunks_upserted": total_chunks, "relations_upserted": total_rels}))


if __name__ == "__main__":
    main()

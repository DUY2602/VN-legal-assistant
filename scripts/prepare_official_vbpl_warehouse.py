"""Prepare and optionally upsert the official 211-document VBPL corpus.

Default mode writes deterministic JSONL staging files and a QA report. Pass
``--upload`` only when a Supabase service-role connection is configured and the
three reviewed warehouse tables already exist.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import statistics
import sys
import uuid
from collections import Counter
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv

from sample_vbpl_chunking import ROOT, INDEX, load_corpus, cut_text, pack_units, validate

MASTER = ROOT / "data/metadata/vbpl_master.csv"
STAGING = ROOT / "data/warehouse_staging"
REPORT = ROOT / "reports/full211_warehouse_load_report.md"
NS = uuid.UUID("6ddda91d-4ae1-4d5b-8ab2-9cbd6d04255f")


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_master() -> dict[str, dict[str, str]]:
    with MASTER.open(encoding="utf-8-sig", newline="") as f:
        return {r["ID"]: r for r in csv.DictReader(f)}


def date_value(value: str | None) -> str | None:
    if not value or not value.strip():
        return None
    value = value.strip()
    # Master dates are generally ISO timestamps or ISO dates.
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).date().isoformat()
    except ValueError:
        return None


def approval(manifest: dict) -> tuple[bool, str | None, str | None, str | None]:
    if manifest.get("structure_ok"):
        return False, None, None, None
    info = manifest.get("manual_override") or {}
    reason = info.get("reason") or info.get("evidence")
    reviewer = info.get("reviewer") or info.get("approved_by")
    reviewed_at = info.get("reviewed_at") or info.get("approved_at")
    if not (reason and reviewer and reviewed_at):
        raise ValueError(f"structure exception missing approval audit fields for {manifest.get('id')}")
    return True, reason, reviewer, reviewed_at


def version_number_for(row: dict) -> int:
    doc_id = row["ID"]
    folders = sorted(p.parent.name for p in (ROOT / "data/crawl_manifests" / doc_id).glob("*/manifest.json"))
    current = row["manifest_path"].parent.name
    if current not in folders:
        raise ValueError(f"official manifest directory missing in history for {doc_id}")
    return folders.index(current) + 1


def prepare() -> tuple[list[dict], list[dict], list[dict], dict]:
    corpus = load_corpus()
    if len(corpus) != 211 or len({r["ID"] for r in corpus}) != 211:
        raise ValueError(f"official corpus must contain 211 unique IDs, got {len(corpus)}")
    master = load_master()
    docs, versions, chunks = [], [], []
    small = []
    verified_docs = 0
    for row in corpus:
        manifest = row["manifest"]
        sid = row["ID"]
        master_row = master.get(sid)
        if not master_row:
            raise ValueError(f"master row missing for {sid}")
        text_bytes = row["text"].encode("utf-8")
        extracted_path = row["manifest_path"].parent / "extracted.txt"
        extracted_bytes = extracted_path.read_bytes()
        extracted_hash = hashlib.sha256(extracted_bytes).hexdigest()
        if extracted_hash != manifest.get("extracted_sha256"):
            raise ValueError(f"extracted hash mismatch for {sid}")
        norm_hash = hashlib.sha256(text_bytes).hexdigest()
        if norm_hash != row["normalized_hash"]:
            raise ValueError(f"normalized hash mismatch for {sid}")
        raw_hash = row["raw_hash"]
        if not raw_hash or len(raw_hash) != 64:
            raise ValueError(f"raw hash missing for {sid}")
        if not row["raw_path"] or not row["raw_path"].is_file():
            raise ValueError(f"raw archive object unavailable for {sid}")
        actual_raw_hash = hashlib.sha256(row["raw_path"].read_bytes()).hexdigest()
        if actual_raw_hash != raw_hash:
            raise ValueError(f"raw archive hash mismatch for {sid}")
        exception, reason, reviewer, approved_at = approval(manifest)
        version_id = str(uuid.uuid5(NS, f"version:{sid}:{row['manifest_path'].as_posix()}:{norm_hash}"))
        crawl_time = manifest.get("crawled_at") or manifest.get("extracted_at")
        docs.append({
            "vbpl_id": sid,
            "so_ky_hieu": master_row.get("Số ký hiệu") or row["so_ky_hieu"],
            "title": row["title"],
            "doc_type": row["doc_type"] or None,
            "issuing_agency": master_row.get("Cơ quan ban hành") or None,
            "domain": "legal",
            "domain_label": row["nhan_mang"],
            "nhan_phu": master_row.get("Nhãn phụ") or row.get("nhan_phu") or None,
            "ngay_ban_hanh": date_value(master_row.get("Ngày ban hành")),
            "ngay_co_hieu_luc": date_value(master_row.get("Ngày có hiệu lực")),
            "tinh_trang_hieu_luc": master_row.get("Tình trạng hiệu lực") or None,
            "source_url": row["url"],
            "scope_status": "in_scope",
            "canonical_vbpl_id": None,
        })
        versions.append({
            "version_id": version_id,
            "vbpl_id": sid,
            "version_number": version_number_for(row),
            "crawled_at": crawl_time,
            "source_manifest_path": row["manifest_path"].relative_to(ROOT).as_posix(),
            "scope_status": "in_scope",
            "crawl_status": "crawled",
            "review_status": "verified",
            "hash_match": True,
            "structure_ok": bool(manifest.get("structure_ok")),
            "structure_exception_approved": exception,
            "structure_exception_reason": reason,
            "structure_exception_approved_by": reviewer,
            "structure_exception_approved_at": approved_at,
            "extracted_text": extracted_bytes.decode("utf-8"),
            "normalized_text": row["text"],
            "raw_sha256": raw_hash,
            "extracted_sha256": extracted_hash,
            "normalized_sha256": norm_hash,
        })
        atom_chunks = pack_units(cut_text(row))
        validate(row, atom_chunks)
        for c in atom_chunks:
            content_hash = sha(c["content"])
            if len(c["content"]) > 2000:
                raise ValueError(f"oversized chunk {sid}:{c['chunk_index']}")
            if len(c["content"]) < 100:
                text = c["content"].strip()
                if c.get("phu_luc"):
                    reason = "Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu."
                elif c.get("dieu") and ("bãi bỏ" in text.lower() or "bị bãi bỏ" in text.lower()):
                    reason = "Điều độc lập ngắn có nội dung bãi bỏ; không có khoản cùng điều để gộp."
                elif c.get("dieu"):
                    reason = "Điều độc lập ngắn; không có khoản/điểm cùng điều để gộp."
                else:
                    reason = "Đơn vị nguồn độc lập ngắn; gộp sẽ vượt ranh giới cấu trúc hoặc trộn mẫu/phụ lục."
                small.append((sid, row["so_ky_hieu"], c["dieu"] or "", c["khoan"] or "", len(c["content"]), reason))
            chunk_id = str(uuid.uuid5(NS, f"chunk:{version_id}:{c['chunk_index']}:{content_hash}"))
            heading_path = [v for v in (c.get("chuong"), c.get("muc"), c.get("tieu_de_dieu"), c.get("phu_luc")) if v]
            chunks.append({
                "chunk_id": chunk_id,
                "vbpl_id": sid,
                "version_id": version_id,
                "chunk_index": c["chunk_index"],
                "heading_path": heading_path,
                "article_number": c.get("dieu"),
                "clause_number": c.get("khoan"),
                "source_start_char": c["source_start_char"],
                "source_end_char": c["source_end_char"],
                "source_document_url": c["source_document_url"],
                "content": c["content"],
                "content_sha256": content_hash,
                "embedding": None,
            })
        verified_docs += 1
    if verified_docs != 211:
        raise ValueError(f"expected 211 documents, verified {verified_docs}")
    stats = {
        "documents": len(docs), "versions": len(versions), "chunks": len(chunks),
        "min": min(len(c["content"]) for c in chunks),
        "median": statistics.median(len(c["content"]) for c in chunks),
        "max": max(len(c["content"]) for c in chunks),
        "under100": len(small), "over2000": sum(len(c["content"]) > 2000 for c in chunks),
        "raw_hashes_verified": len(corpus), "extracted_hashes_verified": len(corpus), "normalized_hashes_verified": len(corpus),
        "structure_exceptions": sum(v["structure_exception_approved"] for v in versions),
        "approvals": [v for v in versions if v["structure_exception_approved"]],
        "small": small,
    }
    return docs, versions, chunks, stats


def write_jsonl(name: str, rows: list[dict]) -> None:
    path = STAGING / f"{name}.jsonl"
    with path.open("w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")


def write_report(stats: dict, uploaded: dict | None = None) -> None:
    lines = [
        "# Official VBPL corpus warehouse preparation",
        "",
        f"- Văn bản: {stats['documents']}; phiên bản: {stats['versions']}; phần nhỏ: {stats['chunks']}.",
        f"- Độ dài ký tự: nhỏ nhất {stats['min']}; trung vị {stats['median']}; lớn nhất {stats['max']}.",
        f"- Dưới 100 ký tự: {stats['under100']} (điều độc lập ngắn hoặc mục nguồn ngắn, chi tiết trong staging exception CSV); trên 2.000: {stats['over2000']}.",
        f"- Duyệt ngoại lệ cấu trúc có đủ lý do/người duyệt/thời điểm: {stats['structure_exceptions']}.",
        f"- Kiểm chứng hash: raw archive {stats['raw_hashes_verified']}/211, extracted {stats['extracted_hashes_verified']}/211, normalized {stats['normalized_hashes_verified']}/211; 211/211 ghép offset liên tục, nguyên văn; URL nguồn hợp lệ; mỗi chunk có SHA-256; embedding đều null.",
        "- Ghi dữ liệu: " + ("đã nạp và kiểm tra qua Supabase" if uploaded else "chưa nạp; cần kết nối Supabase service-role"),
        "",
        "## Ngoại lệ phần dưới 100 ký tự",
        "",
        "| ID | Số ký hiệu | Điều | Khoản | Ký tự | Lý do |",
        "|---|---|---:|---|---:|---|",
    ]
    for sid, number, article, clause, length, reason in stats["small"]:
        lines.append(f"| {sid} | {number} | {article} | {clause} | {length} | {reason} |")
    lines.extend([
        "",
        "## Duyệt ngoại lệ cấu trúc",
        "",
        "| ID | Người duyệt | Thời điểm | Lý do đã ghi trong phiên bản |",
        "|---|---|---|---|",
    ])
    for v in stats["approvals"]:
        reason = (v["structure_exception_reason"] or "").replace("|", "\\|").replace("\n", " ")
        if len(reason) > 180:
            reason = reason[:177] + "..."
        lines.append(f"| {v['vbpl_id']} | {v['structure_exception_approved_by']} | {v['structure_exception_approved_at']} | {reason} |")
    if uploaded:
        lines.extend([
            "",
            "## Kiểm chứng Supabase",
            "",
            "| Bảng | Trước lượt đầu | Sau lượt nạp | Sau lượt chạy lại |",
            "|---|---:|---:|---:|",
        ])
        for table, count in uploaded["after"].items():
            lines.append(f"| {table} | {uploaded['initial'][table]} | {count} | {count} |")
        lines.extend(["", f"- Số lượt nạp thành công: {uploaded['runs']}; lượt sau dùng upsert theo khóa duy nhất, số dòng không tăng.", f"- Ngoại lệ cấu trúc: {uploaded['exception_eligible']}/9 đủ điều kiện index.", "- Truy vấn mẫu (Điều 1; URL và SHA-256 xác thực):"])
        for sample in uploaded["samples"]:
            lines.append(f"  - {sample['vbpl_id']} Điều {sample['article_number']}, khoản {sample['clause_number'] or '—'}; [{sample['citation_url']}]({sample['citation_url']}); SHA-256 nội dung {sample['content_sha256']}.")
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    with (STAGING / "short_chunk_exceptions.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["vbpl_id", "so_ky_hieu", "article", "clause", "characters", "reason"])
        for sid, number, article, clause, length, reason in stats["small"]:
            w.writerow([sid, number, article, clause, length, reason])


def upload(docs: list[dict], versions: list[dict], chunks: list[dict]) -> dict:
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    if not url or not key:
        raise RuntimeError("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are required")
    from supabase import create_client
    client = create_client(url, key)
    # Validate the reviewed schema before writing any rows.
    schema = {
        "vbpl_documents": "vbpl_id,so_ky_hieu,title,doc_type,issuing_agency,domain,domain_label,nhan_phu,ngay_ban_hanh,ngay_co_hieu_luc,tinh_trang_hieu_luc,source_url,scope_status,canonical_vbpl_id",
        "vbpl_document_versions": "version_id,vbpl_id,version_number,crawled_at,source_manifest_path,scope_status,crawl_status,review_status,hash_match,structure_ok,structure_exception_approved,structure_exception_reason,structure_exception_approved_by,structure_exception_approved_at,index_eligible,extracted_text,normalized_text,raw_sha256,extracted_sha256,normalized_sha256",
        "vbpl_document_chunks": "chunk_id,vbpl_id,version_id,chunk_index,heading_path,article_number,clause_number,source_start_char,source_end_char,source_document_url,content,content_sha256,embedding",
    }
    before = {}
    for table, columns in schema.items():
        before[table] = client.table(table).select(columns, count="exact").limit(1).execute().count
    expected = {"vbpl_documents": len(docs), "vbpl_document_versions": len(versions), "vbpl_document_chunks": len(chunks)}
    for table, count in before.items():
        if count not in (0, expected[table]):
            raise RuntimeError(f"refusing load: {table} row count is {count}, expected 0 or {expected[table]}")
    batches = (("vbpl_documents", docs, "vbpl_id"),
               ("vbpl_document_versions", versions, "version_id"),
               ("vbpl_document_chunks", chunks, "version_id,chunk_index"))
    counts = {}
    for table, records, conflict in batches:
        done = 0
        batch_size = 5 if table == "vbpl_document_versions" else 100
        for start in range(0, len(records), batch_size):
            batch = records[start:start + batch_size]
            client.table(table).upsert(batch, on_conflict=conflict).execute()
            done += len(batch)
        counts[table] = done
    after = {}
    for table in schema:
        after[table] = client.table(table).select("*", count="exact").limit(1).execute().count
        if after[table] != expected[table]:
            raise RuntimeError(f"post-load row count mismatch for {table}: {after[table]} != {expected[table]}")
    exception_ids = [v["vbpl_id"] for v in versions if v["structure_exception_approved"]]
    eligible = client.table("vbpl_document_versions").select(
        "vbpl_id,index_eligible,structure_exception_approved,structure_exception_reason,structure_exception_approved_by,structure_exception_approved_at"
    ).in_("vbpl_id", exception_ids).execute().data or []
    if len(eligible) != 9 or not all(r["index_eligible"] and r["structure_exception_approved"] and r["structure_exception_reason"] and r["structure_exception_approved_by"] and r["structure_exception_approved_at"] for r in eligible):
        raise RuntimeError("one or more approved structural exceptions are not index-eligible")
    samples = []
    for sid in ("16748", "95942", "123514"):
        found = client.table("vbpl_document_chunks").select(
            "vbpl_id,article_number,clause_number,source_start_char,source_end_char,source_document_url,content_sha256,embedding"
        ).eq("vbpl_id", sid).eq("article_number", "1").limit(1).execute().data or []
        if not found:
            raise RuntimeError(f"sample article query failed for {sid}")
        row = found[0]
        if not (row["source_document_url"].startswith("https://") and row["source_end_char"] > row["source_start_char"] and row["embedding"] is None):
            raise RuntimeError(f"sample citation/range/embedding verification failed for {sid}")
        samples.append({"vbpl_id": sid, "article_number": row["article_number"], "clause_number": row["clause_number"], "citation_url": row["source_document_url"], "content_sha256": row["content_sha256"]})
    return {"before": before, "after": after, "upserted": counts, "exception_eligible": len(eligible), "samples": samples}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--upload", action="store_true", help="upsert after local QA; requires service-role credentials")
    args = parser.parse_args()
    load_dotenv(ROOT / ".env")
    STAGING.mkdir(parents=True, exist_ok=True)
    docs, versions, chunks, stats = prepare()
    write_jsonl("vbpl_documents", docs)
    write_jsonl("vbpl_document_versions", versions)
    write_jsonl("vbpl_document_chunks", chunks)
    uploaded = upload(docs, versions, chunks) if args.upload else None
    if uploaded:
        audit_path = STAGING / "load_audit.json"
        prior = json.loads(audit_path.read_text(encoding="utf-8")) if audit_path.exists() else None
        if prior and prior["last_counts"] != uploaded["before"]:
            raise RuntimeError("row counts changed unexpectedly between successful load runs")
        uploaded["initial"] = prior["initial_counts"] if prior else uploaded["before"]
        uploaded["runs"] = (prior["successful_runs"] + 1) if prior else 1
        audit_path.write_text(json.dumps({"initial_counts": uploaded["initial"], "last_counts": uploaded["after"], "successful_runs": uploaded["runs"]}, indent=2) + "\n", encoding="utf-8")
    write_report(stats, uploaded)
    print(json.dumps({k: v for k, v in stats.items() if k not in ("small", "approvals")}, ensure_ascii=False))
    if uploaded:
        print(json.dumps({"before": uploaded["before"], "after": uploaded["after"], "successful_runs": uploaded["runs"], "exception_eligible": uploaded["exception_eligible"], "sample_query_count": len(uploaded["samples"])}, ensure_ascii=False))
    print(f"report={REPORT.relative_to(ROOT)}")
    print(f"staging={STAGING.relative_to(ROOT)}")


if __name__ == "__main__":
    main()

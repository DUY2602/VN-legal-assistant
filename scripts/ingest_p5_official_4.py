"""Incremental, idempotent ingestion of 4 verified official-source documents (Priority 5 Part 2)."""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from pathlib import Path

import pymupdf
from dotenv import load_dotenv
from supabase import create_client

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.live_search_api import encode_query  # noqa: E402

RAW_BASE = ROOT.parent / "VN-legal-raw-archive" / "p5_official_candidates_20261218"
SNAP_TAG = "20261218T091600+0700"

DOCS = [
    {
        "vbpl_id": "137984",
        "so_ky_hieu": "07/VBHN-BCT",
        "title": "Quyết định ban hành Danh mục hàng hóa, dịch vụ thiết yếu phải đăng ký hợp đồng theo mẫu, điều kiện giao dịch chung",
        "doc_type": "Văn bản hợp nhất",
        "issuing_agency": "Bộ Công Thương",
        "domain": "legal",
        "domain_label": "2. Hợp đồng / dân sự / thương mại / tranh chấp",
        "ngay_ban_hanh": "2019-08-25",
        "tinh_trang_hieu_luc": "Chưa xác định",
        "source_url": "https://congbao.chinhphu.vn/",
        "pdfs": ["2019_645 + 646_07-VBHN-BCT.pdf"],
    },
    {
        "vbpl_id": "106969",
        "so_ky_hieu": "12/VBHN-BCT",
        "title": "Thông tư hướng dẫn đăng ký hoạt động nhượng quyền thương mại",
        "doc_type": "Văn bản hợp nhất",
        "issuing_agency": "Bộ Công Thương",
        "domain": "legal",
        "domain_label": "2. Hợp đồng / dân sự / thương mại / tranh chấp",
        "ngay_ban_hanh": "2016-07-09",
        "tinh_trang_hieu_luc": "Chưa xác định",
        "source_url": "https://congbao.chinhphu.vn/",
        "pdfs": ["12_VBHN-BCT(14461).pdf"],
    },
    {
        "vbpl_id": "176657",
        "so_ky_hieu": "11/VBHN-VPQH",
        "title": "Văn bản hợp nhất Bộ luật Hình sự",
        "doc_type": "Văn bản hợp nhất",
        "issuing_agency": "Văn phòng Quốc hội",
        "domain": "legal",
        "domain_label": "3. Công nghệ / giao dịch điện tử / dữ liệu",
        "ngay_ban_hanh": "2025-02-24",
        "tinh_trang_hieu_luc": "Chưa xác định",
        "source_url": "https://congbao.chinhphu.vn/",
        "pdfs": [
            "2025_507 + 508_11-VBHN-VPQH.pdf",
            "2025_509 + 510_11-VBHN-VPQH.pdf",
            "2025_511 + 512_11-VBHN-VPQH.pdf",
            "2025_513 + 514_11-VBHN-VPQH.pdf",
        ],
    },
    {
        "vbpl_id": "106949",
        "so_ky_hieu": "06/VBHN-BCT",
        "title": "Thông tư quy định về quản lý website thương mại điện tử",
        "doc_type": "Văn bản hợp nhất",
        "issuing_agency": "Bộ Công Thương",
        "domain": "legal",
        "domain_label": "2. Hợp đồng / dân sự / thương mại / tranh chấp",
        "ngay_ban_hanh": "2016-06-21",
        "tinh_trang_hieu_luc": "Chưa xác định",
        "source_url": "https://congbao.chinhphu.vn/",
        "pdfs": ["06_VBHN-BCT(14450).pdf"],
    },
]

ART_RE = re.compile(r"(?m)^(?:\s*)(Điều\s+(\d+[a-z]?)\b[^\n]*)")


def extract_normalized(doc_cfg: dict) -> str:
    parts = []
    for pdf_name in doc_cfg["pdfs"]:
        pdf_path = RAW_BASE / doc_cfg["vbpl_id"] / pdf_name
        pdf = pymupdf.open(pdf_path)
        for page in pdf:
            parts.append(page.get_text())
    raw = "\n".join(parts)
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in raw.splitlines()]
    return "\n".join(ln for ln in lines if ln)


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
    summary = []

    for cfg in DOCS:
        vid = cfg["vbpl_id"]
        norm_text = extract_normalized(cfg)
        sha = hashlib.sha256(norm_text.encode("utf-8")).hexdigest()

        snap_dir = ROOT / "data" / "crawl_manifests" / vid / SNAP_TAG
        snap_dir.mkdir(parents=True, exist_ok=True)
        (snap_dir / "normalized.txt").write_text(norm_text, encoding="utf-8")
        (snap_dir / "manifest.json").write_text(json.dumps({
            "vbpl_id": vid,
            "so_ky_hieu": cfg["so_ky_hieu"],
            "title": cfg["title"],
            "source_url": cfg["source_url"],
            "normalized_sha256": sha,
            "normalized_chars": len(norm_text),
            "snapshot": SNAP_TAG,
        }, ensure_ascii=False, indent=2), encoding="utf-8")

        sb.table("vbpl_documents").upsert({
            "vbpl_id": vid,
            "so_ky_hieu": cfg["so_ky_hieu"],
            "title": cfg["title"],
            "doc_type": cfg["doc_type"],
            "issuing_agency": cfg["issuing_agency"],
            "domain": cfg["domain"],
            "domain_label": cfg["domain_label"],
            "ngay_ban_hanh": cfg["ngay_ban_hanh"],
            "tinh_trang_hieu_luc": cfg["tinh_trang_hieu_luc"],
            "source_url": cfg["source_url"],
            "scope_status": "in_scope",
        }, on_conflict="vbpl_id").execute()

        articles = split_articles(norm_text)
        prov_rows = []
        for idx, art in enumerate(articles):
            prov_rows.append({
                "node_id": f"{vid}::art::{art['art_num']}::{idx}",
                "vbpl_id": vid,
                "so_ky_hieu": cfg["so_ky_hieu"],
                "title": cfg["title"],
                "zone": cfg["domain"],
                "label": art["label"],
                "excerpt": art["text"][:1200],
                "start_char": art["start"],
                "end_char": art["end"],
                "content_sha256": sha,
            })

        for i in range(0, len(prov_rows), 100):
            sb.table("vbpl_search_provisions").upsert(prov_rows[i:i+100], on_conflict="node_id").execute()

        # Verify embedding dimension on first article
        vec = encode_query(articles[0]["text"][:1000])
        summary.append({
            "vbpl_id": vid,
            "so_ky_hieu": cfg["so_ky_hieu"],
            "chars": len(norm_text),
            "sha256": sha[:16],
            "provisions": len(prov_rows),
            "vec_dim": len(vec),
        })

    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

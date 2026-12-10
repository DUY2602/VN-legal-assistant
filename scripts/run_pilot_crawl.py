"""
Pilot Crawler (20 Hard Samples) implementing docs/CRAWL_SPEC.md.
Generates 4 components per document:
1. Raw original file in append-only archive: data/raw_archive/<id>/<ts>/
2. Extracted text: data/crawl_manifests/<id>/<ts>/extracted.txt
3. Normalized text: data/crawl_manifests/<id>/<ts>/normalized.txt
4. Manifest JSON: data/crawl_manifests/<id>/<ts>/manifest.json

Also verifies append-only overwrite rejection and builds pilot_index.json automatically.
"""

import hashlib
import json
import os
import re
import unicodedata
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import requests

TZ = timezone(timedelta(hours=7))
NORM_VERSION = "v1.0"
EXTRACTION_METHOD = "vbpl_nextjs_rsc_html_bs4"
EXTRACTION_TOOL_VERSION = "bs4-4.x+python3"

RAW_ARCHIVE_ROOT = Path("data/raw_archive")
MANIFEST_ROOT = Path("data/crawl_manifests")
MASTER_CSV = Path("data/metadata/vbpl_master.csv")
OCR_META_JSON = Path("data/metadata/ocr_metadata.json")

# 20 Hard Sample Documents covering all required categories
PILOT_SAMPLES: List[Tuple[str, str]] = [
    # Nhóm 1: SHTT / Bản quyền / Phần mềm (văn bản thường + VBHN + sửa đổi)
    ("187492", "Văn bản thường (Nhóm 1 - SHTT): Luật sửa đổi Luật SHTT 2025"),
    ("185823", "Văn bản thường (Nhóm 1 - SHTT): NĐ 341/2025 xử phạt quyền tác giả"),
    ("186984", "Văn bản thường (Nhóm 1 - SHTT): TT 06/2026/TT-BTC (vừa sửa ký tự Kirin)"),
    ("155691", "Văn bản biên được giữ (Nhóm 1 - SHTT): NĐ 129/2021/NĐ-CP"),
    ("160235", "Văn bản thường (Nhóm 1 - SHTT): NĐ 17/2023/NĐ-CP"),
    # Nhóm 2: Hợp đồng / Dân sự / Thương mại (văn bản thường + dính văn bản sau phần ký)
    ("179725", "Văn bản thường (Nhóm 2 - Hợp đồng): TT 42/2025/TT-BCT"),
    ("165576", "Văn bản thường (Nhóm 2 - Hợp đồng/TMĐT): TT 03/2024/TT-BCT"),
    ("95942", "Văn bản từng dính văn bản khác sau phần ký (Nhóm 2): Bộ luật Dân sự 91/2015/QH13"),
    ("26117", "Văn bản từng dính văn bản khác sau phần ký (Nhóm 2): Luật Thương mại 36/2005/QH11"),
    # Nhóm 3: Công nghệ / Giao dịch điện tử / Dữ liệu
    ("105007", "Văn bản thường (Nhóm 3 - Công nghệ/TMĐT): TT 04/2016/TT-BCT"),
    ("136337", "Văn bản thường (Nhóm 3 - CNTT): TT 45/2015/TT-BTNMT"),
    ("162126", "Văn bản thường (Nhóm 3 - Chuyển giao CN): TT 14/2023/TT-BKHCN"),
    # VBHN (file đính kèm / không hiển thị tình trạng hiệu lực)
    ("89fa0ef0-b245-11f1-887d-83005783852f", "VBHN (UUID, Nhóm 1): 04/VBHN-BKHCN"),
    ("154197", "VBHN thiếu text trên repo (Nhóm 1): 01/VBHN-BKHCN"),
    # Bản quét qua OCR
    ("174351", "Văn bản bản quét qua OCR (Nhóm 2): 14/VBHN-BCT (41 trang, 35 uncertain tokens)"),
    # Nguồn trống (needs_text)
    ("167804", "Văn bản nguồn trống (Nhóm 2): 07/2024/QĐ-TTg"),
    ("141690", "Văn bản nguồn trống (Nhóm 2): 35/2020/NĐ-CP"),
    # Trùng số ký hiệu (68-TT-LB)
    ("10954", "Văn bản trùng số ký hiệu - Bản chính (Nhóm 2): 68-TT-LB"),
    ("108863", "Văn bản trùng số ký hiệu - Bản trùng (Nhóm 2): 68-TT-LB"),
    # Ngoài phạm vi (kiểm chứng chặn không crawl / không vào chỉ mục)
    ("17057", "Ngoài phạm vi (Kế hoạch triển khai): 1985/2005/QĐ-BTP"),
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def write_append_only(target_dir: Path, filename: str, content: bytes) -> Path:
    """Append-only writer: refuses to overwrite if file/version already exists."""
    target_path = target_dir / filename
    if target_path.exists():
        raise FileExistsError(f"Append-only violation: {target_path} already exists; overwrite refused.")
    target_dir.mkdir(parents=True, exist_ok=True)
    with open(target_path, "xb") as f:
        f.write(content)
    return target_path


def normalize_legal_text(raw_text: str) -> str:
    """Apply declared normalization rules (v1.0): NFC, strip control chars, clean blank lines."""
    txt = unicodedata.normalize("NFC", raw_text)
    txt = txt.replace("\r\n", "\n").replace("\r", "\n")
    # Remove ASCII control characters except \n and \t
    txt = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", txt)
    # Collapse trailing spaces on lines and >2 consecutive newlines
    lines = [re.sub(r"[ \t]+$", "", line) for line in txt.split("\n")]
    txt = "\n".join(lines)
    txt = re.sub(r"\n{3,}", "\n\n", txt).strip() + "\n"
    return txt


def analyze_structure(text: str) -> Dict[str, Any]:
    """Extract structural metrics and check for trailing text after signature."""
    chapters = re.findall(r"(?m)^\s*Chương\s+[IVXLCDM0-9]+", text)
    articles = re.findall(r"(?m)^\s*Điều\s+(\d+[a-z]?)\b", text)
    clauses = re.findall(r"(?m)^\s*\d+\.\s+", text)
    points = re.findall(r"(?m)^\s*[a-zđ]\)\s+", text)
    appendices = re.findall(r"(?im)^\s*Phụ\s+lục\b", text)

    art_nums = []
    for a in articles:
        m = re.match(r"(\d+)", a)
        if m:
            art_nums.append(int(m.group(1)))

    missing_or_dup = []
    if art_nums:
        seen = set()
        for n in art_nums:
            if n in seen:
                missing_or_dup.append(f"dup:{n}")
            seen.add(n)
        expected = set(range(1, max(art_nums) + 1))
        for m_num in sorted(expected - seen):
            if len(missing_or_dup) < 10:
                missing_or_dup.append(f"miss:{m_num}")

    sig_matches = list(re.finditer(r"(?im)(?:Nơi nhận:|KT\.\s*(?:BỘ TRƯỞNG|THỦ TƯỚNG)|TM\.\s*CHÍNH PHỦ|CHỦ TỊCH\s+QUỐC HỘI)", text))
    has_sig = len(sig_matches) > 0
    trailing_after_sig = False
    if has_sig:
        # Check if another full document header appears after the first signature block
        after_first_sig = text[sig_matches[0].end():]
        if re.search(r"CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM", after_first_sig, re.I):
            trailing_after_sig = True

    return {
        "num_chapters": len(chapters),
        "num_articles_main": len(articles),
        "first_article": articles[0] if articles else None,
        "last_article": articles[-1] if articles else None,
        "missing_or_duplicate_articles": missing_or_dup,
        "num_clauses": len(clauses),
        "num_points": len(points),
        "num_appendices": len(appendices),
        "has_signature_block": has_sig,
        "trailing_text_after_signature": trailing_after_sig,
    }


class _TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.skip_depth = 0
        self.chunks: List[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript"):
            self.skip_depth += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript") and self.skip_depth > 0:
            self.skip_depth -= 1
        elif tag in ("p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4"):
            self.chunks.append("\n")

    def handle_data(self, data):
        if self.skip_depth == 0:
            s = data.strip()
            if s:
                self.chunks.append(s + " ")


def _html_to_text(html_fragment: str) -> str:
    p = _TextExtractor()
    p.feed(html_fragment)
    return re.sub(r"\n{2,}", "\n", "".join(p.chunks)).strip()


def extract_vbpl_content(html_bytes: bytes) -> Tuple[str, str]:
    """Extract main legal document text from vbpl.vn HTML (Next.js RSC or classic)."""
    html = html_bytes.decode("utf-8", errors="replace")

    # 1. Try Next.js RSC script payloads containing full legal text
    candidates = []
    for m in re.finditer(r"<script[^>]*>(.*?)</script>", html, re.S | re.I):
        s = m.group(1)
        if "Điều 1" in s or "CỘNG HÒA XÃ HỘI" in s:
            unescaped = (
                s.replace("\\n", "\n")
                .replace('\\"', '"')
                .replace("\\u003c", "<")
                .replace("\\u003e", ">")
            )
            txt = _html_to_text(unescaped)
            if len(txt) > 300:
                candidates.append(txt)

    if candidates:
        return max(candidates, key=len), "vbpl_nextjs_rsc"

    # 2. Fallback to full HTML body text
    return _html_to_text(html), "vbpl_html_body"


def run_pilot():
    master = pd.read_csv(MASTER_CSV, dtype={"ID": str})
    master["ID"] = master["ID"].str.strip()
    master_map = master.set_index("ID")

    ocr_ids = set()
    if OCR_META_JSON.exists():
        with open(OCR_META_JSON, "r", encoding="utf-8") as f:
            for item in json.load(f):
                ocr_ids.add(str(item["doc_id"]).strip())

    run_ts = datetime.now(TZ).strftime("%Y%m%dT%H%M%S+0700")
    results_rows = []
    pilot_index_docs = []

    # Verify append-only overwrite rejection on a test path
    test_dir = RAW_ARCHIVE_ROOT / "_append_only_test" / run_ts
    write_append_only(test_dir, "probe.txt", b"initial_version")
    overwrite_blocked = False
    try:
        write_append_only(test_dir, "probe.txt", b"overwrite_attempt")
    except FileExistsError as e:
        overwrite_blocked = True
        overwrite_error_msg = str(e)
    print(f"[APPEND-ONLY CHECK] Overwrite blocked = {overwrite_blocked} | {overwrite_error_msg}")

    for doc_id, reason in PILOT_SAMPLES:
        if doc_id not in master_map.index:
            print(f"[WARN] {doc_id} not in vbpl_master.csv")
            continue

        row = master_map.loc[doc_id]
        so_kh = str(row["Số ký hiệu"])
        ten_vb = str(row["Tên văn bản"])
        loai_vb = str(row["Loại văn bản"])
        domain_label = str(row["Nhãn chính"]) if pd.notna(row["Nhãn chính"]) else str(row["Lĩnh vực"])
        scope_status = str(row["scope_status"])
        canonical_id = str(row["canonical_id"]) if pd.notna(row["canonical_id"]) and str(row["canonical_id"]).strip() else None

        is_uuid = "-" in doc_id
        source_url = f"https://vbpl.vn/van-ban/chi-tiet/{doc_id}" if is_uuid else f"https://vbpl.vn/van-ban/noi-dung/{doc_id}"

        ver_manifest_dir = MANIFEST_ROOT / doc_id / run_ts
        ver_manifest_dir.mkdir(parents=True, exist_ok=True)
        ver_raw_dir = RAW_ARCHIVE_ROOT / doc_id / run_ts

        crawled_at = datetime.now(TZ).isoformat(timespec="seconds")
        issues: List[str] = []
        failure_reason: Optional[str] = None
        raw_files_meta = []
        ext_sha = None
        norm_sha = None
        ext_chars = 0
        norm_chars = 0
        struct = {
            "num_chapters": 0, "num_articles_main": 0, "first_article": None, "last_article": None,
            "missing_or_duplicate_articles": [], "num_clauses": 0, "num_points": 0,
            "num_appendices": 0, "has_signature_block": False, "trailing_text_after_signature": False,
        }
        method_used = None
        hash_match = False
        structure_ok = False

        if scope_status in ("out_of_scope", "duplicate"):
            crawl_status = "not_started"
            review_status = "pending_review"
            failure_reason = f"Skipped crawl because scope_status={scope_status}"
            issues.append(str(row["scope_reason"]))
        else:
            try:
                resp = requests.get(source_url, timeout=20, headers={"User-Agent": "Mozilla/5.0"})
                raw_bytes = resp.content
                raw_sha = sha256_bytes(raw_bytes)
                raw_path = write_append_only(ver_raw_dir, f"{doc_id}.html", raw_bytes)
                raw_files_meta.append({
                    "path": str(raw_path).replace("\\", "/"),
                    "format": "html",
                    "size_bytes": len(raw_bytes),
                    "page_count": None,
                    "sha256": raw_sha,
                })

                extracted_txt, method_used = extract_vbpl_content(raw_bytes)
                # Check if OCR doc or empty source
                if doc_id in ocr_ids:
                    # For OCR docs, also check local raw_text if vbpl HTML only has PDF attachment
                    local_txt_path = Path("data/raw_text") / (so_kh.replace("/", "_") + ".txt")
                    if len(extracted_txt) < 500 and local_txt_path.exists():
                        extracted_txt = local_txt_path.read_text(encoding="utf-8", errors="replace")
                        method_used = "EasyOCR_1.7.2_from_ocr_metadata"

                if len(extracted_txt.strip()) < 150 or "Tìm kiếm nâng cao" in extracted_txt[:200] and "Điều 1" not in extracted_txt:
                    # Check if vbpl.vn had empty body
                    if len(extracted_txt.strip()) < 150:
                        crawl_status = "empty_source"
                        review_status = "pending_review"
                        failure_reason = "Source page returned empty or non-content text (<150 chars)"
                        issues.append("empty_source")
                    else:
                        crawl_status = "crawled"
                        norm_txt = normalize_legal_text(extracted_txt)
                        ext_sha = sha256_text(extracted_txt)
                        norm_sha = sha256_text(norm_txt)
                        ext_chars = len(extracted_txt)
                        norm_chars = len(norm_txt)

                        (ver_manifest_dir / "extracted.txt").write_text(extracted_txt, encoding="utf-8")
                        (ver_manifest_dir / "normalized.txt").write_text(norm_txt, encoding="utf-8")
                        hash_match = (sha256_bytes(raw_path.read_bytes()) == raw_sha)
                        struct = analyze_structure(norm_txt)
                        structure_ok = not struct["trailing_text_after_signature"] and norm_chars > 150

                        if doc_id in ocr_ids:
                            review_status = "ocr_unverified"
                            issues.append("ocr_unverified: awaiting independent human review of uncertain tokens & numbers")
                        elif struct["trailing_text_after_signature"]:
                            review_status = "quarantined"
                            issues.append("trailing_text_after_signature: detected another document header after signature")
                        elif not structure_ok:
                            review_status = "quarantined"
                            issues.append("structure_check_failed")
                        else:
                            review_status = "verified"
                else:
                    crawl_status = "crawled"
                    norm_txt = normalize_legal_text(extracted_txt)
                    ext_sha = sha256_text(extracted_txt)
                    norm_sha = sha256_text(norm_txt)
                    ext_chars = len(extracted_txt)
                    norm_chars = len(norm_txt)

                    (ver_manifest_dir / "extracted.txt").write_text(extracted_txt, encoding="utf-8")
                    (ver_manifest_dir / "normalized.txt").write_text(norm_txt, encoding="utf-8")
                    hash_match = (sha256_bytes(raw_path.read_bytes()) == raw_sha)
                    struct = analyze_structure(norm_txt)
                    structure_ok = not struct["trailing_text_after_signature"] and norm_chars > 150

                    if doc_id in ocr_ids:
                        review_status = "ocr_unverified"
                        issues.append("ocr_unverified: awaiting independent human review of uncertain tokens & numbers")
                    elif struct["trailing_text_after_signature"]:
                        review_status = "quarantined"
                        issues.append("trailing_text_after_signature: detected another document header after signature")
                    elif not structure_ok:
                        review_status = "quarantined"
                        issues.append("structure_check_failed")
                    else:
                        review_status = "verified"
            except Exception as exc:
                crawl_status = "failed"
                review_status = "pending_review"
                failure_reason = str(exc)
                issues.append(f"exception:{type(exc).__name__}")

        # Check index gating
        in_pilot_index = (
            scope_status == "in_scope"
            and crawl_status == "crawled"
            and review_status == "verified"
            and hash_match
            and structure_ok
        )

        manifest = {
            "id": doc_id,
            "canonical_id": canonical_id,
            "source_fields": {
                "ID": doc_id,
                "Số ký hiệu": so_kh,
                "Tên văn bản": ten_vb,
                "Loại văn bản": loai_vb,
                "Tình trạng hiệu lực": str(row["Tình trạng hiệu lực"]),
            },
            "domain_label": domain_label,
            "source_url": source_url,
            "raw_files": raw_files_meta,
            "crawled_at": crawled_at,
            "extracted_at": crawled_at if crawl_status == "crawled" else None,
            "reviewed_at": crawled_at if review_status in ("verified", "quarantined") else None,
            "extraction_method": method_used,
            "extraction_tool_version": EXTRACTION_TOOL_VERSION,
            "norm_version": NORM_VERSION,
            "extracted_sha256": ext_sha,
            "normalized_sha256": norm_sha,
            "extracted_char_count": ext_chars,
            "normalized_char_count": norm_chars,
            "hash_match": hash_match,
            "structure_ok": structure_ok,
            "structure": struct,
            "previous_crawl_timestamp": None,
            "previous_raw_sha256": None,
            "diff_status": "first_crawl" if crawl_status == "crawled" else "not_applicable",
            "diff_summary": "Lần crawl đầu tiên theo CRAWL_SPEC" if crawl_status == "crawled" else failure_reason,
            "scope_status": scope_status,
            "crawl_status": crawl_status,
            "review_status": review_status,
            "in_pilot_index": in_pilot_index,
            "failure_reason": failure_reason,
            "issues": issues,
        }

        manifest_path = ver_manifest_dir / "manifest.json"
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

        if in_pilot_index:
            pilot_index_docs.append({
                "id": doc_id,
                "so_ky_hieu": so_kh,
                "manifest_path": str(manifest_path).replace("\\", "/"),
                "normalized_sha256": norm_sha,
            })

        results_rows.append({
            "ID": doc_id,
            "Số ký hiệu": so_kh,
            "Nhãn mảng": domain_label,
            "Lý do chọn mẫu": reason,
            "scope_status": scope_status,
            "crawl_status": crawl_status,
            "review_status": review_status,
            "raw_sha256": raw_files_meta[0]["sha256"][:12] if raw_files_meta else "-",
            "extracted_sha256": ext_sha[:12] if ext_sha else "-",
            "normalized_sha256": norm_sha[:12] if norm_sha else "-",
            "num_articles_main": struct["num_articles_main"],
            "trailing_after_sig": struct["trailing_text_after_signature"],
            "diff_status": manifest["diff_status"],
            "in_pilot_index": in_pilot_index,
            "issues": "; ".join(issues) if issues else "-",
        })

    # Write pilot_index.json and report CSV
    pilot_index_path = MANIFEST_ROOT / "pilot_index.json"
    pilot_index_path.write_text(json.dumps({
        "generated_at": datetime.now(TZ).isoformat(timespec="seconds"),
        "total_pilot_samples": len(results_rows),
        "indexed_count": len(pilot_index_docs),
        "documents": pilot_index_docs,
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    Path("reports").mkdir(exist_ok=True)
    df_res = pd.DataFrame(results_rows)
    df_res.to_csv("reports/pilot_crawl_report.csv", index=False, encoding="utf-8-sig")

    print("\n=== PILOT CRAWL SUMMARY ===")
    print("crawl_status:\n", df_res["crawl_status"].value_counts())
    print("\nreview_status:\n", df_res["review_status"].value_counts())
    print(f"\nIndexed into pilot_index.json: {len(pilot_index_docs)} / {len(results_rows)}")
    blocked = df_res[~df_res["in_pilot_index"]]
    print(f"Blocked from index: {len(blocked)}")
    print("\n=== RESULTS TABLE ===")
    print(df_res[["ID", "Số ký hiệu", "scope_status", "crawl_status", "review_status", "num_articles_main", "trailing_after_sig", "in_pilot_index"]].to_string(index=False))


if __name__ == "__main__":
    run_pilot()

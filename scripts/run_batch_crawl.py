"""
Batch Crawler implementing docs/CRAWL_SPEC.md.

Reuses the verified extraction, normalization, structure check, append-only
external raw archive (../VN-legal-raw-archive), and manifest logic from
scripts/run_pilot_crawl.py.

Default execution (`python scripts/run_batch_crawl.py`) runs Batch 1:
- Reads data/metadata/scope_v1.csv in exact file order and selects the FIRST 30
  documents whose review_status != 'verified' in data/metadata/vbpl_master.csv.
- Sleeps at least 2.0 seconds between HTTP requests.
- Stops gracefully on HTTP 429 / 403 / 503 or source block/CAPTCHA without
  aggressive retries or bypasses.
- Writes raw files append-only ('xb') outside Git to ../VN-legal-raw-archive/<id>/<ts>/.
- Writes extracted.txt, normalized.txt (UTF-8 LF '\\n'), and manifest.json to
  data/crawl_manifests/<id>/<ts>/.
- Separates ocr_pending (PDF/DOC attachment present/downloaded but no extractable
  text layer) from empty_source (no full text AND no usable attachment).
- Builds data/crawl_manifests/batch1_index.json strictly gated on:
  in_scope + crawled + verified + hash_match + structure_ok.
- Generates reports/batch1_crawl_report.csv automatically from the manifests.
- Writes back crawl_status and review_status to data/metadata/vbpl_master.csv
  ONLY for the crawled batch docs (never alters scope_status).
"""

import argparse
import json
import re
import sys
import time
import urllib.parse
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import requests

# Ensure sibling import from scripts/ works regardless of working directory
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from run_pilot_crawl import (  # noqa: E402
    EXTRACTION_TOOL_VERSION,
    HTTP_HEADERS,
    MANIFEST_ROOT,
    MASTER_CSV,
    NORM_VERSION,
    OCR_META_JSON,
    RAW_ARCHIVE_ROOT,
    TZ,
    VBPL_GATEWAY_API,
    _html_to_text,
    analyze_structure,
    check_min_structure,
    extract_pdf_text_and_pages,
    extract_vbpl_content,
    find_previous_manifest,
    has_doc_number,
    is_loading_or_boilerplate,
    normalize_legal_text,
    sha256_bytes,
    sha256_text,
    verify_alternative_identity,
    verify_vbhn_source_identity,
    write_append_only,
)

SCOPE_V1_CSV = Path("data/metadata/scope_v1.csv")
DEFAULT_SLEEP_SECONDS = 2.0
BLOCK_HTTP_STATUSES = {403, 429, 503}
ANTI_BOT_MARKERS = (
    "cf-challenge",
    "challenges.cloudflare.com",
    "g-recaptcha",
    "h-captcha",
    "cf-turnstile",
    "<title>just a moment...</title>",
    "<title>access denied</title>",
)


class SourceBlockedError(RuntimeError):
    """Raised when the upstream source returns 429/403/503 or an anti-bot/CAPTCHA wall."""

    def __init__(self, message: str, http_status: Optional[int] = None):
        super().__init__(message)
        self.http_status = http_status


class RateLimitedFetcher:
    """Enforces a minimum delay between every HTTP request and detects blocks."""

    def __init__(self, min_interval: float = DEFAULT_SLEEP_SECONDS):
        self.min_interval = max(float(min_interval), 2.0)
        self._last_request_ts: Optional[float] = None
        self.session = requests.Session()
        self.session.headers.update(HTTP_HEADERS)

    def get(self, url: str, timeout: int = 25) -> requests.Response:
        if self._last_request_ts is not None:
            elapsed = time.monotonic() - self._last_request_ts
            remaining = self.min_interval - elapsed
            if remaining > 0:
                time.sleep(remaining)
        self._last_request_ts = time.monotonic()
        resp = self.session.get(url, timeout=timeout)

        if resp.status_code in BLOCK_HTTP_STATUSES:
            raise SourceBlockedError(
                f"Source returned HTTP {resp.status_code} for {url}; stopping batch gracefully",
                http_status=resp.status_code,
            )

        content_type = (resp.headers.get("Content-Type") or "").lower()
        if "text/html" in content_type:
            snippet = resp.text[:4000].lower()
            for marker in ANTI_BOT_MARKERS:
                if marker in snippet:
                    raise SourceBlockedError(
                        f"Detected anti-bot/CAPTCHA marker '{marker}' on {url}; stopping batch gracefully",
                        http_status=resp.status_code,
                    )
        return resp


def fetch_gateway_doc_rate_limited(
    fetcher: RateLimitedFetcher, doc_id: str
) -> Tuple[Optional[Dict[str, Any]], Optional[int], Optional[str]]:
    url = f"{VBPL_GATEWAY_API}/qtdc/public/doc/{urllib.parse.quote(doc_id)}"
    resp = fetcher.get(url, timeout=20)
    ct = resp.headers.get("Content-Type")
    if resp.status_code != 200:
        return None, resp.status_code, ct
    payload = resp.json()
    return payload.get("data"), resp.status_code, ct


def process_batch_doc(
    fetcher: RateLimitedFetcher,
    doc_id: str,
    row: pd.Series,
    run_ts: str,
    ocr_ids: set,
) -> Tuple[Dict[str, Any], Path, bool]:
    """
    Crawl, extract, normalize, verify, and write manifest for one document.
    Returns (manifest_dict, manifest_path, stop_batch_flag).
    """
    so_kh = str(row["Số ký hiệu"])
    ten_vb = str(row["Tên văn bản"])
    loai_vb = str(row["Loại văn bản"])
    co_quan = str(row["Cơ quan ban hành"]) if "Cơ quan ban hành" in row.index else ""
    ngay_bh = str(row["Ngày ban hành"]) if "Ngày ban hành" in row.index else ""
    domain_label = (
        str(row["Nhãn chính"])
        if pd.notna(row["Nhãn chính"]) and str(row["Nhãn chính"]).strip()
        else str(row["Lĩnh vực"])
    )
    scope_status = str(row["scope_status"])
    canonical_id = (
        str(row["canonical_id"]).strip()
        if pd.notna(row["canonical_id"]) and str(row["canonical_id"]).strip()
        else None
    )

    is_uuid = "-" in doc_id
    source_url = (
        f"https://vbpl.vn/van-ban/chi-tiet/{doc_id}"
        if is_uuid
        else f"https://vbpl.vn/van-ban/noi-dung/{doc_id}"
    )

    ver_manifest_dir = MANIFEST_ROOT / doc_id / run_ts
    ver_manifest_dir.mkdir(parents=True, exist_ok=True)
    ver_raw_dir = RAW_ARCHIVE_ROOT / doc_id / run_ts

    crawled_at = datetime.now(TZ).isoformat(timespec="seconds")
    issues: List[str] = []
    failure_reason: Optional[str] = None
    raw_files_meta: List[Dict[str, Any]] = []
    ext_sha: Optional[str] = None
    norm_sha: Optional[str] = None
    ext_chars = 0
    norm_chars = 0
    struct: Dict[str, Any] = {
        "num_chapters": 0,
        "num_articles_main": 0,
        "first_article": None,
        "last_article": None,
        "missing_or_duplicate_articles": [],
        "num_clauses": 0,
        "num_points": 0,
        "num_appendices": 0,
        "has_signature_block": False,
        "trailing_text_after_signature": False,
        "doc_number_found": False,
        "alt_identity_verified": False,
    }
    method_used: Optional[str] = None
    hash_match = False
    structure_ok = False
    fallback_url: Optional[str] = None
    source_http_status: Optional[int] = None
    source_content_type: Optional[str] = None
    has_attachment_on_source = False
    stop_batch = False

    if scope_status in ("out_of_scope", "duplicate"):
        crawl_status = "not_started"
        review_status = "pending_review"
        failure_reason = f"Skipped crawl because scope_status={scope_status}"
        issues.append(str(row["scope_reason"]) or failure_reason)
    else:
        try:
            resp = fetcher.get(source_url, timeout=25)
            source_http_status = resp.status_code
            source_content_type = resp.headers.get("Content-Type")
            raw_bytes = resp.content
            raw_sha = sha256_bytes(raw_bytes)
            raw_path = write_append_only(ver_raw_dir, f"{doc_id}.html", raw_bytes)
            raw_files_meta.append(
                {
                    "path": str(raw_path).replace("\\", "/"),
                    "format": "html",
                    "size_bytes": len(raw_bytes),
                    "page_count": None,
                    "http_status": source_http_status,
                    "content_type": source_content_type,
                    "sha256": raw_sha,
                }
            )

            extracted_txt, method_used = extract_vbpl_content(raw_bytes)

            # Fallback to vbpl.vn gateway API when HTML is loading/placeholder or empty
            if is_loading_or_boilerplate(extracted_txt):
                gw_data, gw_status, gw_ct = fetch_gateway_doc_rate_limited(fetcher, doc_id)
                if gw_data:
                    doc_content_obj = gw_data.get("documentContent") or {}
                    gw_html = (
                        doc_content_obj.get("content", "")
                        if isinstance(doc_content_obj, dict)
                        else ""
                    )
                    if gw_data.get("hasContent") and gw_html and len(gw_html.strip()) > 200:
                        gw_txt = _html_to_text(gw_html)
                        if not is_loading_or_boilerplate(gw_txt):
                            extracted_txt = gw_txt
                            method_used = "vbpl_gateway_api_html"
                            fallback_url = f"{VBPL_GATEWAY_API}/qtdc/public/doc/{doc_id}"
                            gw_bytes = gw_html.encode("utf-8")
                            gw_raw_path = write_append_only(
                                ver_raw_dir, f"{doc_id}_api.html", gw_bytes
                            )
                            raw_files_meta.append(
                                {
                                    "path": str(gw_raw_path).replace("\\", "/"),
                                    "format": "html",
                                    "size_bytes": len(gw_bytes),
                                    "page_count": None,
                                    "http_status": gw_status,
                                    "content_type": gw_ct,
                                    "sha256": sha256_bytes(gw_bytes),
                                }
                            )

                    # Fetch attached PDF/DOC if still loading/empty or if VBHN/scan doc has original PDF
                    attach_name = gw_data.get("documentContentFileName") or gw_data.get(
                        "documentContentFileDocName"
                    )
                    if attach_name:
                        has_attachment_on_source = True
                    if attach_name and (
                        is_loading_or_boilerplate(extracted_txt)
                        or doc_id in ocr_ids
                        or gw_data.get("isConsolidatedDocument")
                    ):
                        dl_url = (
                            f"{VBPL_GATEWAY_API}/qtdc/public/doc/minio/buckets/vbpl/"
                            f"{urllib.parse.quote(doc_id)}/{urllib.parse.quote(attach_name)}/download"
                        )
                        dl_resp = fetcher.get(dl_url, timeout=60)
                        if dl_resp.status_code == 200 and len(dl_resp.content) > 0:
                            dl_bytes = dl_resp.content
                            dl_sha = sha256_bytes(dl_bytes)
                            safe_name = re.sub(r'[<>:"/\\|?*]', "_", attach_name)
                            dl_path = write_append_only(ver_raw_dir, safe_name, dl_bytes)
                            ext_lower = Path(safe_name).suffix.lower().lstrip(".") or "bin"
                            pdf_text = ""
                            page_cnt: Optional[int] = None
                            if ext_lower == "pdf":
                                pdf_text, page_cnt = extract_pdf_text_and_pages(dl_bytes)
                            raw_files_meta.append(
                                {
                                    "path": str(dl_path).replace("\\", "/"),
                                    "format": ext_lower,
                                    "size_bytes": len(dl_bytes),
                                    "page_count": page_cnt,
                                    "http_status": dl_resp.status_code,
                                    "content_type": dl_resp.headers.get("Content-Type"),
                                    "sha256": dl_sha,
                                }
                            )
                            if is_loading_or_boilerplate(extracted_txt) and len(pdf_text.strip()) >= 150:
                                extracted_txt = pdf_text
                                method_used = f"vbpl_attached_{ext_lower}_pymupdf"
                                fallback_url = dl_url
                            elif is_loading_or_boilerplate(extracted_txt):
                                fallback_url = dl_url

            # For known OCR docs, check local OCR text when HTML/PDF text layer is insufficient
            if doc_id in ocr_ids and len(extracted_txt.strip()) < 500:
                local_txt_path = Path("data/raw_text") / (so_kh.replace("/", "_") + ".txt")
                if local_txt_path.exists():
                    extracted_txt = local_txt_path.read_text(encoding="utf-8", errors="replace")
                    method_used = "EasyOCR_1.7.2_from_ocr_metadata"

            # Verification Gate (separating ocr_pending vs empty_source)
            if is_loading_or_boilerplate(extracted_txt):
                has_attach_raw = any(
                    f["format"] in ("pdf", "doc", "docx") for f in raw_files_meta
                )
                if has_attach_raw or has_attachment_on_source:
                    crawl_status = "ocr_pending"
                    review_status = "ocr_unverified"
                    failure_reason = (
                        "Attached PDF/DOC has no extractable text layer "
                        "(scanned PDF or binary attachment needs OCR)"
                    )
                    issues.append("scanned_pdf_or_attachment_needs_ocr")
                else:
                    crawl_status = "empty_source"
                    review_status = "pending_review"
                    failure_reason = (
                        "Source page returned loading placeholder or empty content "
                        "and no usable attachment"
                    )
                    issues.append("empty_source_or_loading_placeholder")
            else:
                crawl_status = "crawled"
                extracted_txt = extracted_txt.replace("\r\n", "\n").replace("\r", "\n")
                norm_txt = normalize_legal_text(extracted_txt)
                ext_sha = sha256_text(extracted_txt)
                norm_sha = sha256_text(norm_txt)
                ext_chars = len(extracted_txt)
                norm_chars = len(norm_txt)

                ext_path = ver_manifest_dir / "extracted.txt"
                norm_path = ver_manifest_dir / "normalized.txt"
                ext_path.write_bytes(extracted_txt.encode("utf-8"))
                norm_path.write_bytes(norm_txt.encode("utf-8"))

                raw_hash_ok = all(
                    sha256_bytes(Path(f["path"]).read_bytes()) == f["sha256"]
                    for f in raw_files_meta
                )
                ext_hash_ok = sha256_bytes(ext_path.read_bytes()) == ext_sha
                norm_hash_ok = sha256_bytes(norm_path.read_bytes()) == norm_sha
                hash_match = raw_hash_ok and ext_hash_ok and norm_hash_ok

                struct = analyze_structure(norm_txt)
                doc_num_ok = has_doc_number(norm_txt, so_kh)
                struct["doc_number_found"] = doc_num_ok
                alt_id_ok = False
                alt_id_evidence: Optional[Dict[str, Any]] = None
                if not doc_num_ok:
                    alt_id_ok, alt_id_evidence = verify_alternative_identity(
                        norm_txt,
                        ten_vb=ten_vb,
                        co_quan=co_quan,
                        ngay_bh=ngay_bh,
                        so_kh=so_kh,
                        loai_vb=loai_vb,
                    )
                    struct["alt_identity_verified"] = alt_id_ok
                    struct["alt_identity_evidence"] = alt_id_evidence
                    if alt_id_ok:
                        variant = alt_id_evidence.get("joint_doc_variant")
                        if variant:
                            issues.append(
                                f"joint_doc_number_variant_verified: expected '{so_kh}', found variant '{variant}'; "
                                f"verified via title='{alt_id_evidence['matched_title']}', "
                                f"authority={alt_id_evidence['matched_authorities']}, "
                                f"date='{alt_id_evidence['matched_date']}'"
                            )
                        else:
                            issues.append(
                                f"doc_number_mismatch_alt_id_verified: '{so_kh}' not found; "
                                f"verified via title='{alt_id_evidence['matched_title']}', "
                                f"authority={alt_id_evidence['matched_authorities']}, "
                                f"date='{alt_id_evidence['matched_date']}'"
                            )
                    else:
                        vbhn_ok, vbhn_evidence = verify_vbhn_source_identity(
                            norm_txt,
                            ten_vb=ten_vb,
                            co_quan=co_quan,
                            so_kh=so_kh,
                            loai_vb=loai_vb,
                        )
                        if vbhn_ok:
                            alt_id_ok = True
                            struct["alt_identity_verified"] = True
                            struct["vbhn_source_identity"] = vbhn_evidence
                            issues.append(
                                f"vbhn_id_from_source_record: '{so_kh}' not found in text; "
                                f"accepted via source record + underlying title='{vbhn_evidence['matched_title']}'"
                            )
                else:
                    struct["alt_identity_verified"] = False

                identity_ok = doc_num_ok or alt_id_ok
                min_struct_ok, struct_reason = check_min_structure(
                    struct, loai_vb, norm_chars, identity_ok=identity_ok
                )
                if min_struct_ok and struct_reason == "non_article_structure_accepted":
                    issues.append(
                        f"non_article_structure_accepted: roman_sections={struct.get('num_roman_sections', 0)}, "
                        f"numbered_sections={struct.get('num_numbered_sections', 0)}, "
                        f"norm_chars={norm_chars}"
                    )
                elif min_struct_ok and struct_reason == "short_doc_structure_accepted":
                    issues.append(
                        f"short_doc_structure_accepted: norm_chars={norm_chars}, "
                        f"has_signature_block={struct.get('has_signature_block', False)}, "
                        f"has_clear_ending={struct.get('has_clear_ending', False)}"
                    )
                structure_ok = min_struct_ok and identity_ok

                if doc_id in ocr_ids:
                    review_status = "ocr_unverified"
                    failure_reason = "OCR document awaiting independent human review"
                    issues.append(
                        "ocr_unverified: awaiting independent human review of uncertain tokens & numbers"
                    )
                elif struct["trailing_text_after_signature"]:
                    review_status = "quarantined"
                    failure_reason = "Detected another separate document after signature"
                    issues.append(
                        "trailing_text_after_signature: detected another separate document after signature"
                    )
                elif not identity_ok:
                    missing_parts = []
                    variant_note = ""
                    if alt_id_evidence is not None:
                        if not alt_id_evidence.get("title_ok"):
                            missing_parts.append("title")
                        if not alt_id_evidence.get("authority_ok"):
                            missing_parts.append("authority")
                        if not alt_id_evidence.get("date_ok"):
                            missing_parts.append("date")
                        if alt_id_evidence.get("joint_doc_variant"):
                            variant_note = f"; variant='{alt_id_evidence['joint_doc_variant']}'"
                    missing_suffix = f" (alt_id missing: {', '.join(missing_parts)}{variant_note})" if missing_parts else ""
                    review_status = "quarantined"
                    failure_reason = (
                        f"doc_number_mismatch: '{so_kh}' not found in extracted text{missing_suffix}"
                    )
                    issues.append(failure_reason)
                elif not min_struct_ok:
                    review_status = "quarantined"
                    failure_reason = f"structure_check_failed: {struct_reason}"
                    issues.append(failure_reason)
                elif not hash_match:
                    review_status = "quarantined"
                    failure_reason = "SHA-256 verification failed after writing files"
                    issues.append("hash_mismatch")
                else:
                    review_status = "verified"

        except SourceBlockedError as exc:
            crawl_status = "failed"
            review_status = "pending_review"
            source_http_status = exc.http_status
            failure_reason = str(exc)
            issues.append(f"source_blocked:http_{exc.http_status}")
            stop_batch = True
        except Exception as exc:
            crawl_status = "failed"
            review_status = "pending_review"
            failure_reason = f"{type(exc).__name__}: {exc}"
            issues.append(f"exception:{type(exc).__name__}")

    # Previous crawl comparison
    prev_manifest = find_previous_manifest(doc_id, run_ts)
    prev_ts = prev_manifest.get("crawled_at") if prev_manifest else None
    prev_raw_files = (prev_manifest.get("raw_files") or []) if prev_manifest else []
    prev_raw_sha = prev_raw_files[0].get("sha256") if prev_raw_files else None
    prev_norm_sha = prev_manifest.get("normalized_sha256") if prev_manifest else None
    prev_ext_sha = prev_manifest.get("extracted_sha256") if prev_manifest else None
    curr_raw_sha = raw_files_meta[0].get("sha256") if raw_files_meta else None

    if crawl_status != "crawled":
        diff_status = "not_applicable"
        diff_summary = failure_reason
    elif prev_manifest is None or (prev_norm_sha is None and prev_raw_sha is None):
        diff_status = "first_crawl"
        diff_summary = "Lần crawl đầu tiên theo CRAWL_SPEC"
    elif norm_sha and prev_norm_sha and norm_sha == prev_norm_sha:
        diff_status = "unchanged"
        if curr_raw_sha == prev_raw_sha:
            diff_summary = f"Nội dung gốc và chuẩn hóa không đổi so với phiên bản {prev_ts}"
        else:
            diff_summary = (
                f"normalized_sha256 không đổi so với phiên bản {prev_ts} "
                "(raw_sha256 khác do token động trên HTML)"
            )
    elif ext_sha and prev_ext_sha and ext_sha == prev_ext_sha:
        diff_status = "unchanged"
        diff_summary = f"extracted_sha256 không đổi so với phiên bản {prev_ts}"
    elif curr_raw_sha and prev_raw_sha and curr_raw_sha == prev_raw_sha:
        diff_status = "unchanged"
        diff_summary = f"Nội dung gốc không đổi so với phiên bản {prev_ts}"
    else:
        diff_status = "source_changed"
        diff_summary = f"Nội dung văn bản thay đổi so với phiên bản {prev_ts}"

    in_batch_index = (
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
            "Cơ quan ban hành": co_quan,
            "Ngày ban hành": ngay_bh,
            "Tình trạng hiệu lực": str(row["Tình trạng hiệu lực"]),
        },
        "domain_label": domain_label,
        "source_url": source_url,
        "fallback_url": fallback_url,
        "source_http_status": source_http_status,
        "source_content_type": source_content_type,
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
        "previous_crawl_timestamp": prev_ts,
        "previous_raw_sha256": prev_raw_sha,
        "diff_status": diff_status,
        "diff_summary": diff_summary,
        "scope_status": scope_status,
        "crawl_status": crawl_status,
        "review_status": review_status,
        "in_batch_index": in_batch_index,
        "failure_reason": failure_reason,
        "issues": issues,
    }

    manifest_path = ver_manifest_dir / "manifest.json"
    manifest_path.write_bytes(
        json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8")
    )
    return manifest, manifest_path, stop_batch


def build_outputs_from_manifests(
    manifest_paths: List[Path],
    batch_name: str,
    index_path: Path,
    report_csv_path: Path,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Generate index JSON and crawl report CSV automatically from manifest.json files."""
    report_rows: List[Dict[str, Any]] = []
    index_docs: List[Dict[str, Any]] = []

    for mpath in manifest_paths:
        m = json.loads(mpath.read_text(encoding="utf-8"))
        so_kh = (m.get("source_fields") or {}).get("Số ký hiệu", "")
        raw_files = m.get("raw_files") or []
        struct = m.get("structure") or {}

        passes_gate = (
            m.get("scope_status") == "in_scope"
            and m.get("crawl_status") == "crawled"
            and m.get("review_status") == "verified"
            and bool(m.get("hash_match"))
            and bool(m.get("structure_ok"))
        )

        if passes_gate:
            index_docs.append(
                {
                    "id": m["id"],
                    "so_ky_hieu": so_kh,
                    "manifest_path": str(mpath).replace("\\", "/"),
                    "normalized_sha256": m["normalized_sha256"],
                }
            )

        report_rows.append(
            {
                "ID": m["id"],
                "Số ký hiệu": so_kh,
                "Nhãn mảng": m.get("domain_label", ""),
                "scope_status": m.get("scope_status", ""),
                "crawl_status": m.get("crawl_status", ""),
                "review_status": m.get("review_status", ""),
                "hash_match": bool(m.get("hash_match")),
                "structure_ok": bool(m.get("structure_ok")),
                "raw_sha256": raw_files[0]["sha256"][:12] if raw_files else "-",
                "extracted_sha256": m["extracted_sha256"][:12] if m.get("extracted_sha256") else "-",
                "normalized_sha256": m["normalized_sha256"][:12] if m.get("normalized_sha256") else "-",
                "num_articles_main": struct.get("num_articles_main", 0),
                "num_clauses": struct.get("num_clauses", 0),
                "trailing_after_sig": bool(struct.get("trailing_text_after_signature")),
                "diff_status": m.get("diff_status", ""),
                "in_batch_index": passes_gate,
                "manifest_path": str(mpath).replace("\\", "/"),
                "failure_reason": m.get("failure_reason") or "-",
                "issues": "; ".join(m.get("issues") or []) if m.get("issues") else "-",
            }
        )

    index_payload = {
        "generated_at": datetime.now(TZ).isoformat(timespec="seconds"),
        "batch_name": batch_name,
        "total_batch_docs": len(report_rows),
        "indexed_count": len(index_docs),
        "documents": index_docs,
    }
    index_path.parent.mkdir(parents=True, exist_ok=True)
    index_path.write_bytes(
        json.dumps(index_payload, ensure_ascii=False, indent=2).encode("utf-8")
    )

    report_csv_path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(report_rows).to_csv(report_csv_path, index=False, encoding="utf-8-sig")
    return report_rows, index_docs


def run_batch(
    batch_size: int = 30,
    sleep_seconds: float = DEFAULT_SLEEP_SECONDS,
    batch_name: str = "batch1",
    update_master: bool = True,
) -> None:
    scope_df = pd.read_csv(SCOPE_V1_CSV, dtype=str, keep_default_na=False)
    scope_df["ID"] = scope_df["ID"].str.strip()

    master = pd.read_csv(MASTER_CSV, dtype=str, keep_default_na=False)
    master["ID"] = master["ID"].str.strip()
    master_map = master.set_index("ID")

    ocr_ids = set()
    if OCR_META_JSON.exists():
        with open(OCR_META_JSON, "r", encoding="utf-8") as f:
            for item in json.load(f):
                ocr_ids.add(str(item["doc_id"]).strip())

    # Select first N documents in scope_v1.csv exact order that have not been started yet
    # (skipping verified docs and previously attempted empty_source/ocr_pending/quarantined docs)
    selected_ids: List[str] = []
    for _, srow in scope_df.iterrows():
        did = srow["ID"]
        if did not in master_map.index:
            print(f"[WARN] {did} in scope_v1.csv not found in vbpl_master.csv; skipping.")
            continue
        if (
            master_map.loc[did, "crawl_status"] == "not_started"
            and master_map.loc[did, "review_status"] != "verified"
        ):
            selected_ids.append(did)
        if len(selected_ids) >= batch_size:
            break

    print(
        f"[BATCH START] name={batch_name} | selected={len(selected_ids)} docs | "
        f"sleep>={max(sleep_seconds, 2.0):.1f}s | raw_archive={RAW_ARCHIVE_ROOT}"
    )

    run_ts = datetime.now(TZ).strftime("%Y%m%dT%H%M%S+0700")
    fetcher = RateLimitedFetcher(min_interval=sleep_seconds)
    manifest_paths: List[Path] = []
    status_updates: Dict[str, Tuple[str, str]] = {}
    consecutive_errors = 0
    stopped_early = False

    for idx, doc_id in enumerate(selected_ids, start=1):
        row = master_map.loc[doc_id]
        so_kh = str(row["Số ký hiệu"])
        print(f"[{idx:02d}/{len(selected_ids):02d}] Crawling {doc_id} ({so_kh}) ...", flush=True)

        manifest, mpath, stop_batch = process_batch_doc(fetcher, doc_id, row, run_ts, ocr_ids)
        manifest_paths.append(mpath)
        status_updates[doc_id] = (manifest["crawl_status"], manifest["review_status"])

        print(
            f"        -> crawl_status={manifest['crawl_status']} | "
            f"review_status={manifest['review_status']} | "
            f"hash_match={manifest['hash_match']} | structure_ok={manifest['structure_ok']} | "
            f"in_index={manifest['in_batch_index']}"
            + (f" | reason={manifest['failure_reason']}" if manifest.get("failure_reason") else ""),
            flush=True,
        )

        if stop_batch:
            print("[BATCH STOPPED] Source block/429 detected; halting gracefully.", flush=True)
            stopped_early = True
            break

        if manifest["crawl_status"] == "failed":
            consecutive_errors += 1
            if consecutive_errors >= 3:
                print(
                    "[BATCH STOPPED] 3 consecutive network/source failures; halting gracefully.",
                    flush=True,
                )
                stopped_early = True
                break
        else:
            consecutive_errors = 0

    index_path = MANIFEST_ROOT / f"{batch_name}_index.json"
    report_csv_path = Path("reports") / f"{batch_name}_crawl_report.csv"
    report_rows, index_docs = build_outputs_from_manifests(
        manifest_paths, batch_name, index_path, report_csv_path
    )

    if update_master and status_updates:
        updated_cnt = 0
        for row_idx, r in master.iterrows():
            did = r["ID"]
            if did in status_updates:
                c_stat, r_stat = status_updates[did]
                master.at[row_idx, "crawl_status"] = c_stat
                master.at[row_idx, "review_status"] = r_stat
                updated_cnt += 1
        master.to_csv(MASTER_CSV, index=False, encoding="utf-8-sig")
        print(
            f"[MASTER UPDATE] Updated crawl_status & review_status for {updated_cnt} "
            f"{batch_name} docs in {MASTER_CSV}"
        )

    df_res = pd.DataFrame(report_rows)
    print(f"\n=== {batch_name.upper()} CRAWL SUMMARY ===")
    print(f"Processed: {len(report_rows)} / {len(selected_ids)} (stopped_early={stopped_early})")
    if not df_res.empty:
        print("\ncrawl_status:\n", df_res["crawl_status"].value_counts().to_string())
        print("\nreview_status:\n", df_res["review_status"].value_counts().to_string())
        print(f"\nIndexed into {index_path}: {len(index_docs)} / {len(report_rows)}")
        blocked = df_res[~df_res["in_batch_index"]]
        print(f"Blocked from index: {len(blocked)}")
        if not blocked.empty:
            print("\n=== EXCEPTIONS / BLOCKED DOCS ===")
            print(
                blocked[
                    ["ID", "Số ký hiệu", "crawl_status", "review_status", "failure_reason", "issues"]
                ].to_string(index=False)
            )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run VBPL batch crawler (CRAWL_SPEC)")
    parser.add_argument("--batch-num", type=int, default=None, help="Batch number (e.g. 2 -> batch2_index.json, batch2_crawl_report.csv)")
    parser.add_argument("--batch-size", type=int, default=30, help="Number of unverified scope_v1 docs to crawl")
    parser.add_argument("--sleep-seconds", type=float, default=DEFAULT_SLEEP_SECONDS, help="Minimum delay (>=2.0s) between HTTP requests")
    parser.add_argument("--batch-name", default="batch1", help="Batch name prefix for index and report files (overridden by --batch-num)")
    parser.add_argument("--no-update-master", action="store_true", help="Do not write back statuses to vbpl_master.csv")
    args = parser.parse_args()
    batch_name = f"batch{args.batch_num}" if args.batch_num is not None else args.batch_name
    run_batch(
        batch_size=args.batch_size,
        sleep_seconds=args.sleep_seconds,
        batch_name=batch_name,
        update_master=not args.no_update_master,
    )


if __name__ == "__main__":
    main()

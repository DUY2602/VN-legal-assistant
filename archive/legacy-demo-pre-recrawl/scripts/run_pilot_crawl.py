"""
Pilot Crawler implementing docs/CRAWL_SPEC.md.
Generates 4 components per document:
1. Raw original file in append-only external archive:
   <RAW_ARCHIVE_ROOT>/<id>/<ts>/ (default: ../VN-legal-raw-archive)
2. Extracted text: data/crawl_manifests/<id>/<ts>/extracted.txt
3. Normalized text: data/crawl_manifests/<id>/<ts>/normalized.txt
4. Manifest JSON: data/crawl_manifests/<id>/<ts>/manifest.json

Also verifies append-only overwrite rejection, builds pilot_index.json automatically,
supports re-crawl diff_status='unchanged' checks, and optionally writes back
crawl_status / review_status to data/metadata/vbpl_master.csv (--update-master).
"""

import argparse
import hashlib
import html as html_lib
import json
import os
import re
import time
import unicodedata
import urllib.parse
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import requests

try:
    import pymupdf  # type: ignore
except ImportError:
    pymupdf = None  # type: ignore

TZ = timezone(timedelta(hours=7))
NORM_VERSION = "v1.1"
EXTRACTION_TOOL_VERSION = "htmlparser+pymupdf+python3"

RAW_ARCHIVE_ROOT = Path(os.environ.get("RAW_ARCHIVE_ROOT", "../VN-legal-raw-archive"))
MANIFEST_ROOT = Path("data/crawl_manifests")
MASTER_CSV = Path("data/metadata/vbpl_master.csv")
OCR_META_JSON = Path("data/metadata/ocr_metadata.json")
VBPL_GATEWAY_API = "https://vbpl-bientap-gateway.moj.gov.vn/api"
HTTP_HEADERS = {"User-Agent": "Mozilla/5.0"}

# Hard Sample Documents + Supplemental Pilot Samples
PILOT_SAMPLES: List[Tuple[str, str]] = [
    # Nhóm 1: SHTT / Bản quyền / Phần mềm (văn bản thường + VBHN + sửa đổi)
    ("187492", "Văn bản thường (Nhóm 1 - SHTT): Luật sửa đổi Luật SHTT 2025"),
    ("185823", "Văn bản thường (Nhóm 1 - SHTT): NĐ 341/2025 xử phạt quyền tác giả"),
    ("186984", "Văn bản thường (Nhóm 1 - SHTT): TT 06/2026/TT-BTC (phụ lục/mẫu sau phần ký)"),
    ("155691", "Văn bản biên được giữ (Nhóm 1 - SHTT): NĐ 129/2021/NĐ-CP"),
    ("160235", "Văn bản thường (Nhóm 1 - SHTT): NĐ 17/2023/NĐ-CP"),
    # Nhóm 2: Hợp đồng / Dân sự / Thương mại (văn bản thường + dính văn bản sau phần ký)
    ("179725", "Văn bản thường (Nhóm 2 - Hợp đồng): TT 42/2025/TT-BCT"),
    ("165576", "Văn bản thường (Nhóm 2 - Hợp đồng/TMĐT): TT 03/2024/TT-BCT"),
    ("95942", "Văn bản từng dính văn bản khác sau phần ký (Nhóm 2): Bộ luật Dân sự 91/2015/QH13"),
    ("26117", "Văn bản từng dính văn bản khác sau phần ký (Nhóm 2): Luật Thương mại 36/2005/QH11"),
    # Nhóm 3: Công nghệ / Giao dịch điện tử / Dữ liệu
    ("105007", "Văn bản thường (Nhóm 3 - Công nghệ/TMĐT): TT 04/2016/TT-BCT"),
    ("136337", "Văn bản thường (Nhóm 3 - CNTT): TT 45/2015/TT-BTNMT (phụ lục/mẫu sau phần ký)"),
    ("162126", "Văn bản thường (Nhóm 3 - Chuyển giao CN): TT 14/2023/TT-BKHCN"),
    # VBHN (file đính kèm / không hiển thị tình trạng hiệu lực)
    ("89fa0ef0-b245-11f1-887d-83005783852f", "VBHN (UUID, Nhóm 1): 04/VBHN-BKHCN"),
    ("154197", "VBHN scan PDF không text layer (Nhóm 1): 01/VBHN-BKHCN"),
    # Bản quét qua OCR
    ("174351", "Văn bản bản quét qua OCR (Nhóm 2): 14/VBHN-BCT (41 trang, 35 uncertain tokens)"),
    # Nguồn trống / kiểm tra fallback
    ("167804", "Văn bản nguồn trống/API (Nhóm 2): 07/2024/QĐ-TTg"),
    ("141690", "Văn bản nguồn trống/API (Nhóm 2): 35/2020/NĐ-CP"),
    # Trùng số ký hiệu (68-TT-LB)
    ("10954", "Văn bản trùng số ký hiệu - Bản chính (Nhóm 2): 68-TT-LB"),
    ("108863", "Văn bản trùng số ký hiệu - Bản trùng (Nhóm 2): 68-TT-LB"),
    # Ngoài phạm vi (kiểm chứng chặn không crawl / không vào chỉ mục)
    ("17057", "Ngoài phạm vi (Kế hoạch triển khai): 1985/2005/QĐ-BTP"),
    # Supplemental pilot samples
    ("176657", "VBHN bổ sung (empty_source): 11/VBHN-VPQH"),
    ("165913", "Luật bổ sung (Nhóm 3 - Viễn thông): 20/2023/QH15"),
]

_CYRILLIC_HOMOGLYPHS = str.maketrans({
    "\u0410": "A", "\u0430": "a",
    "\u0412": "B",
    "\u0421": "C", "\u0441": "c",
    "\u0415": "E", "\u0435": "e",
    "\u041a": "K", "\u043a": "k",
    "\u041c": "M",
    "\u041d": "H",
    "\u041e": "O", "\u043e": "o",
    "\u0420": "P", "\u0440": "p",
    "\u0422": "T",
    "\u0425": "X", "\u0445": "x",
})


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


def _decode_js_and_html_entities(text: str) -> str:
    """Decode literal JS unicode escapes (\\u0026, \\u003c, \\u003e) and HTML entities."""
    s = (
        text.replace("\\u0026", "&")
        .replace("\\u003c", "<")
        .replace("\\u003e", ">")
        .replace("\\u0027", "'")
        .replace("\\/", "/")
    )
    # Unescape twice in case of double-encoded entities like &amp;nbsp;
    s = html_lib.unescape(html_lib.unescape(s))
    return s


def normalize_legal_text(raw_text: str) -> str:
    """Apply declared normalization rules (v1.1): decode entities, NFC, strip control chars, clean blank lines."""
    txt = _decode_js_and_html_entities(raw_text)
    txt = txt.replace("\xa0", " ")
    txt = unicodedata.normalize("NFC", txt)
    txt = txt.replace("\r\n", "\n").replace("\r", "\n")
    # Remove ASCII control characters except \n and \t
    txt = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", txt)
    # Collapse trailing spaces on lines and >2 consecutive newlines
    lines = [re.sub(r"[ \t]+$", "", line) for line in txt.split("\n")]
    txt = "\n".join(lines)
    txt = re.sub(r"\n{3,}", "\n\n", txt).strip() + "\n"
    return txt


def is_loading_or_boilerplate(text: str) -> bool:
    """Detect vbpl.vn loading skeletons and portal boilerplate without legal body."""
    stripped = text.strip()
    if len(stripped) < 150:
        return True
    loading_markers = (
        "Đang tải dữ liệu",
        "Vui lòng chờ trong giây lát",
        "Portal VBPL - Đang tải nội dung",
    )
    if any(m.lower() in stripped.lower() for m in loading_markers):
        return True
    if "CƠ SỞ DỮ LIỆU QUỐC GIA" in stripped and "Đơn vị chủ quản" in stripped and len(stripped) < 1200:
        if not re.search(r"(?m)^\s*(?:Điều\s+\d+|1\.\s+)", stripped):
            return True
    return False


def _normalize_doc_num_for_match(s: str) -> str:
    s = unicodedata.normalize("NFC", s).translate(_CYRILLIC_HOMOGLYPHS).upper()
    s = re.sub(r"\s+", "", s)
    return s


def has_doc_number(text: str, so_kh: str) -> bool:
    """Check whether the document's Số ký hiệu appears in extracted/normalized text."""
    target = _normalize_doc_num_for_match(so_kh)
    if not target or target == "NAN":
        return False
    norm_txt = _normalize_doc_num_for_match(text)
    return target in norm_txt


_JOINT_AGENCY_ABBREV_ALIASES: Dict[str, Tuple[str, ...]] = {
    "BVHTT": ("BVHTTDL", "BVHTT"),
    "BVHTTDL": ("BVHTT", "BVHTTDL"),
    "BKH": ("BKHCN", "BKHCNMT", "BKH"),
    "BKHCN": ("BKH", "BKHCNMT", "BKHCN"),
    "BKHĐT": ("BKHDT", "BKHĐT"),
    "BKHDT": ("BKHĐT", "BKHDT"),
    "BGD": ("BGDĐT", "BGDDT", "BGD"),
    "BGDĐT": ("BGD", "BGDDT", "BGDĐT"),
    "BNN": ("BNNPTNT", "BNN"),
    "BNNPTNT": ("BNN", "BNNPTNT"),
    "BLĐTBXH": ("BLDTBXH", "BLĐTBXH"),
    "BTNMT": ("BTNMT",),
    "BTTTT": ("BTTTT", "BBCVT"),
    "BGTVT": ("BGTVT",),
}

_AGENCY_NAME_ALIASES: Dict[str, Tuple[str, ...]] = {
    "bộ văn hóa thông tin và thể thao": (
        "bộ văn hóa thể thao và du lịch",
        "bộ văn hóa thông tin",
    ),
    "bộ văn hóa thể thao và du lịch": (
        "bộ văn hóa thông tin và thể thao",
        "bộ văn hóa thông tin",
    ),
    "bộ thương mại": ("bộ công thương",),
    "bộ công thương": ("bộ thương mại",),
    "bộ bưu chính viễn thông": ("bộ thông tin và truyền thông",),
    "bộ thông tin và truyền thông": ("bộ bưu chính viễn thông",),
    "bộ khoa học công nghệ và môi trường": ("bộ khoa học và công nghệ",),
    "bộ khoa học và công nghệ": ("bộ khoa học công nghệ và môi trường",),
}


def _is_joint_document(so_kh: str, loai_vb: str = "", co_quan: str = "") -> bool:
    """Detect whether a document is a multi-agency joint document (TTLT / văn bản liên tịch)."""
    skh = _normalize_doc_num_for_match(so_kh or "")
    if any(tag in skh for tag in ("TTLT", "TT-LB", "TTLB", "NQLT", "QĐLT", "QDLT")):
        return True
    loai_norm = _normalize_vn_for_identity(loai_vb or "")
    if "liên tịch" in loai_norm or "liên bộ" in loai_norm:
        return True
    agencies = [a.strip() for a in re.split(r"[;]", co_quan or "") if a.strip() and a.strip().lower() != "nan"]
    return len(agencies) >= 2


def _joint_agency_token_matches(meta_tok: str, text_tok: str) -> bool:
    """Compare two joint-document agency abbreviation tokens allowing '&' and known abbreviation variants."""
    m = re.sub(r"[&\s]+", "", _normalize_doc_num_for_match(meta_tok))
    t = re.sub(r"[&\s]+", "", _normalize_doc_num_for_match(text_tok))
    if not m or not t:
        return False
    if m == t:
        return True
    if t in _JOINT_AGENCY_ABBREV_ALIASES.get(m, ()) or m in _JOINT_AGENCY_ABBREV_ALIASES.get(t, ()):
        return True
    # Allow strict abbreviation prefix (e.g. BVHTT vs BVHTTDL, BKH vs BKHCN) when len >= 3
    if len(m) >= 3 and len(t) >= 3 and (t.startswith(m) or m.startswith(t)):
        return True
    return False


def find_joint_doc_number_variant(text: str, so_kh: str) -> Optional[str]:
    """
    Find an abbreviation / '&' variant of a joint-document Số ký hiệu in text
    (e.g., metadata '02/2008/TTLT-TANDTC-VKSNDTC-BVHTT-BKH-BTP' vs text
    '02/2008/TTLT-TANDTC-VKSNDTC-BVHTT&DL -BKH&CN-BTP').
    Returns the matched variant string as it appears in text, or None.
    """
    skh_norm = _normalize_doc_num_for_match(so_kh or "")
    if not skh_norm or skh_norm == "NAN":
        return None
    m_meta = re.match(r"^(\d+/\d{4}/(?:TTLT|TT-LB|TTLB|NQLT|QĐLT|QDLT))-(.+)$", skh_norm)
    if not m_meta:
        return None
    prefix = m_meta.group(1)
    meta_tokens = [tok for tok in m_meta.group(2).split("-") if tok]
    if len(meta_tokens) < 2:
        return None

    # Search candidate joint doc numbers in the document header / body
    cand_pat = re.compile(
        re.escape(prefix) + r"\s*-\s*([A-ZĐ0-9&]+(?:\s*-\s*[A-ZĐ0-9&]+)+)",
        re.I,
    )
    search_region = unicodedata.normalize("NFC", text[:4000]).translate(_CYRILLIC_HOMOGLYPHS)
    for m_cand in cand_pat.finditer(search_region):
        raw_match = re.sub(r"\s+", " ", m_cand.group(0)).strip()
        cand_tokens = [tok.strip() for tok in re.split(r"\s*-\s*", m_cand.group(1)) if tok.strip()]
        if len(cand_tokens) != len(meta_tokens):
            continue
        if all(_joint_agency_token_matches(mt, ct) for mt, ct in zip(meta_tokens, cand_tokens)):
            return raw_match
    return None


_VN_ORTHO_PAIRS = (
    ("hoá", "hóa"),
    ("hoà", "hòa"),
    ("hoả", "hỏa"),
    ("hoã", "hõa"),
    ("hoạ", "họa"),
    ("toà", "tòa"),
    ("toá", "tóa"),
    ("toả", "tỏa"),
    ("toạ", "tọa"),
    ("uỷ", "ủy"),
    ("uý", "úy"),
    ("uỳ", "ùy"),
    ("uỹ", "ũy"),
    ("uỵ", "ụy"),
    ("oà", "òa"),
    ("oá", "óa"),
    ("oả", "ỏa"),
    ("oã", "õa"),
    ("oạ", "ọa"),
    ("quí", "quý"),
)


def _normalize_vn_for_identity(s: str) -> str:
    """Normalize Vietnamese text for identity matching (NFC, homoglyphs, tone placement, whitespace)."""
    s = unicodedata.normalize("NFC", s).translate(_CYRILLIC_HOMOGLYPHS).lower()
    for old_form, new_form in _VN_ORTHO_PAIRS:
        s = s.replace(old_form, new_form)
    s = re.sub(r"[^\w\s]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _extract_core_title_candidates(ten_vb: str, so_kh: str, loai_vb: str) -> List[str]:
    """Derive core title candidate strings from metadata Tên văn bản."""
    raw = unicodedata.normalize("NFC", ten_vb or "").strip()
    if not raw or raw.lower() == "nan":
        return []

    cleaned = raw
    if so_kh and so_kh.lower() != "nan":
        cleaned = re.sub(r"\bsố\s+" + re.escape(so_kh.strip()), " ", cleaned, flags=re.I)
        cleaned = cleaned.replace(so_kh.strip(), " ")
    # Also strip generic "số XX/YYYY/..." if slightly different spacing
    cleaned = re.sub(r"\bsố\s+\d+[\w/\-.]+", " ", cleaned, flags=re.I)
    # Strip trailing date clause if present in title metadata (e.g., "ngày 08/6/2016")
    cleaned = re.sub(r"\bngày\s+\d{1,2}[/\-.]\d{1,2}[/\-.]\d{4}\b", " ", cleaned, flags=re.I)

    candidates: List[str] = []
    norm_full = _normalize_vn_for_identity(cleaned)
    if len(norm_full) >= 10:
        candidates.append(norm_full)

    # Also try stripping leading document type (e.g., "thông tư liên tịch", "nghị định", "luật")
    loai_norm = _normalize_vn_for_identity(loai_vb or "")
    if loai_norm and norm_full.startswith(loai_norm + " "):
        stripped = norm_full[len(loai_norm):].strip()
        if len(stripped) >= 10:
            candidates.append(stripped)
            # Also handle optional leading "về việc" / "về"
            for prefix in ("về việc ", "về "):
                if stripped.startswith(prefix) and len(stripped[len(prefix):].strip()) >= 10:
                    candidates.append(stripped[len(prefix):].strip())
    return candidates


def _parse_issue_date(ngay_bh: str) -> Optional[Tuple[int, int, int]]:
    """Parse (year, month, day) from metadata Ngày ban hành."""
    s = (ngay_bh or "").strip()
    if not s or s.lower() == "nan":
        return None
    m = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})", s)
    if m:
        return int(m.group(1)), int(m.group(2)), int(m.group(3))
    m = re.match(r"^(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{4})", s)
    if m:
        return int(m.group(3)), int(m.group(2)), int(m.group(1))
    return None


def verify_alternative_identity(
    norm_txt: str,
    ten_vb: str,
    co_quan: str,
    ngay_bh: str,
    so_kh: str = "",
    loai_vb: str = "",
) -> Tuple[bool, Dict[str, Any]]:
    """
    Alternative identity check when Số ký hiệu is missing/typo/abbreviated in extracted text,
    including joint-document (TTLT) abbreviation/'&' variants and multi-agency header lists.
    Requires ALL THREE evidences in normalized text (never auto-overrides if any is missing):
      1. Core document title (Tên văn bản)
      2. Issuing authority (Cơ quan ban hành) - all semicolon-separated authorities
      3. Issue date (Ngày ban hành) - 'ngày DD tháng MM năm YYYY' or 'DD/MM/YYYY'
    """
    norm_body = _normalize_vn_for_identity(norm_txt)
    norm_header = _normalize_vn_for_identity(norm_txt[:1500])
    is_joint = _is_joint_document(so_kh, loai_vb, co_quan)
    joint_variant = find_joint_doc_number_variant(norm_txt, so_kh) if is_joint else None

    # 1. Core document title check
    title_candidates = _extract_core_title_candidates(ten_vb, so_kh, loai_vb)
    matched_title: Optional[str] = None
    for cand in title_candidates:
        if cand in norm_body:
            matched_title = cand
            break
    title_ok = matched_title is not None

    # 2. Issuing authority check (all listed agencies must appear; allow title prefixes & historical aliases)
    raw_agencies = [
        a.strip()
        for a in re.split(r"[;]", unicodedata.normalize("NFC", co_quan or ""))
        if a.strip() and a.strip().lower() != "nan"
    ]
    matched_agencies: List[str] = []
    missing_agencies: List[str] = []
    header_agency_hits = 0
    for ag in raw_agencies:
        ag_norm = _normalize_vn_for_identity(ag)
        variants = [ag_norm]
        for lead in ("viện trưởng ", "chánh án ", "bộ trưởng ", "thủ trưởng "):
            if ag_norm.startswith(lead):
                variants.append(ag_norm[len(lead):].strip())
        # Expand known historical / restructured agency name aliases
        for v in list(variants):
            for alias in _AGENCY_NAME_ALIASES.get(v, ()):
                if alias not in variants:
                    variants.append(alias)
        if any(v and v in norm_body for v in variants):
            matched_agencies.append(ag)
            if any(v and v in norm_header for v in variants):
                header_agency_hits += 1
        else:
            missing_agencies.append(ag)
    authority_ok = len(raw_agencies) > 0 and len(missing_agencies) == 0
    multi_agency_header_found = is_joint and len(raw_agencies) >= 2 and header_agency_hits >= 2

    # 3. Issue date check
    parsed_date = _parse_issue_date(ngay_bh)
    date_ok = False
    matched_date_str: Optional[str] = None
    if parsed_date is not None:
        year, month, day = parsed_date
        pat_long = (
            rf"ngày\s+0?{day}\s+tháng\s+0?{month}\s+năm\s+{year}\b"
        )
        pat_short = (
            rf"(?<!\d)0?{day}[/\-.]0?{month}[/\-.]{year}(?!\d)"
        )
        m_long = re.search(pat_long, norm_txt, re.I)
        if m_long:
            date_ok = True
            matched_date_str = re.sub(r"\s+", " ", m_long.group(0)).strip()
        else:
            m_short = re.search(pat_short, norm_txt)
            if m_short:
                date_ok = True
                matched_date_str = m_short.group(0).strip()

    all_ok = title_ok and authority_ok and date_ok
    evidence = {
        "verified": all_ok,
        "is_joint_document": is_joint,
        "joint_doc_variant": joint_variant,
        "multi_agency_header_found": multi_agency_header_found,
        "title_ok": title_ok,
        "matched_title": matched_title,
        "authority_ok": authority_ok,
        "matched_authorities": matched_agencies,
        "missing_authorities": missing_agencies,
        "date_ok": date_ok,
        "expected_date": f"{parsed_date[2]:02d}/{parsed_date[1]:02d}/{parsed_date[0]}" if parsed_date else None,
        "matched_date": matched_date_str,
    }
    return all_ok, evidence


def _is_vbhn_document(so_kh: str, loai_vb: str = "") -> bool:
    """Detect whether a document is a Văn bản hợp nhất (VBHN)."""
    if "VBHN" in _normalize_doc_num_for_match(so_kh or ""):
        return True
    loai_norm = _normalize_vn_for_identity(loai_vb or "")
    return "văn bản hợp nhất" in loai_norm or "vbhn" in loai_norm


def _extract_vbhn_underlying_title_candidates(ten_vb: str, so_kh: str) -> List[str]:
    """Derive underlying original document title candidates from VBHN metadata without stripping internal doc numbers."""
    raw = unicodedata.normalize("NFC", ten_vb or "").strip()
    if not raw or raw.lower() == "nan":
        return []

    cleaned = raw
    # Strip only leading "Văn bản hợp nhất [số <so_kh>]" prefix, preserving internal doc references (e.g. Nghị định số 103/2006/NĐ-CP)
    cleaned = re.sub(r"^\s*văn\s+bản\s+hợp\s+nhất\s*", "", cleaned, flags=re.I)
    if so_kh and so_kh.lower() != "nan":
        cleaned = re.sub(r"^\s*số\s+" + re.escape(so_kh.strip()) + r"\b", "", cleaned, flags=re.I)
        cleaned = re.sub(r"^\s*" + re.escape(so_kh.strip()) + r"\b", "", cleaned, flags=re.I)
    cleaned = re.sub(r"^\s*số\s+\d+/VBHN[\w\-]*\b", "", cleaned, flags=re.I)
    cleaned = cleaned.strip(" :-–—")

    candidates: List[str] = []
    norm_full = _normalize_vn_for_identity(cleaned)
    if len(norm_full) >= 10:
        candidates.append(norm_full)

    for prefix in (
        "về việc ",
        "về ",
        "thông tư liên tịch ",
        "thông tư ",
        "nghị định ",
        "quyết định ",
        "pháp lệnh ",
        "bộ luật ",
        "luật ",
        "nghị quyết ",
    ):
        if norm_full.startswith(prefix):
            stripped = norm_full[len(prefix):].strip()
            if len(stripped) >= 10 and stripped not in candidates:
                candidates.append(stripped)
                for sub_pref in ("về việc ", "về "):
                    if stripped.startswith(sub_pref) and len(stripped[len(sub_pref):].strip()) >= 10:
                        sub = stripped[len(sub_pref):].strip()
                        if sub not in candidates:
                            candidates.append(sub)
    return candidates


def verify_vbhn_source_identity(
    norm_txt: str,
    ten_vb: str,
    co_quan: str,
    so_kh: str = "",
    loai_vb: str = "",
) -> Tuple[bool, Dict[str, Any]]:
    """
    VBHN rule when the VBHN document number is omitted from the consolidated text:
    Accept identity from the source record when the extracted text matches the underlying
    original document title/content (e.g. Thông tư/Nghị định gốc) and issuing authority.
    """
    is_vbhn = _is_vbhn_document(so_kh, loai_vb)
    if not is_vbhn:
        return False, {"is_vbhn": False, "verified": False}

    norm_body = _normalize_vn_for_identity(norm_txt)
    norm_head = _normalize_vn_for_identity(norm_txt[:5000])

    # 1. Underlying original document title check
    title_candidates = _extract_vbhn_underlying_title_candidates(ten_vb, so_kh)
    matched_title: Optional[str] = None
    for cand in title_candidates:
        if cand in norm_body:
            matched_title = cand
            break
    if matched_title is None:
        head_words = set(norm_head.split())
        for cand in title_candidates:
            cand_words = cand.split()
            if len(cand_words) >= 6:
                overlap = sum(1 for w in cand_words if w in head_words) / len(cand_words)
                if overlap >= 0.85:
                    matched_title = cand
                    break
    title_ok = matched_title is not None

    # 2. Underlying consolidated/original document content cue
    head_raw = norm_txt[:5000]
    has_consolidation_cue = bool(
        re.search(
            r"(?i)(?:được\s+sửa\s+đổi,\s*bổ\s+sung\s+bởi|văn\s+bản\s+hợp\s+nhất|hợp\s+nhất\s+(?:thông\s+tư|nghị\s+định|luật|bộ\s+luật|pháp\s+lệnh|quyết\s+định))",
            head_raw,
        )
    )
    has_underlying_doc_ref = bool(
        re.search(
            r"(?im)^\s*(?:THÔNG\s+TƯ|NGHỊ\s+ĐỊNH|LUẬT|BỘ\s+LUẬT|QUYẾT\s+ĐỊNH|PHÁP\s+LỆNH|NGHỊ\s+QUYẾT)\b",
            head_raw,
        )
        and re.search(
            r"(?i)(?:Thông\s+tư|Nghị\s+định|Luật|Bộ\s+luật|Quyết\s+định|Pháp\s+lệnh|Nghị\s+quyết)\s+số\s+\d+[\w/\-.]+",
            head_raw,
        )
    )
    underlying_content_ok = has_consolidation_cue or has_underlying_doc_ref

    # 3. Issuing authority check (if metadata has co_quan)
    raw_agencies = [
        a.strip()
        for a in re.split(r"[;]", unicodedata.normalize("NFC", co_quan or ""))
        if a.strip() and a.strip().lower() != "nan"
    ]
    matched_agencies: List[str] = []
    missing_agencies: List[str] = []
    for ag in raw_agencies:
        ag_norm = _normalize_vn_for_identity(ag)
        variants = [ag_norm]
        for lead in ("viện trưởng ", "chánh án ", "bộ trưởng ", "thủ trưởng "):
            if ag_norm.startswith(lead):
                variants.append(ag_norm[len(lead):].strip())
        for v in list(variants):
            for alias in _AGENCY_NAME_ALIASES.get(v, ()):
                if alias not in variants:
                    variants.append(alias)
        if any(v and v in norm_body for v in variants):
            matched_agencies.append(ag)
        else:
            missing_agencies.append(ag)
    authority_ok = (len(raw_agencies) == 0) or (len(missing_agencies) == 0)

    verified = is_vbhn and title_ok and underlying_content_ok and authority_ok
    evidence = {
        "is_vbhn": True,
        "verified": verified,
        "title_ok": title_ok,
        "matched_title": matched_title,
        "underlying_content_ok": underlying_content_ok,
        "has_consolidation_cue": has_consolidation_cue,
        "has_underlying_doc_ref": has_underlying_doc_ref,
        "authority_ok": authority_ok,
        "matched_authorities": matched_agencies,
        "missing_authorities": missing_agencies,
    }
    return verified, evidence


def _is_appendix_or_form_header(text: str, sig_end: int, match_start: int, match_end: int) -> bool:
    """Distinguish valid attached appendices/forms from a genuinely concatenated separate document."""
    before_window = text[max(sig_end, match_start - 350):match_start]
    after_window = text[match_end:min(len(text), match_end + 450)]

    # Explicit appendix / form markers right before the national motto
    if re.search(
        r"(?im)(?:Phụ\s+lục|Mẫu\s*(?:số|\d+|[A-Z]{1,4}-\d+)|Biểu\s+mẫu|Kèm\s+theo\s+(?:Thông\s+tư|Nghị\s+định|Quyết\s+định|Luật))",
        before_window,
    ):
        return True

    # Standard form titles or placeholder date/number lines right after the motto
    if re.search(
        r"(?im)(?:ĐƠN\s+ĐỀ\s+NGHỊ|BÁO\s+CÁO|KẾ\s+HOẠCH|ĐỀ\s+BÀI|PHIẾU\s+|TỜ\s+KHAI|BIÊN\s+BẢN|DANH\s+SÁCH|BẢNG\s+)",
        after_window,
    ):
        return True

    if re.search(r"(?:ngày\s*[.…_]+\s*tháng|Số:\s*[.…_\s]+/[A-ZĐ0-9-]+)", after_window, re.I):
        return True

    return False


def analyze_structure(text: str) -> Dict[str, Any]:
    """Extract structural metrics and check for genuinely concatenated trailing documents after signature."""
    chapters = re.findall(r"(?m)^\s*Chương\s+[IVXLCDM0-9]+", text)
    articles = re.findall(r"(?m)^\s*Điều\s+(\d+[a-z]?)\b", text)
    clauses = re.findall(r"(?m)^\s*\d+\.\s+", text)
    points = re.findall(r"(?m)^\s*[a-zđ]\)\s+", text)
    appendices = re.findall(r"(?im)^\s*(?:Phụ\s+lục|Mẫu\s+(?:số|\d+|[A-Z]{1,4}-\d+))\b", text)
    roman_sections = re.findall(
        r"(?m)^\s*(?:(?:Mục|Phần)\s+)?(?:(?:X{1,3}(?:IX|IV|V?I{0,3}))|(?:IX|IV|VI{0,3}|I{1,3}))[./\-:]\s+\S",
        text,
    )
    numbered_sections = re.findall(r"(?m)^\s*\d+(?:\.\d+)*\s*[./\-]\s+\S", text)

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

    sig_matches = list(
        re.finditer(
            r"(?im)(?:Nơi nhận\s*:|KT[./]\s*(?:BỘ TRƯỞNG|THỦ TƯỚNG)|TM[./]\s*CHÍNH PHỦ|CHỦ TỊCH\s+QUỐC HỘI)",
            text,
        )
    )
    has_sig = len(sig_matches) > 0
    tail_region = text[-1500:] if len(text) > 1500 else text
    has_clear_ending = has_sig or bool(
        re.search(
            r"(?im)(?:\(\s*Đã\s+ký\s*\)|Nơi\s+nhận\s*:|KT[./]\s*(?:BỘ\s+TRƯỞNG|THỦ\s+TƯỚNG|CHỦ\s+TỊCH)|TM[./]\s*(?:CHÍNH\s+PHỦ|QUỐC\s+HỘI)|Thứ\s+trưởng|Bộ\s+trưởng|Thủ\s+tướng|Chủ\s+tịch\s+Quốc\s+hội|thông\s+qua\s+ngày\s+\d{1,2}\s+tháng|\./\.\s*$)",
            tail_region,
        )
    )
    trailing_after_sig = False
    if has_sig:
        sig_end = sig_matches[0].end()
        after_first_sig = text[sig_end:]
        in_appendix_section = False
        for m in re.finditer(r"CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM", after_first_sig, re.I):
            abs_start = sig_end + m.start()
            abs_end = sig_end + m.end()
            # Once we've seen a Phụ lục / Mẫu header after signature, forms inside it belong to the same doc
            between_sig_and_match = text[sig_end:abs_start]
            if re.search(r"(?im)^\s*(?:Phụ\s+lục|Mẫu\s*(?:số|\d+|[A-Z]{1,4}-\d+))", between_sig_and_match):
                in_appendix_section = True
            if _is_appendix_or_form_header(text, sig_end, abs_start, abs_end):
                in_appendix_section = True
                continue
            if in_appendix_section:
                # Inside appendix section, only flag if a full separate Law/Decree/Circular with real date & number starts
                after_win = text[abs_end:min(len(text), abs_end + 450)]
                has_real_legal_doc = bool(
                    re.search(r"(?m)^\s*(?:LUẬT|BỘ LUẬT|NGHỊ ĐỊNH|THÔNG TƯ|PHÁP LỆNH|NGHỊ QUYẾT)\b", after_win)
                    and re.search(r"ngày\s+\d{1,2}\s+tháng\s+\d{1,2}\s+năm\s+\d{4}", after_win, re.I)
                )
                if has_real_legal_doc:
                    trailing_after_sig = True
                    break
            else:
                trailing_after_sig = True
                break

    return {
        "num_chapters": len(chapters),
        "num_articles_main": len(articles),
        "first_article": articles[0] if articles else None,
        "last_article": articles[-1] if articles else None,
        "missing_or_duplicate_articles": missing_or_dup,
        "num_clauses": len(clauses),
        "num_points": len(points),
        "num_appendices": len(appendices),
        "num_roman_sections": len(roman_sections),
        "num_numbered_sections": len(numbered_sections),
        "has_signature_block": has_sig,
        "has_clear_ending": has_clear_ending,
        "trailing_text_after_signature": trailing_after_sig,
    }


def check_min_structure(
    struct: Dict[str, Any],
    loai_vb: str,
    norm_chars: int,
    identity_ok: bool = True,
) -> Tuple[bool, Optional[str]]:
    """Enforce minimum clause/article structure by document type, allowing legacy non-Article structures."""
    if norm_chars < 300:
        return False, "norm_chars_below_300"
    if struct["trailing_text_after_signature"]:
        return False, "trailing_text_after_signature"

    doc_type_norm = unicodedata.normalize("NFC", loai_vb).strip().lower()
    if doc_type_norm in ("luật", "bộ luật", "nghị định"):
        if struct["num_articles_main"] >= 1:
            return True, None
        fail_reason = f"missing_articles_for_{doc_type_norm}"
    else:
        if struct["num_articles_main"] >= 1 or struct["num_clauses"] >= 2:
            return True, None
        fail_reason = f"insufficient_structure_for_{doc_type_norm or 'unknown'}"

    # Non-Article structure rule: older documents using Roman numerals (I., II., I/) or
    # numbered sections (1., 2., 1/, 1-) without Điều are accepted if sufficiently long,
    # identity matches, and has signature/clear ending.
    has_non_article_sections = (
        struct.get("num_roman_sections", 0) >= 2
        or struct.get("num_numbered_sections", 0) >= 2
    )
    has_ending = bool(struct.get("has_signature_block") or struct.get("has_clear_ending"))
    if (
        struct["num_articles_main"] == 0
        and norm_chars >= 800
        and identity_ok
        and has_non_article_sections
        and has_ending
    ):
        return True, "non_article_structure_accepted"

    # Short-document structure rule: short documents (e.g. interpretive resolutions,
    # directives, decisions without Điều) whose identity matches and that have a
    # signature block or clear ending (e.g. (Đã ký), Nơi nhận, ./.) pass validation.
    if (
        struct["num_articles_main"] == 0
        and 300 <= norm_chars <= 5000
        and identity_ok
        and has_ending
    ):
        return True, "short_doc_structure_accepted"

    return False, fail_reason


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
    raw = re.sub(r"\n{2,}", "\n", "".join(p.chunks)).strip()
    return _decode_js_and_html_entities(raw)


def _strip_rsc_wrapper(js_payload: str) -> str:
    """Strip Next.js self.__next_f.push([1,"..."]) wrapper and unescape JS string."""
    s = js_payload.strip()
    m = re.match(r'^self\.__next_f\.push\(\[\s*\d+\s*,\s*"(.*)"\s*\]\)\s*;?\s*$', s, re.S)
    if m:
        s = m.group(1)
    s = (
        s.replace("\\r\\n", "\n")
        .replace("\\n", "\n")
        .replace('\\"', '"')
        .replace("\\t", " ")
    )
    return _decode_js_and_html_entities(s)


def extract_vbpl_content(html_bytes: bytes) -> Tuple[str, str]:
    """Extract main legal document text from vbpl.vn HTML (Next.js RSC or classic)."""
    html_str = html_bytes.decode("utf-8", errors="replace")

    # 1. Try Next.js RSC script payloads containing full legal text
    candidates = []
    for m in re.finditer(r"<script[^>]*>(.*?)</script>", html_str, re.S | re.I):
        s = m.group(1)
        if "Điều 1" in s or "CỘNG HÒA XÃ HỘI" in s:
            unescaped = _strip_rsc_wrapper(s)
            txt = _html_to_text(unescaped)
            if len(txt) > 300:
                candidates.append(txt)

    if candidates:
        return max(candidates, key=len), "vbpl_nextjs_rsc"

    # 2. Fallback to full HTML body text
    return _html_to_text(html_str), "vbpl_html_body"


def fetch_vbpl_gateway_doc(doc_id: str) -> Tuple[Optional[Dict[str, Any]], Optional[int], Optional[str]]:
    """Fetch document metadata, HTML content, and attachment names from vbpl.vn gateway API."""
    url = f"{VBPL_GATEWAY_API}/qtdc/public/doc/{urllib.parse.quote(doc_id)}"
    resp = requests.get(url, timeout=20, headers=HTTP_HEADERS)
    ct = resp.headers.get("Content-Type")
    if resp.status_code != 200:
        return None, resp.status_code, ct
    payload = resp.json()
    return payload.get("data"), resp.status_code, ct


def extract_pdf_text_and_pages(pdf_bytes: bytes) -> Tuple[str, Optional[int]]:
    """Extract text layer and page count from PDF bytes using PyMuPDF."""
    if pymupdf is None:
        return "", None
    doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    try:
        pages = len(doc)
        text = "\n".join(page.get_text() for page in doc)
        return text, pages
    finally:
        doc.close()


def find_previous_manifest(doc_id: str, current_run_ts: str) -> Optional[Dict[str, Any]]:
    """Find the most recent prior manifest.json for doc_id before current_run_ts."""
    doc_dir = MANIFEST_ROOT / doc_id
    if not doc_dir.exists():
        return None
    versions = sorted(
        [p for p in doc_dir.iterdir() if p.is_dir() and p.name != current_run_ts and (p / "manifest.json").exists()]
    )
    if not versions:
        return None
    latest = versions[-1]
    try:
        return json.loads((latest / "manifest.json").read_text(encoding="utf-8"))
    except Exception:
        return None


def _process_single_doc(
    doc_id: str,
    reason: str,
    row: pd.Series,
    run_ts: str,
    ocr_ids: set,
) -> Tuple[Dict[str, Any], Dict[str, Any], Optional[Dict[str, Any]]]:
    so_kh = str(row["Số ký hiệu"])
    ten_vb = str(row["Tên văn bản"])
    loai_vb = str(row["Loại văn bản"])
    domain_label = str(row["Nhãn chính"]) if pd.notna(row["Nhãn chính"]) and str(row["Nhãn chính"]).strip() else str(row["Lĩnh vực"])
    scope_status = str(row["scope_status"])
    canonical_id = str(row["canonical_id"]).strip() if pd.notna(row["canonical_id"]) and str(row["canonical_id"]).strip() else None

    is_uuid = "-" in doc_id
    source_url = f"https://vbpl.vn/van-ban/chi-tiet/{doc_id}" if is_uuid else f"https://vbpl.vn/van-ban/noi-dung/{doc_id}"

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
        "num_chapters": 0, "num_articles_main": 0, "first_article": None, "last_article": None,
        "missing_or_duplicate_articles": [], "num_clauses": 0, "num_points": 0,
        "num_appendices": 0, "has_signature_block": False, "trailing_text_after_signature": False,
        "doc_number_found": False,
    }
    method_used: Optional[str] = None
    hash_match = False
    structure_ok = False
    fallback_url: Optional[str] = None
    source_http_status: Optional[int] = None
    source_content_type: Optional[str] = None
    has_attachment_on_source = False

    if scope_status in ("out_of_scope", "duplicate"):
        crawl_status = "not_started"
        review_status = "pending_review"
        failure_reason = f"Skipped crawl because scope_status={scope_status}"
        issues.append(str(row["scope_reason"]))
    else:
        try:
            resp = requests.get(source_url, timeout=25, headers=HTTP_HEADERS)
            source_http_status = resp.status_code
            source_content_type = resp.headers.get("Content-Type")
            raw_bytes = resp.content
            raw_sha = sha256_bytes(raw_bytes)
            raw_path = write_append_only(ver_raw_dir, f"{doc_id}.html", raw_bytes)
            raw_files_meta.append({
                "path": str(raw_path).replace("\\", "/"),
                "format": "html",
                "size_bytes": len(raw_bytes),
                "page_count": None,
                "http_status": source_http_status,
                "content_type": source_content_type,
                "sha256": raw_sha,
            })

            extracted_txt, method_used = extract_vbpl_content(raw_bytes)

            # Fallback to vbpl.vn gateway API when HTML is loading/placeholder or empty
            if is_loading_or_boilerplate(extracted_txt):
                gw_data, gw_status, gw_ct = fetch_vbpl_gateway_doc(doc_id)
                if gw_data:
                    doc_content_obj = gw_data.get("documentContent") or {}
                    gw_html = doc_content_obj.get("content", "") if isinstance(doc_content_obj, dict) else ""
                    if gw_data.get("hasContent") and gw_html and len(gw_html.strip()) > 200:
                        gw_txt = _html_to_text(gw_html)
                        if not is_loading_or_boilerplate(gw_txt):
                            extracted_txt = gw_txt
                            method_used = "vbpl_gateway_api_html"
                            fallback_url = f"{VBPL_GATEWAY_API}/qtdc/public/doc/{doc_id}"
                            gw_raw_path = write_append_only(ver_raw_dir, f"{doc_id}_api.html", gw_html.encode("utf-8"))
                            gw_raw_sha = sha256_bytes(gw_html.encode("utf-8"))
                            raw_files_meta.append({
                                "path": str(gw_raw_path).replace("\\", "/"),
                                "format": "html",
                                "size_bytes": len(gw_html.encode("utf-8")),
                                "page_count": None,
                                "http_status": gw_status,
                                "content_type": gw_ct,
                                "sha256": gw_raw_sha,
                            })

                    # Fetch attached PDF/DOC if still loading/empty or if VBHN/scan doc has original PDF
                    attach_name = gw_data.get("documentContentFileName") or gw_data.get("documentContentFileDocName")
                    if attach_name:
                        has_attachment_on_source = True
                    if attach_name and (is_loading_or_boilerplate(extracted_txt) or doc_id in ocr_ids or gw_data.get("isConsolidatedDocument")):
                        dl_url = f"{VBPL_GATEWAY_API}/qtdc/public/doc/minio/buckets/vbpl/{urllib.parse.quote(doc_id)}/{urllib.parse.quote(attach_name)}/download"
                        dl_resp = requests.get(dl_url, timeout=60, headers=HTTP_HEADERS)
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
                            raw_files_meta.append({
                                "path": str(dl_path).replace("\\", "/"),
                                "format": ext_lower,
                                "size_bytes": len(dl_bytes),
                                "page_count": page_cnt,
                                "http_status": dl_resp.status_code,
                                "content_type": dl_resp.headers.get("Content-Type"),
                                "sha256": dl_sha,
                            })
                            if is_loading_or_boilerplate(extracted_txt) and len(pdf_text.strip()) >= 150:
                                extracted_txt = pdf_text
                                method_used = f"vbpl_attached_{ext_lower}_pymupdf"
                                fallback_url = dl_url
                            elif is_loading_or_boilerplate(extracted_txt):
                                fallback_url = dl_url

            # For OCR docs, check local OCR text when HTML/PDF text layer is insufficient
            if doc_id in ocr_ids and len(extracted_txt.strip()) < 500:
                local_txt_path = Path("data/raw_text") / (so_kh.replace("/", "_") + ".txt")
                if local_txt_path.exists():
                    extracted_txt = local_txt_path.read_text(encoding="utf-8", errors="replace")
                    method_used = "EasyOCR_1.7.2_from_ocr_metadata"

            # Verification Gate
            if is_loading_or_boilerplate(extracted_txt):
                has_attach_raw = any(f["format"] in ("pdf", "doc", "docx") for f in raw_files_meta)
                if has_attach_raw or has_attachment_on_source:
                    crawl_status = "ocr_pending"
                    review_status = "ocr_unverified"
                    failure_reason = "Attached PDF/DOC has no extractable text layer (scanned PDF or binary attachment needs OCR)"
                    issues.append("scanned_pdf_or_attachment_needs_ocr")
                else:
                    crawl_status = "empty_source"
                    review_status = "pending_review"
                    failure_reason = "Source page returned loading placeholder or empty content and no usable attachment"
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
                raw_hash_ok = all(sha256_bytes(Path(f["path"]).read_bytes()) == f["sha256"] for f in raw_files_meta)
                ext_hash_ok = sha256_bytes(ext_path.read_bytes()) == ext_sha
                norm_hash_ok = sha256_bytes(norm_path.read_bytes()) == norm_sha
                hash_match = raw_hash_ok and ext_hash_ok and norm_hash_ok

                struct = analyze_structure(norm_txt)
                doc_num_ok = has_doc_number(norm_txt, so_kh)
                struct["doc_number_found"] = doc_num_ok
                alt_id_ok = False
                alt_id_evidence: Optional[Dict[str, Any]] = None
                if not doc_num_ok:
                    co_quan = str(row["Cơ quan ban hành"]) if "Cơ quan ban hành" in row.index else ""
                    ngay_bh = str(row["Ngày ban hành"]) if "Ngày ban hành" in row.index else ""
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
                    issues.append("ocr_unverified: awaiting independent human review of uncertain tokens & numbers")
                elif struct["trailing_text_after_signature"]:
                    review_status = "quarantined"
                    issues.append("trailing_text_after_signature: detected another separate document after signature")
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
                    issues.append(f"doc_number_mismatch: '{so_kh}' not found in extracted text{missing_suffix}")
                elif not min_struct_ok:
                    review_status = "quarantined"
                    issues.append(f"structure_check_failed: {struct_reason}")
                else:
                    review_status = "verified"

        except Exception as exc:
            crawl_status = "failed"
            review_status = "pending_review"
            failure_reason = str(exc)
            issues.append(f"exception:{type(exc).__name__}")

    # Previous crawl comparison (compare normalized_sha256 / extracted_sha256 first so dynamic HTML tokens don't false-trigger source_changed)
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
            diff_summary = f"normalized_sha256 không đổi so với phiên bản {prev_ts} (raw_sha256 khác do token động trên HTML)"
    elif ext_sha and prev_ext_sha and ext_sha == prev_ext_sha:
        diff_status = "unchanged"
        diff_summary = f"extracted_sha256 không đổi so với phiên bản {prev_ts}"
    elif curr_raw_sha and prev_raw_sha and curr_raw_sha == prev_raw_sha:
        diff_status = "unchanged"
        diff_summary = f"Nội dung gốc không đổi so với phiên bản {prev_ts}"
    else:
        diff_status = "source_changed"
        diff_summary = f"Nội dung văn bản thay đổi so với phiên bản {prev_ts}"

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
        "in_pilot_index": in_pilot_index,
        "failure_reason": failure_reason,
        "issues": issues,
    }

    manifest_path = ver_manifest_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    index_entry = None
    if in_pilot_index:
        index_entry = {
            "id": doc_id,
            "so_ky_hieu": so_kh,
            "manifest_path": str(manifest_path).replace("\\", "/"),
            "normalized_sha256": norm_sha,
        }

    result_row = {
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
        "diff_status": diff_status,
        "in_pilot_index": in_pilot_index,
        "issues": "; ".join(issues) if issues else "-",
    }
    return manifest, result_row, index_entry


def run_pilot(
    only_ids: Optional[List[str]] = None,
    recrawl_id: Optional[str] = None,
    update_master: bool = False,
) -> None:
    master = pd.read_csv(MASTER_CSV, dtype=str, keep_default_na=False)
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
    latest_status_by_id: Dict[str, Tuple[str, str]] = {}

    # Verify append-only overwrite rejection on external raw archive
    test_dir = RAW_ARCHIVE_ROOT / "_append_only_test" / run_ts
    write_append_only(test_dir, "probe.txt", b"initial_version")
    overwrite_blocked = False
    overwrite_error_msg = ""
    try:
        write_append_only(test_dir, "probe.txt", b"overwrite_attempt")
    except FileExistsError as e:
        overwrite_blocked = True
        overwrite_error_msg = str(e)
    print(f"[APPEND-ONLY CHECK] Root={RAW_ARCHIVE_ROOT} | Overwrite blocked = {overwrite_blocked} | {overwrite_error_msg}")

    samples = PILOT_SAMPLES
    if only_ids:
        only_set = set(only_ids)
        samples = [s for s in PILOT_SAMPLES if s[0] in only_set]

    for doc_id, reason in samples:
        if doc_id not in master_map.index:
            print(f"[WARN] {doc_id} not in vbpl_master.csv; skipping gracefully.")
            continue
        row = master_map.loc[doc_id]
        manifest, res_row, idx_entry = _process_single_doc(doc_id, reason, row, run_ts, ocr_ids)
        results_rows.append(res_row)
        latest_status_by_id[doc_id] = (manifest["crawl_status"], manifest["review_status"])
        if idx_entry:
            pilot_index_docs.append(idx_entry)

    # Optional re-crawl pass on 1 doc to verify diff_status='unchanged'
    if recrawl_id:
        if recrawl_id not in master_map.index:
            print(f"[WARN] recrawl_id={recrawl_id} not in vbpl_master.csv")
        else:
            time.sleep(1.1)
            recrawl_ts = datetime.now(TZ).strftime("%Y%m%dT%H%M%S+0700")
            row = master_map.loc[recrawl_id]
            manifest, res_row, _ = _process_single_doc(
                recrawl_id, f"Re-crawl pass ({recrawl_ts})", row, recrawl_ts, ocr_ids
            )
            print(
                f"[RECRAWL CHECK] id={recrawl_id} ts={recrawl_ts} "
                f"diff_status={manifest['diff_status']} prev_ts={manifest['previous_crawl_timestamp']}"
            )
            results_rows.append(res_row)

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

    if update_master and latest_status_by_id:
        for idx, r in master.iterrows():
            did = r["ID"]
            if did in latest_status_by_id:
                c_stat, r_stat = latest_status_by_id[did]
                master.at[idx, "crawl_status"] = c_stat
                master.at[idx, "review_status"] = r_stat
        master.to_csv(MASTER_CSV, index=False, encoding="utf-8-sig")
        print(f"[MASTER UPDATE] Updated crawl_status & review_status for {len(latest_status_by_id)} pilot docs in {MASTER_CSV}")

    print("\n=== PILOT CRAWL SUMMARY ===")
    print("crawl_status:\n", df_res["crawl_status"].value_counts())
    print("\nreview_status:\n", df_res["review_status"].value_counts())
    print(f"\nIndexed into pilot_index.json: {len(pilot_index_docs)} / {len(results_rows)}")
    blocked = df_res[~df_res["in_pilot_index"]]
    print(f"Blocked from index: {len(blocked)}")
    print("\n=== RESULTS TABLE ===")
    print(
        df_res[
            ["ID", "Số ký hiệu", "scope_status", "crawl_status", "review_status", "num_articles_main", "trailing_after_sig", "diff_status", "in_pilot_index"]
        ].to_string(index=False)
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run VBPL pilot crawler")
    parser.add_argument("--only", nargs="*", help="Only crawl specified document IDs")
    parser.add_argument("--recrawl-id", help="Run a second crawl pass on 1 doc ID to test diff_status='unchanged'")
    parser.add_argument("--update-master", action="store_true", help="Write back crawl_status & review_status to vbpl_master.csv")
    args = parser.parse_args()
    run_pilot(only_ids=args.only, recrawl_id=args.recrawl_id, update_master=args.update_master)


if __name__ == "__main__":
    main()

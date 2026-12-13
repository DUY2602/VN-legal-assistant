#!/usr/bin/env python3
"""Deterministic Stage 2 GraphRAG extractor for the 10-document VBPL sample.

Reads `reports/sample10_viewer/tree_snapshot.json` (10 docs, 4,911 nodes, 1,257 chunks),
extracts:
  1. Doc/article relations (`amends`, `supplements`, `supersedes`, `guides`,
     `refers_to`, `defines`, `sanctions`)
  2. Legal entities (`subject`, `object`, `right`, `obligation`,
     `permitted_or_prohibited_act`, `condition`, `deadline`, `penalty`, `authority`)
  3. Exact/normalized entity deduplication + `uncertain_duplicates` (not auto-merged)
  4. Entity-to-entity triples `(subject, predicate, object, condition)`
  5. `pending_verification` for any ungrounded/ambiguous candidates (excluded from graph)

Verifies:
  - 0 grounded items lacking verbatim evidence; 100% exact match in `normalized_text`
  - Idempotency across two in-process runs (0 duplicate IDs, identical output)
  - 0/24 backlog docs anywhere
  - Stratified manual-review sample (15 relations + 15 entities)

Exports:
  - `reports/sample10_graph_viewer/graph_snapshot.json`
  - `reports/sample10_graph_stage2_verification.json`

Never uses an LLM, never edits `normalized.txt`, never accesses live Supabase,
never uploads to Supabase Storage, and never includes any of the 24 backlog docs.
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
import uuid
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent

TREE_SNAPSHOT_PATH = REPO_ROOT / "reports" / "sample10_viewer" / "tree_snapshot.json"
MASTER_CSV_PATH = REPO_ROOT / "data" / "metadata" / "vbpl_master.csv"

GRAPH_SNAPSHOT_OUT = REPO_ROOT / "reports" / "sample10_graph_viewer" / "graph_snapshot.json"
VERIFICATION_OUT = REPO_ROOT / "reports" / "sample10_graph_stage2_verification.json"

NAMESPACE_STAGE2 = uuid.UUID("7f3c9b20-1d4e-4a8b-9c12-000000000002")

DOMAIN_ZONES = [
    "1. Bản quyền / SHTT / phần mềm",
    "2. Hợp đồng / dân sự / thương mại / tranh chấp",
    "3. Công nghệ / giao dịch điện tử / dữ liệu",
]

RELATION_TYPES = [
    "amends",
    "supplements",
    "supersedes",
    "guides",
    "refers_to",
    "defines",
    "sanctions",
]

ENTITY_TYPES = [
    "subject",
    "object",
    "right",
    "obligation",
    "permitted_or_prohibited_act",
    "condition",
    "deadline",
    "penalty",
    "authority",
]

# ---------------------------------------------------------------------------
# Deterministic Relation Regexes (Vietnamese Legal Corpus)
# ---------------------------------------------------------------------------
RELATION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "amends",
        re.compile(
            r"(?i)\b(?:sửa\s+đổi(?:\s*,\s*bổ\s+sung)?)\s+"
            r"(?:một\s+số\s+điều\s+của\s+)?"
            r"(?P<target>(?:Luật|Bộ\s+luật|Nghị\s+định|Thông\s+tư|Nghị\s+quyết|Quyết\s+định)"
            r"(?:\s+số)?\s+[0-9]{1,4}/[0-9]{4}/[A-ZĐ0-9\-]+|"
            r"(?:điểm\s+[a-zđ]\s+)?(?:khoản\s+\d+\s+)?Điều\s+\d+[a-zđ]?|"
            r"khoản\s+\d+(?:\s+Điều\s+\d+[a-zđ]?)?)"
        ),
    ),
    (
        "supplements",
        re.compile(
            r"(?i)\bbổ\s+sung\s+"
            r"(?P<target>(?:(?:Điều|khoản|điểm)\s+[0-9a-zđ]+(?:\s+(?:vào|của)\s+"
            r"(?:Điều\s+\d+[a-zđ]?|Thông\s+tư|Nghị\s+định|Luật)[^\n.;]{0,50})?|"
            r"(?:Luật|Bộ\s+luật|Nghị\s+định|Thông\s+tư|Nghị\s+quyết|Quyết\s+định)"
            r"(?:\s+số)?\s+[0-9]{1,4}/[0-9]{4}/[A-ZĐ0-9\-]+))"
        ),
    ),
    (
        "supersedes",
        re.compile(
            r"(?i)\b(?:bãi\s+bỏ|thay\s+thế|hết\s+hiệu\s+lực(?:\s+thi\s+hành)?(?:\s+đối\s+với)?)\s+"
            r"(?P<target>(?:một\s+số\s+điều\s+của\s+)?"
            r"(?:(?:Luật|Bộ\s+luật|Nghị\s+định|Thông\s+tư|Nghị\s+quyết|Quyết\s+định|Văn\s+bản)"
            r"(?:\s+số)?\s+[0-9]{1,4}/[0-9]{4}/[A-ZĐ0-9\-]+|"
            r"(?:điểm\s+[a-zđ]\s+)?(?:khoản\s+\d+\s+)?Điều\s+\d+[a-zđ]?))"
        ),
    ),
    (
        "guides",
        re.compile(
            r"(?i)\b(?:hướng\s+dẫn\s+thi\s+hành|quy\s+định\s+chi\s+tiết(?:\s+thi\s+hành)?|căn\s+cứ)\s+"
            r"(?P<target>(?:một\s+số\s+điều\s+của\s+)?"
            r"(?:Luật|Bộ\s+luật|Nghị\s+định|Thông\s+tư|Nghị\s+quyết|Quyết\s+định)"
            r"(?:\s+số)?\s+[^\n.;]{3,80})"
        ),
    ),
    (
        "refers_to",
        re.compile(
            r"(?i)\b(?:theo\s+quy\s+định\s+tại|quy\s+định\s+tại|áp\s+dụng\s+(?:quy\s+định\s+tại)?)\s+"
            r"(?P<target>(?:điểm\s+[a-zđ]\s+)?(?:khoản\s+\d+\s+)?Điều\s+\d+[a-zđ]?"
            r"(?:\s+(?:của\s+)?(?:Luật|Bộ\s+luật|Nghị\s+định|Thông\s+tư|Nghị\s+quyết)"
            r"(?:\s+số)?\s+[0-9]{1,4}/[0-9]{4}/[A-ZĐ0-9\-]+)?|"
            r"(?:Luật|Bộ\s+luật|Nghị\s+định|Thông\s+tư|Nghị\s+quyết)"
            r"(?:\s+số)?\s+[0-9]{1,4}/[0-9]{4}/[A-ZĐ0-9\-]+)"
        ),
    ),
    (
        "defines",
        re.compile(
            r"(?im)(?:^|\.\s+|\n)\s*(?:\d+\.\s*)?"
            r"(?P<target>[A-ZĐÂÊÔƠƯa-zđâêôơư][^\n.;:]{2,55}?)\s+"
            r"(?:là\s+(?:việc|hành\s+vi|tổ\s+chức|cá\s+nhân|quyền|nghĩa\s+vụ|tài\s+sản|"
            r"hợp\s+đồng|giao\s+dịch|công\s+nghệ|dữ\s+liệu|thông\s+tin|tác\s+phẩm|"
            r"nhãn\s+hiệu|sáng\s+chế|bên)[^\n.;]{5,120})"
        ),
    ),
    (
        "sanctions",
        re.compile(
            r"(?i)\b(?P<target>(?:bị\s+xử\s+phạt|xử\s+phạt\s+vi\s+phạm\s+hành\s+chính|"
            r"phạt\s+tiền(?:\s+từ\s+[^\n.;]{3,50})?|bồi\s+thường\s+thiệt\s+hại|"
            r"buộc\s+(?:chấm\s+dứt|khắc\s+phục|tiêu\s+hủy|cải\s+chính)[^\n.;]{0,45}|"
            r"tước\s+quyền\s+sử\s+dụng[^\n.;]{0,40}|đình\s+chỉ\s+hoạt\s+động[^\n.;]{0,40}|"
            r"xử\s+lý\s+vi\s+phạm[^\n.;]{0,40}))"
        ),
    ),
]

RE_DOC_CODE = re.compile(r"\b([0-9]{1,4}/[0-9]{4}/[A-ZĐ0-9\-]+)\b")
RE_ARTICLE_REF = re.compile(r"(?i)\bĐiều\s+(\d+[a-zđ]?)\b")

# ---------------------------------------------------------------------------
# Vietnamese Legal Terminology Lexicon & Regex Rules for Entities
# ---------------------------------------------------------------------------
ENTITY_LEXICON: dict[str, list[str]] = {
    "authority": [
        "Ủy ban Thường vụ Quốc hội",
        "Tòa án nhân dân tối cao",
        "Viện kiểm sát nhân dân",
        "Thủ tướng Chính phủ",
        "Bộ Khoa học và Công nghệ",
        "Bộ Công Thương",
        "Bộ Tài chính",
        "Bộ Văn hóa, Thể thao và Du lịch",
        "Bộ Thông tin và Truyền thông",
        "Bộ Tư pháp",
        "Cục Sở hữu trí tuệ",
        "Cục Bản quyền tác giả",
        "Ủy ban nhân dân",
        "cơ quan quản lý nhà nước",
        "cơ quan có thẩm quyền",
        "Quốc hội",
        "Chính phủ",
        "Tòa án nhân dân",
        "Thanh tra chuyên ngành",
    ],
    "subject": [
        "chủ sở hữu quyền tác giả",
        "chủ sở hữu quyền liên quan",
        "chủ sở hữu quyền sở hữu công nghiệp",
        "nhà sản xuất bản ghi âm, ghi hình",
        "bên nhận chuyển giao",
        "bên chuyển giao",
        "bên giao kết",
        "bên bị vi phạm",
        "bên vi phạm",
        "tổ chức phát sóng",
        "tổ chức, cá nhân",
        "cá nhân, tổ chức",
        "người biểu diễn",
        "người nộp đơn",
        "người tiêu dùng",
        "người đại diện",
        "người giám hộ",
        "chủ thể kinh doanh",
        "tác giả",
        "pháp nhân",
        "doanh nghiệp",
        "thương nhân",
        "bên bán",
        "bên mua",
        "bên thuê",
        "bên cho thuê",
    ],
    "object": [
        "chương trình máy tính",
        "quyền sở hữu công nghiệp",
        "kiểu dáng công nghiệp",
        "chỉ dẫn địa lý",
        "bí mật kinh doanh",
        "hợp đồng chuyển giao công nghệ",
        "giao dịch điện tử",
        "tài sản trí tuệ",
        "văn bằng bảo hộ",
        "giấy chứng nhận đăng ký",
        "bản ghi âm, ghi hình",
        "quyền tác giả",
        "quyền liên quan",
        "tên thương mại",
        "hợp đồng dân sự",
        "giao dịch dân sự",
        "thông tin điện tử",
        "nhãn hiệu",
        "sáng chế",
        "công nghệ",
        "phần mềm",
        "dữ liệu",
        "tác phẩm",
        "tài sản",
    ],
}

ENTITY_REGEX_RULES: list[tuple[str, re.Pattern[str]]] = [
    (
        "right",
        re.compile(
            r"(?i)\b(?P<val>có\s+quyền\s+[^.;:\n]{4,75}|"
            r"quyền\s+(?:nhân\s+thân|tài\s+sản|sử\s+dụng|định\s+đoạt|sở\s+hữu|"
            r"yêu\s+cầu|khởi\s+kiện|khiếu\s+nại|tự\s+bảo\s+vệ|công\s+bố|sao\s+chép))"
        ),
    ),
    (
        "obligation",
        re.compile(
            r"(?i)\b(?P<val>(?:có\s+nghĩa\s+vụ|có\s+trách\s+nhiệm)\s+[^.;:\n]{5,75}|"
            r"nghĩa\s+vụ\s+(?:thanh\s+toán|bảo\s+mật|cung\s+cấp\s+thông\s+tin|đăng\s+ký|bồi\s+thường))"
        ),
    ),
    (
        "permitted_or_prohibited_act",
        re.compile(
            r"(?i)\b(?P<val>(?:được\s+phép|không\s+được|nghiêm\s+cấm|bị\s+cấm)\s+[^.;:\n]{4,70}|"
            r"hành\s+vi\s+(?:xâm\s+phạm|cạnh\s+tranh\s+không\s+lành\s+mạnh)[^.;:\n]{0,45})"
        ),
    ),
    (
        "condition",
        re.compile(
            r"(?i)\b(?P<val>(?:trừ\s+trường\s+hợp|trong\s+trường\s+hợp|với\s+điều\s+kiện)\s+[^.;:\n]{5,75})"
        ),
    ),
    (
        "deadline",
        re.compile(
            r"(?i)\b(?P<val>(?:trong\s+thời\s+hạn|chậm\s+nhất\s+là)\s+\d+\s+(?:ngày\s+làm\s+việc|ngày|tháng|năm|giờ)[^.;:\n]{0,40}|"
            r"\d+\s+(?:ngày\s+làm\s+việc|ngày|tháng|năm)\s+kể\s+từ\s+ngày[^.;:\n]{0,40})"
        ),
    ),
    (
        "penalty",
        re.compile(
            r"(?i)\b(?P<val>phạt\s+tiền(?:\s+từ\s+[^.;:\n]{3,45})?|"
            r"tước\s+quyền\s+sử\s+dụng[^.;:\n]{0,40}|"
            r"đình\s+chỉ\s+hoạt\s+động[^.;:\n]{0,40}|"
            r"bồi\s+thường\s+thiệt\s+hại|"
            r"buộc\s+(?:tiêu\s+hủy|chấm\s+dứt\s+hành\s+vi\s+vi\s+phạm)[^.;:\n]{0,30})"
        ),
    ),
]

TRIPLE_PREDICATE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("có_quyền", re.compile(r"(?i)\bcó\s+quyền\b")),
    ("có_nghĩa_vụ", re.compile(r"(?i)\b(?:có\s+nghĩa\s+vụ|có\s+trách\s+nhiệm|phải)\b")),
    ("bị_cấm", re.compile(r"(?i)\b(?:không\s+được|nghiêm\s+cấm|bị\s+cấm)\b")),
    ("được_phép", re.compile(r"(?i)\bđược\s+phép\b")),
    ("quản_lý", re.compile(r"(?i)\b(?:quản\s+lý\s+nhà\s+nước|hướng\s+dẫn|ban\s+hành|cấp\s+giấy)\b")),
    ("chuyển_giao", re.compile(r"(?i)\b(?:chuyển\s+giao|chuyển\s+nhượng)\b")),
    ("bồi_thường", re.compile(r"(?i)\bbồi\s+thường\s+thiệt\s+hại\b")),
]


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def det_uuid(key: str) -> str:
    return str(uuid.uuid5(NAMESPACE_STAGE2, key))


def normalize_entity_name(text: str) -> str:
    s = re.sub(r"\s+", " ", text.strip().lower())
    s = re.sub(r"^[,.;:\-\s]+|[,.;:\-\s]+$", "", s)
    return s


def load_backlog_ids() -> set[str]:
    backlog: set[str] = set()
    with MASTER_CSV_PATH.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            vid = (row.get("ID") or row.get("vbpl_id") or "").strip()
            crawl_status = (row.get("crawl_status") or "").strip()
            review_status = (row.get("review_status") or "").strip()
            if review_status in {"ocr_unverified", "quarantined"} or crawl_status == "empty_source":
                backlog.add(vid)
    return backlog


def build_lexicon_regexes() -> dict[str, re.Pattern[str]]:
    compiled: dict[str, re.Pattern[str]] = {}
    for etype, phrases in ENTITY_LEXICON.items():
        # Longest match first so "chủ sở hữu quyền tác giả" beats "tác giả"
        sorted_phrases = sorted(phrases, key=len, reverse=True)
        escaped = [re.escape(p).replace(r"\ ", r"\s+") for p in sorted_phrases]
        compiled[etype] = re.compile(r"(?i)\b(?P<val>" + "|".join(escaped) + r")\b")
    return compiled


LEXICON_REGEXES = build_lexicon_regexes()


def resolve_target(
    target_ref: str,
    current_vbpl_id: str,
    doc_by_code: dict[str, dict[str, Any]],
    article_node_map: dict[tuple[str, str], str],
) -> tuple[str | None, str | None]:
    target_doc_id: str | None = None
    m_code = RE_DOC_CODE.search(target_ref)
    if m_code:
        code = m_code.group(1).upper()
        if code in doc_by_code:
            target_doc_id = doc_by_code[code]["vbpl_id"]

    m_art = RE_ARTICLE_REF.search(target_ref)
    target_node_id: str | None = None
    if m_art:
        art_num = m_art.group(1).lower()
        lookup_doc = target_doc_id or current_vbpl_id
        target_node_id = article_node_map.get((lookup_doc, art_num))
    elif target_doc_id:
        target_node_id = doc_by_code[m_code.group(1).upper()]["doc_node_id"]  # type: ignore[index]

    return target_doc_id, target_node_id


def extract_stage2(tree_data: dict[str, Any], snapshot_at: str) -> dict[str, Any]:
    docs = tree_data["documents"]

    # Build lookup tables for target resolution
    doc_by_code: dict[str, dict[str, Any]] = {}
    article_node_map: dict[tuple[str, str], str] = {}
    node_lookup: dict[str, dict[str, Any]] = {}

    for doc in docs:
        vid = doc["vbpl_id"]
        doc_node_id = None
        for n in doc["nodes"]:
            node_lookup[n["node_id"]] = n
            if n["node_type"] == "document":
                doc_node_id = n["node_id"]
            elif n["node_type"] == "article" and n.get("article_number"):
                article_node_map[(vid, str(n["article_number"]).lower())] = n["node_id"]
        code = (doc.get("so_ky_hieu") or "").strip().upper()
        if code:
            doc_by_code[code] = {"vbpl_id": vid, "doc_node_id": doc_node_id}

    relations: list[dict[str, Any]] = []
    seen_rel_ids: set[str] = set()

    # entity_key (etype, canonical_norm) -> entity record
    entities_by_key: dict[tuple[str, str], dict[str, Any]] = {}
    seen_mention_keys: set[tuple[str, str, int, int]] = set()

    triples: list[dict[str, Any]] = []
    seen_triple_ids: set[str] = set()

    pending_verification: list[dict[str, Any]] = []

    for doc in docs:
        vid = doc["vbpl_id"]
        so_ky_hieu = doc["so_ky_hieu"]
        domain_label = doc["domain_label"]
        normalized_text = doc["normalized_text"]

        for ch in doc["chunks"]:
            chunk_id = ch["chunk_id"]
            node_id = ch["node_id"]
            chunk_start = ch["evidence_start"]
            content = ch["content"]

            # 1. Extract Relations
            for rel_type, rx in RELATION_PATTERNS:
                for m in rx.finditer(content):
                    ev_text = m.group(0).strip()
                    if not ev_text:
                        continue
                    lead_ws = len(m.group(0)) - len(m.group(0).lstrip())
                    trail_ws = len(m.group(0)) - len(m.group(0).rstrip())
                    ev_start = chunk_start + m.start() + lead_ws
                    ev_end = chunk_start + m.end() - trail_ws
                    ev_slice = normalized_text[ev_start:ev_end]

                    target_raw = (m.groupdict().get("target") or ev_text).strip()
                    target_ref = re.sub(r"\s+", " ", target_raw)[:140]

                    if ev_slice != ev_text:
                        pending_verification.append(
                            {
                                "item_kind": "relation",
                                "relation_type": rel_type,
                                "vbpl_id": vid,
                                "chunk_id": chunk_id,
                                "source_node_id": node_id,
                                "target_ref": target_ref,
                                "reason": "evidence_span_mismatch",
                            }
                        )
                        continue

                    target_doc_id, target_node_id = resolve_target(
                        target_ref, vid, doc_by_code, article_node_map
                    )
                    rel_id = det_uuid(
                        f"rel:{vid}:{chunk_id}:{rel_type}:{ev_start}:{ev_end}:{target_ref}"
                    )
                    if rel_id in seen_rel_ids:
                        continue
                    seen_rel_ids.add(rel_id)

                    relations.append(
                        {
                            "relation_id": rel_id,
                            "relation_type": rel_type,
                            "vbpl_id": vid,
                            "so_ky_hieu": so_ky_hieu,
                            "domain_label": domain_label,
                            "source_node_id": node_id,
                            "source_node_path": ch["node_path"],
                            "chunk_id": chunk_id,
                            "target_ref": target_ref,
                            "target_doc_vbpl_id": target_doc_id,
                            "target_node_id": target_node_id,
                            "evidence_start": ev_start,
                            "evidence_end": ev_end,
                            "evidence_text": ev_slice,
                            "evidence_sha256": sha256_text(ev_slice),
                        }
                    )

            # 2. Extract Entities (Lexicon + Regex)
            chunk_mentions: list[dict[str, Any]] = []
            occupied_spans: list[tuple[int, int]] = []

            def add_entity_mention(etype: str, raw_val: str, local_s: int, local_e: int) -> None:
                ev_text = raw_val.strip()
                if len(ev_text) < 2:
                    return
                lead_ws = len(raw_val) - len(raw_val.lstrip())
                trail_ws = len(raw_val) - len(raw_val.rstrip())
                ev_start = chunk_start + local_s + lead_ws
                ev_end = chunk_start + local_e - trail_ws
                if ev_end <= ev_start:
                    return

                ev_slice = normalized_text[ev_start:ev_end]
                if ev_slice != ev_text:
                    pending_verification.append(
                        {
                            "item_kind": "entity",
                            "entity_type": etype,
                            "vbpl_id": vid,
                            "chunk_id": chunk_id,
                            "node_id": node_id,
                            "raw_text": ev_text,
                            "reason": "evidence_span_mismatch",
                        }
                    )
                    return

                mkey = (vid, etype, ev_start, ev_end)
                if mkey in seen_mention_keys:
                    return
                seen_mention_keys.add(mkey)

                canon_norm = normalize_entity_name(ev_slice)
                if len(canon_norm) < 2:
                    return

                ekey = (etype, canon_norm)
                if ekey not in entities_by_key:
                    eid = det_uuid(f"ent:{etype}:{canon_norm}")
                    entities_by_key[ekey] = {
                        "entity_id": eid,
                        "entity_type": etype,
                        "canonical_name": ev_slice,
                        "normalized_name": canon_norm,
                        "aliases": [],
                        "domain_labels": set(),
                        "vbpl_ids": set(),
                        "mentions": [],
                    }
                ent = entities_by_key[ekey]
                if ev_slice != ent["canonical_name"] and ev_slice not in ent["aliases"]:
                    ent["aliases"].append(ev_slice)
                ent["domain_labels"].add(domain_label)
                ent["vbpl_ids"].add(vid)
                mention_rec = {
                    "mention_id": det_uuid(f"ment:{ent['entity_id']}:{chunk_id}:{ev_start}:{ev_end}"),
                    "vbpl_id": vid,
                    "so_ky_hieu": so_ky_hieu,
                    "domain_label": domain_label,
                    "chunk_id": chunk_id,
                    "node_id": node_id,
                    "node_path": ch["node_path"],
                    "evidence_start": ev_start,
                    "evidence_end": ev_end,
                    "evidence_text": ev_slice,
                    "evidence_sha256": sha256_text(ev_slice),
                }
                ent["mentions"].append(mention_rec)
                chunk_mentions.append(
                    {
                        "entity_id": ent["entity_id"],
                        "entity_type": etype,
                        "canonical_name": ent["canonical_name"],
                        "local_start": local_s + lead_ws,
                        "local_end": local_e - trail_ws,
                        "evidence_text": ev_slice,
                    }
                )

            # Lexicon matches (non-overlapping within same span)
            for etype, rx in LEXICON_REGEXES.items():
                for m in rx.finditer(content):
                    s, e = m.start("val"), m.end("val")
                    if any(not (e <= os or s >= oe) for os, oe in occupied_spans):
                        continue
                    occupied_spans.append((s, e))
                    add_entity_mention(etype, m.group("val"), s, e)

            # Regex-rule matches
            for etype, rx in ENTITY_REGEX_RULES:
                for m in rx.finditer(content):
                    s, e = m.start("val"), m.end("val")
                    add_entity_mention(etype, m.group("val"), s, e)

            # 3. Extract Entity-to-Entity Triples per sentence in chunk
            for sm in re.finditer(r"[^\n.!?]+[.!?]?", content):
                sent = sm.group(0).strip()
                if len(sent) < 15:
                    continue
                s_start = sm.start() + (len(sm.group(0)) - len(sm.group(0).lstrip()))
                s_end = sm.end() - (len(sm.group(0)) - len(sm.group(0).rstrip()))

                # Find mentions inside this sentence
                sent_ments = [
                    cm
                    for cm in chunk_mentions
                    if cm["local_start"] >= s_start and cm["local_end"] <= s_end
                ]
                subjects = [
                    cm for cm in sent_ments if cm["entity_type"] in {"subject", "authority"}
                ]
                objects = [
                    cm
                    for cm in sent_ments
                    if cm["entity_type"]
                    in {"object", "right", "obligation", "permitted_or_prohibited_act", "penalty"}
                ]
                conds = [cm for cm in sent_ments if cm["entity_type"] == "condition"]

                if not subjects or not objects:
                    continue

                pred = None
                for pname, prx in TRIPLE_PREDICATE_PATTERNS:
                    if prx.search(sent):
                        pred = pname
                        break
                if not pred:
                    continue

                subj = min(subjects, key=lambda x: x["local_start"])
                # Pick first object appearing after subject (or first object in sentence)
                after_objs = [o for o in objects if o["local_start"] > subj["local_start"]]
                obj = min(after_objs, key=lambda x: x["local_start"]) if after_objs else objects[0]
                if subj["entity_id"] == obj["entity_id"]:
                    continue

                ev_start = chunk_start + s_start
                ev_end = chunk_start + s_end
                ev_slice = normalized_text[ev_start:ev_end]
                if ev_slice != sent:
                    pending_verification.append(
                        {
                            "item_kind": "triple",
                            "vbpl_id": vid,
                            "chunk_id": chunk_id,
                            "subject": subj["canonical_name"],
                            "predicate": pred,
                            "object": obj["canonical_name"],
                            "reason": "evidence_span_mismatch",
                        }
                    )
                    continue

                tid = det_uuid(
                    f"triple:{vid}:{chunk_id}:{subj['entity_id']}:{pred}:{obj['entity_id']}:{ev_start}"
                )
                if tid in seen_triple_ids:
                    continue
                seen_triple_ids.add(tid)

                triples.append(
                    {
                        "triple_id": tid,
                        "subject_entity_id": subj["entity_id"],
                        "subject": subj["canonical_name"],
                        "predicate": pred,
                        "object_entity_id": obj["entity_id"],
                        "object": obj["canonical_name"],
                        "condition": conds[0]["evidence_text"] if conds else None,
                        "vbpl_id": vid,
                        "so_ky_hieu": so_ky_hieu,
                        "domain_label": domain_label,
                        "source_node_id": node_id,
                        "chunk_id": chunk_id,
                        "evidence_start": ev_start,
                        "evidence_end": ev_end,
                        "evidence_text": ev_slice,
                        "evidence_sha256": sha256_text(ev_slice),
                    }
                )

    # Finalize entities list & detect uncertain near-duplicates (do NOT auto-merge)
    entities: list[dict[str, Any]] = []
    merged_mentions_count = 0
    for ent in sorted(entities_by_key.values(), key=lambda x: (x["entity_type"], x["normalized_name"])):
        mentions = ent["mentions"]
        if len(mentions) > 1:
            merged_mentions_count += len(mentions) - 1
        entities.append(
            {
                "entity_id": ent["entity_id"],
                "entity_type": ent["entity_type"],
                "canonical_name": ent["canonical_name"],
                "normalized_name": ent["normalized_name"],
                "aliases": sorted(ent["aliases"]),
                "domain_labels": sorted(ent["domain_labels"]),
                "vbpl_ids": sorted(ent["vbpl_ids"]),
                "mention_count": len(mentions),
                "mentions": mentions,
            }
        )

    # Detect uncertain near-duplicates within the same entity_type
    uncertain_duplicates: list[dict[str, Any]] = []
    by_type: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for ent in entities:
        by_type[ent["entity_type"]].append(ent)

    for etype, group in by_type.items():
        # Limit pairwise comparison to reasonable token sets
        token_sets = {
            e["entity_id"]: set(e["normalized_name"].split()) for e in group
        }
        for i in range(len(group)):
            e1 = group[i]
            t1 = token_sets[e1["entity_id"]]
            if len(t1) < 2:
                continue
            for j in range(i + 1, len(group)):
                e2 = group[j]
                t2 = token_sets[e2["entity_id"]]
                if len(t2) < 2:
                    continue
                inter = len(t1 & t2)
                union = len(t1 | t2)
                jaccard = inter / union if union else 0.0
                is_sub = (
                    e1["normalized_name"] in e2["normalized_name"]
                    or e2["normalized_name"] in e1["normalized_name"]
                )
                if (jaccard >= 0.72 or (is_sub and jaccard >= 0.55)) and jaccard < 1.0:
                    uncertain_duplicates.append(
                        {
                            "entity_type": etype,
                            "entity_a_id": e1["entity_id"],
                            "entity_a_name": e1["canonical_name"],
                            "entity_b_id": e2["entity_id"],
                            "entity_b_name": e2["canonical_name"],
                            "token_jaccard": round(jaccard, 4),
                            "status": "kept_separate_needs_review",
                        }
                    )
                    if len(uncertain_duplicates) >= 120:
                        break
            if len(uncertain_duplicates) >= 120:
                break

    # Build compact document + referenced structure nodes for the graph viewer
    referenced_node_ids: set[str] = set()
    for r in relations:
        referenced_node_ids.add(r["source_node_id"])
        if r["target_node_id"]:
            referenced_node_ids.add(r["target_node_id"])
    for e in entities:
        for m in e["mentions"]:
            referenced_node_ids.add(m["node_id"])
    for t in triples:
        referenced_node_ids.add(t["source_node_id"])

    viewer_docs: list[dict[str, Any]] = []
    for doc in docs:
        doc_nodes = [
            {
                "node_id": n["node_id"],
                "vbpl_id": n["vbpl_id"],
                "node_type": n["node_type"],
                "parent_node_id": n["parent_node_id"],
                "path": n["path"],
                "label": n["label"],
                "title": n["title"],
                "article_number": n["article_number"],
                "clause_number": n["clause_number"],
                "span_start_char": n["span_start_char"],
                "span_end_char": n["span_end_char"],
            }
            for n in doc["nodes"]
            if n["node_type"] in {"document", "article"} or n["node_id"] in referenced_node_ids
        ]
        viewer_docs.append(
            {
                "vbpl_id": doc["vbpl_id"],
                "version_id": doc["version_id"],
                "so_ky_hieu": doc["so_ky_hieu"],
                "title": doc["title"],
                "doc_type": doc["doc_type"],
                "issuing_agency": doc["issuing_agency"],
                "domain_label": doc["domain_label"],
                "source_url": doc["source_url"],
                "crawled_at": doc["crawled_at"],
                "normalized_sha256": doc["normalized_sha256"],
                "normalized_char_count": doc["normalized_char_count"],
                "normalized_text": doc["normalized_text"],
                "nodes": doc_nodes,
            }
        )

    rel_counts = dict(Counter(r["relation_type"] for r in relations))
    ent_counts = dict(Counter(e["entity_type"] for e in entities))
    triple_counts = dict(Counter(t["predicate"] for t in triples))

    return {
        "snapshot_at": snapshot_at,
        "domain_zones": DOMAIN_ZONES,
        "documents": viewer_docs,
        "relations": relations,
        "entities": entities,
        "triples": triples,
        "uncertain_duplicates": uncertain_duplicates,
        "pending_verification": pending_verification,
        "summary": {
            "total_docs": len(viewer_docs),
            "total_relations": len(relations),
            "relations_by_type": rel_counts,
            "total_entities": len(entities),
            "entities_by_type": ent_counts,
            "total_entity_mentions": sum(e["mention_count"] for e in entities),
            "merged_duplicate_mentions": merged_mentions_count,
            "total_triples": len(triples),
            "triples_by_predicate": triple_counts,
            "uncertain_duplicates_count": len(uncertain_duplicates),
            "pending_verification_count": len(pending_verification),
        },
    }


def verify_snapshot(
    snapshot: dict[str, Any],
    tree_data: dict[str, Any],
    backlog_ids: set[str],
) -> dict[str, Any]:
    doc_text_map = {d["vbpl_id"]: d["normalized_text"] for d in tree_data["documents"]}
    snapshot_doc_ids = {d["vbpl_id"] for d in snapshot["documents"]}
    overlap = sorted(snapshot_doc_ids & backlog_ids)

    # 1. Automated 100% verbatim evidence verification
    rel_checked = 0
    rel_matched = 0
    rel_mismatched = 0
    for r in snapshot["relations"]:
        rel_checked += 1
        nt = doc_text_map[r["vbpl_id"]]
        s, e = r["evidence_start"], r["evidence_end"]
        sliced = nt[s:e]
        if sliced == r["evidence_text"] and sha256_text(sliced) == r["evidence_sha256"]:
            rel_matched += 1
        else:
            rel_mismatched += 1

    ent_mentions_checked = 0
    ent_mentions_matched = 0
    ent_mentions_mismatched = 0
    for ent in snapshot["entities"]:
        for m in ent["mentions"]:
            ent_mentions_checked += 1
            nt = doc_text_map[m["vbpl_id"]]
            s, e = m["evidence_start"], m["evidence_end"]
            sliced = nt[s:e]
            if sliced == m["evidence_text"] and sha256_text(sliced) == m["evidence_sha256"]:
                ent_mentions_matched += 1
            else:
                ent_mentions_mismatched += 1

    triple_checked = 0
    triple_matched = 0
    triple_mismatched = 0
    for t in snapshot["triples"]:
        triple_checked += 1
        nt = doc_text_map[t["vbpl_id"]]
        s, e = t["evidence_start"], t["evidence_end"]
        sliced = nt[s:e]
        if sliced == t["evidence_text"] and sha256_text(sliced) == t["evidence_sha256"]:
            triple_matched += 1
        else:
            triple_mismatched += 1

    # 2. Duplicate ID check
    rel_ids = [r["relation_id"] for r in snapshot["relations"]]
    ent_ids = [e["entity_id"] for e in snapshot["entities"]]
    triple_ids = [t["triple_id"] for t in snapshot["triples"]]
    dup_rel_ids = len(rel_ids) - len(set(rel_ids))
    dup_ent_ids = len(ent_ids) - len(set(ent_ids))
    dup_triple_ids = len(triple_ids) - len(set(triple_ids))

    # 3. Stratified manual-review sample (15 relations across types + 15 entities across types)
    rel_by_type: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in snapshot["relations"]:
        rel_by_type[r["relation_type"]].append(r)

    rel_sample: list[dict[str, Any]] = []
    for rtype in RELATION_TYPES:
        pool = rel_by_type.get(rtype, [])
        for item in pool[:3]:
            if len(rel_sample) < 15:
                rel_sample.append(
                    {
                        "relation_id": item["relation_id"],
                        "relation_type": item["relation_type"],
                        "so_ky_hieu": item["so_ky_hieu"],
                        "source_node_path": item["source_node_path"],
                        "target_ref": item["target_ref"],
                        "evidence_start": item["evidence_start"],
                        "evidence_end": item["evidence_end"],
                        "evidence_text": item["evidence_text"],
                    }
                )
    if len(rel_sample) < 15:
        used = {x["relation_id"] for x in rel_sample}
        for r in snapshot["relations"]:
            if r["relation_id"] not in used:
                rel_sample.append(
                    {
                        "relation_id": r["relation_id"],
                        "relation_type": r["relation_type"],
                        "so_ky_hieu": r["so_ky_hieu"],
                        "source_node_path": r["source_node_path"],
                        "target_ref": r["target_ref"],
                        "evidence_start": r["evidence_start"],
                        "evidence_end": r["evidence_end"],
                        "evidence_text": r["evidence_text"],
                    }
                )
                used.add(r["relation_id"])
                if len(rel_sample) >= 15:
                    break

    ent_by_type: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for e in snapshot["entities"]:
        ent_by_type[e["entity_type"]].append(e)

    ent_sample: list[dict[str, Any]] = []
    for etype in ENTITY_TYPES:
        pool = sorted(ent_by_type.get(etype, []), key=lambda x: -x["mention_count"])
        for item in pool[:2]:
            if len(ent_sample) < 15:
                m0 = item["mentions"][0]
                ent_sample.append(
                    {
                        "entity_id": item["entity_id"],
                        "entity_type": item["entity_type"],
                        "canonical_name": item["canonical_name"],
                        "mention_count": item["mention_count"],
                        "sample_so_ky_hieu": m0["so_ky_hieu"],
                        "sample_evidence_start": m0["evidence_start"],
                        "sample_evidence_end": m0["evidence_end"],
                        "sample_evidence_text": m0["evidence_text"],
                    }
                )

    return {
        "verified_at": snapshot["snapshot_at"],
        "sample_doc_ids": [d["vbpl_id"] for d in snapshot["documents"]],
        "backlog_excluded_count": len(backlog_ids),
        "backlog_overlap_count": len(overlap),
        "backlog_overlap_ids": overlap,
        "summary": snapshot["summary"],
        "evidence_verification": {
            "relations_checked": rel_checked,
            "relations_exact_matched": rel_matched,
            "relations_mismatched": rel_mismatched,
            "entity_mentions_checked": ent_mentions_checked,
            "entity_mentions_exact_matched": ent_mentions_matched,
            "entity_mentions_mismatched": ent_mentions_mismatched,
            "triples_checked": triple_checked,
            "triples_exact_matched": triple_matched,
            "triples_mismatched": triple_mismatched,
            "ungrounded_in_graph": rel_mismatched + ent_mentions_mismatched + triple_mismatched,
        },
        "duplicate_id_check": {
            "duplicate_relation_ids": dup_rel_ids,
            "duplicate_entity_ids": dup_ent_ids,
            "duplicate_triple_ids": dup_triple_ids,
        },
        "manual_review_sample": {
            "sampling_method": (
                "Stratified deterministic sampling: up to 3 relations per relation_type "
                "(across 7 types, padded to 15) and up to 2 highest-mention entities per "
                "entity_type (across 9 types, capped at 15)."
            ),
            "relations_sample_count": len(rel_sample),
            "entities_sample_count": len(ent_sample),
            "relations_sample": rel_sample,
            "entities_sample": ent_sample,
        },
        "uncertain_duplicates_sample": snapshot["uncertain_duplicates"][:25],
        "pending_verification": snapshot["pending_verification"],
    }


def main() -> None:
    with TREE_SNAPSHOT_PATH.open("r", encoding="utf-8") as f:
        tree_data = json.load(f)

    backlog_ids = load_backlog_ids()
    snapshot_at = datetime.now(timezone.utc).isoformat()

    # Run 1 & Run 2 in-process to verify strict determinism & idempotency
    snap1 = extract_stage2(tree_data, snapshot_at)
    snap2 = extract_stage2(tree_data, snapshot_at)

    idempotent = (
        [r["relation_id"] for r in snap1["relations"]]
        == [r["relation_id"] for r in snap2["relations"]]
        and [e["entity_id"] for e in snap1["entities"]]
        == [e["entity_id"] for e in snap2["entities"]]
        and [t["triple_id"] for t in snap1["triples"]]
        == [t["triple_id"] for t in snap2["triples"]]
    )

    verification = verify_snapshot(snap1, tree_data, backlog_ids)
    verification["idempotency_check"] = {
        "passed": idempotent,
        "run1_relations": len(snap1["relations"]),
        "run2_relations": len(snap2["relations"]),
        "run1_entities": len(snap1["entities"]),
        "run2_entities": len(snap2["entities"]),
        "run1_triples": len(snap1["triples"]),
        "run2_triples": len(snap2["triples"]),
    }

    GRAPH_SNAPSHOT_OUT.parent.mkdir(parents=True, exist_ok=True)
    with GRAPH_SNAPSHOT_OUT.open("w", encoding="utf-8") as f:
        json.dump(snap1, f, ensure_ascii=False, indent=2)

    with VERIFICATION_OUT.open("w", encoding="utf-8") as f:
        json.dump(verification, f, ensure_ascii=False, indent=2)

    print("Stage 2 Graph Extraction Complete:")
    print(json.dumps(verification["summary"], ensure_ascii=False, indent=2))
    print("Evidence verification:", verification["evidence_verification"])
    print("Idempotency:", verification["idempotency_check"])
    print("Backlog overlap:", verification["backlog_overlap_count"])


if __name__ == "__main__":
    main()

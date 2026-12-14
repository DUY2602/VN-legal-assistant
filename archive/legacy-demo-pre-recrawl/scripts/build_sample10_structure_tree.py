#!/usr/bin/env python3
"""Deterministic structure tree builder for the 10-document VBPL sample (GraphRAG Stage 1).

Builds hierarchical legal document trees:
    document -> chapter -> section -> article -> clause -> point
plus `appendix_form` (for Phụ lục / Mẫu số) and `non_article_section` (for non-Article
documents and preamble sections).

Attaches all 1,257 chunks from `data/chunk_samples/sample10_vbpl_chunks.jsonl`, computes
verbatim `(evidence_start, evidence_end)` spans in each document's latest `normalized.txt`,
verifies SHA-256 against `manifest.json`, checks idempotency across two runs, and exports:
  - `reports/sample10_viewer/tree_snapshot.json`
  - `reports/sample10_tree_verification.json`

Never uses an LLM, never modifies `normalized.txt`, never accesses live Supabase, and
never includes any of the 24 backlog documents.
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

SAMPLE10_IDS = [
    "16748",
    "95942",
    "123514",
    "14957",
    "179572",
    "a1949f80-688f-11f1-86d3-03b574f4bb73",
    "30948",
    "170641",
    "15694",
    "6260",
]

CHUNKS_PATH = REPO_ROOT / "data" / "chunk_samples" / "sample10_vbpl_chunks.jsonl"
MANIFESTS_DIR = REPO_ROOT / "data" / "crawl_manifests"
MASTER_CSV_PATH = REPO_ROOT / "data" / "metadata" / "vbpl_master.csv"
STAGING_DOCS_PATH = REPO_ROOT / "data" / "warehouse_staging" / "vbpl_documents.jsonl"
STAGING_VERSIONS_PATH = REPO_ROOT / "data" / "warehouse_staging" / "vbpl_document_versions.jsonl"

SNAPSHOT_OUT_PATH = REPO_ROOT / "reports" / "sample10_viewer" / "tree_snapshot.json"
VERIFICATION_OUT_PATH = REPO_ROOT / "reports" / "sample10_tree_verification.json"

NAMESPACE_VBPL = uuid.UUID("7f3c9b20-1d4e-4a8b-9c12-000000000001")

# Deterministic regexes for Vietnamese legal document structure
RE_APPENDIX = re.compile(
    r"^(PHỤ\s+LỤC(?:\s+\S+)?|Phụ\s+lục(?:\s+\S+)?|MẪU\s+SỐ(?:\s+\S+)?|Mẫu\s+số(?:\s+\S+)?)(?:\b|$)"
)
RE_PHAN = re.compile(r"^(PHẦN\s+THỨ\s+[A-ZĐÂÊÔƠƯ\d]+|Phần\s+thứ\s+[A-Za-zĐđÂâÊêÔôƠơƯư\d]+)\b(.*)$")
RE_CHUONG = re.compile(r"^(Chương\s+(?:[IVXLCDM]+|\d+))\b\.?\s*(.*)$", re.IGNORECASE)
RE_MUC = re.compile(r"^(Mục\s+(?:\d+|[IVXLCDM]+))\b\.?\s*(.*)$", re.IGNORECASE)
RE_DIEU = re.compile(r"^Điều\s+(\d+[a-zA-ZđĐ]?)\.\s*(.*)$")
RE_ROMAN_SEC = re.compile(r"^([IVXLCDM]+)\.\s+(.+)$")
RE_CLAUSE = re.compile(r"^(\d+(?:\.\d+)?)\.\s+(.+)$")
RE_POINT = re.compile(r"^([a-zđ])\)\s+(.+)$")


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def det_uuid(vbpl_id: str, normalized_sha256: str, node_key: str) -> str:
    return str(uuid.uuid5(NAMESPACE_VBPL, f"{vbpl_id}:{normalized_sha256}:{node_key}"))


def load_backlog_ids() -> set[str]:
    """Load the 24 backlog doc IDs (ocr_unverified, empty_source, source_mismatch/quarantined)."""
    backlog: set[str] = set()
    with MASTER_CSV_PATH.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            vid = (row.get("ID") or row.get("vbpl_id") or "").strip()
            crawl_status = (row.get("crawl_status") or "").strip()
            review_status = (row.get("review_status") or "").strip()
            if review_status in {"ocr_unverified", "quarantined"} or crawl_status == "empty_source":
                backlog.add(vid)
    return backlog


def load_staging_metadata() -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    docs: dict[str, dict[str, Any]] = {}
    if STAGING_DOCS_PATH.exists():
        with STAGING_DOCS_PATH.open("r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    rec = json.loads(line)
                    if rec.get("vbpl_id") in SAMPLE10_IDS:
                        docs[rec["vbpl_id"]] = rec
    versions: dict[str, dict[str, Any]] = {}
    if STAGING_VERSIONS_PATH.exists():
        with STAGING_VERSIONS_PATH.open("r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    rec = json.loads(line)
                    if rec.get("vbpl_id") in SAMPLE10_IDS:
                        versions[rec["vbpl_id"]] = rec
    return docs, versions


def find_latest_manifest_dir(vbpl_id: str) -> Path:
    doc_dir = MANIFESTS_DIR / vbpl_id
    if not doc_dir.exists():
        raise FileNotFoundError(f"Missing manifest directory for {vbpl_id}: {doc_dir}")
    subdirs = sorted([p for p in doc_dir.iterdir() if p.is_dir()])
    if not subdirs:
        raise FileNotFoundError(f"No timestamped manifest directory for {vbpl_id}")
    return subdirs[-1]


def iter_lines_with_offsets(text: str) -> list[tuple[int, int, str]]:
    """Return [(start_char, end_char, line_without_newline)] covering text exactly."""
    lines: list[tuple[int, int, str]] = []
    pos = 0
    for raw_line in text.splitlines(keepends=True):
        start = pos
        end = pos + len(raw_line)
        lines.append((start, end, raw_line.rstrip("\r\n")))
        pos = end
    return lines


def has_article_structure(lines: list[tuple[int, int, str]]) -> bool:
    """Determine if document uses formal Điều structure (rejecting single prose citation like Điều 66 in 6260)."""
    dieu_nums: list[str] = []
    for _, _, line in lines:
        s = line.strip()
        m = RE_DIEU.match(s)
        if m:
            dieu_nums.append(m.group(1))
    if not dieu_nums:
        return False
    return "1" in dieu_nums or len(dieu_nums) >= 2


def parse_document_tree(
    vbpl_id: str,
    version_id: str,
    normalized_sha256: str,
    norm_text: str,
    doc_meta: dict[str, Any],
) -> list[dict[str, Any]]:
    """Deterministically parse `normalized.txt` into structure tree nodes."""
    lines = iter_lines_with_offsets(norm_text)
    is_article_doc = has_article_structure(lines)

    nodes: list[dict[str, Any]] = []
    used_keys: set[str] = set()

    def make_key(base: str) -> str:
        key = base
        idx = 2
        while key in used_keys:
            key = f"{base}#{idx}"
            idx += 1
        used_keys.add(key)
        return key

    def add_node(
        *,
        node_type: str,
        node_key: str,
        parent: dict[str, Any] | None,
        label: str | None,
        title: str | None,
        start_char: int,
        article_number: str | None = None,
        clause_number: str | None = None,
        point_number: str | None = None,
        is_appendix_or_form: bool = False,
        is_non_article: bool = False,
    ) -> dict[str, Any]:
        depth = 0 if parent is None else parent["depth"] + 1
        path = "doc" if parent is None else f"{parent['path']}/{node_key}"
        node = {
            "node_id": det_uuid(vbpl_id, normalized_sha256, node_key),
            "vbpl_id": vbpl_id,
            "version_id": version_id,
            "normalized_sha256": normalized_sha256,
            "node_key": node_key,
            "node_type": node_type,
            "parent_node_id": parent["node_id"] if parent else None,
            "path": path,
            "depth": depth,
            "order_index": len(nodes),
            "label": label,
            "title": title,
            "article_number": article_number,
            "clause_number": clause_number,
            "point_number": point_number,
            "is_appendix_or_form": is_appendix_or_form,
            "is_non_article": is_non_article,
            "span_start_char": start_char,
            "span_end_char": len(norm_text),
        }
        nodes.append(node)
        return node

    doc_node = add_node(
        node_type="document",
        node_key="doc",
        parent=None,
        label=doc_meta.get("so_ky_hieu") or vbpl_id,
        title=doc_meta.get("title") or doc_meta.get("ten_van_ban"),
        start_char=0,
    )

    # Active stack pointers
    cur_part: dict[str, Any] | None = None
    cur_chapter: dict[str, Any] | None = None
    cur_section: dict[str, Any] | None = None
    cur_article: dict[str, Any] | None = None
    cur_non_art: dict[str, Any] | None = None
    cur_appendix: dict[str, Any] | None = None
    cur_clause: dict[str, Any] | None = None
    cur_point: dict[str, Any] | None = None

    def close_node(node: dict[str, Any] | None, end_char: int) -> None:
        if node is not None and end_char > node["span_start_char"]:
            node["span_end_char"] = end_char

    def close_from_point(end_char: int) -> None:
        nonlocal cur_point
        close_node(cur_point, end_char)
        cur_point = None

    def close_from_clause(end_char: int) -> None:
        nonlocal cur_clause
        close_from_point(end_char)
        close_node(cur_clause, end_char)
        cur_clause = None

    def close_from_article(end_char: int) -> None:
        nonlocal cur_article, cur_non_art
        close_from_clause(end_char)
        close_node(cur_article, end_char)
        close_node(cur_non_art, end_char)
        cur_article = None
        cur_non_art = None

    def close_from_section(end_char: int) -> None:
        nonlocal cur_section
        close_from_article(end_char)
        close_node(cur_section, end_char)
        cur_section = None

    def close_from_chapter(end_char: int) -> None:
        nonlocal cur_chapter
        close_from_section(end_char)
        close_node(cur_chapter, end_char)
        cur_chapter = None

    def close_from_part(end_char: int) -> None:
        nonlocal cur_part
        close_from_chapter(end_char)
        close_node(cur_part, end_char)
        cur_part = None

    def close_appendix(end_char: int) -> None:
        nonlocal cur_appendix
        close_from_clause(end_char)
        close_node(cur_appendix, end_char)
        cur_appendix = None

    i = 0
    while i < len(lines):
        start_char, _, raw_line = lines[i]
        s = raw_line.strip()
        if not s:
            i += 1
            continue

        # 1. Appendix / Form
        m_app = RE_APPENDIX.match(s)
        if m_app:
            close_from_part(start_char)
            close_appendix(start_char)
            app_label = m_app.group(1).strip()
            app_title = None
            if i + 1 < len(lines):
                nxt = lines[i + 1][2].strip()
                if nxt and not RE_CLAUSE.match(nxt) and not RE_APPENDIX.match(nxt):
                    app_title = nxt
            cur_appendix = add_node(
                node_type="appendix_form",
                node_key=make_key(f"appendix:{app_label}"),
                parent=doc_node,
                label=app_label,
                title=app_title,
                start_char=start_char,
                is_appendix_or_form=True,
            )
            i += 1
            continue

        if cur_appendix is not None:
            # Inside an appendix: optionally detect numbered clauses
            m_cl = RE_CLAUSE.match(s)
            if m_cl and len(m_cl.group(1)) <= 6:
                close_from_clause(start_char)
                cl_num = m_cl.group(1)
                cur_clause = add_node(
                    node_type="clause",
                    node_key=make_key(f"clause:{cur_appendix['node_key']}:{cl_num}"),
                    parent=cur_appendix,
                    label=f"Khoản {cl_num}",
                    title=m_cl.group(2).strip()[:120],
                    start_char=start_char,
                    clause_number=cl_num,
                    is_appendix_or_form=True,
                )
            i += 1
            continue

        # 2. Part (PHẦN THỨ ...)
        m_phan = RE_PHAN.match(s)
        if m_phan and len(s) <= 80:
            close_from_part(start_char)
            phan_label = m_phan.group(1).strip()
            phan_title = m_phan.group(2).strip() or None
            if not phan_title and i + 1 < len(lines):
                nxt = lines[i + 1][2].strip()
                if nxt and not RE_CHUONG.match(nxt) and not RE_DIEU.match(nxt):
                    phan_title = nxt
            cur_part = add_node(
                node_type="section",
                node_key=make_key(f"part:{phan_label}"),
                parent=doc_node,
                label=phan_label,
                title=phan_title,
                start_char=start_char,
            )
            i += 1
            continue

        # 3. Chapter (Chương ...)
        m_ch = RE_CHUONG.match(s)
        if m_ch and len(s) <= 120:
            close_from_chapter(start_char)
            ch_label = m_ch.group(1).strip()
            ch_title = m_ch.group(2).strip() or None
            if not ch_title and i + 1 < len(lines):
                nxt = lines[i + 1][2].strip()
                if nxt and not RE_MUC.match(nxt) and not RE_DIEU.match(nxt):
                    ch_title = nxt
            parent = cur_part or doc_node
            cur_chapter = add_node(
                node_type="chapter",
                node_key=make_key(f"chapter:{ch_label}"),
                parent=parent,
                label=ch_label,
                title=ch_title,
                start_char=start_char,
            )
            i += 1
            continue

        # 4. Section (Mục ...)
        m_muc = RE_MUC.match(s)
        if m_muc and len(s) <= 120:
            close_from_section(start_char)
            muc_label = m_muc.group(1).strip()
            muc_title = m_muc.group(2).strip() or None
            if not muc_title and i + 1 < len(lines):
                nxt = lines[i + 1][2].strip()
                if nxt and not RE_DIEU.match(nxt) and not RE_CHUONG.match(nxt):
                    muc_title = nxt
            parent = cur_chapter or cur_part or doc_node
            cur_section = add_node(
                node_type="section",
                node_key=make_key(f"section:{muc_label}"),
                parent=parent,
                label=muc_label,
                title=muc_title,
                start_char=start_char,
            )
            i += 1
            continue

        # 5. Article (Điều ...) - only if document has real Article structure
        if is_article_doc:
            m_dieu = RE_DIEU.match(s)
            if m_dieu:
                close_from_article(start_char)
                dieu_num = m_dieu.group(1).strip()
                dieu_title = s
                parent = cur_section or cur_chapter or cur_part or doc_node
                cur_article = add_node(
                    node_type="article",
                    node_key=make_key(f"article:{dieu_num}"),
                    parent=parent,
                    label=f"Điều {dieu_num}",
                    title=dieu_title,
                    start_char=start_char,
                    article_number=dieu_num,
                )
                i += 1
                continue
        else:
            # Non-article document: detect Roman numeral sections (I., II., ...)
            m_rom = RE_ROMAN_SEC.match(s)
            if m_rom and len(s) <= 160:
                close_from_article(start_char)
                rom_num = m_rom.group(1).strip()
                cur_non_art = add_node(
                    node_type="non_article_section",
                    node_key=make_key(f"non_article:{rom_num}"),
                    parent=doc_node,
                    label=f"Mục {rom_num}",
                    title=s,
                    start_char=start_char,
                    is_non_article=True,
                )
                i += 1
                continue

        # 6. Clause (1., 2., 1.1., ...) inside active article or non_article_section
        active_container = cur_article or cur_non_art
        if active_container is not None:
            m_cl = RE_CLAUSE.match(s)
            if m_cl and len(m_cl.group(1)) <= 6:
                close_from_clause(start_char)
                cl_num = m_cl.group(1)
                cur_clause = add_node(
                    node_type="clause",
                    node_key=make_key(f"clause:{active_container['node_key']}:{cl_num}"),
                    parent=active_container,
                    label=f"Khoản {cl_num}",
                    title=m_cl.group(2).strip()[:120],
                    start_char=start_char,
                    article_number=cur_article["article_number"] if cur_article else None,
                    clause_number=cl_num,
                    is_non_article=active_container["is_non_article"],
                )
                i += 1
                continue

            if cur_clause is not None:
                m_pt = RE_POINT.match(s)
                if m_pt:
                    close_from_point(start_char)
                    pt_num = m_pt.group(1)
                    cur_point = add_node(
                        node_type="point",
                        node_key=make_key(f"point:{cur_clause['node_key']}:{pt_num}"),
                        parent=cur_clause,
                        label=f"Điểm {pt_num}",
                        title=m_pt.group(2).strip()[:120],
                        start_char=start_char,
                        article_number=cur_clause["article_number"],
                        clause_number=cur_clause["clause_number"],
                        point_number=pt_num,
                        is_non_article=cur_clause["is_non_article"],
                    )
                    i += 1
                    continue

        i += 1

    # Ensure non-article docs without Roman headings (e.g. 15694) or with preamble text have a non_article_section
    return nodes


def ensure_preamble_and_attach_chunks(
    vbpl_id: str,
    version_id: str,
    normalized_sha256: str,
    norm_text: str,
    nodes: list[dict[str, Any]],
    doc_chunks: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Attach all chunks to their exact tree node and compute verbatim evidence spans."""
    doc_node = nodes[0]
    used_keys = {n["node_key"] for n in nodes}

    def add_non_article_node(label: str, start_c: int, end_c: int) -> dict[str, Any]:
        base = f"non_article:{label}"
        key = base
        idx = 2
        while key in used_keys:
            key = f"{base}#{idx}"
            idx += 1
        used_keys.add(key)
        node = {
            "node_id": det_uuid(vbpl_id, normalized_sha256, key),
            "vbpl_id": vbpl_id,
            "version_id": version_id,
            "normalized_sha256": normalized_sha256,
            "node_key": key,
            "node_type": "non_article_section",
            "parent_node_id": doc_node["node_id"],
            "path": f"{doc_node['path']}/{key}",
            "depth": 1,
            "order_index": len(nodes),
            "label": label,
            "title": label,
            "article_number": None,
            "clause_number": None,
            "point_number": None,
            "is_appendix_or_form": False,
            "is_non_article": True,
            "span_start_char": start_c,
            "span_end_char": end_c,
        }
        nodes.append(node)
        return node

    attached: list[dict[str, Any]] = []
    exceptions: list[dict[str, Any]] = []

    nodes_by_type_and_label: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for n in nodes:
        if n["label"]:
            nodes_by_type_and_label[(n["node_type"], n["label"].lower())].append(n)

    def pick_target_node(chunk: dict[str, Any], ev_start: int, ev_end: int) -> dict[str, Any]:
        # 1. Appendix / Form chunk
        if chunk.get("phu_luc"):
            pl_label = chunk["phu_luc"].strip().lower()
            candidates = [
                n for n in nodes
                if n["node_type"] == "appendix_form"
                and n["span_start_char"] <= ev_end - 1 < n["span_end_char"]
            ]
            if not candidates:
                candidates = nodes_by_type_and_label.get(("appendix_form", pl_label), [])
            if candidates:
                app_node = candidates[0]
                # Check if chunk maps to a single clause inside the appendix
                khoan = chunk.get("khoan")
                if khoan and "–" not in khoan and "-" not in khoan and "," not in khoan:
                    cl_cands = [
                        n for n in nodes
                        if n["parent_node_id"] == app_node["node_id"]
                        and n["node_type"] == "clause"
                        and n["clause_number"] == khoan
                        and n["span_start_char"] <= ev_end - 1 < n["span_end_char"]
                    ]
                    if cl_cands:
                        return cl_cands[0]
                return app_node

        # 2. Article chunk (only if an actual article node overlaps this span)
        dieu = chunk.get("dieu")
        if dieu:
            art_cands = [
                n for n in nodes
                if n["node_type"] == "article"
                and n["article_number"] == str(dieu)
                and n["span_start_char"] < ev_end
                and n["span_end_char"] > ev_start
            ]
            if art_cands:
                art_node = art_cands[0]
                khoan = chunk.get("khoan")
                if khoan and "–" not in khoan and "-" not in khoan and "," not in khoan:
                    cl_cands = [
                        n for n in nodes
                        if n["parent_node_id"] == art_node["node_id"]
                        and n["node_type"] == "clause"
                        and n["clause_number"] == str(khoan)
                    ]
                    if cl_cands:
                        cl_node = cl_cands[0]
                        diem = chunk.get("diem")
                        if diem and "–" not in diem and "-" not in diem and "," not in diem:
                            pt_cands = [
                                n for n in nodes
                                if n["parent_node_id"] == cl_node["node_id"]
                                and n["node_type"] == "point"
                                and n["point_number"] == str(diem)
                            ]
                            if pt_cands:
                                return pt_cands[0]
                        return cl_node
                return art_node

        # 3. Non-article section / clause / point containment by span
        anchor = max(ev_start, ev_end - 1)
        deep_cands = [
            n for n in nodes
            if n["node_type"] in {"point", "clause", "non_article_section"}
            and n["span_start_char"] <= anchor < n["span_end_char"]
        ]
        if deep_cands:
            deep_cands.sort(key=lambda x: (x["depth"], x["span_start_char"]), reverse=True)
            return deep_cands[0]

        # 4. Create a deterministic non_article_section for preamble/body without Roman headings
        existing_na = [
            n for n in nodes
            if n["node_type"] == "non_article_section"
            and n["span_start_char"] <= ev_start
            and n["span_end_char"] >= ev_end
        ]
        if existing_na:
            return existing_na[0]

        first_struct = min(
            (n["span_start_char"] for n in nodes if n["node_type"] != "document"),
            default=len(norm_text),
        )
        sec_start = 0 if ev_start < first_struct else ev_start
        sec_end = first_struct if ev_end <= first_struct else len(norm_text)
        label = "Phần mở đầu" if first_struct < len(norm_text) else "Nội dung chính"
        return add_non_article_node(label, sec_start, max(sec_end, ev_end))

    for chunk in sorted(doc_chunks, key=lambda c: c["chunk_index"]):
        content = chunk["content"]
        s_char = chunk.get("source_start_char")
        e_char = chunk.get("source_end_char")

        match_status = "unmatched"
        ev_start: int | None = None
        ev_end: int | None = None
        ev_sha: str | None = None
        match_notes: str | None = None

        if (
            isinstance(s_char, int)
            and isinstance(e_char, int)
            and 0 <= s_char < e_char <= len(norm_text)
            and norm_text[s_char:e_char] == content
        ):
            match_status = "exact"
            ev_start, ev_end = s_char, e_char
            ev_sha = sha256_text(norm_text[ev_start:ev_end])
        else:
            # Try header-stripped verbatim search without modifying normalized.txt
            lines_c = content.splitlines(keepends=True)
            stripped = "".join(lines_c[1:]) if len(lines_c) > 1 else content
            pos = norm_text.find(stripped)
            if pos != -1:
                match_status = "header_stripped_exact"
                ev_start = pos
                ev_end = pos + len(stripped)
                ev_sha = sha256_text(norm_text[ev_start:ev_end])
                match_notes = "First line header stripped to match verbatim normalized.txt"
            else:
                match_status = "mismatch"
                match_notes = "Chunk content did not match normalized.txt at source_start_char:source_end_char or after header strip"
                exceptions.append(
                    {
                        "vbpl_id": vbpl_id,
                        "chunk_index": chunk["chunk_index"],
                        "reason": match_notes,
                        "proposed_fix": "Re-verify chunk offsets against normalized.txt without modifying original text",
                    }
                )

        target_node = pick_target_node(
            chunk,
            ev_start if ev_start is not None else 0,
            ev_end if ev_end is not None else len(norm_text),
        )

        # Build ancestor trace back to document
        node_map = {n["node_id"]: n for n in nodes}
        trace_nodes: list[str] = []
        cur: dict[str, Any] | None = target_node
        while cur is not None:
            trace_nodes.append(cur["node_id"])
            pid = cur["parent_node_id"]
            cur = node_map.get(pid) if pid else None
        trace_nodes.reverse()

        attached.append(
            {
                "chunk_id": det_uuid(vbpl_id, normalized_sha256, f"chunk:{chunk['chunk_index']}"),
                "vbpl_id": vbpl_id,
                "version_id": version_id,
                "normalized_sha256": normalized_sha256,
                "chunk_index": chunk["chunk_index"],
                "node_id": target_node["node_id"],
                "node_type": target_node["node_type"],
                "node_path": target_node["path"],
                "ancestor_node_ids": trace_nodes,
                "heading_context": chunk.get("heading_context"),
                "chuong": chunk.get("chuong"),
                "muc": chunk.get("muc"),
                "dieu": chunk.get("dieu"),
                "tieu_de_dieu": chunk.get("tieu_de_dieu"),
                "khoan": chunk.get("khoan"),
                "diem": chunk.get("diem"),
                "phu_luc": chunk.get("phu_luc"),
                "content": content,
                "evidence_start": ev_start,
                "evidence_end": ev_end,
                "evidence_sha256": ev_sha,
                "match_status": match_status,
                "match_notes": match_notes,
            }
        )

    return nodes, attached, exceptions


def build_all() -> tuple[dict[str, Any], dict[str, Any]]:
    backlog_ids = load_backlog_ids()
    overlap = set(SAMPLE10_IDS) & backlog_ids
    if overlap:
        raise RuntimeError(f"Backlog doc overlap detected: {sorted(overlap)}")

    staging_docs, staging_versions = load_staging_metadata()

    chunks_by_doc: dict[str, list[dict[str, Any]]] = defaultdict(list)
    with CHUNKS_PATH.open("r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            rec = json.loads(line)
            vid = rec["vbpl_id"]
            if vid not in SAMPLE10_IDS:
                raise RuntimeError(f"Unexpected vbpl_id in sample10 JSONL: {vid}")
            chunks_by_doc[vid].append(rec)

    documents_out: list[dict[str, Any]] = []
    all_exceptions: list[dict[str, Any]] = []
    per_doc_verification: list[dict[str, Any]] = []
    node_type_totals: Counter[str] = Counter()
    match_status_totals: Counter[str] = Counter()
    total_orphans = 0
    total_chunks = 0
    total_hash_matches = 0

    for vid in SAMPLE10_IDS:
        latest_dir = find_latest_manifest_dir(vid)
        manifest = json.loads((latest_dir / "manifest.json").read_text(encoding="utf-8"))
        norm_text = (latest_dir / "normalized.txt").read_text(encoding="utf-8")
        actual_sha = sha256_text(norm_text)
        manifest_sha = manifest.get("normalized_sha256")
        sha_matches = actual_sha == manifest_sha
        if sha_matches:
            total_hash_matches += 1

        doc_meta = staging_docs.get(vid, {})
        ver_meta = staging_versions.get(vid, {})
        version_id = ver_meta.get("version_id") or det_uuid(vid, actual_sha, "version")

        raw_nodes = parse_document_tree(
            vbpl_id=vid,
            version_id=version_id,
            normalized_sha256=actual_sha,
            norm_text=norm_text,
            doc_meta=doc_meta,
        )
        nodes, attached_chunks, doc_exceptions = ensure_preamble_and_attach_chunks(
            vbpl_id=vid,
            version_id=version_id,
            normalized_sha256=actual_sha,
            norm_text=norm_text,
            nodes=raw_nodes,
            doc_chunks=chunks_by_doc[vid],
        )

        # Verify trace & spans for this doc
        node_ids = {n["node_id"] for n in nodes}
        orphans = [
            c for c in attached_chunks
            if c["node_id"] not in node_ids
            or not c["ancestor_node_ids"]
            or c["ancestor_node_ids"][0] != nodes[0]["node_id"]
        ]
        total_orphans += len(orphans)
        total_chunks += len(attached_chunks)
        all_exceptions.extend(doc_exceptions)

        doc_node_counts = Counter(n["node_type"] for n in nodes)
        node_type_totals.update(doc_node_counts)
        doc_match_counts = Counter(c["match_status"] for c in attached_chunks)
        match_status_totals.update(doc_match_counts)

        per_doc_verification.append(
            {
                "vbpl_id": vid,
                "so_ky_hieu": doc_meta.get("so_ky_hieu") or manifest.get("so_ky_hieu"),
                "version_id": version_id,
                "manifest_timestamp": latest_dir.name,
                "normalized_sha256": actual_sha,
                "manifest_sha256_match": sha_matches,
                "node_count": len(nodes),
                "node_counts_by_type": dict(doc_node_counts),
                "chunk_count": len(attached_chunks),
                "orphan_count": len(orphans),
                "match_counts": dict(doc_match_counts),
            }
        )

        documents_out.append(
            {
                "vbpl_id": vid,
                "version_id": version_id,
                "so_ky_hieu": doc_meta.get("so_ky_hieu") or manifest.get("so_ky_hieu"),
                "title": doc_meta.get("title") or manifest.get("ten_van_ban"),
                "doc_type": doc_meta.get("doc_type") or manifest.get("loai_van_ban"),
                "issuing_agency": doc_meta.get("issuing_agency") or manifest.get("co_quan_ban_hanh"),
                "domain_label": doc_meta.get("domain_label") or chunks_by_doc[vid][0].get("nhan_mang"),
                "source_url": doc_meta.get("source_url") or chunks_by_doc[vid][0].get("source_document_url"),
                "crawled_at": ver_meta.get("crawled_at") or manifest.get("crawled_at"),
                "normalized_sha256": actual_sha,
                "normalized_char_count": len(norm_text),
                "normalized_text": norm_text,
                "nodes": nodes,
                "chunks": attached_chunks,
            }
        )

    snapshot_at = datetime.now(timezone.utc).isoformat()
    snapshot = {
        "snapshot_at": snapshot_at,
        "sample_size": len(documents_out),
        "total_nodes": sum(node_type_totals.values()),
        "total_chunks": total_chunks,
        "node_counts_by_type": dict(node_type_totals),
        "verification_summary": {
            "orphan_chunks": total_orphans,
            "evidence_matched_exact": match_status_totals.get("exact", 0),
            "evidence_matched_header_stripped": match_status_totals.get("header_stripped_exact", 0),
            "evidence_mismatched": match_status_totals.get("mismatch", 0) + match_status_totals.get("unmatched", 0),
            "manifest_sha256_matched_docs": total_hash_matches,
            "backlog_docs_included": 0,
        },
        "documents": documents_out,
    }

    verification = {
        "verified_at": snapshot_at,
        "sample_doc_ids": SAMPLE10_IDS,
        "backlog_excluded_count": len(backlog_ids),
        "backlog_overlap_count": len(overlap),
        "total_docs": len(documents_out),
        "manifest_sha256_matched_docs": total_hash_matches,
        "total_nodes": sum(node_type_totals.values()),
        "node_counts_by_type": dict(node_type_totals),
        "total_chunks": total_chunks,
        "orphan_chunks": total_orphans,
        "match_status_counts": dict(match_status_totals),
        "exceptions": all_exceptions,
        "per_document": per_doc_verification,
    }
    return snapshot, verification


def check_idempotency() -> dict[str, Any]:
    """Run build_all() twice in-process and verify 0 duplicate nodes/chunks and identical output."""
    snap1, ver1 = build_all()
    snap2, ver2 = build_all()

    node_ids_1 = [n["node_id"] for d in snap1["documents"] for n in d["nodes"]]
    node_ids_2 = [n["node_id"] for d in snap2["documents"] for n in d["nodes"]]
    chunk_ids_1 = [c["chunk_id"] for d in snap1["documents"] for c in d["chunks"]]
    chunk_ids_2 = [c["chunk_id"] for d in snap2["documents"] for c in d["chunks"]]

    dup_nodes = len(node_ids_1) - len(set(node_ids_1))
    dup_chunks = len(chunk_ids_1) - len(set(chunk_ids_1))
    identical_nodes = node_ids_1 == node_ids_2
    identical_chunks = chunk_ids_1 == chunk_ids_2

    return {
        "duplicate_node_ids_run1": dup_nodes,
        "duplicate_chunk_ids_run1": dup_chunks,
        "identical_node_ids_across_runs": identical_nodes,
        "identical_chunk_ids_across_runs": identical_chunks,
        "passed": (dup_nodes == 0 and dup_chunks == 0 and identical_nodes and identical_chunks),
    }


def main() -> None:
    snapshot, verification = build_all()
    idem = check_idempotency()
    verification["idempotency"] = idem

    SNAPSHOT_OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    SNAPSHOT_OUT_PATH.write_text(
        json.dumps(snapshot, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    VERIFICATION_OUT_PATH.write_text(
        json.dumps(verification, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(
        json.dumps(
            {
                "total_docs": verification["total_docs"],
                "total_nodes": verification["total_nodes"],
                "node_counts_by_type": verification["node_counts_by_type"],
                "total_chunks": verification["total_chunks"],
                "orphan_chunks": verification["orphan_chunks"],
                "match_status_counts": verification["match_status_counts"],
                "manifest_sha256_matched_docs": verification["manifest_sha256_matched_docs"],
                "backlog_overlap_count": verification["backlog_overlap_count"],
                "idempotency_passed": idem["passed"],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()

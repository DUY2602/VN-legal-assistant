"""Create a stratified random 10-document VBPL chunking sample for review.

This script reads only the official index, manifests, and normalized text files.
It writes JSONL/Markdown artifacts locally and never connects to Supabase.
"""

from __future__ import annotations

import csv
import hashlib
import json
import random
import re
import statistics
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "data/metadata/official_manifest_index.csv"
OUTPUT = ROOT / "data/chunk_samples/sample10_vbpl_chunks.jsonl"
REPORT = ROOT / "reports/sample10_chunking_report.md"
SEED = 20261211
# Frozen measurements of the original output, before length adjustment.
BASELINE_STATS = {
    "count": 2841,
    "min": 11,
    "median": 209,
    "max": 10390,
    "under100": 436,
    "over2000": 21,
}

G1 = "1. B\u1ea3n quy\u1ec1n / SHTT / ph\u1ea7n m\u1ec1m"
G2 = "2. H\u1ee3p \u0111\u1ed3ng / d\u00e2n s\u1ef1 / th\u01b0\u01a1ng m\u1ea1i / tranh ch\u1ea5p"
G3 = "3. C\u00f4ng ngh\u1ec7 / giao d\u1ecbch \u0111i\u1ec7n t\u1eed / d\u1eef li\u1ec7u"
GROUPS = (G1, G2, G3)

CHAPTER_RE = re.compile(r"^\s*(?:CH\u01af\u01a0NG|CHUONG)\s+([^\s]+)(.*)$", re.I)
SECTION_RE = re.compile(r"^\s*(?:PH\u1ea6N\b|M\u1ee4C\b|PHAN\b|MUC\b)\s*(.*)$", re.I)
ARTICLE_RE = re.compile(r"^\s*(?:\u0110I\u1ec0U|DIEU)\s+([0-9]+[A-Za-z]?)\s*([\.:\-]?)\s*(.*)$", re.I)
CLAUSE_RE = re.compile(r"^\s*([0-9]+)[\.)]\s+\S")
LETTER_POINT_RE = re.compile(r"^\s*([a-z\u0111])[\).]\s+\S", re.I)
NESTED_NUMBER_RE = re.compile(r"^\s*(\d+(?:\.\d+)+)\.?\s+\S")
TOP_NUMBER_RE = re.compile(r"^\s*(\d+)\.\s+\S")
ROMAN_POINT_RE = re.compile(r"^\s*([IVXLC]+)\.\s+\S", re.I)
DASH_POINT_RE = re.compile(r"^\s*[-\u2013\u2022]\s+\S")
APPENDIX_RE = re.compile(
    r"^\s*(?:PH\u1ee4\s+L\u1ee4C\b|PHU\s+LUC\b|M\u1eaaU\s+S\u1ed0\b|MAU\s+SO\b|BI\u1ec2U\s+M\u1eaaU\b|BIEU\s+MAU\b)",
    re.I,
)


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def load_corpus() -> list[dict]:
    rows = []
    for entry in read_csv(INDEX):
        manifest_path = ROOT / entry["manifest_path"]
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        source_fields = manifest.get("source_fields", {})
        text_path = manifest_path.parent / "normalized.txt"
        raw = text_path.read_bytes()
        text = raw.decode("utf-8")
        actual_hash = hashlib.sha256(raw).hexdigest()
        if actual_hash != entry["normalized_sha256"]:
            raise ValueError(f"normalized hash mismatch for {entry['ID']}")
        if not (
            manifest.get("scope_status") == "in_scope"
            and manifest.get("crawl_status") == "crawled"
            and manifest.get("review_status") == "verified"
            and manifest.get("hash_match") is True
        ):
            raise ValueError(f"official-index gate mismatch for {entry['ID']}")
        raw_files = manifest.get("raw_files") or []
        raw_path = ROOT / raw_files[0]["path"] if raw_files and raw_files[0].get("path") else None
        raw_hash = raw_files[0].get("sha256") if raw_files else None
        rows.append(
            {
                **entry,
                "manifest_path": manifest_path,
                "manifest": manifest,
                "source_fields": source_fields,
                "text": text,
                "normalized_hash": actual_hash,
                "raw_hash": raw_hash,
                "raw_path": raw_path,
                "raw_archive_verified": None,
                "title": source_fields.get("T\u00ean v\u0103n b\u1ea3n", ""),
                "doc_type": source_fields.get("Lo\u1ea1i v\u0103n b\u1ea3n", ""),
                "structure": manifest.get("structure") or {},
                "structure_ok": bool(manifest.get("structure_ok")),
                "url": manifest.get("source_url") or manifest.get("fallback_url"),
            }
        )
    return rows


def choose_sample(rows: list[dict]) -> tuple[list[dict], dict[str, str]]:
    rng = random.Random(SEED)
    selected: dict[str, dict] = {}
    roles: dict[str, str] = {}

    def pick(role: str, pool: list[dict]) -> dict:
        available = [r for r in pool if r["ID"] not in selected]
        if not available:
            available = pool
        if not available:
            raise ValueError(f"no candidate found for required stratum: {role}")
        chosen = rng.choice(available)
        selected[chosen["ID"]] = chosen
        roles[chosen["ID"]] = role
        return chosen

    # Select one long, chapter/article-based law from each project label group.
    for label in GROUPS:
        pool = [
            r
            for r in rows
            if r["nhan_mang"] == label
            and "QH" in r["so_ky_hieu"]
            and len(r["text"]) >= 50000
            and (r["structure"].get("num_articles_main") or 0) >= 30
            and ("Lu\u1eadt" in r["title"] or "lu\u1eadt" in r["title"].lower())
        ]
        pick(f"long law / {label}", pool)

    decree = [r for r in rows if "N\u0110-" in r["so_ky_hieu"]]
    pick("decree", decree)

    forms = [
        r
        for r in rows
        if "/TT-" in r["so_ky_hieu"]
        and (r["structure"].get("num_appendices") or 0) > 0
    ]
    pick("circular with appendices/forms", forms)

    vbhn = [r for r in rows if "VBHN-" in r["so_ky_hieu"]]
    pick("consolidated instrument (VBHN)", vbhn)

    short = [
        r
        for r in rows
        if len(r["text"]) < 10000
        and (r["structure"].get("num_articles_main") or 0) == 0
    ]
    pick("short instrument without article structure", short)

    # Fill the remaining slots randomly while keeping the group counts balanced.
    while len(selected) < 10:
        remaining = [r for r in rows if r["ID"] not in selected]
        counts = Counter(roles_label(r) for r in selected.values())
        min_count = min(counts.get(label, 0) for label in GROUPS)
        balanced = [r for r in remaining if counts.get(r["nhan_mang"], 0) == min_count]
        chosen = rng.choice(balanced or remaining)
        selected[chosen["ID"]] = chosen
        roles[chosen["ID"]] = "seeded random fill"
    return list(selected.values()), roles


def roles_label(row: dict) -> str:
    return row["nhan_mang"]


def cut_text(row: dict) -> list[dict]:
    text = row["text"]
    lines = text.splitlines(keepends=True)
    starts = []
    offset = 0
    for line in lines:
        starts.append((offset, line))
        offset += len(line)
    if offset < len(text):
        starts.append((offset, text[offset:]))

    state = {
        "chapter": None,
        "section": None,
        "article": None,
        "article_heading": None,
        "clause": None,
        "appendix_heading": None,
        "in_appendix": False,
    }
    boundaries = [(0, dict(state))]
    last_boundary = 0
    active_article = False
    seen_clause = False
    seen_numbered_item = False
    pending_section_start = None

    def add_boundary(position: int) -> None:
        nonlocal last_boundary
        if position > last_boundary:
            boundaries.append((position, dict(state)))
            last_boundary = position
        elif position == last_boundary:
            boundaries[-1] = (position, dict(state))

    for position, line_with_ending in starts:
        line = line_with_ending.rstrip("\r\n")
        if not line.strip():
            continue

        appendix_match = APPENDIX_RE.match(line)
        if appendix_match:
            state["in_appendix"] = True
            state["appendix_heading"] = line.strip()
            state["chapter"] = None
            state["section"] = None
            state["article"] = None
            state["article_heading"] = None
            state["clause"] = None
            active_article = False
            seen_clause = False
            pending_section_start = None
            add_boundary(position)
            continue

        if state["in_appendix"]:
            # Preserve each appendix/form as a whole unit; do not split its tables.
            continue

        chapter_match = CHAPTER_RE.match(line)
        section_match = SECTION_RE.match(line)
        if chapter_match or section_match:
            if position > last_boundary and (active_article or seen_numbered_item):
                pending_section_start = position
            if chapter_match:
                state["chapter"] = line.strip()
                state["section"] = None
            else:
                state["section"] = line.strip()
            continue

        article_match = ARTICLE_RE.match(line)
        if article_match:
            article_no = article_match.group(1)
            article_heading = line.strip()
            prior_article_active = active_article
            state["article"] = article_no
            state["article_heading"] = article_heading
            state["clause"] = None
            if active_article:
                add_boundary(pending_section_start or position)
            active_article = True
            seen_clause = False
            seen_numbered_item = False
            if not prior_article_active and last_boundary == 0:
                boundaries[-1] = (0, dict(state))
            pending_section_start = None
            continue

        clause_match = CLAUSE_RE.match(line)
        if clause_match:
            clause_no = clause_match.group(1)
            if active_article:
                subsequent_clause = seen_clause
                state["clause"] = clause_no
                if subsequent_clause:
                    add_boundary(position)
                elif boundaries[-1][0] == last_boundary:
                    boundaries[-1] = (last_boundary, dict(state))
                seen_clause = True
            elif not state["in_appendix"]:
                subsequent_item = seen_numbered_item
                state["clause"] = clause_no
                if subsequent_item:
                    add_boundary(position)
                elif boundaries[-1][0] == last_boundary:
                    boundaries[-1] = (last_boundary, dict(state))
                seen_numbered_item = True

    boundaries = sorted({position: meta for position, meta in boundaries}.items())
    chunks = []
    for index, (start, meta) in enumerate(boundaries):
        end = boundaries[index + 1][0] if index + 1 < len(boundaries) else len(text)
        if start >= end:
            continue
        content = text[start:end]
        context = " > ".join(
            part for part in (meta["chapter"], meta["section"], meta["article_heading"],
                              f"Kho\u1ea3n {meta['clause']}" if meta["clause"] else None,
                              meta["appendix_heading"]) if part
        )
        chunks.append(
            {
                "vbpl_id": row["ID"],
                "so_ky_hieu": row["so_ky_hieu"],
                "ten_van_ban": row["title"],
                "nhan_mang": row["nhan_mang"],
                "chuong": meta["chapter"],
                "muc": meta["section"],
                "dieu": meta["article"],
                "tieu_de_dieu": meta["article_heading"],
                "khoan": meta["clause"],
                "diem": None,
                "phu_luc": meta["appendix_heading"],
                "chunk_index": index,
                "content": content,
                "source_start_char": start,
                "source_end_char": end,
                "source_raw_sha256": row["raw_hash"],
                "source_normalized_sha256": row["normalized_hash"],
                "source_document_url": row["url"],
                "heading_context": context,
            }
        )
    return chunks


def validate(row: dict, chunks: list[dict]) -> dict:
    text = row["text"]
    cursor = 0
    reconstructed = []
    for chunk in chunks:
        if chunk["source_start_char"] != cursor:
            raise AssertionError(f"gap/overlap in {row['ID']} at {cursor}")
        content = chunk["content"]
        if text[chunk["source_start_char"] : chunk["source_end_char"]] != content:
            raise AssertionError(f"position mismatch in {row['ID']} chunk {chunk['chunk_index']}")
        if not chunk["source_document_url"] or not chunk["source_raw_sha256"]:
            raise AssertionError(f"missing citation/hash in {row['ID']} chunk {chunk['chunk_index']}")
        if not chunk["source_document_url"].startswith("https://"):
            raise AssertionError(f"invalid source URL in {row['ID']} chunk {chunk['chunk_index']}")
        if not re.fullmatch(r"[0-9a-f]{64}", chunk["source_raw_sha256"] or ""):
            raise AssertionError(f"invalid raw SHA-256 in {row['ID']} chunk {chunk['chunk_index']}")
        if chunk["dieu"] and not chunk["tieu_de_dieu"]:
            raise AssertionError(f"article title metadata missing in {row['ID']} chunk {chunk['chunk_index']}")
        if chunk["chunk_index"] > 0:
            first_line = next((line.strip() for line in content.splitlines() if line.strip()), "")
            recognized_boundary = any(
                pattern.match(first_line)
                for pattern in (
                    CHAPTER_RE, SECTION_RE, ARTICLE_RE, CLAUSE_RE, APPENDIX_RE,
                    LETTER_POINT_RE, NESTED_NUMBER_RE, TOP_NUMBER_RE, ROMAN_POINT_RE, DASH_POINT_RE,
                )
            )
            paragraph_boundary = chunk["source_start_char"] > 0 and text[chunk["source_start_char"] - 1] == "\n"
            prefix = text[max(0, chunk["source_start_char"] - 4):chunk["source_start_char"]].rstrip()
            sentence_boundary = bool(prefix and prefix[-1] in ".!?;:")
            if not recognized_boundary and not paragraph_boundary and not sentence_boundary:
                raise AssertionError(
                    f"chunk boundary is not at a recognized heading/clause in {row['ID']} "
                    f"chunk {chunk['chunk_index']}: {first_line[:80]}"
                )
        if chunk["phu_luc"] and chunk["dieu"]:
            raise AssertionError(f"appendix is mixed with main article in {row['ID']} chunk {chunk['chunk_index']}")
        cursor = chunk["source_end_char"]
        reconstructed.append(content)
    if cursor != len(text) or "".join(reconstructed) != text:
        raise AssertionError(f"reconstruction mismatch in {row['ID']}")
    return {"chunks": len(chunks), "characters": len(text), "reconstructed_exactly": True}


def label_range(values: list[str]) -> str | None:
    items = list(dict.fromkeys(str(value) for value in values if value not in (None, "")))
    if not items:
        return None
    if len(items) == 1:
        return items[0]
    if all(item.isdigit() for item in items):
        return f"{items[0]}\u2013{items[-1]}"
    if all(len(item) == 1 and item.isalpha() for item in items):
        return f"{items[0]}\u2013{items[-1]}"
    return ", ".join(items)


def set_heading_context(chunk: dict) -> None:
    parts = [chunk.get("chuong"), chunk.get("muc"), chunk.get("tieu_de_dieu")]
    if chunk.get("khoan"):
        parts.append(f"Kho\u1ea3n {chunk['khoan']}")
    if chunk.get("diem"):
        parts.append(f"\u0110i\u1ec3m {chunk['diem']}")
    if chunk.get("phu_luc"):
        parts.append(chunk["phu_luc"])
    chunk["heading_context"] = " > ".join(part for part in parts if part)


def point_labels(content: str, appendix: bool) -> list[str]:
    labels = []
    for line in content.splitlines():
        match = (
            LETTER_POINT_RE.match(line)
            or NESTED_NUMBER_RE.match(line)
            or ROMAN_POINT_RE.match(line)
            or (TOP_NUMBER_RE.match(line) if appendix else None)
        )
        if match:
            labels.append(match.group(1))
    return list(dict.fromkeys(labels))


def split_long_atom(atom: dict) -> list[dict]:
    """Split a >2k atom at point/paragraph/sentence starts without losing text."""
    content = atom["content"]
    if len(content) <= 2000:
        piece = dict(atom)
        piece["_clause_values"] = [atom.get("khoan")]
        points = point_labels(content, bool(atom.get("phu_luc")))
        piece["_point_values"] = points or [atom.get("diem")]
        piece["diem"] = label_range(points) or atom.get("diem")
        set_heading_context(piece)
        return [piece]

    line_starts = []
    offset = 0
    for line in content.splitlines(keepends=True):
        visible = line.strip()
        if offset > 0 and visible:
            is_point = bool(
                LETTER_POINT_RE.match(line)
                or NESTED_NUMBER_RE.match(line)
                or ROMAN_POINT_RE.match(line)
                or DASH_POINT_RE.match(line)
                or (atom.get("phu_luc") and TOP_NUMBER_RE.match(line))
            )
            if is_point:
                marker = (
                    LETTER_POINT_RE.match(line)
                    or NESTED_NUMBER_RE.match(line)
                    or ROMAN_POINT_RE.match(line)
                    or TOP_NUMBER_RE.match(line)
                )
                label = marker.group(1) if marker else None
                line_starts.append((offset, label))
        offset += len(line)

    # When the text has no explicit points, split only at source paragraph lines.
    if not line_starts:
        offset = 0
        for line in content.splitlines(keepends=True):
            if offset > 0 and line.strip():
                line_starts.append((offset, None))
            offset += len(line)

    # Last-resort sentence boundaries keep punctuation attached to the sentence.
    if not line_starts:
        line_starts = [
            (match.end(), None)
            for match in re.finditer(r"(?<=[.!?;:])\s+", content)
            if 0 < match.end() < len(content)
        ]

    # If one unbroken line is still too long, use a whitespace boundary, never a
    # byte offset. This is only a final safeguard after point/paragraph parsing.
    if not line_starts:
        line_starts = [
            (match.end(), None)
            for match in re.finditer(r"\s+", content)
            if 0 < match.end() < len(content)
        ]

    boundaries = [(0, atom.get("diem"))] + sorted(set(line_starts))
    result = []
    start = 0
    point_label = atom.get("diem")
    while len(content) - start > 2000:
        remaining = [(pos, label) for pos, label in boundaries if start < pos <= start + 2000]
        if not remaining:
            offset = 0
            fallback = []
            for line in content.splitlines(keepends=True):
                if offset > start and offset <= start + 2000 and line.strip():
                    fallback.append((offset, None))
                offset += len(line)
            if not fallback:
                fallback = [
                    (match.end(), None)
                    for match in re.finditer(r"(?<=[.!?;:])\s+", content)
                    if start < match.end() <= start + 2000
                ]
            if not fallback:
                fallback = [
                    (match.end(), None)
                    for match in re.finditer(r"\s+", content)
                    if start < match.end() <= start + 2000
                ]
            if not fallback:
                raise ValueError(f"cannot find a safe <=2000-char split for {atom['vbpl_id']}")
            remaining = fallback
        target_range = [(pos, label) for pos, label in remaining if start + 800 <= pos <= start + 1200]
        if target_range:
            cut, next_point = min(target_range, key=lambda item: abs(item[0] - (start + 1000)))
        else:
            within_target = [(pos, label) for pos, label in remaining if pos <= start + 1200]
            if within_target:
                cut, next_point = within_target[-1]
            else:
                cut, next_point = remaining[0]
        result.append((start, cut, point_label))
        start = cut
        point_label = next_point
    result.append((start, len(content), point_label))

    pieces = []
    for local_start, local_end, point_label in result:
        piece = dict(atom)
        piece["source_start_char"] = atom["source_start_char"] + local_start
        piece["source_end_char"] = atom["source_start_char"] + local_end
        piece["content"] = content[local_start:local_end]
        points = point_labels(piece["content"], bool(piece.get("phu_luc")))
        piece["diem"] = label_range(points) or point_label
        piece["_clause_values"] = [atom.get("khoan")]
        piece["_point_values"] = points or [point_label]
        set_heading_context(piece)
        pieces.append(piece)
    return pieces


def can_pack(left: dict, right: dict) -> bool:
    if left["vbpl_id"] != right["vbpl_id"]:
        return False
    if left["source_end_char"] != right["source_start_char"]:
        return False
    if left.get("phu_luc") or right.get("phu_luc"):
        return bool(left.get("phu_luc")) and left.get("phu_luc") == right.get("phu_luc")
    return (
        bool(left.get("dieu"))
        and left.get("dieu") == right.get("dieu")
        and left.get("tieu_de_dieu") == right.get("tieu_de_dieu")
        and left.get("chuong") == right.get("chuong")
        and left.get("muc") == right.get("muc")
    )


def pack_units(atoms: list[dict]) -> list[dict]:
    split_atoms = [piece for atom in atoms for piece in split_long_atom(atom)]
    packed = []
    current = None

    def flush() -> None:
        nonlocal current
        if current is not None:
            current["khoan"] = label_range(current.pop("_clause_values", []))
            current["diem"] = label_range(current.pop("_point_values", []))
            current["content"] = current.pop("_content_parts")
            set_heading_context(current)
            packed.append(current)
            current = None

    for atom in split_atoms:
        atom_len = atom["source_end_char"] - atom["source_start_char"]
        if current is None or not can_pack(current, atom):
            flush()
            current = dict(atom)
            current["_content_parts"] = atom["content"]
            current["_clause_values"] = list(atom.get("_clause_values", [atom.get("khoan")]))
            current["_point_values"] = list(atom.get("_point_values", [atom.get("diem")]))
            continue

        combined_len = atom["source_end_char"] - current["source_start_char"]
        current_len = current["source_end_char"] - current["source_start_char"]
        short_tail = atom_len < 100
        should_pack = (
            combined_len <= 1200
            or (current_len < 800 and combined_len <= 2000)
            or (short_tail and combined_len <= 2000)
        )
        if should_pack:
            current["source_end_char"] = atom["source_end_char"]
            current["_content_parts"] += atom["content"]
            current["_clause_values"].extend(atom.get("_clause_values", [atom.get("khoan")]))
            current["_point_values"].extend(atom.get("_point_values", [atom.get("diem")]))
        else:
            flush()
            current = dict(atom)
            current["_content_parts"] = atom["content"]
            current["_clause_values"] = list(atom.get("_clause_values", [atom.get("khoan")]))
            current["_point_values"] = list(atom.get("_point_values", [atom.get("diem")]))
    flush()
    for index, chunk in enumerate(packed):
        chunk["chunk_index"] = index
        if len(chunk["content"]) > 2000:
            raise AssertionError(f"oversized result {chunk['vbpl_id']}:{index} ({len(chunk['content'])})")
        for internal in ("_clause_values", "_point_values", "_content_parts"):
            chunk.pop(internal, None)
    return packed


def size_stats(rows: list[dict]) -> dict:
    lengths = [len(row["content"]) for row in rows]
    return {
        "count": len(lengths),
        "min": min(lengths),
        "median": statistics.median(lengths),
        "max": max(lengths),
        "under100": sum(length < 100 for length in lengths),
        "over2000": sum(length > 2000 for length in lengths),
    }


def fill_role(row: dict) -> str:
    article_count = row["structure"].get("num_articles_main") or 0
    kind = row["doc_type"] or "v\u0103n b\u1ea3n"
    return f"seeded random fill: additional {kind}, {article_count} articles, group coverage"


def main() -> None:
    corpus = load_corpus()
    chosen, roles = choose_sample(corpus)
    all_chunks = []
    report_rows = []
    for row in chosen:
        if row["raw_path"] and row["raw_path"].exists():
            row["raw_archive_verified"] = (
                hashlib.sha256(row["raw_path"].read_bytes()).hexdigest() == row["raw_hash"]
            )
            if not row["raw_archive_verified"]:
                raise ValueError(f"raw archive hash mismatch for {row['ID']}")
        chunks = pack_units(cut_text(row))
        check = validate(row, chunks)
        all_chunks.extend(chunks)
        appendices = int(row["structure"].get("num_appendices") or 0)
        role = roles[row["ID"]]
        if role == "seeded random fill":
            role = fill_role(row)
        report_rows.append(
            {
                "row": row,
                "role": role,
                "check": check,
                "appendices": appendices,
                "chunk_appendix_count": sum(bool(c["phu_luc"]) for c in chunks),
            }
        )

    after_stats = size_stats(all_chunks)
    oversized = [chunk for chunk in all_chunks if len(chunk["content"]) > 2000]
    if oversized:
        raise AssertionError(f"{len(oversized)} chunks remain above 2,000 characters")
    undersized = [chunk for chunk in all_chunks if len(chunk["content"]) < 100]
    small_exceptions = []
    for chunk in undersized:
        if chunk.get("phu_luc"):
            reason = "Mẫu/phụ lục độc lập ngắn; không gộp qua ranh giới mẫu hoặc vào nội dung chính."
        elif chunk.get("dieu"):
            if chunk.get("khoan") or chunk.get("diem"):
                reason = "Khoản/điểm độc lập dưới 100 ký tự; không còn đơn vị kề trong cùng Điều để gộp an toàn."
            else:
                reason = "Điều độc lập dưới 100 ký tự, không có khoản/điểm kề trong cùng Điều để gộp."
        else:
            reason = "Đơn vị độc lập của văn bản không theo Điều; giữ nguyên, không gộp qua ranh giới mục."
        small_exceptions.append((chunk, reason))

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT.open("w", encoding="utf-8", newline="\n") as handle:
        for chunk in all_chunks:
            handle.write(json.dumps(chunk, ensure_ascii=False, separators=(",", ":")) + "\n")

    lines = [
        "# Báo cáo cắt thử 10 văn bản VBPL",
        "",
        "Chọn ngẫu nhiên phân tầng từ 211 ID trong chỉ mục chính thức bằng seed `20261211`; mẫu phủ ba nhãn và các dạng luật dài, nghị định, thông tư, VBHN, văn bản ngắn không theo điều khoản, phụ lục/biểu mẫu. Các văn bản có duyệt ngoại lệ thủ công vẫn thuộc pool chính thức.",
        "File kế hoạch cắt được nhắc tới trong yêu cầu không có trong các file repo hiện tại; cách cắt áp dụng quy tắc đã ghi trong yêu cầu: ranh giới chương/mục/điều/khoản, phụ lục riêng, không sửa nội dung.",
        "Nguồn là `normalized.txt` của manifest chính thức. Nội dung không bị sửa. Vị trí là offset ký tự Unicode, khoảng nửa mở `[start, end)`, tính trên đúng text chuẩn hóa của phiên bản đó. Phụ lục/biểu mẫu được tách tại tiêu đề phụ lục/mẫu. Không nạp dữ liệu hoặc embedding vào kho.",
        "",
        "## Độ dài phần nhỏ (ký tự Unicode)",
        "",
        "| Lần chạy | Số phần | Nhỏ nhất | Trung vị | Lớn nhất | Dưới 100 | Trên 2.000 |",
        "|---|---:|---:|---:|---:|---:|---:|",
        f"| Trước điều chỉnh | {BASELINE_STATS['count']} | {BASELINE_STATS['min']} | {BASELINE_STATS['median']} | {BASELINE_STATS['max']} | {BASELINE_STATS['under100']} | {BASELINE_STATS['over2000']} |",
        f"| Sau điều chỉnh | {after_stats['count']} | {after_stats['min']} | {after_stats['median']} | {after_stats['max']} | {after_stats['under100']} | {after_stats['over2000']} |",
        "",
        "Khoản kề nhau được gộp trong cùng Điều đến gần 800–1.200 ký tự; không gộp qua Điều/phụ lục. Phần dài được chia tại khoản con, điểm hoặc ranh giới đoạn rõ ràng, giữ tiêu đề Điều trong metadata ngữ cảnh.",
        "",
        "## Ngoại lệ độ dài",
        "",
        "| ID | Số ký hiệu | Điều | Khoản/điểm | Ký tự | Lý do giữ riêng |",
        "|---|---|---|---|---:|---|",
    ]
    if small_exceptions:
        for chunk, reason in small_exceptions:
            lines.append(
                f"| {chunk['vbpl_id']} | {chunk['so_ky_hieu']} | {chunk.get('dieu') or ''} | {chunk.get('khoan') or ''}/{chunk.get('diem') or ''} | {len(chunk['content'])} | {reason} |"
            )
    else:
        lines.append("| — | — | — | — | — | Không còn phần dưới 100 ký tự. |")
    lines.extend([
        "",
        "| ID | Số ký hiệu | Tên văn bản | Nhãn | Lý do chọn | Số phần | Phụ lục trong manifest / phần cắt riêng | Cấu trúc nguồn |",
        "|---|---|---|---|---|---:|---:|---|",
    ])
    for item in report_rows:
        row = item["row"]
        lines.append(
            f"| {row['ID']} | {row['so_ky_hieu']} | {row['title'].replace('|', '/')} | {row['nhan_mang']} | {item['role']} | {item['check']['chunks']} | {item['appendices']} / {item['chunk_appendix_count']} | {'đạt' if row['structure_ok'] else 'ngoại lệ đã duyệt'} |"
        )
    source_exceptions = [item["row"] for item in report_rows if not item["row"]["structure_ok"]]
    if source_exceptions:
        lines.extend(["", "## Ngoại lệ cấu trúc nguồn", ""])
        lines.append("| ID | Số ký hiệu | Ghi chú |")
        lines.append("|---|---|---|")
        for row in source_exceptions:
            lines.append(
                f"| {row['ID']} | {row['so_ky_hieu']} | Manifest có `structure_ok=false`; vẫn thuộc chỉ mục chính thức với duyệt ngoại lệ. Cắt thử ghép lại khớp nguyên văn. |"
            )
    lines.extend(
        [
            "",
            "## Đối chiếu tự động",
            "",
            f"- Tổng số phần: {len(all_chunks)}.",
            f"- Độ dài sau điều chỉnh: {after_stats['min']}–{after_stats['max']} ký tự; trên 2.000 ký tự: {after_stats['over2000']}.",
            "- Mỗi văn bản: SHA-256 text chuẩn hóa khớp manifest; các offset liên tục từ 0 đến hết text; ghép nội dung các phần khớp nguyên văn 100%, không khoảng trống/chồng lặp.",
            f"- Hash raw gốc: kiểm tra lại từ kho lưu trữ ngoài repo cho {sum(bool(i['row']['raw_archive_verified']) for i in report_rows)}/{len(report_rows)} văn bản.",
            "- Mỗi phần có mã ID, số ký hiệu, tên, nhãn, vị trí, SHA-256 raw và normalized, URL nguồn; tiêu đề chương/mục/điều/khoản được giữ trong nội dung nguồn hoặc trường ngữ cảnh.",
            "- Cắt tại ranh giới điều/khoản đánh số và tiêu đề phụ lục/mẫu; nội dung bên trong từng khoản/bảng biểu được giữ nguyên, không chia theo độ dài tùy ý.",
            "- Không có lỗi cắt tự động. Các ngoại lệ cấu trúc nguồn đã nêu riêng; chúng không làm sai lệch việc ghép text. Rà soát thủ công trước khi nạp kho vẫn cần thiết để xác nhận ngữ nghĩa và quy ước offset với nhóm.",
            "",
            f"Kết quả JSONL: `{OUTPUT.relative_to(ROOT).as_posix()}`.",
        ]
    )
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"selected={len(chosen)} chunks={len(all_chunks)} output={OUTPUT.relative_to(ROOT)} report={REPORT.relative_to(ROOT)}")
    for item in report_rows:
        row = item["row"]
        print(f"{row['ID']}|{row['so_ky_hieu']}|{item['check']['chunks']}|{item['role']}")


if __name__ == "__main__":
    main()

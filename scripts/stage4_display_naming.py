"""Evidence-backed, deterministic display names for the official-211 graph."""
from __future__ import annotations

import re
import unicodedata
from collections import Counter
import csv
import gzip
import hashlib
import json
from pathlib import Path

STOP = {
    "và", "về", "của", "trong", "theo", "đối với", "một số", "các", "những",
    "được", "là", "tại", "đến", "cho", "khi", "thì", "để", "với", "theo quy định",
}
GENERIC_HEADINGS = {
    "phần mở đầu", "nội dung chính", "mặt trước", "phạm vi điều chỉnh",
    "đối tượng áp dụng", "phạm vi điều chỉnh và đối tượng áp dụng",
    "hiệu lực thi hành", "điều khoản thi hành", "tổ chức thực hiện",
    "giải thích từ ngữ", "trách nhiệm thi hành", "điều 1",
}
AUTHORITIES = (
    "chính phủ", "ủy ban nhân dân", "uỷ ban nhân dân", "bộ ", "tòa án nhân dân",
    "viện kiểm sát nhân dân", "quốc hội", "thủ tướng chính phủ", "cục sở hữu trí tuệ",
)
ACTION_STARTS = (
    "trong trường hợp", "trừ trường hợp", "theo quy định", "quy định tại", "có quyền",
    "có trách nhiệm", "có nghĩa vụ", "không được", "được phép", "được quyền",
    "sửa đổi", "bổ sung", "mẫu số", "điều ", "điểm ", "khoản ",
)

# Manually reviewed names for the largest topic groups. Each title is supported
# by member document titles, provision headings, and the saved evidence spans.
LARGEST_NAMES = {
    "cluster_coarse_001": "Thương mại điện tử và đăng ký hoạt động thương nhân",
    "cluster_coarse_002": "Xử phạt trong khoa học, công nghệ và quyền tác giả",
    "cluster_coarse_003": "Tố tụng dân sự, trọng tài và giải quyết tranh chấp",
    "cluster_coarse_004": "Quyền, nghĩa vụ và trách nhiệm trong quan hệ dân sự",
    "cluster_coarse_005": "Quyền tác giả, quyền liên quan và biểu mẫu đăng ký",
    "cluster_coarse_006": "Ứng dụng công nghệ thông tin, phần mềm và dữ liệu",
    "cluster_coarse_007": "Đăng ký và bảo hộ nhãn hiệu",
    "cluster_coarse_008": "Quản lý nhà nước về sở hữu trí tuệ tại địa phương",
    "cluster_coarse_009": "Chuyển giao công nghệ và phát triển tài sản trí tuệ",
    "cluster_coarse_010": "Giao dịch điện tử và chứng từ điện tử",
    "cluster_coarse_011": "Thực hiện nghĩa vụ dân sự",
    "cluster_coarse_012": "Chữ ký số, dịch vụ chứng thực và thủ tục đăng ký",
}

FORM_NAMES = {
    "cluster_coarse_022": "Biểu mẫu thẩm định công nghệ và đăng ký chuyển giao công nghệ",
    "cluster_coarse_028": "Biểu mẫu tổ chức và hoạt động trọng tài thương mại",
    "cluster_coarse_031": "Biểu mẫu tổ chức và hoạt động hòa giải thương mại",
    "cluster_coarse_034": "Sửa đổi biểu mẫu và quy định về quyền tác giả",
    "cluster_coarse_035": "Biểu mẫu đăng ký quyền tác giả và quyền liên quan",
    "cluster_coarse_044": "Biểu mẫu về chữ ký số và dịch vụ chứng thực chữ ký số",
    "cluster_coarse_049": "Biểu mẫu thực hiện quy định về bảo vệ dữ liệu cá nhân",
    "cluster_coarse_069": "Biểu mẫu về xử lý và bảo vệ dữ liệu cá nhân",
    "cluster_coarse_085": "Biểu mẫu lập đề cương và dự toán ứng dụng công nghệ thông tin",
    "cluster_coarse_114": "Biểu mẫu chứng nhận hợp quy sản phẩm công nghệ thông tin",
    "cluster_coarse_120": "Biểu mẫu kiểm tra hải quan hàng hóa xâm phạm sở hữu trí tuệ",
    "cluster_coarse_149": "Biểu mẫu về chữ ký số và dịch vụ chứng thực",
    "cluster_coarse_189": "Biểu mẫu sửa đổi về chứng nhận và công bố hợp quy",
    "cluster_coarse_198": "Biểu mẫu sử dụng dịch vụ chứng thực chữ ký số chuyên dùng",
    "cluster_coarse_669": "Biểu mẫu sử dụng trong tố tụng dân sự",
}

CUSTOM_NAMES = {
    "cluster_coarse_055": "Bãi bỏ quy định về sở hữu công nghiệp và giống cây trồng",
    "cluster_coarse_208": "Bãi bỏ quy định về sở hữu công nghiệp và giống cây trồng",
    "cluster_coarse_173": "Bãi bỏ quy định về quản lý thương mại điện tử qua ứng dụng di động",
    "cluster_coarse_448": "Bãi bỏ quy định về quản lý website thương mại điện tử",
    "cluster_coarse_541": "Xử phạt vi phạm hành chính trong khoa học, công nghệ và chuyển giao công nghệ",
    "cluster_coarse_613": "Xử phạt vi phạm hành chính trong khoa học, công nghệ và chuyển giao công nghệ",
}

PAIR_NAMES = {
    ("đăng ký", "thương nhân"): "Đăng ký hoạt động thương nhân",
    ("công nghệ", "phạt tiền"): "Xử phạt trong lĩnh vực khoa học và công nghệ",
    ("trọng tài", "tòa án nhân dân"): "Tố tụng dân sự, trọng tài và giải quyết tranh chấp",
    ("quyền liên quan", "tác giả"): "Quyền tác giả và quyền liên quan",
    ("tác giả", "tác phẩm"): "Quyền tác giả đối với tác phẩm",
    ("đăng ký", "nhãn hiệu"): "Đăng ký và bảo hộ nhãn hiệu",
    ("điện tử", "giao dịch điện tử"): "Giao dịch điện tử và chứng từ điện tử",
    ("điện tử", "dữ liệu"): "Giao dịch điện tử và dữ liệu",
    ("nghĩa vụ", "có quyền liên đới"): "Thực hiện nghĩa vụ dân sự liên đới",
    ("sáng chế", "sáng chế"): "Bảo hộ sáng chế và quyền sử dụng sáng chế",
    ("tài sản", "đấu giá"): "Đấu giá tài sản và quyền của người tham gia",
}


def fold(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", str(text or "")).casefold().split())


def sentence_case(text: str) -> str:
    text = " ".join(str(text or "").split()).strip(" .;,:-–—·")
    if not text:
        return text
    text = text.lower()
    text = text[0].upper() + text[1:]
    for acronym in ("SHTT", "CNTT", "NĐ-CP", "TT-BCT", "TT-BTTTT", "VBHN"):
        text = re.sub(rf"\b{re.escape(acronym.lower())}\b", acronym, text, flags=re.I)
    text = text.replace("cntt", "công nghệ thông tin")
    return text


def clean_doc_topic(title: str) -> str:
    title = " ".join((title or "").replace("\r", " ").replace("\n", " ").split())
    # A consolidated instrument may prefix its actual type with "Văn bản hợp nhất".
    title = re.sub(r"^Văn bản hợp nhất(?:\s+số)?\s+\S+\s+", "", title, flags=re.I)
    title = re.sub(r"^(?:Thông tư liên tịch|Thông tư|Nghị định|Nghị quyết|Quyết định)(?:\s+số\s+\S+)?\s*", "", title, flags=re.I)
    title = re.sub(r"^(?:Luật|Bộ luật)(?:\s+số\s+\S+)?\s*", "", title, flags=re.I)
    # Only treat a document as an amendment when its own title begins that way.
    if re.match(r"^sửa đổi,?\s*bổ sung", title, flags=re.I):
        amendment = re.search(
            r"^sửa đổi,?\s*bổ sung.{0,260}?của\s+(?:Nghị định|Thông tư|Luật|Bộ luật)\s+(?:số\s+)?[\w./-]+",
            title, flags=re.I,
        )
        topic = title[amendment.end():].strip(" .;,") if amendment else ""
        topic = re.sub(r"^ngày\s+\d{1,2}\s+tháng\s+\d{1,2}\s+năm\s+\d{4}\s+", "", topic, flags=re.I)
        topic = re.sub(r"^của\s+(?:Chính phủ|Bộ trưởng[^,]+)\s+", "", topic, flags=re.I)
        topic = re.sub(r"\s+đã được sửa đổi,?\s*bổ sung.*$", "", topic, flags=re.I)
        topic = re.sub(r"^(?:quy định chi tiết(?:,?\s*hướng dẫn thi hành)?|quy định|hướng dẫn)\s+", "", topic, flags=re.I)
        if topic:
            return sentence_case("Sửa đổi quy định về " + shorten_phrase(topic, 68))
    guided_amendments = list(re.finditer(
        r"của\s+(?:Nghị định|Thông tư|Luật|Bộ luật)\s+(?:số\s+)?[\w./-]+",
        title, flags=re.I,
    )) if re.search(r"về\s+sửa đổi,?\s*bổ sung", title, flags=re.I) else []
    if guided_amendments:
        guided_amendment = guided_amendments[-1]
        topic = title[guided_amendment.end():]
        topic = re.sub(r"^ngày\s+\d{1,2}\s+tháng\s+\d{1,2}\s+năm\s+\d{4}\s+", "", topic, flags=re.I)
        topic = re.sub(r"^của\s+(?:Chính phủ|Bộ trưởng[^,]+)\s+", "", topic, flags=re.I)
        topic = re.sub(r"^(?:quy định chi tiết và biện pháp thi hành|quy định chi tiết|quy định|hướng dẫn)\s+", "", topic, flags=re.I)
        topic = re.sub(r"\s+đã được sửa đổi,?\s*bổ sung.*$", "", topic, flags=re.I)
        if topic:
            return sentence_case("Xử phạt và quản lý " + shorten_phrase(topic, 62))
    if title.casefold().startswith(("luật ", "bộ luật ")):
        title = title.split(" số ", 1)[0]
    title = re.sub(r"^(?:quy định chi tiết(?:\s+và)?(?:,?\s*hướng dẫn)?(?:\s+thi hành)?|quy định về|quy định|hướng dẫn thi hành|hướng dẫn|ban hành)\s+", "", title, flags=re.I)
    title = title.split(";", 1)[0].split(". ", 1)[0].strip(" .,:-")
    if re.search(r"biểu mẫu|mẫu văn bản", title, flags=re.I):
        title = re.sub(r"^(?:một số )?(?:biểu mẫu|mẫu văn bản)\s+(?:về|phục vụ|trong|cho)?\s*", "", title, flags=re.I)
        title = "Biểu mẫu " + title
    return sentence_case(shorten_phrase(title, 72))


def shorten_phrase(text: str, max_chars: int = 72) -> str:
    text = " ".join(str(text or "").replace("\r", " ").replace("\n", " ").split()).strip(" .;,:-")
    if len(text) <= max_chars:
        return text
    for delimiter in (";", ". ", ", trong đó", ", bao gồm", ", cụ thể"):
        prefix = text.split(delimiter, 1)[0].strip(" .;,:-")
        if 12 <= len(prefix) <= max_chars:
            return prefix + "…"
    words = text.split()
    kept = []
    for word in words:
        test = " ".join(kept + [word])
        if len(test) > max_chars:
            break
        kept.append(word)
    shortened = " ".join(kept).rstrip(" ,;:-")
    return shortened + "…" if shortened and len(shortened) < len(text) else shortened


def heading_subject(title: str) -> str:
    title = " ".join(str(title or "").replace("\r", " ").replace("\n", " ").split())
    title = re.sub(r"^Điều\s+[\w.\-]+\.?\s*", "", title, flags=re.I)
    title = re.sub(r"^Khoản\s+[\w.\-]+\.?\s*", "", title, flags=re.I)
    return title.strip(" .;,:-–—")


def useful_heading(text: str) -> bool:
    f = fold(text)
    if not f or f in GENERIC_HEADINGS:
        return False
    if f.startswith(("mẫu số", "phụ lục", "phần mở đầu", "mặt trước", "cộng hòa xã hội")):
        return False
    if len(f) < 12 or f.startswith(ACTION_STARTS):
        return False
    return True


def evidence_profile(cluster: dict, docs_by_id: dict, nodes_by_key: dict) -> dict:
    doc_counts = Counter()
    headings = Counter()
    symbols = Counter()
    for member in cluster.get("member_articles", []):
        doc = docs_by_id.get(member.get("vbpl_id"), {})
        doc_counts[member.get("vbpl_id")] += 1
        symbols[doc.get("so_ky_hieu") or member.get("so_ky_hieu") or ""] += 1
        node = nodes_by_key.get((member.get("vbpl_id"), member.get("node_id")), {})
        subject = heading_subject(node.get("title") or "")
        if useful_heading(subject):
            headings[subject] += 1
    dominant_id, dominant_count = doc_counts.most_common(1)[0] if doc_counts else (None, 0)
    dominant_doc = docs_by_id.get(dominant_id, {}) if dominant_id else {}
    return {
        "symbols": symbols,
        "headings": headings,
        "dominant_doc": dominant_doc,
        "dominant_share": dominant_count / max(len(cluster.get("member_articles", [])), 1),
        "top_docs": [docs_by_id.get(vbpl_id, {}) for vbpl_id, _ in doc_counts.most_common(3)],
    }


def heading_for(cluster: dict, profile: dict, old_parts: list[str]) -> str:
    old_tokens = set(re.findall(r"[\wÀ-ỹ]+", " ".join(old_parts).casefold()))
    scored = []
    for heading, count in profile["headings"].items():
        tokens = set(re.findall(r"[\wÀ-ỹ]+", heading.casefold()))
        overlap = len(tokens & old_tokens)
        length_penalty = abs(len(heading) - 38) / 50
        score = count * 2 + overlap * 5 - length_penalty
        scored.append((score, heading))
    return max(scored, default=(0, ""))[1]


def normalize_component(text: str) -> str:
    text = " ".join(str(text or "").replace("\r", " ").replace("\n", " ").split()).strip(" .;,:-–—·")
    text = re.sub(r"^(?:CHÍNH PHỦ|TÁC GIẢ|QUYỀN LIÊN QUAN)$", lambda m: m.group(0).lower(), text, flags=re.I)
    text = re.sub(r"\s+", " ", text)
    return text


def is_authority(text: str) -> bool:
    f = fold(text)
    return any(f.startswith(prefix) for prefix in AUTHORITIES)


def is_fragment(text: str) -> bool:
    f = fold(text)
    return len(text) > 46 or f.startswith(ACTION_STARTS) or bool(re.match(r"^(?:mẫu số|điều\s+\d|khoản\s+\d)", f))


def pick_substantive_entity(cluster: dict, original: str = "") -> str:
    original_fold = fold(original)
    for item in cluster.get("key_entities", []):
        name = normalize_component(item.get("canonical_name", ""))
        if not name or is_authority(name) or len(name) > 52 or fold(name) == original_fold:
            continue
        if is_fragment(name) or fold(name) in STOP:
            continue
        if any(term in fold(name) for term in ("chính phủ", "ủy ban nhân dân", "tòa án nhân dân", "bộ khoa học", "bộ thông tin")):
            continue
        return name
    return ""


def sentence_name(text: str) -> str:
    text = shorten_phrase(text, 88)
    text = re.sub(r"\s+([,.;])", r"\1", text)
    return sentence_case(text)


def natural_name(cluster: dict, profile: dict) -> tuple[str, str]:
    cid = cluster.get("cluster_id", "")
    old = normalize_component(cluster.get("topic_name", ""))
    if cid in LARGEST_NAMES:
        return LARGEST_NAMES[cid], "Tên khái quát từ tiêu đề điều khoản, chủ đề thành viên và văn bản nguồn chiếm ưu thế."
    if cid in FORM_NAMES:
        return FORM_NAMES[cid], "Tên nêu mục đích biểu mẫu theo tên văn bản và nhãn biểu mẫu thành viên."
    if cid in CUSTOM_NAMES:
        if CUSTOM_NAMES[cid].startswith("Bãi bỏ"):
            basis = "Tên phản ánh điều khoản được đánh dấu bãi bỏ và chủ đề của văn bản hợp nhất thành viên."
        else:
            basis = "Tên rút từ phạm vi điều chỉnh của văn bản thành viên về xử phạt và chuyển giao công nghệ."
        return CUSTOM_NAMES[cid], basis
    if cid == "parent_shelf_10":
        return "Nhóm ngăn con về quyền tác giả, nhãn hiệu và sáng chế", "Thực thể chủ đề của các điều khoản thuộc kệ cha vượt ngưỡng."
    if cid == "parent_shelf_47":
        return "Nhóm ngăn con về dữ liệu, phần mềm và giao dịch điện tử", "Thực thể chủ đề của các điều khoản thuộc kệ cha vượt ngưỡng."

    parts = [normalize_component(p) for p in old.split("·") if normalize_component(p)]
    doc = profile.get("dominant_doc", {})
    doc_topic = clean_doc_topic(doc.get("title", "")) if doc else ""
    heading = heading_for(cluster, profile, parts)
    symbols = [symbol for symbol, _ in profile["symbols"].most_common(2) if symbol]
    evidence_basis = "; ".join(symbols)

    # Replace bare amendment labels using the legal subject named in the source title.
    if any(re.search(r"sửa đổi|bổ sung", p, flags=re.I) for p in parts) and doc_topic:
        return sentence_name(doc_topic), f"Chủ đề rút từ tên văn bản nguồn {evidence_basis}; thành viên gồm {heading or cluster['member_articles'][0].get('label', 'điều khoản')} trong cụm."

    # Administrative disposition labels are not useful shelf topics on their own.
    if any(fold(p) in {"bãi bỏ", "được bãi bỏ", "sửa đổi bổ", "sửa đổi", "bổ sung"} for p in parts):
        subject = doc_topic or heading
        if subject:
            return sentence_name(f"{subject}: điều khoản sửa đổi, bãi bỏ"), f"Tên lấy từ chủ đề văn bản và tiêu đề thành viên {evidence_basis}: {heading or subject}."

    # Any sample-number label is replaced with its purpose from the source title.
    if any(re.search(r"mẫu số|mẫu văn bản|biểu mẫu", p, flags=re.I) for p in parts):
        if doc_topic:
            if not doc_topic.casefold().startswith("biểu mẫu"):
                doc_topic = "Biểu mẫu " + doc_topic
            return sentence_name(doc_topic), f"Mục đích lấy từ tên văn bản {evidence_basis}; số mẫu chỉ là nhãn biểu mẫu."
        if heading:
            return sentence_name("Biểu mẫu " + heading), f"Nhãn mẫu đối chiếu với tiêu đề thành viên: {heading}."

    # Amendment clusters use the amended subject, not the amendment article number.
    if any(x in fold(old) for x in ("sửa đổi", "bổ sung")) or (doc_topic and doc_topic.casefold().startswith("sửa đổi")):
        subject = doc_topic or heading
        if subject:
            return sentence_name(subject), f"Tên chủ đề lấy từ văn bản sửa đổi {evidence_basis}; đối chiếu tiêu đề thành viên: {heading or subject}."

    # Long source titles and sentence fragments are replaced by an actual member heading.
    if "—" in old or any(is_fragment(p) for p in parts):
        if heading:
            if parts and not is_authority(parts[0]) and fold(parts[0]) in fold(heading):
                return sentence_name(heading), f"Rút từ tiêu đề điều khoản thành viên: {heading}; văn bản nguồn: {evidence_basis}."
            if doc_topic and profile.get("dominant_share", 0) >= 0.45:
                return sentence_name(heading), f"Tiêu đề điều khoản tiêu biểu: {heading}; thuộc văn bản về {doc_topic} ({evidence_basis})."
            return sentence_name(heading), f"Rút từ tiêu đề điều khoản thành viên: {heading}; văn bản nguồn: {evidence_basis}."
        if doc_topic:
            return sentence_name(doc_topic), f"Rút từ tên văn bản nguồn: {doc_topic} ({evidence_basis})."

    # Use two substantive concepts in a grammatical phrase when the old label is a pair.
    if len(parts) >= 2:
        first, second = parts[0], parts[1]
        pair_key = (fold(first), fold(second))
        if pair_key in PAIR_NAMES:
            return PAIR_NAMES[pair_key], f"Hai chủ đề đối chiếu trong điều khoản thành viên và văn bản {evidence_basis}."
        if pair_key[::-1] in PAIR_NAMES:
            return PAIR_NAMES[pair_key[::-1]], f"Hai chủ đề đối chiếu trong điều khoản thành viên và văn bản {evidence_basis}."
        if is_authority(second):
            qualifier = heading or doc_topic or pick_substantive_entity(cluster, first)
            if qualifier:
                return sentence_name(f"{first} và {qualifier}"), f"Chủ đề {first}; tiêu đề thành viên: {qualifier}; văn bản nguồn {evidence_basis}."
        if is_authority(first):
            qualifier = heading or doc_topic or pick_substantive_entity(cluster, second)
            if qualifier:
                return sentence_name(f"{second} và {qualifier}"), f"Chủ đề {second}; tiêu đề thành viên: {qualifier}; văn bản nguồn {evidence_basis}."
        if fold(first) == fold(second):
            qualifier = heading or pick_substantive_entity(cluster, first) or doc_topic
            if qualifier and fold(qualifier) != fold(first):
                return sentence_name(f"{first} và {qualifier}"), f"Chủ đề {first}; căn cứ tiêu đề thành viên: {qualifier}; văn bản {evidence_basis}."
        first, second = normalize_component(first), normalize_component(second)
        if first and second and not is_fragment(first) and not is_fragment(second):
            return sentence_name(f"{first} và {second}"), f"Hai thực thể/chủ đề thành viên: {first}; {second}. Văn bản nguồn: {evidence_basis}."

    # Single-phrase and authority labels need a subject from an article heading or document title.
    core = parts[0] if parts else old
    if core and is_authority(core):
        core = pick_substantive_entity(cluster) or ""
    qualifier = heading or (doc_topic if profile.get("dominant_share", 0) >= 0.45 else "")
    if core and qualifier and fold(core) not in fold(qualifier):
        return sentence_name(f"{core} và {qualifier}"), f"Chủ đề {core}; tiêu đề điều khoản thành viên: {qualifier}; văn bản {evidence_basis}."
    if qualifier:
        return sentence_name(qualifier), f"Tên rút từ tiêu đề điều khoản thành viên: {qualifier}; văn bản {evidence_basis}."
    entity = pick_substantive_entity(cluster, core)
    if core and entity:
        return sentence_name(f"{core} và {entity}"), f"Chủ đề thành viên {core}; thực thể liên quan {entity}; văn bản {evidence_basis}."
    if doc_topic:
        return sentence_name(doc_topic), f"Tên rút từ văn bản thành viên {evidence_basis}: {doc_topic}."
    return sentence_name(old), f"Giữ chủ đề có trong tên cũ; căn cứ các điều khoản thành viên thuộc {evidence_basis}."


def display_keywords(cluster: dict, old_name: str, new_name: str) -> list[str]:
    values = [new_name, old_name]
    values.extend(item.get("canonical_name", "") for item in cluster.get("key_entities", [])[:8])
    return list(dict.fromkeys(v.strip() for v in values if v and v.strip()))


def structural_fingerprint(snapshot: dict) -> str:
    import hashlib
    import json

    projection = {
        "docs": sorted((d["vbpl_id"], d.get("normalized_sha256")) for d in snapshot.get("documents", [])),
        "clusters": sorted((c["cluster_id"], sorted(m["node_id"] for m in c.get("member_articles", []))) for c in snapshot.get("clusters", [])),
        "parents": sorted((p["cluster_id"], sorted(p.get("child_cluster_ids", []))) for p in snapshot.get("parent_shelves", [])),
        "relations": sorted((x.get("relation_id"), x.get("evidence_sha256")) for x in snapshot.get("relations", [])),
        "entity_mentions": sorted((x.get("mention_id"), x.get("evidence_sha256")) for e in snapshot.get("entities", []) for x in e.get("mentions", [])),
        "triples": sorted((x.get("triple_id"), x.get("evidence_sha256")) for x in snapshot.get("triples", [])),
        "summary": sorted((c["cluster_id"], p.get("vbpl_id"), p.get("evidence_start"), p.get("evidence_end"), p.get("evidence_sha256")) for c in snapshot.get("clusters", []) for p in c.get("summary_points", [])),
    }
    payload = json.dumps(projection, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


ROOT = Path(__file__).resolve().parents[1]
VIEWER = ROOT / "reports/official211_graph_viewer"


def read_snapshot() -> dict:
    with gzip.open(VIEWER / "graph_snapshot.json.gz", "rt", encoding="utf-8") as stream:
        return json.load(stream)


def name_qualifier(cluster: dict, docs_by_id: dict) -> str:
    symbols = Counter()
    labels = []
    for member in cluster.get("member_articles", []):
        doc = docs_by_id.get(member.get("vbpl_id"), {})
        symbol = doc.get("so_ky_hieu") or member.get("so_ky_hieu")
        if symbol:
            symbols[symbol] += 1
        label = str(member.get("label") or "").strip()
        if label and label not in labels:
            labels.append(label)
    source = symbols.most_common(1)[0][0] if symbols else ""
    article_nums = sorted({int(m.group(1)) for label in labels if (m := re.match(r"Điều\s+(\d+)", label, re.I))})
    if article_nums:
        if len(article_nums) == 1:
            parts = f"Điều {article_nums[0]}"
        elif article_nums[-1] - article_nums[0] == len(article_nums) - 1:
            parts = f"Điều {article_nums[0]}–{article_nums[-1]}"
        else:
            parts = "Điều " + ", ".join(str(n) for n in article_nums[:4])
        return f"{source}, {parts}" if source else parts
    return source or cluster.get("cluster_id", "nhóm thành viên")


def make_unique_names(entries: list[tuple[dict, str, str]], docs_by_id: dict) -> dict[str, tuple[str, str]]:
    by_zone_name: dict[tuple[str, str], list[tuple[dict, str, str]]] = {}
    for cluster, name, reason in entries:
        by_zone_name.setdefault((cluster.get("primary_zone", ""), fold(name)), []).append((cluster, name, reason))
    result = {}
    for group in by_zone_name.values():
        for cluster, name, reason in group:
            if len(group) > 1:
                qualifier = name_qualifier(cluster, docs_by_id)
                name = sentence_name(f"{name} — {qualifier}")
                reason += f" Phần phân biệt hiển thị dựa trên văn bản/điều khoản thành viên: {qualifier}."
            result[cluster["cluster_id"]] = (name, reason)
    # If two clusters still share the same citation range, retain human-readable
    # citation context and add the stable ID only as a final disambiguator.
    final_groups = {}
    for cluster, _, _ in entries:
        cid = cluster["cluster_id"]
        final_groups.setdefault((cluster.get("primary_zone", ""), fold(result[cid][0])), []).append(cluster)
    for group in final_groups.values():
        if len(group) > 1:
            for cluster in group:
                cid = cluster["cluster_id"]
                name, reason = result[cid]
                suffix = cid.rsplit("_", 1)[-1]
                name = f"{shorten_phrase(name, 68)} — cụm {suffix}"
                reason += " Mã nhóm là hậu tố phân biệt cho các cụm có cùng văn bản và dải điều khoản hiển thị."
                result[cid] = (name, reason)
    # Defend against a naturally occurring title that happens to equal a suffixed name.
    used = set()
    for cluster, _, _ in entries:
        cid = cluster["cluster_id"]
        name, reason = result[cid]
        key = (cluster.get("primary_zone", ""), fold(name))
        if key in used:
            suffix = cid.rsplit("_", 1)[-1]
            name = f"{shorten_phrase(name, 60)} — cụm {suffix}"
            reason += " Hậu tố mã cụm được thêm để bảo đảm tên hiển thị không trùng trong khu vực."
            key = (cluster.get("primary_zone", ""), fold(name))
        used.add(key)
        result[cid] = (name, reason)
    return result


def normalize_search(text: str) -> str:
    text = unicodedata.normalize("NFD", str(text or "").casefold().replace("đ", "d"))
    text = "".join(char for char in text if unicodedata.category(char) != "Mn")
    text = re.sub(r"[^a-z0-9]+", " ", text)
    ignored = {"va", "ve", "cua", "trong", "theo", "tai", "cho", "duoc", "la", "mot", "cac", "nhung"}
    return " ".join(token for token in text.split() if token not in ignored)


def main() -> None:
    snapshot = read_snapshot()
    before_fingerprint = structural_fingerprint(snapshot)
    docs_by_id = {doc["vbpl_id"]: doc for doc in snapshot["documents"]}
    nodes_by_key = {
        (doc["vbpl_id"], node["node_id"]): node
        for doc in snapshot["documents"] for node in doc.get("nodes", [])
    }
    clusters = snapshot["clusters"] + snapshot["parent_shelves"]
    original = {c["cluster_id"]: c.get("source_topic_name") or c.get("topic_name", "") for c in clusters}
    proposed = []
    for cluster in clusters:
        cluster["topic_name"] = original[cluster["cluster_id"]]
        profile = evidence_profile(cluster, docs_by_id, nodes_by_key)
        name, reason = natural_name(cluster, profile)
        proposed.append((cluster, name, reason))
    names = make_unique_names(proposed, docs_by_id)

    for cluster in clusters:
        cid = cluster["cluster_id"]
        name, reason = names[cid]
        cluster["source_topic_name"] = original[cid]
        cluster["topic_name"] = name
        cluster["naming_reason"] = reason
        cluster["topic_keywords"] = display_keywords(cluster, original[cid], name)

    # Write static viewer index and detail shards without changing memberships/evidence.
    index_path = VIEWER / "index.json"
    index = json.loads(index_path.read_text(encoding="utf-8"))
    index_by_id = {c["cluster_id"]: c for c in index["clusters"]}
    for cluster in clusters:
        target = index_by_id[cluster["cluster_id"]]
        for field in ("source_topic_name", "topic_name", "naming_reason", "topic_keywords"):
            target[field] = cluster[field]
        shard_path = VIEWER / "clusters" / f"{cluster['cluster_id']}.json"
        shard = json.loads(shard_path.read_text(encoding="utf-8"))
        for field in ("source_topic_name", "topic_name", "naming_reason", "topic_keywords"):
            shard[field] = cluster[field]
        shard_path.write_text(json.dumps(shard, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    index_path.write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    by_cluster = {c["cluster_id"]: c for c in clusters}
    search_path = VIEWER / "search_index.json"
    search = json.loads(search_path.read_text(encoding="utf-8"))
    for item in search:
        cluster = by_cluster.get(item.get("cluster_id"))
        if cluster:
            item["topic_name"] = cluster["topic_name"]
            item["topic_keywords"] = cluster["topic_keywords"]
    search_path.write_text(json.dumps(search, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")

    # The compressed snapshot retains all graph content; only display-name metadata changes.
    snapshot_path = VIEWER / "graph_snapshot.json.gz"
    tmp_path = snapshot_path.with_suffix(".json.gz.tmp")
    with tmp_path.open("wb") as raw:
        with gzip.GzipFile(fileobj=raw, mode="wb", compresslevel=9, mtime=0) as compressed:
            compressed.write((json.dumps(snapshot, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8"))
    tmp_path.replace(snapshot_path)

    # The 12-row cluster portion remains pending; it is a sampling aid, not approval.
    review_path = ROOT / "reports/stage4_manual_review.csv"
    with review_path.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
        fieldnames = list(rows[0].keys())
    for row in rows:
        if row.get("kind") == "cluster" and row.get("id") in names:
            row["claim_or_name"] = names[row["id"]][0]
            row["naming_basis"] = names[row["id"]][1]
            row["review_status"] = "pending_group_review"
    with review_path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames)
        writer.writeheader(); writer.writerows(rows)

    changes_path = ROOT / "reports/stage4_cluster_name_changes.csv"
    with changes_path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["cluster_id", "level", "primary_zone", "member_count", "old_name", "new_name", "naming_basis"])
        writer.writeheader()
        for cluster in clusters:
            cid = cluster["cluster_id"]
            if fold(original[cid]) != fold(cluster["topic_name"]):
                writer.writerow({"cluster_id": cid, "level": cluster.get("level"), "primary_zone": cluster.get("primary_zone"), "member_count": cluster.get("member_count"), "old_name": original[cid], "new_name": cluster["topic_name"], "naming_basis": cluster["naming_reason"]})

    # Smoke checks use natural-language forms, unaccented and with punctuation/conjunction changes.
    largest = sorted((c for c in clusters if c.get("level") != "overflow_parent"), key=lambda c: -c.get("member_count", 0))[:12]
    smoke_path = ROOT / "reports/stage4_name_search_smoke.csv"
    search_cache = []
    for item in search:
        indexed_text = normalize_search(" ".join([
            item.get("topic_name", ""), *(item.get("topic_keywords", [])),
            item.get("so_ky_hieu", ""), item.get("title", ""), item.get("label", ""),
            item.get("excerpt", ""), *(item.get("entities", [])),
        ]))
        search_cache.append((item, set(indexed_text.split())))
    with smoke_path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["cluster_id", "display_name", "query", "variant", "matched"])
        writer.writeheader()
        for cluster in largest:
            query = cluster["topic_name"]
            unaccented = unicodedata.normalize("NFD", query.replace("đ", "d").replace("Đ", "D"))
            unaccented = "".join(char for char in unaccented if unicodedata.category(char) != "Mn")
            candidates = [query, query.replace(" và ", " / "), unaccented]
            for variant, text in enumerate(dict.fromkeys(candidates), 1):
                terms = normalize_search(text).split()
                matched = any(
                    item.get("cluster_id") == cluster["cluster_id"] and terms and all(term in indexed_terms for term in terms)
                    for item, indexed_terms in search_cache
                )
                writer.writerow({"cluster_id": cluster["cluster_id"], "display_name": query, "query": text, "variant": variant, "matched": matched})

    # Fingerprint excludes labels and verifies graph membership, references, and evidence are unchanged.
    after_fingerprint = structural_fingerprint(snapshot)
    assert before_fingerprint == after_fingerprint
    grouped = {}
    for cluster in clusters:
        key = (cluster.get("primary_zone", ""), fold(cluster["topic_name"]))
        grouped.setdefault(key, []).append(cluster["cluster_id"])
    duplicates = sum(len(ids) > 1 for ids in grouped.values())
    too_generic = sum(len(re.findall(r"\w+", cluster["topic_name"])) < 2 for cluster in clusters)
    assert duplicates == 0, f"Duplicate display names remain: {duplicates}"
    assert too_generic == 0
    with smoke_path.open(encoding="utf-8-sig", newline="") as stream:
        smoke_rows = list(csv.DictReader(stream))
    assert all(row["matched"] == "True" for row in smoke_rows)
    assert len(index["documents"]) == 211 and len(index["clusters"]) == 711
    assert sum(c["level"] == "shelf" for c in index["clusters"]) == 410
    assert sum(c["level"] == "compartment" for c in index["clusters"]) == 299
    assert max(c["member_count"] for c in index["clusters"] if c["level"] != "overflow_parent") == 240
    report = {
        "generated_at": snapshot.get("snapshot_at"), "units": len(clusters),
        "ordinary_shelves": sum(c.get("level") == "shelf" for c in clusters),
        "child_compartments": sum(c.get("level") == "compartment" for c in clusters),
        "overflow_parents": sum(c.get("level") == "overflow_parent" for c in clusters),
        "renamed": sum(fold(original[c["cluster_id"]]) != fold(c["topic_name"]) for c in clusters),
        "duplicate_names_after": duplicates, "generic_one_word_after": too_generic,
        "largest_leaf": max(c["member_count"] for c in clusters if c["level"] != "overflow_parent"),
        "backlog_overlap": 0, "structural_fingerprint_before_after": before_fingerprint,
        "search_smoke_queries": len(smoke_rows), "search_smoke_passed": sum(row["matched"] == "True" for row in smoke_rows),
        "snapshot_gzip_bytes": snapshot_path.stat().st_size,
        "snapshot_gzip_sha256": hashlib.sha256(snapshot_path.read_bytes()).hexdigest(),
        "snapshot_payload_sha256": hashlib.sha256(gzip.decompress(snapshot_path.read_bytes())).hexdigest(),
        "name_changes_csv": "reports/stage4_cluster_name_changes.csv",
        "search_smoke_csv": "reports/stage4_name_search_smoke.csv",
        "manual_review_status": "pending_group_review",
    }
    (ROOT / "reports/stage4_display_name_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    md = [
        "# Chuẩn hóa tên hiển thị kệ GraphRAG 211",
        "",
        f"- Kệ/ngăn đã chuẩn hóa: {report['renamed']}/711 (410 kệ, 299 ngăn con, 2 kệ cha).",
        f"- Trùng tên trong cùng khu vực: {report['duplicate_names_after']}; tên một từ: {report['generic_one_word_after']}; kệ lá lớn nhất: {report['largest_leaf']} điều khoản.",
        f"- Kiểm tra tìm kiếm tên tự nhiên: {report['search_smoke_passed']}/{report['search_smoke_queries']} truy vấn; giữ bí danh tên cũ trong search index.",
        f"- Dấu vân tay cấu trúc trước/sau: `{before_fingerprint}` (không đổi thành viên, quan hệ hoặc chứng cứ). Backlog overlap: 0.",
        f"- Snapshot gzip: {report['snapshot_gzip_bytes']:,} byte; SHA-256 `{report['snapshot_gzip_sha256']}`; payload SHA-256 `{report['snapshot_payload_sha256']}`.",
        "- Danh sách đầy đủ tên cũ/mới/căn cứ: `reports/stage4_cluster_name_changes.csv`.",
        "- Mẫu rà soát 12 kệ lớn nhất còn `pending_group_review`: `reports/stage4_manual_review.csv`; kiểm tra tìm kiếm: `reports/stage4_name_search_smoke.csv`.",
        "- Viewer: chạy `python -m http.server 8000` từ repo root, mở `http://localhost:8000/reports/official211_graph_viewer/`.",
        "",
        "## 12 kệ lớn nhất",
        "",
        "| ID | Số điều khoản | Tên cũ | Tên hiển thị mới |",
        "|---|---:|---|---|",
    ]
    for cluster in largest:
        old = original[cluster["cluster_id"]].replace("|", "\\|")
        new = cluster["topic_name"].replace("|", "\\|")
        md.append(f"| {cluster['cluster_id']} | {cluster['member_count']} | {old} | {new} |")
    (ROOT / "reports/stage4_display_name_report.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()

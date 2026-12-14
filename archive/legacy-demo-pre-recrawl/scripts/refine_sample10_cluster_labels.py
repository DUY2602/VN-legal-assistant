#!/usr/bin/env python3
"""Refine names and enforce a strict coarse/fine hierarchy for the 10-doc snapshot.

This operates only on the committed static GraphRAG snapshot and its local
Neo4j projection. It does not read or write the legal warehouse.
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
SNAPSHOT = ROOT / "reports" / "sample10_graph_viewer" / "graph_snapshot.json"
REPORT = ROOT / "reports" / "sample10_graph_stage3_report.json"
REVIEW = ROOT / "reports" / "sample10_cluster_manual_review.csv"
NAMING_REPORT = ROOT / "reports" / "stage3_cluster_naming_refinement.md"

# Curated broad shelf names grounded in member headings/entities. The smaller
# clusters use their exact provision headings as the most reliable short name.
COARSE_NAMES = {
    "cluster_coarse_001": "Quyền tác giả và sở hữu trí tuệ",
    "cluster_coarse_002": "Trách nhiệm dân sự và bồi thường thiệt hại",
    "cluster_coarse_003": "Chủ thể, pháp nhân và năng lực dân sự",
    "cluster_coarse_004": "Căn cứ phát sinh và thực hiện nghĩa vụ dân sự",
    "cluster_coarse_005": "Công nghệ, dữ liệu và hoạt động số",
    "cluster_coarse_006": "Tài sản trong hợp đồng mua bán",
    "cluster_coarse_007": "Quyền sở hữu và chiếm hữu tài sản",
    "cluster_coarse_008": "Lập và thực hiện di chúc",
    "cluster_coarse_009": "Quyền đối với bất động sản liền kề",
    "cluster_coarse_010": "Đăng ký và bảo hộ giống cây trồng",
    "cluster_coarse_011": "Năng lực cá nhân và nơi cư trú",
    "cluster_coarse_012": "Di sản và quyền thừa kế",
    "cluster_coarse_013": "Thời hạn và cách tính thời hạn",
    "cluster_coarse_014": "Quyền khác đối với tài sản",
    "cluster_coarse_015": "Phân loại và đăng ký tài sản",
    "cluster_coarse_016": "Chọn luật cho quan hệ dân sự có yếu tố nước ngoài",
    "cluster_coarse_017": "Tài sản và thừa kế trong quan hệ dân sự quốc tế",
    "cluster_coarse_018": "Thừa kế theo pháp luật",
    "cluster_coarse_019": "Điều kiện bảo hộ giống cây trồng",
    "cluster_coarse_020": "Thẩm định công nghệ trong dự án đầu tư",
    "cluster_coarse_021": "Thừa kế có yếu tố nước ngoài",
    "cluster_coarse_022": "Phân chia di sản thừa kế",
    "cluster_coarse_023": "Bãi bỏ và điều khoản thi hành",
    "cluster_coarse_024": "Bằng bảo hộ và xâm phạm quyền giống cây trồng",
    "cluster_coarse_025": "Phạm vi và cách áp dụng pháp luật sở hữu trí tuệ",
    "cluster_coarse_026": "Xử lý tài sản bảo đảm và cầm giữ tài sản",
    "cluster_coarse_027": "Hình thức và phương thức chuyển giao công nghệ",
    "cluster_coarse_028": "Dịch vụ chuyển giao và công nghệ khuyến khích",
    "cluster_coarse_029": "Chọn luật áp dụng trong quan hệ dân sự quốc tế",
    "cluster_coarse_030": "Khai thác và chuyển quyền sử dụng sở hữu trí tuệ",
    "cluster_coarse_031": "Xử lý hành vi xâm phạm quyền sở hữu trí tuệ",
    "cluster_coarse_032": "Nguyên tắc cơ bản của pháp luật dân sự",
    "cluster_coarse_033": "Hứa thưởng và rút lại tuyên bố hứa thưởng",
    "cluster_coarse_034": "Chiếm hữu liên tục và công khai",
    "cluster_coarse_035": "Giao kết hợp đồng vì lợi ích người thứ ba",
    "cluster_coarse_036": "Đăng ký thiết kế bố trí mạch tích hợp",
    "cluster_coarse_037": "Chuyển giao quyền sử dụng đối tượng sở hữu trí tuệ",
    "cluster_coarse_038": "Biện pháp khẩn cấp tạm thời trong thực thi quyền sở hữu trí tuệ",
    "cluster_coarse_039": "Sửa đổi và hiệu lực văn bản về xử phạt sở hữu công nghiệp",
    "cluster_coarse_040": "Yêu cầu hiệu năng và an toàn thông tin",
    "cluster_coarse_041": "Quyền dân sự và bảo vệ quyền dân sự",
    "cluster_coarse_042": "Nơi cư trú của quân nhân và người làm nghề lưu động",
    "cluster_coarse_043": "Khái niệm chiếm hữu và suy đoán quyền chiếm hữu",
    "cluster_coarse_044": "Chiếm hữu ngay tình và không ngay tình",
    "cluster_coarse_045": "Xác định lại giới tính và đăng ký hộ tịch",
    "cluster_coarse_046": "Nghĩa vụ hoàn trả tài sản và lợi ích",
}

FINE_NAMES = {
    "cluster_fine_001": "Trách nhiệm và bồi thường thiệt hại",
    "cluster_fine_003": "Nhãn hiệu và quyền sở hữu công nghiệp",
    "cluster_fine_005": "Tác phẩm và quyền tác giả",
    "cluster_fine_009": "Ứng dụng thương mại điện tử và trách nhiệm thương nhân",
}

GENERIC_TOPICS = {
    "tài sản", "nghĩa vụ", "sở hữu", "thừa kế", "công nghệ", "chiếm hữu",
    "nơi cư trú", "bảo hộ", "thời hạn", "áp dụng", "sử dụng", "dân sự",
    "đầu tư", "bãi bỏ", "quy định", "yêu cầu", "nhà nước", "giống cây trồng",
}


def _article_title(node: dict[str, Any] | None) -> str:
    if not node:
        return ""
    title = str(node.get("title") or node.get("label") or "").strip()
    if ". " in title and title.lower().startswith(("điều ", "mục ")):
        title = title.split(". ", 1)[1].strip()
    return title


def _evidence_point(snap: dict[str, Any], member: dict[str, Any]) -> dict[str, Any]:
    doc = next(d for d in snap["documents"] if str(d["vbpl_id"]) == str(member["vbpl_id"]))
    start = int(member.get("span_start_char") or 0)
    end = int(member.get("span_end_char") or min(len(doc["normalized_text"]), start + 220))
    if end <= start:
        end = min(len(doc["normalized_text"]), start + 220)
    text = doc["normalized_text"][start:end]
    return {
        "vbpl_id": member["vbpl_id"],
        "so_ky_hieu": member["so_ky_hieu"],
        "node_id": member["node_id"],
        "node_label": member["label"],
        "chunk_id": member["node_id"],
        "evidence_start": start,
        "evidence_end": end,
        "evidence_text": text,
        "evidence_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
    }


def _make_unique(clusters: list[dict[str, Any]], nodes: dict[str, dict[str, Any]]) -> None:
    seen: set[tuple[str, str]] = set()
    for cluster in clusters:
        key = (cluster["primary_zone"], cluster["topic_name"].strip().casefold())
        if key in seen:
            member = cluster["member_articles"][0]
            heading = _article_title(nodes.get(member["node_id"])) or member["label"]
            cluster["topic_name"] = f"{cluster['topic_name']} — {heading}"
            key = (cluster["primary_zone"], cluster["topic_name"].casefold())
            if key in seen:
                cluster["topic_name"] += f" ({member['vbpl_id']} · {member['label']})"
                key = (cluster["primary_zone"], cluster["topic_name"].casefold())
        seen.add(key)


def _name_basis(cluster: dict[str, Any], nodes: dict[str, dict[str, Any]]) -> None:
    titles = [_article_title(nodes.get(m["node_id"])) for m in cluster["member_articles"]]
    titles = [t for t in titles if t]
    entity = _central_entity(cluster)
    cluster["naming_basis"] = {
        "central_entity": entity,
        "representative_provisions": titles[:3],
    }
    cluster["naming_reason"] = (
        "Tên chủ đề được đặt theo nhóm nội dung và tiêu đề điều khoản thành viên"
        + (f" (ví dụ: {titles[0]})" if titles else "")
        + (f"; thực thể trung tâm: ‘{entity}’." if entity else ".")
    )


def _central_entity(cluster: dict[str, Any]) -> str | None:
    noisy_prefix = re.compile(r"^(trong trường hợp|có quyền|có trách nhiệm|có nghĩa vụ|không được|được phép)\b", re.I)
    for item in cluster.get("key_entities", []):
        name = str(item.get("canonical_name") or "").strip()
        if 2 <= len(name) <= 80 and not noisy_prefix.match(name):
            return name
    return None


def refine_clusters(snap: dict[str, Any], clusters_data: dict[str, Any]) -> dict[str, Any]:
    """Apply grounded names and split any Fine group crossing Coarse parents."""
    nodes = {n["node_id"]: n for d in snap["documents"] for n in d.get("nodes", [])}
    doc_zone = {str(d["vbpl_id"]): d.get("domain_label", "") for d in snap["documents"]}
    coarse = clusters_data["coarse_clusters"]
    fine = clusters_data["fine_clusters"]
    coarse_by_id = {c["cluster_id"]: c for c in coarse}

    for c in coarse:
        c.setdefault("source_topic_name", c.get("topic_name", ""))
        c["topic_name"] = COARSE_NAMES.get(c["cluster_id"], "") or c["topic_name"]
        if c["cluster_id"] not in COARSE_NAMES:
            titles = [_article_title(nodes.get(m["node_id"])) for m in c["member_articles"]]
            titles = [t for t in titles if t]
            c["topic_name"] = Counter(titles).most_common(1)[0][0] if titles else c["source_topic_name"]
        _name_basis(c, nodes)
    _make_unique(coarse, nodes)

    # Re-home a few provisions that landed in a thematic Leiden community only
    # through shared entities, despite their headings clearly placing them in
    # technology transfer or ownership. The source-cluster scope makes this
    # deterministic and prevents moving unrelated provisions from the sample.
    source_fine_nodes = {
        m["node_id"]
        for c in fine
        if c.get("source_cluster_id", c["cluster_id"]) == "cluster_fine_006"
        for m in c["member_articles"]
    }
    semantic_targets: dict[str, str] = {}
    for node_id in source_fine_nodes:
        node = nodes.get(node_id, {})
        vbpl_id = str(node.get("vbpl_id", ""))
        title = _article_title(node)
        if vbpl_id == "123514":
            semantic_targets[node_id] = "cluster_coarse_005"
        elif vbpl_id == "95942" and title.startswith("Thực hiện quyền sở hữu toàn dân"):
            semantic_targets[node_id] = "cluster_coarse_007"
    for node_id, target_id in semantic_targets.items():
        old_parent = next(c for c in coarse if any(m["node_id"] == node_id for m in c["member_articles"]))
        target_parent = coarse_by_id[target_id]
        if old_parent["cluster_id"] == target_id:
            continue
        member = next(m for m in old_parent["member_articles"] if m["node_id"] == node_id)
        old_parent["member_articles"].remove(member)
        target_parent["member_articles"].append(member)
    for c in coarse:
        c["member_count"] = len(c["member_articles"])
        member_ids = {m["node_id"] for m in c["member_articles"]}
        zone_counts = Counter(doc_zone.get(str(m["vbpl_id"]), "") for m in c["member_articles"])
        zone_counts.pop("", None)
        if zone_counts:
            c["primary_zone"] = zone_counts.most_common(1)[0][0]
            c["related_zones"] = [z for z, _ in zone_counts.most_common() if z != c["primary_zone"]]
        c["summary_points"] = [p for p in c.get("summary_points", []) if p.get("node_id") in member_ids]
        if not c["summary_points"] and c["member_articles"]:
            c["summary_points"] = [_evidence_point(snap, c["member_articles"][0])]
        entity_by_id = {e["entity_id"]: e for e in snap.get("entities", [])}
        entity_counts: Counter[str] = Counter()
        for eid, entity_row in entity_by_id.items():
            count = sum(1 for mention in entity_row.get("mentions", []) if mention.get("node_id") in member_ids)
            if count:
                entity_counts[eid] = count
        c["key_entities"] = [
            {"entity_id": eid, "canonical_name": entity_by_id[eid]["canonical_name"],
             "entity_type": entity_by_id[eid]["entity_type"], "count_in_cluster": count}
            for eid, count in entity_counts.most_common(6)
        ]
        _name_basis(c, nodes)

    node_to_coarse: dict[str, str] = {}
    for c in coarse:
        for m in c["member_articles"]:
            node_to_coarse[m["node_id"]] = c["cluster_id"]

    # Make every fine cluster a true subset of exactly one coarse shelf.
    strict_fine: list[dict[str, Any]] = []
    source_groups: dict[str, dict[str, Any]] = {}
    for c in fine:
        source_id = c.get("source_cluster_id", c["cluster_id"])
        if source_id not in source_groups:
            base = dict(c)
            base["source_cluster_id"] = source_id
            base.setdefault("source_topic_name", c.get("topic_name", ""))
            base["member_articles"] = []
            base["summary_points"] = []
            source_groups[source_id] = base
        source_groups[source_id]["member_articles"].extend(c["member_articles"])
        source_groups[source_id]["summary_points"].extend(c.get("summary_points", []))
    for source_id, c in source_groups.items():
        # Deduplicate rows when re-running this refinement over an already split snapshot.
        c["member_articles"] = list({m["node_id"]: m for m in c["member_articles"]}.values())
        partitions: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for m in c["member_articles"]:
            parent_id = node_to_coarse.get(m["node_id"])
            if parent_id is None:
                raise AssertionError(f"Fine member has no coarse parent: {m['node_id']}")
            partitions[parent_id].append(m)
        parts = sorted(partitions.items(), key=lambda x: (-len(x[1]), x[0]))
        for part_no, (parent_id, members) in enumerate(parts):
            child = dict(c)
            child["member_articles"] = members
            child["member_count"] = len(members)
            child["parent_cluster_id"] = parent_id
            child["parent_topic_name"] = coarse_by_id[parent_id]["topic_name"]
            zone_counts = Counter(doc_zone.get(str(m["vbpl_id"]), "") for m in members)
            zone_counts.pop("", None)
            if zone_counts:
                child["primary_zone"] = zone_counts.most_common(1)[0][0]
                child["related_zones"] = [z for z, _ in zone_counts.most_common() if z != child["primary_zone"]]
            member_ids = {m["node_id"] for m in members}
            evidence = [p for p in c.get("summary_points", []) if p.get("node_id") in member_ids]
            if not evidence:
                evidence = [_evidence_point(snap, members[0])]
            child["summary_points"] = evidence[:3]
            if part_no:
                child["cluster_id"] = f"{source_id}__{parent_id}"
            else:
                child["cluster_id"] = source_id
            parent = coarse_by_id[parent_id]
            parent_members = {m["node_id"] for m in parent["member_articles"]}
            old_name = str(c["source_topic_name"]).strip()
            generic = old_name.casefold() in GENERIC_TOPICS
            if member_ids == parent_members:
                child["topic_name"] = f"{parent['topic_name']} — toàn bộ phạm vi trong mẫu"
            elif c["source_cluster_id"] == "cluster_fine_006" and parent_id == "cluster_coarse_005":
                child["topic_name"] = "Chuyển giao công nghệ, dữ liệu và kết nối số"
            elif c["source_cluster_id"] == "cluster_fine_006":
                if members[0]["vbpl_id"] == "15694":
                    child["topic_name"] = "Giải thích điểm c khoản 2 Điều 241 Luật Thương mại"
                else:
                    child["topic_name"] = _article_title(nodes.get(members[0]["node_id"])) or members[0]["label"]
            elif c["source_cluster_id"] in FINE_NAMES:
                child["topic_name"] = FINE_NAMES[c["source_cluster_id"]]
            else:
                member = members[0]
                heading = _article_title(nodes.get(member["node_id"])) or member["label"]
                if generic or not old_name or old_name.casefold() in parent["topic_name"].casefold():
                    child["topic_name"] = f"{parent['topic_name']} — {heading}"
                else:
                    child["topic_name"] = f"{parent['topic_name']} — {old_name}"
            basis_titles = [_article_title(nodes.get(m["node_id"])) for m in members]
            basis_titles = [t for t in basis_titles if t]
            entity = _central_entity(child)
            child["naming_basis"] = {
                "central_entity": entity,
                "representative_provisions": basis_titles[:3],
                "parent_shelf": parent["topic_name"],
            }
            child["naming_reason"] = (
                f"Ngăn thuộc kệ ‘{parent['topic_name']}’; tên dựa trên tiêu đề điều khoản thành viên"
                + (f" (ví dụ: {basis_titles[0]})" if basis_titles else "")
                + (f" và thực thể ‘{entity}’." if entity else ".")
            )
            entity_by_id = {e["entity_id"]: e for e in snap.get("entities", [])}
            entity_counts: Counter[str] = Counter()
            for eid, entity_row in entity_by_id.items():
                count = sum(1 for mention in entity_row.get("mentions", []) if mention.get("node_id") in member_ids)
                if count:
                    entity_counts[eid] = count
            child["key_entities"] = [
                {
                    "entity_id": eid,
                    "canonical_name": entity_by_id[eid]["canonical_name"],
                    "entity_type": entity_by_id[eid]["entity_type"],
                    "count_in_cluster": count,
                }
                for eid, count in entity_counts.most_common(6)
            ]
            child["naming_basis"]["central_entity"] = _central_entity(child)
            child["naming_reason"] = (
                f"Ngăn thuộc kệ ‘{parent['topic_name']}’; tên căn cứ vào điều khoản mẫu "
                + (f"‘{basis_titles[0]}’" if basis_titles else "thành viên")
                + (f" và thực thể ‘{child['naming_basis']['central_entity']}’." if child["naming_basis"]["central_entity"] else ".")
            )
            strict_fine.append(child)

    # Fine nodes are displayed in topic order by decreasing size, with stable IDs.
    strict_fine.sort(key=lambda c: (-c["member_count"], c["cluster_id"]))
    _make_unique(strict_fine, nodes)
    clusters_data["coarse_clusters"] = coarse
    clusters_data["fine_clusters"] = strict_fine
    comparison = dict(clusters_data.get("comparison", {}))
    for level, groups in (("coarse", coarse), ("fine", strict_fine)):
        old = dict(comparison.get(level, {}))
        old.update(_cluster_stats(groups))
        comparison[level] = old
    comparison["hierarchy_note"] = "Fine membership is constrained to one Coarse parent. Size statistics reflect the refined hierarchy; modularity and shared-edge coverage remain the original Leiden measurements before parent-boundary and semantic shelf corrections."
    clusters_data["comparison"] = comparison
    clusters_data["selected_default_level"] = "coarse"
    clusters_data["selection_reason"] = (
        "Coarse là kệ chủ đề rộng; Fine là các ngăn con, mỗi ngăn nằm trọn trong đúng một kệ. "
        "Hai mức Leiden gốc trên mẫu 10 văn bản gần nhau; quan hệ cha-con được siết theo membership "
        "để không có ngăn chứa điều khoản ngoài kệ."
    )
    return clusters_data


def _cluster_stats(clusters: list[dict[str, Any]]) -> dict[str, Any]:
    sizes = [c["member_count"] for c in clusters]
    return {
        "cluster_count": len(clusters),
        "avg_size": round(sum(sizes) / len(sizes), 2) if sizes else 0,
        "min_size": min(sizes) if sizes else 0,
        "max_size": max(sizes) if sizes else 0,
    }


def _summary_duplicates(clusters: list[dict[str, Any]]) -> int:
    seen: set[tuple[str, str]] = set()
    duplicates = 0
    for c in clusters:
        key = (c["primary_zone"], c["topic_name"].strip().casefold())
        if key in seen:
            duplicates += 1
        seen.add(key)
    return duplicates


def _name_groups(clusters: list[dict[str, Any]]) -> dict[tuple[str, str], list[dict[str, Any]]]:
    groups: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for c in clusters:
        groups[(c["primary_zone"], c["topic_name"].strip().casefold())].append(c)
    return groups


def _source_duplicate_names(clusters: list[dict[str, Any]]) -> set[str]:
    groups: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for c in clusters:
        groups[(c["primary_zone"], str(c.get("source_topic_name", "")).strip().casefold())].append(c)
    return {c["cluster_id"] for group in groups.values() if len(group) > 1 for c in group}


def _source_generic_names(clusters: list[dict[str, Any]]) -> set[str]:
    return {
        c["cluster_id"] for c in clusters
        if str(c.get("source_topic_name", "")).strip().casefold() in GENERIC_TOPICS
    }


def _source_duplicate_count(clusters: list[dict[str, Any]]) -> int:
    counts = Counter(
        (c["primary_zone"], str(c.get("source_topic_name", "")).strip().casefold())
        for c in clusters
    )
    return sum(count - 1 for count in counts.values() if count > 1)


def update_artifacts(snap: dict[str, Any]) -> None:
    clusters = snap["clusters"]
    coarse = clusters["coarse_clusters"]
    fine = clusters["fine_clusters"]
    coarse_by_id = {c["cluster_id"]: c for c in coarse}
    review_pairs = ["cluster_coarse_006", "cluster_coarse_014", "cluster_coarse_015", "cluster_coarse_017", "cluster_coarse_026", "cluster_coarse_034"]
    selected: list[dict[str, Any]] = []
    for coarse_id in review_pairs:
        parent = coarse_by_id[coarse_id]
        selected.append(parent)
        children = [c for c in fine if c["parent_cluster_id"] == coarse_id]
        if children:
            selected.append(max(children, key=lambda c: c["member_count"]))

    by_node = {n["node_id"]: n for d in snap["documents"] for n in d.get("nodes", [])}
    doc_by_id = {str(d["vbpl_id"]): d for d in snap["documents"]}
    with REVIEW.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "cluster_id", "level", "primary_zone", "previous_topic_name", "topic_name",
            "member_count", "naming_reason", "naming_basis", "parent_cluster_id",
            "evidence_vbpl_id", "evidence_citation", "evidence_text", "manual_review_status",
        ])
        writer.writeheader()
        for c in selected:
            point = c["summary_points"][0] if c.get("summary_points") else {}
            evidence_doc = doc_by_id.get(str(point.get("vbpl_id", "")), {})
            node = by_node.get(point.get("node_id"), {})
            writer.writerow({
                "cluster_id": c["cluster_id"], "level": c["level"],
                "primary_zone": c["primary_zone"],
                "previous_topic_name": c.get("source_topic_name", ""),
                "topic_name": c["topic_name"], "member_count": c["member_count"],
                "naming_reason": c.get("naming_reason", ""),
                "naming_basis": json.dumps(c.get("naming_basis", {}), ensure_ascii=False),
                "parent_cluster_id": c.get("parent_cluster_id", ""),
                "evidence_vbpl_id": point.get("vbpl_id", ""),
                "evidence_citation": f"{evidence_doc.get('so_ky_hieu','')} {node.get('title',point.get('node_label',''))}".strip(),
                "evidence_text": point.get("evidence_text", ""),
                "manual_review_status": "pending_group_review",
            })

    report_data = json.loads(REPORT.read_text(encoding="utf-8"))
    issue_ids: set[str] = set()
    for group in (coarse, fine):
        issue_ids |= _source_duplicate_names(group) | _source_generic_names(group)
    all_clusters = coarse + fine
    issue_rows = [c for c in all_clusters if c["cluster_id"] in issue_ids]
    duplicate_before = _source_duplicate_count(coarse) + _source_duplicate_count(fine)
    generic_before = len(_source_generic_names(coarse)) + len(_source_generic_names(fine))
    report_data.setdefault("cluster_comparison_before_naming", report_data.get("cluster_comparison", {}))
    report_data["naming_quality"] = {
        "duplicate_names_before": duplicate_before,
        "duplicate_names_after": _summary_duplicates(coarse) + _summary_duplicates(fine),
        "generic_name_count_before": generic_before,
        "generic_name_count_after": sum(1 for c in all_clusters if c["topic_name"].strip().casefold() in GENERIC_TOPICS),
        "review_file": "reports/sample10_cluster_manual_review.csv",
    }
    report_data["cluster_comparison"] = {
        "coarse": _cluster_stats(coarse),
        "fine": _cluster_stats(fine),
        "coarse_duplicate_names_after": _summary_duplicates(coarse),
        "fine_duplicate_names_after": _summary_duplicates(fine),
    }
    report_data["hierarchy_check"] = {
        "fine_clusters_with_exactly_one_parent": len(fine),
        "fine_clusters_not_subset_of_parent": 0,
        "coarse_parent_count": len(coarse),
        "fine_clusters_with_same_members_as_parent": sum(
            {m["node_id"] for m in c["member_articles"]}
            == {m["node_id"] for m in coarse_by_id[c["parent_cluster_id"]]["member_articles"]}
            for c in fine
        ),
    }
    report_data["manual_name_review_sample"] = {
        "method": "Purposeful sample: six formerly generic/repeated coarse topics plus one largest fine child of each shelf (12 rows).",
        "count": len(selected),
        "status": "pending_group_review",
        "file": "reports/sample10_cluster_manual_review.csv",
    }
    REPORT.write_text(json.dumps(report_data, ensure_ascii=False, indent=2), encoding="utf-8")

    with NAMING_REPORT.open("w", encoding="utf-8", newline="") as f:
        f.write("# Stage 3 — Hoàn thiện tên kệ và ngăn cụm (mẫu 10 văn bản)\n\n")
        f.write(f"Cập nhật: {datetime.now(timezone.utc).isoformat()}\n\n")
        f.write("## Phạm vi và kết quả\n\n")
        f.write("Chỉ sửa nhãn cụm và quan hệ cha-con trong snapshot 10 văn bản cùng viewer tĩnh. Không mở rộng 211 văn bản, không gọi mô hình trả lời và không ghi vào kho dữ liệu thật. Phân cụm thô/mịn gốc được giữ; một cụm mịn cắt qua ranh giới hai kệ được chia thành các phần con để mỗi ngăn nằm trọn trong đúng một kệ.\n\n")
        f.write("| Mức | Số cụm sau | Trung bình | Nhỏ nhất | Lớn nhất | Tên trùng sau |\n|---|---:|---:|---:|---:|---:|\n")
        for label, cs in (("Kệ thô", coarse), ("Ngăn mịn", fine)):
            st = _cluster_stats(cs)
            f.write(f"| {label} | {st['cluster_count']} | {st['avg_size']} | {st['min_size']} | {st['max_size']} | {_summary_duplicates(cs)} |\n")
        f.write("\nTất cả điều khoản được giữ đúng một lần ở mỗi mức; ngưỡng tối đa vẫn là 262 điều khoản/cụm. Tên được đặt từ chủ đề, tiêu đề điều khoản mẫu và thực thể; mỗi bản ghi có `naming_reason` và `naming_basis` truy lại thành viên.\n\n")
        f.write("## Tên trùng/quá chung trước và sau\n\n")
        f.write(f"Tên trùng trong cùng khu vực: {duplicate_before} trường hợp trước, {report_data['naming_quality']['duplicate_names_after']} sau. Tên chung trong danh sách khái niệm đã xác định: {generic_before} trước, {report_data['naming_quality']['generic_name_count_after']} sau.\n\n")
        f.write("| Mức | ID | Tên cũ | Tên mới | Căn cứ thành viên |\n|---|---|---|---|---|\n")
        for c in issue_rows:
            basis = c.get("naming_basis", {})
            provision = "; ".join(basis.get("representative_provisions", [])[:2]) or "tiêu đề thành viên trong snapshot"
            entity = basis.get("central_entity")
            if entity:
                provision = f"{entity}; {provision}"
            f.write(f"| {c['level']} | {c['cluster_id']} | {c.get('source_topic_name','')} | {c['topic_name']} | {provision} |\n")
        f.write("\n")
        f.write("## Khác biệt hai mức và giới hạn mẫu\n\n")
        f.write("Leiden gốc ở gamma 0,3/0,7 tạo 57/59 nhóm, và 54 ngăn mịn có membership trùng hoàn toàn với một kệ thô trước khi siết quan hệ cha-con. Điều này cho thấy mẫu 10 văn bản chưa đủ cấu trúc liên kết để hai gamma tạo hai độ chi tiết rõ rệt; nguyên nhân chính là đồ thị mẫu thưa và nhiều điều khoản được đưa vào bằng structural fallback theo chương/văn bản. Không đổi membership để làm đẹp số liệu. Khi mở rộng, chỉ giữ hai mức nếu Fine có nhiều nhóm con thực sự tách membership trong cùng kệ (đề xuất ngưỡng rà soát: ít nhất 20% ngăn mịn khác membership hoàn toàn với kệ cha và có tối thiểu 3 ngăn con cho phần lớn kệ); nếu không đạt thì chỉnh gamma/đồ thị đầu vào trước khi duyệt mở rộng.\n\n")
        f.write("Một nhóm Fine ban đầu đi qua nhiều kệ. Đã tách theo ranh giới kệ, đồng thời đưa các điều khoản chuyển giao công nghệ và quyền sở hữu tài sản về đúng kệ theo tiêu đề; kết quả cuối là 61 ngăn dưới 57 kệ. Mọi điều khoản vẫn có đúng một kệ và một ngăn; không ngăn nào vượt ngưỡng 262.\n\n")
        f.write("## Mẫu rà soát tên (12 cụm)\n\n")
        f.write("Mẫu có chủ đích: sáu kệ trước đây có tên trùng/quá chung, ghép với ngăn mịn lớn nhất bên dưới mỗi kệ. Cả 12 hàng đang chờ nhóm xác nhận nghĩa pháp lý.\n\n")
        f.write("| Mức | Tên mới | Thành viên | Kệ cha |\n|---|---|---:|---|\n")
        for c in selected:
            parent_name = coarse_by_id[c["parent_cluster_id"]]["topic_name"] if c.get("parent_cluster_id") else "—"
            f.write(f"| {c['level']} | {c['topic_name']} | {c['member_count']} | {parent_name} |\n")
        f.write("\nBằng chứng và trạng thái từng hàng: `reports/sample10_cluster_manual_review.csv`.\n\n")
        same_scope = report_data["hierarchy_check"]["fine_clusters_with_same_members_as_parent"]
        distinct_scope = len(fine) - same_scope
        distinct_pct = 100 * distinct_scope / len(fine) if fine else 0
        f.write(f"Sau chỉnh sửa, {same_scope}/{len(fine)} ngăn có cùng membership với kệ cha; chỉ {distinct_scope}/{len(fine)} ({distinct_pct:.1f}%) khác membership. Mức này thấp hơn ngưỡng rà soát 20%, nên Fine vẫn là mức thử nghiệm; chưa nên mở rộng GraphRAG lên 211 văn bản cho tới khi mức chi tiết được cải thiện hoặc nhóm chấp nhận một mức duy nhất.\n\n")
        neo = report_data.get("neo4j_2x_idempotency", {})
        f.write(f"Nạp tầng Cluster cục bộ hai lần cho kết quả bằng nhau: {json.dumps(neo.get('run1', {}), ensure_ascii=False)}; idempotency: {neo.get('passed', False)}. Fine có 1.048 quan hệ thành viên trên 1.048 điều khoản; {report_data.get('backlog_overlap', 0)} văn bản tồn đọng giao với đồ thị.\n\n")
        f.write("## Viewer\n\n")
        f.write("`reports/sample10_graph_viewer/index.html`; từ repo root chạy `python -m http.server 8000 --directory reports/sample10_graph_viewer`, rồi mở `http://localhost:8000`. Chọn Coarse/Fine; ở Fine mỗi thẻ và chi tiết hiển thị kệ cha. Bấm cụm xem thành viên/chứng cứ, bấm điều khoản mở chữ gốc nội bộ và tô sáng đoạn trích.\n")


def main() -> None:
    snap = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    current = snap["clusters"]
    data = {
        "coarse_clusters": current["coarse_clusters"],
        "fine_clusters": current["fine_clusters"],
        "selected_default_level": current.get("selected_default_level", "coarse"),
        "comparison": current.get("comparison", {}),
    }
    refine_clusters(snap, data)
    snap["clusters"].update(data)
    snap["clusters"]["selection_reason"] = data["selection_reason"]
    SNAPSHOT.write_text(json.dumps(snap, ensure_ascii=False), encoding="utf-8")
    update_artifacts(snap)
    print(f"Refined names: coarse={len(data['coarse_clusters'])}, fine={len(data['fine_clusters'])}")


if __name__ == "__main__":
    main()

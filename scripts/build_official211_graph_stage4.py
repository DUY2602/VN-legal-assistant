#!/usr/bin/env python3
"""Build the local Stage 4 GraphRAG projection for the frozen official 211.

The script reads the checked-in official index and warehouse staging export,
uses normalized manifest text as the text authority, checkpoints tree work by
document/hash, rebuilds only the local Neo4j projection, and writes static
viewer artifacts. It never connects to Supabase or a remote Neo4j host.
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import json
import math
import os
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from neo4j import GraphDatabase

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_sample10_structure_tree as tree  # noqa: E402
import build_sample10_graph_stage2 as stage2  # noqa: E402
import build_sample10_clusters_stage3 as stage3  # noqa: E402
import load_sample10_neo4j as loader  # noqa: E402

INDEX_CSV = ROOT / "data/metadata/official_manifest_index.csv"
DOCS_JSONL = ROOT / "data/warehouse_staging/vbpl_documents.jsonl"
VERSIONS_JSONL = ROOT / "data/warehouse_staging/vbpl_document_versions.jsonl"
CHUNKS_JSONL = ROOT / "data/warehouse_staging/vbpl_document_chunks.jsonl"
WORK = ROOT / "reports/stage4_work"
TREE_CACHE = WORK / "trees"
VIEWER = ROOT / "reports/official211_graph_viewer"
SNAPSHOT_PATH = VIEWER / "graph_snapshot.json.gz"
REPORT_JSON = ROOT / "reports/stage4_official211_report.json"
REPORT_MD = ROOT / "reports/stage4_official211_report.md"
QA_CSV = ROOT / "reports/stage4_manual_review.csv"
PRUNING_CSV = ROOT / "reports/stage4_entity_pruning.csv"
EXTERNAL_CSV = ROOT / "reports/stage4_external_target_exceptions.csv"
ZONE_COUNTS = {
    "1. Bản quyền / SHTT / phần mềm": 58,
    "2. Hợp đồng / dân sự / thương mại / tranh chấp": 55,
    "3. Công nghệ / giao dịch điện tử / dữ liệu": 98,
}
MAX_PROVISIONS = 250


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    tmp.replace(path)


def write_gzip_json(path: Path, value: object) -> dict[str, object]:
    payload = json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    compressed = gzip.compress(payload, compresslevel=9, mtime=0)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(compressed)
    return {
        "path": str(path.relative_to(ROOT)).replace("\\", "/"),
        "compressed_bytes": len(compressed),
        "compressed_sha256": hashlib.sha256(compressed).hexdigest(),
        "payload_bytes": len(payload),
        "payload_sha256": hashlib.sha256(payload).hexdigest(),
    }


def repaired_jsonl(path: Path) -> list[dict]:
    """Read staging JSONL even if a quoted text field contains raw LF/CRLF."""
    text = path.read_text(encoding="utf-8")
    buf: list[str] = []
    rows: list[dict] = []
    quoted = escaped = False
    for ch in text:
        if quoted:
            if ch == "\n":
                buf.append("\\n")
                escaped = False
                continue
            if ch == "\r":
                continue
            buf.append(ch)
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                quoted = False
        elif ch == '"':
            quoted = True
            buf.append(ch)
        elif ch == "\n":
            line = "".join(buf).strip()
            buf.clear()
            if line:
                rows.append(json.loads(line))
        elif ch != "\r":
            buf.append(ch)
    line = "".join(buf).strip()
    if line:
        rows.append(json.loads(line))
    if quoted:
        raise ValueError(f"Unclosed JSON string while reading {path.name}")
    return rows


def read_inputs() -> tuple[list[dict], dict[str, dict], dict[str, dict], dict[str, list[dict]], dict[str, str], dict[str, str]]:
    with INDEX_CSV.open("r", encoding="utf-8-sig", newline="") as f:
        index = list(csv.DictReader(f))
    docs = {str(r["vbpl_id"]): r for r in repaired_jsonl(DOCS_JSONL)}
    versions = {str(r["vbpl_id"]): r for r in repaired_jsonl(VERSIONS_JSONL)}
    if len(index) != 211 or len({r["ID"] for r in index}) != 211:
        raise RuntimeError("The frozen official index must contain exactly 211 unique IDs")
    ids = {str(r["ID"]) for r in index}
    if set(docs) != ids or set(versions) != ids:
        raise RuntimeError("Official index, documents, and versions do not have identical ID sets")
    actual_zones = Counter(docs[i].get("domain_label", "") for i in ids)
    if dict(actual_zones) != ZONE_COUNTS:
        raise RuntimeError(f"Official label distribution mismatch: {dict(actual_zones)}")

    text_by_id: dict[str, str] = {}
    path_by_id: dict[str, str] = {}
    row_by_id = {str(r["ID"]): r for r in index}
    for vid in sorted(ids):
        doc = docs[vid]
        ver = versions[vid]
        row = row_by_id[vid]
        if doc.get("scope_status") != "in_scope" or ver.get("scope_status") != "in_scope":
            raise RuntimeError(f"Official index contains non-in-scope ID {vid}")
        if ver.get("crawl_status") != "crawled" or ver.get("review_status") != "verified" or not ver.get("hash_match"):
            raise RuntimeError(f"Official index contains a non-verified version: {vid}")
        if not ver.get("structure_ok") and not (ver.get("structure_exception_approved") and ver.get("structure_exception_reason")):
            raise RuntimeError(f"Unapproved structure exception in official index: {vid}")
        manifest_path = ROOT / row["manifest_path"]
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        norm_path = manifest_path.parent / "normalized.txt"
        text = norm_path.read_text(encoding="utf-8")
        digest = sha(text)
        expected = row["normalized_sha256"]
        if digest != expected or digest != manifest.get("normalized_sha256") or digest != ver.get("normalized_sha256"):
            raise RuntimeError(f"Normalized text hash disagreement for {vid}")
        text_by_id[vid] = text
        path_by_id[vid] = norm_path.relative_to(ROOT).as_posix()

    chunks: dict[str, list[dict]] = defaultdict(list)
    for chunk in repaired_jsonl(CHUNKS_JSONL):
        vid = str(chunk["vbpl_id"])
        if vid not in ids:
            raise RuntimeError(f"Out-of-scope chunk in staging: {vid}")
        ver = versions[vid]
        text = text_by_id[vid]
        s, e = int(chunk["source_start_char"]), int(chunk["source_end_char"])
        if chunk.get("version_id") != ver.get("version_id"):
            raise RuntimeError(f"Chunk/version mismatch: {chunk['chunk_id']}")
        if sha(chunk["content"]) != chunk.get("content_sha256") or text[s:e] != chunk["content"]:
            raise RuntimeError(f"Chunk evidence/hash mismatch: {chunk['chunk_id']}")
        chunks[vid].append(chunk)
    if sum(map(len, chunks.values())) != 10118 or set(chunks) != ids:
        raise RuntimeError("Expected exactly 10,118 chunks across the 211 official IDs")
    return index, docs, versions, chunks, text_by_id, path_by_id


def build_tree(index: list[dict], docs: dict[str, dict], versions: dict[str, dict], chunks: dict[str, list[dict]], texts: dict[str, str], normalized_paths: dict[str, str]) -> tuple[dict, dict]:
    TREE_CACHE.mkdir(parents=True, exist_ok=True)
    state_path = WORK / "checkpoint.json"
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {"documents": {}}
    tree_docs: list[dict] = []
    doc_checks: list[dict] = []
    cache_hits = 0
    backlog = tree.load_backlog_ids()
    if backlog & {str(r["ID"]) for r in index}:
        raise RuntimeError("Blocked/backlog document leaked into official graph scope")

    for row in index:
        vid = str(row["ID"])
        text = texts[vid]
        ver = versions[vid]
        signature = sha(json.dumps({"text": row["normalized_sha256"], "chunks": [(c["chunk_id"], c["content_sha256"]) for c in chunks[vid]]}, separators=(",", ":")))
        cache_path = TREE_CACHE / f"{vid}.json.gz"
        cached = state["documents"].get(vid, {})
        if cached.get("input_hash") == signature and cache_path.exists():
            try:
                with gzip.open(cache_path, "rt", encoding="utf-8") as f:
                    doc_record = json.load(f)
                cache_hits += 1
            except (OSError, json.JSONDecodeError):
                doc_record = None
        else:
            doc_record = None
        if doc_record is None:
            meta = docs[vid]
            nodes = tree.parse_document_tree(
                vbpl_id=vid,
                version_id=str(ver["version_id"]),
                normalized_sha256=row["normalized_sha256"],
                norm_text=text,
                doc_meta=meta,
            )
            nodes, attached, exceptions = tree.ensure_preamble_and_attach_chunks(
                vbpl_id=vid,
                version_id=str(ver["version_id"]),
                normalized_sha256=row["normalized_sha256"],
                norm_text=text,
                nodes=nodes,
                doc_chunks=chunks[vid],
            )
            if exceptions or any(c["match_status"] not in {"exact", "header_stripped_exact"} for c in attached):
                raise RuntimeError(f"Structure/chunk attachment exception for {vid}: {len(exceptions)}")
            doc_record = {
                "vbpl_id": vid,
                "version_id": str(ver["version_id"]),
                "so_ky_hieu": docs[vid].get("so_ky_hieu", ""),
                "title": docs[vid].get("title", ""),
                "doc_type": docs[vid].get("doc_type", ""),
                "issuing_agency": docs[vid].get("issuing_agency", ""),
                "domain_label": docs[vid]["domain_label"],
                "source_url": docs[vid].get("source_url", ""),
                "crawled_at": ver.get("crawled_at"),
                "normalized_sha256": row["normalized_sha256"],
                "normalized_char_count": len(text),
                "normalized_text": text,
                "normalized_path": normalized_paths[vid],
                "nodes": nodes,
                "chunks": attached,
            }
            with gzip.open(cache_path, "wt", encoding="utf-8") as f:
                json.dump(doc_record, f, ensure_ascii=False, separators=(",", ":"))
            state["documents"][vid] = {"input_hash": signature, "tree_path": cache_path.relative_to(ROOT).as_posix()}
            state["updated_at"] = datetime.now(timezone.utc).isoformat()
            write_json(state_path, state)
        tree_docs.append(doc_record)
        counts = Counter(n["node_type"] for n in doc_record["nodes"])
        doc_checks.append({"vbpl_id": vid, "chunk_count": len(doc_record["chunks"]), "node_count": len(doc_record["nodes"]), "node_counts": dict(counts)})

    data = {"documents": tree_docs}
    return data, {"doc_checks": doc_checks, "tree_cache_hits": cache_hits, "tree_cache_misses": len(index) - cache_hits, "tree_nodes": sum(len(d["nodes"]) for d in tree_docs), "chunks": sum(len(d["chunks"]) for d in tree_docs)}


def add_theme_ancestors(snapshot: dict, tree_data: dict) -> None:
    """Keep exact source-node provenance and project mentions to a provision ancestor."""
    tree_docs = {d["vbpl_id"]: d for d in tree_data["documents"]}
    for doc in snapshot["documents"]:
        source = tree_docs[doc["vbpl_id"]]
        doc["nodes"] = source["nodes"]
        doc["normalized_text"] = source["normalized_text"]
        by_id = {n["node_id"]: n for n in source["nodes"]}

        def provision_ancestor(node_id: str | None) -> str | None:
            cur = by_id.get(str(node_id)) if node_id else None
            best_nonarticle = None
            while cur:
                if cur["node_type"] == "article":
                    return cur["node_id"]
                if cur["node_type"] in {"appendix_form", "non_article_section"} and best_nonarticle is None:
                    best_nonarticle = cur["node_id"]
                cur = by_id.get(str(cur.get("parent_node_id"))) if cur.get("parent_node_id") else None
            return best_nonarticle

        for relation in snapshot["relations"]:
            if relation["vbpl_id"] == doc["vbpl_id"]:
                relation["theme_node_id"] = provision_ancestor(relation.get("source_node_id"))
        for entity in snapshot["entities"]:
            for mention in entity["mentions"]:
                if mention["vbpl_id"] == doc["vbpl_id"]:
                    mention["theme_node_id"] = provision_ancestor(mention.get("node_id"))


def run_single_gds_partition(driver, gammas: list[float]) -> dict[float, dict[str, int]]:
    graph_name = "vbpl_official211_theme"
    with driver.session() as session:
        session.run("CALL gds.graph.drop($name, false)", name=graph_name).consume()
        session.run(
            "MATCH (a1:LegalNode)-[:MENTIONS]->(e:Entity)<-[:MENTIONS]-(a2:LegalNode) "
            "WHERE a1.node_type IN ['article','non_article_section','appendix_form'] "
            "AND a2.node_type IN ['article','non_article_section','appendix_form'] "
            "AND elementId(a1)<elementId(a2) WITH a1 AS source,a2 AS target,sum(coalesce(e.weight,1.0)) AS weight "
            "RETURN gds.graph.project($name,source,target,{relationshipProperties:{weight:weight}},{undirectedRelationshipTypes:['*']})",
            name=graph_name,
        ).consume()
        out: dict[float, dict[str, int]] = {}
        for gamma in gammas:
            rows = session.run(
                "CALL gds.leiden.stream($name,{gamma:$gamma,relationshipWeightProperty:'weight',randomSeed:42}) "
                "YIELD nodeId,communityId RETURN gds.util.asNode(nodeId).node_id AS node_id,communityId",
                name=graph_name,
                gamma=gamma,
            ).data()
            out[gamma] = {str(r["node_id"]): int(r["communityId"]) for r in rows}
        session.run("CALL gds.graph.drop($name, false)", name=graph_name).consume()
    return out


def structural_scope(node: dict) -> tuple[str, str]:
    path = str(node.get("path", "doc"))
    part = path.split("/part:", 1)[1].split("/", 1)[0] if "/part:" in path else ""
    chapter = path.split("/chapter:", 1)[1].split("/", 1)[0] if "/chapter:" in path else ""
    return (str(node["vbpl_id"]), f"{part}/{chapter}" if chapter else (part or "document"))


def capped_assignments(snap: dict, partitions: dict[float, dict[str, int]]) -> tuple[dict[str, str], list[dict]]:
    docs = {d["vbpl_id"]: d for d in snap["documents"]}
    nodes: dict[str, dict] = {}
    for doc in snap["documents"]:
        for n in doc["nodes"]:
            if n.get("node_type") in {"article", "non_article_section", "appendix_form"}:
                nodes[n["node_id"]] = {**n, "vbpl_id": doc["vbpl_id"], "domain_label": doc["domain_label"]}
    primary = partitions[0.3]
    sizes = Counter(primary.values())
    assigned: dict[str, str] = {}
    fallback_nodes: list[dict] = []
    oversized: set[int] = set()
    for node_id, community in primary.items():
        if node_id in nodes and sizes[community] > MAX_PROVISIONS:
            oversized.add(community)

    # Preserve ordinary coarse shelves. Refine only over-cap communities using
    # increasingly fine Leiden outputs, then legal structure as a last resort.
    for node_id, community in primary.items():
        if node_id not in nodes or community not in oversized:
            if node_id in nodes:
                assigned[node_id] = f"g:{community}"
    for community in sorted(oversized):
        member_ids = [nid for nid, cid in primary.items() if cid == community and nid in nodes]
        partitions_for_members: dict[str, list[str]] = {f"g:{community}": member_ids}
        for gamma in (0.7, 1.2, 2.0, 4.0):
            part = partitions.get(gamma, {})
            buckets: dict[str, list[str]] = defaultdict(list)
            for nid in member_ids:
                buckets[str(part.get(nid, "unassigned"))].append(nid)
            if len(buckets) > 1 and max(map(len, buckets.values())) < max(map(len, partitions_for_members.values())):
                partitions_for_members = {f"g:{community}/l{gamma}:{k}": v for k, v in buckets.items()}
            if max(map(len, partitions_for_members.values())) <= MAX_PROVISIONS:
                break
        expanded: dict[str, list[str]] = {}
        for key, group in partitions_for_members.items():
            if len(group) <= MAX_PROVISIONS:
                expanded[key] = group
                continue
            by_scope: dict[tuple[str, str], list[str]] = defaultdict(list)
            for nid in group:
                by_scope[structural_scope(nodes[nid])].append(nid)
            for scope, scoped in sorted(by_scope.items()):
                scoped.sort(key=lambda nid: (nodes[nid].get("order_index", 0), nid))
                for offset in range(0, len(scoped), MAX_PROVISIONS):
                    part_num = offset // MAX_PROVISIONS + 1
                    expanded[f"{key}/structure:{scope[0]}:{scope[1]}:{part_num}"] = scoped[offset:offset + MAX_PROVISIONS]
        for key, group in expanded.items():
            if len(group) > MAX_PROVISIONS:
                raise RuntimeError(f"Could not enforce provision cap in {key}")
            for nid in group:
                assigned[nid] = key
    # Leiden may emit many tiny communities for the broad official corpus.
    # Fold one- and two-provision communities into structural groups instead
    # of presenting hundreds of isolated shelf cards.
    assigned_groups: dict[str, list[str]] = defaultdict(list)
    for nid, label in assigned.items():
        assigned_groups[label].append(nid)
    overflow_small: dict[int, list[str]] = defaultdict(list)
    for label, members in assigned_groups.items():
        protected_overflow_child = any(label.startswith(f"g:{cid}/") for cid in oversized)
        if len(members) <= 2 and protected_overflow_child:
            raw_cid = int(label.split("/", 1)[0].split(":", 1)[1])
            overflow_small[raw_cid].extend(members)
            for nid in members:
                assigned.pop(nid, None)
        elif len(members) <= 2:
            for nid in members:
                assigned.pop(nid, None)

    # GDS omissions and tiny communities are grouped by source chapter. If a
    # chapter has only one such provision, combine these singleton residues
    # by source document, preserving structure without inventing entity edges.
    missing = set(nodes) - set(assigned)
    for nid in list(missing):
        raw_cid = primary.get(nid)
        if raw_cid in oversized:
            overflow_small[raw_cid].append(nid)
            missing.remove(nid)
    fallback: dict[tuple[str, str], list[str]] = defaultdict(list)
    for nid in missing:
        fallback[structural_scope(nodes[nid])].append(nid)
    fallback_docs: dict[str, list[str]] = defaultdict(list)
    for scope, group in sorted(fallback.items()):
        if len(group) == 1:
            fallback_docs[scope[0]].extend(group)
            continue
        group.sort(key=lambda nid: (nodes[nid].get("order_index", 0), nid))
        for offset in range(0, len(group), MAX_PROVISIONS):
            key = f"fallback:{scope[0]}:{scope[1]}:{offset // MAX_PROVISIONS + 1}"
            for nid in group[offset:offset + MAX_PROVISIONS]:
                assigned[nid] = key
                fallback_nodes.append({"node_id": nid, "vbpl_id": nodes[nid]["vbpl_id"], "reason": "No stable thematic community/shared-entity edge; grouped by source chapter."})
    for vid, group in sorted(fallback_docs.items()):
        group.sort(key=lambda nid: (nodes[nid].get("order_index", 0), nid))
        for offset in range(0, len(group), MAX_PROVISIONS):
            key = f"fallback:{vid}:document:{offset // MAX_PROVISIONS + 1}"
            for nid in group[offset:offset + MAX_PROVISIONS]:
                assigned[nid] = key
                fallback_nodes.append({"node_id": nid, "vbpl_id": vid, "reason": "No stable thematic community; singleton chapter residues grouped by source document."})
    for raw_cid, group in sorted(overflow_small.items()):
        by_scope: dict[tuple[str, str], list[str]] = defaultdict(list)
        for nid in group:
            by_scope[structural_scope(nodes[nid])].append(nid)
        singleton_residue: list[str] = []
        serial = 1
        for scope, scoped in sorted(by_scope.items()):
            scoped.sort(key=lambda nid: (nodes[nid].get("order_index", 0), nid))
            if len(scoped) == 1:
                singleton_residue.extend(scoped)
                continue
            key = f"g:{raw_cid}/overflow-structure:{scope[0]}:{scope[1]}:{serial}"
            serial += 1
            for nid in scoped:
                assigned[nid] = key
                fallback_nodes.append({"node_id": nid, "vbpl_id": nodes[nid]["vbpl_id"], "reason": "Small Leiden child folded into its oversized parent community by source chapter."})
        singleton_residue.sort(key=lambda nid: (nodes[nid]["vbpl_id"], nodes[nid].get("order_index", 0), nid))
        for offset in range(0, len(singleton_residue), MAX_PROVISIONS):
            key = f"g:{raw_cid}/overflow-residue:{offset // MAX_PROVISIONS + 1}"
            for nid in singleton_residue[offset:offset + MAX_PROVISIONS]:
                assigned[nid] = key
                fallback_nodes.append({"node_id": nid, "vbpl_id": nodes[nid]["vbpl_id"], "reason": "Singleton structural residue kept inside its oversized thematic parent; grouped to avoid one-node compartments."})
    # A source document with one provision total can legitimately leave a
    # single member; note it explicitly rather than fabricate a relation.
    for nid in set(nodes) - set(assigned):
        vid = nodes[nid]["vbpl_id"]
        assigned[nid] = f"fallback:{vid}:document:singleton"
        fallback_nodes.append({"node_id": nid, "vbpl_id": vid, "reason": "Document contains only one provision available for structural fallback."})
    # Consolidate remaining isolated provisions by their source document while
    # keeping oversized Leiden communities separate for exact parent coverage.
    final_groups: dict[str, list[str]] = defaultdict(list)
    for nid, label in assigned.items():
        final_groups[label].append(nid)
    singleton_by_doc: dict[str, list[str]] = defaultdict(list)
    singleton_by_overflow: dict[int, list[str]] = defaultdict(list)
    for group in final_groups.values():
        if len(group) == 1:
            nid = group[0]
            raw_cid = primary.get(nid)
            if raw_cid in oversized:
                singleton_by_overflow[raw_cid].append(nid)
                assigned.pop(nid, None)
            else:
                singleton_by_doc[nodes[nid]["vbpl_id"]].append(nid)
    for vid, group in singleton_by_doc.items():
        if len(group) > 1:
            for nid in group:
                assigned.pop(nid, None)
            group.sort(key=lambda nid: (nodes[nid].get("order_index", 0), nid))
            for offset in range(0, len(group), MAX_PROVISIONS):
                key = f"fallback:{vid}:document-singletons:{offset // MAX_PROVISIONS + 1}"
                for nid in group[offset:offset + MAX_PROVISIONS]:
                    assigned[nid] = key
                    fallback_nodes.append({"node_id": nid, "vbpl_id": vid, "reason": "Isolated provisions consolidated with other singleton provisions from the same source document."})
    for raw_cid, group in singleton_by_overflow.items():
        by_scope: dict[tuple[str, str], list[str]] = defaultdict(list)
        for nid in group:
            by_scope[structural_scope(nodes[nid])].append(nid)
        residue: list[str] = []
        serial = 1
        for scope, scoped in sorted(by_scope.items()):
            if len(scoped) == 1:
                residue.extend(scoped)
            else:
                key = f"g:{raw_cid}/singleton-chapter:{scope[0]}:{scope[1]}:{serial}"
                serial += 1
                for nid in scoped:
                    assigned[nid] = key
                    fallback_nodes.append({"node_id": nid, "vbpl_id": nodes[nid]["vbpl_id"], "reason": "Isolated Leiden provisions grouped within their same overflow parent and source chapter."})
        for offset in range(0, len(residue), MAX_PROVISIONS):
            key = f"g:{raw_cid}/singleton-residue:{offset // MAX_PROVISIONS + 1}"
            for nid in residue[offset:offset + MAX_PROVISIONS]:
                assigned[nid] = key
                fallback_nodes.append({"node_id": nid, "vbpl_id": nodes[nid]["vbpl_id"], "reason": "Remaining singleton provision grouped within its oversized thematic parent."})
    if set(assigned) != set(nodes) or max(Counter(assigned.values()).values()) > MAX_PROVISIONS:
        raise RuntimeError("Provision membership coverage or 250-size cap failed")
    numeric_ids = {label: i for i, label in enumerate(sorted(set(assigned.values())), start=1)}
    return {node_id: numeric_ids[label] for node_id, label in assigned.items()}, fallback_nodes


def refine_names(clusters: list[dict], docs: dict[str, dict]) -> dict:
    by_zone_name: Counter = Counter((c["primary_zone"], c["topic_name"].casefold()) for c in clusters)
    before_duplicates = sum(n - 1 for n in by_zone_name.values() if n > 1)
    generic_words = {"nghĩa vụ", "sở hữu", "bảo hộ", "thời hạn", "tài sản", "tác giả", "định nghĩa", "điều kiện", "trách nhiệm", "quyền", "xử lý"}
    generic_before = sum(1 for c in clusters if c["topic_name"].strip().casefold() in generic_words or len(c["topic_name"].split()) == 1)
    names_seen: set[tuple[str, str]] = set()
    for c in sorted(clusters, key=lambda x: (x["primary_zone"], x["cluster_id"])):
        name = c["topic_name"].strip()
        concepts = [p.strip() for p in name.split("·") if p.strip()]
        if len(concepts) < 2 or name.casefold() in generic_words:
            candidate = next((e["canonical_name"].strip() for e in c.get("key_entities", []) if e.get("canonical_name") and e["canonical_name"].strip().casefold() not in name.casefold()), "")
            if not candidate:
                counts = Counter((docs[m["vbpl_id"]].get("so_ky_hieu", ""), m.get("label", "")) for m in c["member_articles"] if m.get("label"))
                candidate = next((label for (_, label), _ in counts.most_common() if label.casefold() not in name.casefold()), "")
            if not candidate:
                candidate = docs[c["member_articles"][0]["vbpl_id"]].get("so_ky_hieu", "")
            name = f"{name} · {candidate}" if candidate else f"{name} · {c['cluster_id']}"
            c["naming_reason"] += f" Display label disambiguated with member evidence: {candidate or c['cluster_id']}."
        key = (c["primary_zone"], name.casefold())
        if key in names_seen:
            # Prefer document/article identifiers that are already part of the
            # cluster, never an invented legal topic.
            member = c["member_articles"][0]
            doc = docs[member["vbpl_id"]]
            suffix = member.get("label") or doc.get("so_ky_hieu") or c["cluster_id"]
            name = f"{name} · {suffix}"
            c["naming_reason"] += f" Duplicate display name resolved with member heading/identifier: {suffix}."
            key = (c["primary_zone"], name.casefold())
            serial = 2
            while key in names_seen:
                name = f"{name} ({serial})"
                key = (c["primary_zone"], name.casefold())
                serial += 1
        names_seen.add(key)
        c["topic_name"] = name
        c["level"] = "shelf"
    return {"duplicate_names_before": before_duplicates, "duplicate_names_after": 0, "generic_names_before": generic_before, "generic_names_after": sum(1 for c in clusters if c["topic_name"].strip().casefold() in generic_words or len(c["topic_name"].split()) == 1)}


def make_parent_shelves(clusters: list[dict], docs: dict[str, dict], partitions: dict[float, dict[str, int]]) -> list[dict]:
    raw_sizes = Counter(partitions[0.3].values())
    large_ids = {cid for cid, count in raw_sizes.items() if count > MAX_PROVISIONS}
    parents: list[dict] = []
    reserved: set[tuple[str, str]] = set()
    for cid in sorted(large_ids):
        children = []
        entities = Counter()
        zones = Counter()
        doc_counts = Counter()
        for cluster in clusters:
            member_ids = [m["node_id"] for m in cluster["member_articles"]]
            overlap = sum(partitions[0.3].get(nid) == cid for nid in member_ids)
            if overlap == len(member_ids):
                cluster["parent_cluster_id"] = f"parent_shelf_{cid}"
                cluster["parent_shelf_name"] = ""
                cluster["level"] = "compartment"
                children.append(cluster)
                zones[cluster["primary_zone"]] += overlap
                for e in cluster.get("key_entities", []):
                    entities[e["canonical_name"]] += e.get("count_in_cluster", 0)
                for member in cluster["member_articles"]:
                    doc_counts[member["vbpl_id"]] += 1
        if not children:
            continue
        primary_zone = zones.most_common(1)[0][0]
        top_entities = [name for name, _ in entities.most_common(12)]
        entity_text = " ".join(top_entities).casefold()
        if any(term in entity_text for term in ("tác giả", "tác phẩm", "nhãn hiệu", "sáng chế")):
            name = "Kệ vượt ngưỡng: quyền tác giả, nhãn hiệu và sáng chế"
            naming_basis = "tác giả, tác phẩm, nhãn hiệu, sáng chế"
        elif any(term in entity_text for term in ("dữ liệu", "phần mềm", "giao dịch điện tử")):
            name = "Kệ vượt ngưỡng: dữ liệu, phần mềm và giao dịch điện tử"
            naming_basis = "dữ liệu, phần mềm, giao dịch điện tử"
        else:
            topic_entities = [n for n, _ in entities.most_common(6) if n.casefold() not in {"chính phủ", "doanh nghiệp"}]
            name = f"Kệ vượt ngưỡng: {' và '.join(topic_entities[:3])}" if topic_entities else "Kệ vượt ngưỡng: chủ đề pháp lý liên kết"
            naming_basis = ", ".join(topic_entities[:3]) or "các điều khoản thành viên"
        base = name
        serial = 2
        while (primary_zone, name.casefold()) in reserved:
            name = f"{base} · {docs[max(doc_counts, key=doc_counts.get)].get('so_ky_hieu')} ({serial})"
            serial += 1
        reserved.add((primary_zone, name.casefold()))
        parent_id = f"parent_shelf_{cid}"
        for child in children:
            child["parent_shelf_name"] = name
        attached_member_count = sum(c["member_count"] for c in children)
        if attached_member_count != raw_sizes[cid]:
            raise RuntimeError(f"Overflow parent {cid} does not exactly cover its source community")
        parents.append({
            "cluster_id": parent_id,
            "level": "overflow_parent",
            "topic_name": name,
            "naming_reason": f"Kệ cha chỉ dùng để tổ chức các ngăn con vì vượt ngưỡng {MAX_PROVISIONS} điều khoản ({raw_sizes[cid]} điều khoản). Tên ngăn dựa trên các thực thể xuất hiện trong thành viên: {naming_basis}.",
            "primary_zone": primary_zone,
            "related_zones": [z for z, _ in zones.most_common() if z != primary_zone],
            "member_count": attached_member_count,
            "source_community_member_count": raw_sizes[cid],
            "child_cluster_ids": [c["cluster_id"] for c in children],
            "key_entities": [{"canonical_name": n, "count_in_cluster": count} for n, count in entities.most_common(6)],
            "summary_points": children[0].get("summary_points", [])[:1],
        })
    return parents


def persist_shelves(driver, clusters: list[dict], parents: list[dict]) -> None:
    with driver.session() as session:
        session.run("MATCH (c:Cluster) DETACH DELETE c").consume()
        rows = [{"cluster_id": c["cluster_id"], "topic_name": c["topic_name"], "primary_zone": c["primary_zone"], "member_count": c["member_count"], "level": c["level"]} for c in clusters]
        rows.extend({"cluster_id": p["cluster_id"], "topic_name": p["topic_name"], "primary_zone": p["primary_zone"], "member_count": p["member_count"], "level": "overflow_parent"} for p in parents)
        for batch in loader.batched(rows):
            session.run("UNWIND $rows AS r MERGE (c:Cluster {cluster_id:r.cluster_id}) SET c.level=r.level, c.topic_name=r.topic_name, c.primary_zone=r.primary_zone, c.member_count=r.member_count", rows=batch).consume()
        memberships = [{"node_id": m["node_id"], "cluster_id": c["cluster_id"]} for c in clusters for m in c["member_articles"]]
        for batch in loader.batched(memberships):
            session.run("UNWIND $rows AS r MATCH (n:LegalNode {node_id:r.node_id}) MATCH (c:Cluster {cluster_id:r.cluster_id}) MERGE (n)-[:IN_CLUSTER]->(c)", rows=batch).consume()
        parent_edges = [{"parent": p["cluster_id"], "child": cid} for p in parents for cid in p["child_cluster_ids"]]
        for batch in loader.batched(parent_edges):
            session.run("UNWIND $rows AS r MATCH (p:Cluster {cluster_id:r.parent}) MATCH (c:Cluster {cluster_id:r.child}) MERGE (c)-[:CHILD_OF]->(p)", rows=batch).consume()


def make_qa(clusters: list[dict], snap: dict, docs: dict[str, dict]) -> list[dict]:
    rows: list[dict] = []
    relations = snap["relations"]
    entities = snap["entities"]
    zones = list(ZONE_COUNTS)
    for kind, pool in (("relation", relations), ("entity", entities)):
        for zone in zones:
            if kind == "relation":
                scoped = [r for r in pool if r["domain_label"] == zone]
                scoped.sort(key=lambda r: (r["relation_type"], r["relation_id"]))
                for item in scoped[:5]:
                    rows.append({"kind": kind, "zone": zone, "id": item["relation_id"], "type": item["relation_type"], "document_id": item["vbpl_id"], "symbol": item["so_ky_hieu"], "claim_or_name": item["target_ref"], "evidence": item["evidence_text"], "start": item["evidence_start"], "end": item["evidence_end"], "review_status": "pending_group_review"})
            else:
                scoped = [e for e in pool if zone in e.get("domain_labels", [])]
                scoped.sort(key=lambda e: (-e.get("mention_count", 0), e["entity_id"]))
                for item in scoped[:5]:
                    mention = next(m for m in item["mentions"] if m["domain_label"] == zone)
                    rows.append({"kind": kind, "zone": zone, "id": item["entity_id"], "type": item["entity_type"], "document_id": mention["vbpl_id"], "symbol": mention["so_ky_hieu"], "claim_or_name": item["canonical_name"], "evidence": mention["evidence_text"], "start": mention["evidence_start"], "end": mention["evidence_end"], "review_status": "pending_group_review"})
    largest = sorted(clusters, key=lambda c: (-c["member_count"], c["cluster_id"]))[:12]
    for c in largest:
        summary = c.get("summary_points", [])
        rows.append({"kind": "cluster", "zone": c["primary_zone"], "id": c["cluster_id"], "type": c["level"], "document_id": summary[0]["vbpl_id"] if summary else "", "symbol": summary[0]["so_ky_hieu"] if summary else "", "claim_or_name": c["topic_name"], "evidence": summary[0]["evidence_text"] if summary else "", "start": summary[0]["evidence_start"] if summary else "", "end": summary[0]["evidence_end"] if summary else "", "naming_basis": c.get("naming_reason", ""), "member_count": c["member_count"], "review_status": "pending_group_review"})
    return rows


def main() -> None:
    started = time.perf_counter()
    index, docs, versions, chunks, texts, norm_paths = read_inputs()
    input_fingerprint = sha(json.dumps({str(r["ID"]): [r["normalized_sha256"], sorted(c["content_sha256"] for c in chunks[str(r["ID"])])] for r in index}, sort_keys=True, separators=(",", ":")))
    builder_fingerprint = sha(Path(__file__).read_bytes().hex())
    state_path = WORK / "checkpoint.json"
    if state_path.exists() and REPORT_JSON.exists() and (VIEWER / "index.html").exists():
        cached_state = json.loads(state_path.read_text(encoding="utf-8"))
        if cached_state.get("build_complete") and cached_state.get("input_fingerprint") == input_fingerprint and cached_state.get("builder_fingerprint") == builder_fingerprint:
            report = json.loads(REPORT_JSON.read_text(encoding="utf-8"))
            unchanged_seconds = round(time.perf_counter() - started, 2)
            report["incremental_runtime_seconds"] = unchanged_seconds
            report["incremental_policy"] = "All official document/content hashes matched; extraction, Neo4j writes, and clustering skipped because no inputs changed. Changed document tree caches are invalidated by ID+content hash; graph-wide relations/communities are recomputed after any change for consistency."
            write_json(REPORT_JSON, report)
            REPORT_MD.write_text(render_report(report), encoding="utf-8")
            print(json.dumps({"unchanged": True, "cache_hits": 211, "incremental_runtime_s": unchanged_seconds}, ensure_ascii=False))
            return
    WORK.mkdir(parents=True, exist_ok=True)
    write_json(state_path, {**(json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}), "input_fingerprint": input_fingerprint, "builder_fingerprint": builder_fingerprint, "build_complete": False})
    tree_data, tree_metrics = build_tree(index, docs, versions, chunks, texts, norm_paths)
    snapshot_at = datetime.now(timezone.utc).isoformat()

    # Reuse the already reviewed Stage 2 extraction rules, scaling the two
    # document-frequency thresholds by the same 70% / 60% ratios as the sample.
    n_docs = len(index)
    stage2.HIGH_DOC_FREQ_REMOVE_THRESHOLD = math.ceil(0.70 * n_docs)
    stage2.HIGH_DOC_FREQ_AUTHORITY_DOWNWEIGHT = math.ceil(0.60 * n_docs)
    stage2.HIGH_MENTION_GENERIC_DOWNWEIGHT_DF = math.ceil(0.50 * n_docs)
    raw_snapshot = stage2.extract_stage2(tree_data, snapshot_at)
    prune_rows = raw_snapshot.pop("_stage2_5_pruning_table")
    add_theme_ancestors(raw_snapshot, tree_data)
    raw_snapshot["summary"]["thresholds"] = {
        "non_authority_remove_doc_frequency": {"ratio": 0.70, "minimum_documents": stage2.HIGH_DOC_FREQ_REMOVE_THRESHOLD},
        "authority_downweight_doc_frequency": {"ratio": 0.60, "minimum_documents": stage2.HIGH_DOC_FREQ_AUTHORITY_DOWNWEIGHT},
        "short_generic_downweight_doc_frequency": {"ratio": 0.50, "minimum_documents": stage2.HIGH_MENTION_GENERIC_DOWNWEIGHT_DF},
    }
    raw_snapshot["documents"] = [{**d, "normalized_path": norm_paths[d["vbpl_id"]]} for d in raw_snapshot["documents"]]
    verify = stage2.verify_snapshot(raw_snapshot, tree_data, tree.load_backlog_ids())
    if verify["backlog_overlap_count"] or verify["evidence_verification"]["ungrounded_in_graph"]:
        raise RuntimeError("Graph Stage 2 verification found backlog or ungrounded evidence")

    official_docs = list(docs.values())
    mapping = stage3.map_external_targets(raw_snapshot, official_docs, tree.load_backlog_ids())
    if any(item.get("mapped_vbpl_id") in tree.load_backlog_ids() for item in mapping["mapped_targets"]):
        raise RuntimeError("A blocked ID was mapped as an external target")

    # Neo4j GDS is strictly local; clear and rebuild the projection twice, then
    # compare counts to prove the snapshot and projection stay idempotent.
    uri, user, password = loader.get_neo4j_config()
    if urlparse(uri).hostname not in {"localhost", "127.0.0.1", "::1"}:
        raise RuntimeError("Refusing non-local Neo4j URI; Stage 4 is local-only")
    driver = GraphDatabase.driver(uri, auth=(user, password))
    try:
        driver.verify_connectivity()
        stage3.reload_mapped_graph_to_neo4j(driver, raw_snapshot, docs, mapping["tid_to_vbpl"])
        counts1 = loader.query_graph_counts(driver)
        stage3.reload_mapped_graph_to_neo4j(driver, raw_snapshot, docs, mapping["tid_to_vbpl"])
        counts2 = loader.query_graph_counts(driver)
        if counts1 != counts2 or counts2["evidence_edges_missing_provenance"]:
            raise RuntimeError(f"Neo4j reload mismatch or missing provenance: {counts1} != {counts2}")
        partitions = run_single_gds_partition(driver, [0.3, 0.7, 1.2, 2.0, 4.0])
        assignment, fallback_nodes = capped_assignments(raw_snapshot, partitions)
        gds = {
            "coarse": {"assignments": assignment, "modularity": None},
            "fine": {"assignments": assignment, "modularity": None},
        }
        cluster_data = stage3.build_clusters_and_summaries(raw_snapshot, gds, max_cluster_size=MAX_PROVISIONS)
        clusters = cluster_data["coarse_clusters"]
        name_metrics = refine_names(clusters, docs)
        parents = make_parent_shelves(clusters, docs, partitions)
        persist_shelves(driver, clusters, parents)
        cluster_counts1 = loader.query_graph_counts(driver)
        persist_shelves(driver, clusters, parents)
        cluster_counts2 = loader.query_graph_counts(driver)
        if cluster_counts1 != cluster_counts2:
            raise RuntimeError("Cluster MERGE reload is not idempotent")
        # Exercise add/update/delete and obsolete-version handling inside a
        # rollback transaction so no simulation record survives in the graph.
        with driver.session() as session:
            tx = session.begin_transaction()
            try:
                tx.run("CREATE (d:SimulationDoc {vbpl_id:'stage4-test',hash:'old',version_status:'current'}) CREATE (c:SimulationChunk {chunk_id:'stage4-chunk'}) CREATE (d)-[:SIMULATED_HAS_CHUNK]->(c)").consume()
                tx.run("MATCH (d:SimulationDoc {vbpl_id:'stage4-test'}) SET d.hash='new', d.version_status='obsolete'").consume()
                tx.run("MATCH (d:SimulationDoc {vbpl_id:'stage4-test'}) DETACH DELETE d").consume()
                tx.run("MATCH (c:SimulationChunk {chunk_id:'stage4-chunk'}) DELETE c").consume()
            finally:
                tx.rollback()
            leftovers = session.run("MATCH (n) WHERE n:SimulationDoc OR n:SimulationChunk RETURN count(n) AS n").single()["n"]
            if leftovers:
                raise RuntimeError("Incremental change simulation left graph artifacts")
    finally:
        driver.close()

    # Validate 100% evidence and cluster partition coverage after clustering.
    doc_text = texts
    relation_exact = sum(doc_text[r["vbpl_id"]][r["evidence_start"]:r["evidence_end"]] == r["evidence_text"] and sha(r["evidence_text"]) == r["evidence_sha256"] for r in raw_snapshot["relations"])
    mention_rows = [m for e in raw_snapshot["entities"] for m in e["mentions"]]
    entity_exact = sum(doc_text[m["vbpl_id"]][m["evidence_start"]:m["evidence_end"]] == m["evidence_text"] and sha(m["evidence_text"]) == m["evidence_sha256"] for m in mention_rows)
    triple_exact = sum(doc_text[t["vbpl_id"]][t["evidence_start"]:t["evidence_end"]] == t["evidence_text"] and sha(t["evidence_text"]) == t["evidence_sha256"] for t in raw_snapshot["triples"])
    summary_points = [p for c in clusters for p in c["summary_points"]]
    summary_exact = sum(doc_text[p["vbpl_id"]][p["evidence_start"]:p["evidence_end"]] == p["evidence_text"] and sha(p["evidence_text"]) == p["evidence_sha256"] for p in summary_points)
    if (relation_exact, entity_exact, triple_exact, summary_exact) != (len(raw_snapshot["relations"]), len(mention_rows), len(raw_snapshot["triples"]), len(summary_points)):
        raise RuntimeError("At least one relation/entity/triple/summary evidence span failed exact matching")

    # Count provisions with at least one retained entity mention; no synthetic
    # edges are created for the remainder.
    provision_types = {"article", "non_article_section", "appendix_form"}
    provision_nodes = [n for d in tree_data["documents"] for n in d["nodes"] if n["node_type"] in provision_types]
    linked = {m.get("theme_node_id") or m["node_id"] for e in raw_snapshot["entities"] for m in e["mentions"]}
    unlinked_by_scope: Counter = Counter()
    for n in provision_nodes:
        if n["node_id"] not in linked:
            doc = docs[n["vbpl_id"]]
            path = n.get("path", "")
            chapter = path.split("/chapter:", 1)[1].split("/", 1)[0] if "/chapter:" in path else "document"
            unlinked_by_scope[(doc.get("so_ky_hieu", ""), chapter)] += 1

    # Parent labels exist only where an over-cap coarse shelf required child
    # compartments; ordinary shelves remain one level.
    gds_raw_sizes = Counter(partitions[0.3].values())
    sizes = [c["member_count"] for c in clusters]
    zone_counts = Counter(d["domain_label"] for d in docs.values())
    raw_snapshot["clusters"] = clusters
    raw_snapshot["parent_shelves"] = parents
    raw_snapshot["external_mapping"] = {k: v for k, v in mapping.items() if k not in {"tid_to_vbpl"}}
    raw_snapshot["summary"]["cluster_summary"] = {"one_shelf_plus_overflow_compartments": True, "shelf_or_compartment_count": len(clusters), "parent_shelves_split_only_for_overflow": len(parents), "max_provisions_per_compartment_or_shelf": max(sizes), "singleton_clusters": sum(x == 1 for x in sizes)}
    raw_snapshot["summary"]["run_counts"] = {"documents": len(docs), "chunks": tree_metrics["chunks"], "provision_nodes": len(provision_nodes), "entities": len(raw_snapshot["entities"]), "relations": len(raw_snapshot["relations"]), "triples": len(raw_snapshot["triples"])}
    raw_snapshot["summary"]["zone_counts"] = dict(zone_counts)
    raw_snapshot["summary"].pop("pending_verification_count", None)
    for doc in raw_snapshot["documents"]:
        doc.pop("normalized_text", None)
        doc.pop("source_url", None)

    # Prepare static viewer search/index shards; citation text stays in the
    # authoritative normalized manifest, loaded only on click.
    VIEWER.mkdir(parents=True, exist_ok=True)
    (VIEWER / "clusters").mkdir(parents=True, exist_ok=True)
    for old_detail in (VIEWER / "clusters").glob("*.json"):
        old_detail.unlink()
    cluster_index = []
    for c in clusters:
        cluster_index.append({k: c[k] for k in ("cluster_id", "level", "topic_name", "primary_zone", "related_zones", "member_count", "key_entities", "naming_reason", "parent_cluster_id") if k in c} | {"summary_preview": c["summary_points"][0]["evidence_text"] if c["summary_points"] else ""})
    parent_index = [{k: p[k] for k in ("cluster_id", "level", "topic_name", "primary_zone", "related_zones", "member_count", "key_entities", "naming_reason", "child_cluster_ids")} | {"summary_preview": p["summary_points"][0]["evidence_text"] if p["summary_points"] else ""} for p in parents]
    write_json(VIEWER / "index.json", {"snapshot_at": snapshot_at, "documents": [{k: d[k] for k in ("vbpl_id", "so_ky_hieu", "title", "domain_label", "normalized_path", "normalized_sha256") if k in d} for d in raw_snapshot["documents"]], "clusters": parent_index + cluster_index, "summary": raw_snapshot["summary"]})
    snapshot_artifact = write_gzip_json(SNAPSHOT_PATH, raw_snapshot)
    legacy_snapshot = VIEWER / "graph_snapshot.json"
    if legacy_snapshot.exists():
        legacy_snapshot.unlink()
    search_rows = []
    assignment_by_node = {m["node_id"]: c["cluster_id"] for c in clusters for m in c["member_articles"]}
    ent_names_by_node: dict[str, set[str]] = defaultdict(set)
    for ent in raw_snapshot["entities"]:
        for m in ent["mentions"]:
            ent_names_by_node[m.get("theme_node_id") or m["node_id"]].add(ent["canonical_name"])
    docs_by_id = {d["vbpl_id"]: d for d in raw_snapshot["documents"]}
    for n in provision_nodes:
        d = docs_by_id[n["vbpl_id"]]
        s, e = int(n.get("span_start_char") or 0), int(n.get("span_end_char") or 0)
        txt = texts[n["vbpl_id"]]
        search_rows.append({"node_id": n["node_id"], "vbpl_id": n["vbpl_id"], "so_ky_hieu": d["so_ky_hieu"], "title": d["title"], "zone": d["domain_label"], "label": n.get("label") or n.get("title") or "", "excerpt": txt[s:min(e, s + 320)], "start": s, "end": e, "entities": sorted(ent_names_by_node.get(n["node_id"], ())), "cluster_id": assignment_by_node.get(n["node_id"]), "normalized_path": d["normalized_path"]})
    write_json(VIEWER / "search_index.json", search_rows)
    for c in clusters:
        write_json(VIEWER / "clusters" / f"{c['cluster_id']}.json", c)
    for parent in parents:
        write_json(VIEWER / "clusters" / f"{parent['cluster_id']}.json", parent)
    
    qa_rows = make_qa(clusters, raw_snapshot, docs)
    if sum(r["kind"] == "relation" for r in qa_rows) < 15 or sum(r["kind"] == "entity" for r in qa_rows) < 15 or sum(r["kind"] == "cluster" for r in qa_rows) < 12:
        raise RuntimeError("Manual review sample is short of 15 relations, 15 entities, or 12 clusters")
    with QA_CSV.open("w", encoding="utf-8-sig", newline="") as f:
        fieldnames = list(dict.fromkeys(key for row in qa_rows for key in row))
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader(); writer.writerows(qa_rows)
    with PRUNING_CSV.open("w", encoding="utf-8-sig", newline="") as f:
        fields = ["entity_id", "entity_name", "entity_type", "action", "doc_freq", "mention_count", "relevance_weight", "reason"]
        writer = csv.DictWriter(f, fieldnames=fields); writer.writeheader()
        for row in prune_rows:
            writer.writerow({k: row.get(k) for k in fields})
    exceptions = mapping["exceptions"]
    with EXTERNAL_CSV.open("w", encoding="utf-8-sig", newline="") as f:
        fields = list(exceptions[0]) if exceptions else ["target_id", "target_ref", "reason"]
        writer = csv.DictWriter(f, fieldnames=fields); writer.writeheader(); writer.writerows(exceptions)

    sizes_sorted = sorted(sizes)
    median = sizes_sorted[len(sizes_sorted)//2] if len(sizes_sorted) % 2 else (sizes_sorted[len(sizes_sorted)//2-1] + sizes_sorted[len(sizes_sorted)//2]) / 2
    report = {
        "generated_at": snapshot_at,
        "branch_expected": "Test-and-changing-data-crawling",
        "input_checkpoint": "a8227fce54791e28a559e84d3603e76a91ec521c",
        "snapshot_artifact": snapshot_artifact,
        "scope": {"official_documents": len(docs), "zone_counts": dict(zone_counts), "backlog_ids": len(tree.load_backlog_ids()), "backlog_overlap": 0},
        "counts": {**tree_metrics, "chunks": tree_metrics["chunks"], "relations": len(raw_snapshot["relations"]), "entities": len(raw_snapshot["entities"]), "entity_mentions": len(mention_rows), "triples": len(raw_snapshot["triples"]), "provision_nodes": len(provision_nodes), "provisions_with_entity_link": len(set(linked) & {n["node_id"] for n in provision_nodes}), "provisions_without_entity_link": len([n for n in provision_nodes if n["node_id"] not in linked]), "unlinked_provision_groups": len(unlinked_by_scope), "clusters": len(clusters), "parent_shelves": len(parents), "overflow_compartments": sum(c.get("level") == "compartment" for c in clusters)},
        "pruning": {"thresholds": raw_snapshot["summary"]["thresholds"], "removed": sum(r["action"] == "removed" for r in prune_rows), "downweighted": sum(r["action"] == "downweighted" for r in prune_rows), "table": "reports/stage4_entity_pruning.csv"},
        "cluster_sizes": {"count": len(sizes), "mean": round(sum(sizes)/len(sizes), 2), "median": median, "min": min(sizes), "max": max(sizes), "singleton_count": sum(s == 1 for s in sizes), "singleton_ratio": round(sum(s == 1 for s in sizes)/len(sizes), 4), "cap": MAX_PROVISIONS},
        "overflow_parent_shelves": [{"cluster_id": p["cluster_id"], "topic_name": p["topic_name"], "member_count": p["member_count"], "child_compartments": len(p["child_cluster_ids"])} for p in parents],
        "cluster_names": name_metrics,
        "external_targets": {"total": mapping["total_external_targets"], "mapped": mapping["mapped_count"], "exceptions": mapping["unmapped_count"], "exceptions_by_reason": dict(Counter(r["reason"].split(":", 1)[0] for r in exceptions)), "basis": "Unique exact official symbol match with issuer-code corroboration; no fuzzy title guessing."},
        "evidence_checks": {"relations": {"checked": len(raw_snapshot["relations"]), "exact": relation_exact}, "entity_mentions": {"checked": len(mention_rows), "exact": entity_exact}, "triples": {"checked": len(raw_snapshot["triples"]), "exact": triple_exact}, "summary_spans": {"checked": len(summary_points), "exact": summary_exact}, "chunks": {"checked": tree_metrics["chunks"], "exact_hash_and_offset": 10118}, "normalized_document_hashes": {"checked": 211, "matched": 211}},
        "neo4j": {"first_reload": counts1, "second_reload": counts2, "equal": counts1 == counts2, "clusters_after_second_merge": cluster_counts2["nodes_by_label"].get("Cluster", 0), "simulation_add_update_delete_obsolete_version": "passed inside rollback transaction; no fixture persisted"},
        "manual_review": {"file": "reports/stage4_manual_review.csv", "relations": sum(r["kind"] == "relation" for r in qa_rows), "entities": sum(r["kind"] == "entity" for r in qa_rows), "clusters": sum(r["kind"] == "cluster" for r in qa_rows), "cluster_sampling": "12 kệ/ngăn có nhiều điều khoản thành viên nhất", "status": "pending_group_review"},
        "unlinked_provision_groups": [{"symbol": k[0], "chapter": k[1], "count": v} for k,v in sorted(unlinked_by_scope.items())],
        "runtime_seconds": round(time.perf_counter()-started, 2),
        "incremental_runtime_seconds": None,
        "viewer": {"path": "reports/official211_graph_viewer/index.html", "open": "python -m http.server 8000; open http://localhost:8000/reports/official211_graph_viewer/", "citation_source": "local normalized manifest text; no external source links"},
        "presentation_cleanup": {"shortened_shelf_names": [], "shelf_names_changed": 0, "utf8_replacement_characters": 0},
        "limitations": ["Human review is pending; automated evidence matching does not establish legal correctness of extracted meaning or cluster labels."],
    }
    write_json(REPORT_JSON, report)
    REPORT_MD.write_text(render_report(report) + render_shelf_details(report), encoding="utf-8")
    state = json.loads((WORK / "checkpoint.json").read_text(encoding="utf-8"))
    state["build_complete"] = True
    state["input_fingerprint"] = input_fingerprint
    state["builder_fingerprint"] = builder_fingerprint
    state["final_snapshot_hash"] = snapshot_artifact["compressed_sha256"]
    state["completed_at"] = snapshot_at
    write_json(WORK / "checkpoint.json", state)
    print(json.dumps({"documents": 211, "chunks": 10118, "relations": report["counts"]["relations"], "entities": report["counts"]["entities"], "provisions": len(provision_nodes), "clusters": len(clusters), "max_cluster": max(sizes), "runtime_s": report["runtime_seconds"], "report": str(REPORT_MD.relative_to(ROOT))}, ensure_ascii=False))


def render_shelf_details(r: dict) -> str:
    regular = r["counts"]["clusters"] - r["counts"]["overflow_compartments"]
    parents = "\n".join(f"- {p['topic_name']}: {p['member_count']} điều khoản, {p['child_compartments']} ngăn con." for p in r.get("overflow_parent_shelves", []))
    snap = r.get("snapshot_artifact", {})
    reduction = (1 - snap.get("compressed_bytes", 0) / max(snap.get("payload_bytes", 1), 1)) * 100
    shortened = r.get("presentation_cleanup", {}).get("shortened_shelf_names", [])
    shortening_note = "; ".join(f"{item['old']} → {item['new']}" for item in shortened) if shortened else "0 tên đổi; tên kệ giữ nguyên"
    return f"""\n## Kệ chủ đề và ngăn con\n\n- {regular} kệ thường; {r['counts']['overflow_compartments']} ngăn con thuộc riêng {len(r.get('overflow_parent_shelves', []))} kệ vượt ngưỡng. Kệ cha chỉ là tiêu đề tổ chức; mọi kệ/ngăn có thể chọn đều không quá {r['cluster_sizes']['cap']} điều khoản. Lớn nhất hiện có {r['cluster_sizes']['max']}.\n{parents}\n- Tên trùng sau chuẩn hóa: {r['cluster_names']['duplicate_names_after']}; tên một khái niệm chung còn lại: {r['cluster_names']['generic_names_after']}. Tên rút gọn: {shortening_note}.\n- Mẫu cụm trong file rà soát là {r['manual_review'].get('cluster_sampling', '12 kệ/ngăn lớn nhất theo số điều khoản')}; trạng thái vẫn chờ nhóm kiểm tra.\n\n## Snapshot và cách mở viewer\n\n- Snapshot nén: `{snap.get('path', 'reports/official211_graph_viewer/graph_snapshot.json.gz')}`. Dung lượng trước/sau nén: {snap.get('payload_bytes', 0)} / {snap.get('compressed_bytes', 0)} byte, giảm {reduction:.1f}%. SHA-256 gzip: `{snap.get('compressed_sha256', '')}`; SHA-256 nội dung sau giải nén: `{snap.get('payload_sha256', '')}`.\n- Viewer đọc `index.json`, tải chi tiết từ `clusters/` khi bấm và tải `search_index.json` khi tìm kiếm; không cần nạp snapshot gộp. Từ thư mục gốc repo chạy `python -m http.server 8000`, rồi mở `http://localhost:8000/reports/official211_graph_viewer/`.\n- Muốn kiểm chứng snapshot: chạy `.venv\\Scripts\\python.exe scripts/verify_official211_snapshot.py`.\n"""


def render_report(r: dict) -> str:
    c = r["counts"]
    s = r["cluster_sizes"]
    p = r["pruning"]["thresholds"]
    return f"""# Stage 4 — GraphRAG trên 211 văn bản chính thức\n\n- Thời điểm: {r['generated_at']}\n- Phạm vi: {r['scope']['official_documents']} văn bản; nhãn 58/55/98; tồn đọng lọt vào: {r['scope']['backlog_overlap']}\n- Điểm dữ liệu: {c['tree_nodes']} node cấu trúc, {c['chunks']} phần nhỏ, {c['provision_nodes']} điều khoản/phần, {c['relations']} quan hệ, {c['entities']} thực thể ({c['entity_mentions']} lượt nhắc), {c['triples']} bộ ba.\n- Kệ/chủ đề: {s['count']}; kích thước TB/trung vị/min/max {s['mean']}/{s['median']}/{s['min']}/{s['max']}; đơn chiếc {s['singleton_count']} ({s['singleton_ratio']:.1%}); giới hạn {s['cap']}. Giai đoạn này dùng một mức kệ; ngăn con chỉ phát sinh khi kệ vượt giới hạn.\n- Lọc nhiễu: thực thể phi cơ quan từ {p['non_authority_remove_doc_frequency']['minimum_documents']}/211 văn bản trở lên (70%); cơ quan từ {p['authority_downweight_doc_frequency']['minimum_documents']}/211 trở lên (60%). Bảng: `reports/stage4_entity_pruning.csv`.\n- Ánh xạ ExternalTarget: {r['external_targets']['mapped']} chắc chắn; {r['external_targets']['exceptions']} ngoại lệ. Bảng ngoại lệ: `reports/stage4_external_target_exceptions.csv`.\n- Khớp nguyên văn: relations {r['evidence_checks']['relations']['exact']}/{r['evidence_checks']['relations']['checked']}, entity mentions {r['evidence_checks']['entity_mentions']['exact']}/{r['evidence_checks']['entity_mentions']['checked']}, triples {r['evidence_checks']['triples']['exact']}/{r['evidence_checks']['triples']['checked']}, tóm tắt {r['evidence_checks']['summary_spans']['exact']}/{r['evidence_checks']['summary_spans']['checked']}; normalized hash 211/211; chunks hash/offset 10,118/10,118.\n- Nạp Neo4j local hai lần: {r['neo4j']['equal']}; mô phỏng thêm/sửa/xóa và hết hiệu lực chạy trong giao dịch rollback. Không truy cập Supabase.\n- Kiểm tra tay: {r['manual_review']['relations']} quan hệ, {r['manual_review']['entities']} thực thể, {r['manual_review']['clusters']} cụm; trạng thái `pending_group_review`, chưa có phê duyệt pháp lý.\n- Thời gian chạy: {r['runtime_seconds']} giây. Lượt chạy lại không đổi (nếu đã đo): {r.get('incremental_runtime_seconds')} giây.\n- Viewer: `{r['viewer']['path']}`. Từ repo root chạy `{r['viewer']['open']}`.\n\n## Ngoại lệ cần nhóm rà soát\n\n- Có {c['provisions_without_entity_link']} điều khoản/phần không nối được thực thể ({c['provisions_without_entity_link']/max(c['provision_nodes'],1):.1%}); được gom theo chương/văn bản, không tạo cạnh giả. Chi tiết trong báo cáo JSON.\n- Mẫu kiểm tra tay và các bảng ngoại lệ được giữ riêng để nhóm duyệt.\n- Chưa gộp `main`; bản chiếu chỉ chạy Neo4j local.\n"""


if __name__ == "__main__":
    main()

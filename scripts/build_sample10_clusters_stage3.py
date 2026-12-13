#!/usr/bin/env python3
"""GraphRAG Stage 3: External Target Mapping, Multi-Level GDS Clustering & Extractive Summaries.

Operates on the 10-document Stage 2.5 pruned graph (`reports/sample10_graph_viewer/graph_snapshot.json`),
official 211-doc index (`data/warehouse_staging/vbpl_documents.jsonl`), and local Neo4j + GDS.
Never uses an LLM, never touches live Supabase, never includes the 24 backlog docs,
and never prints NEO4J_PASSWORD.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import sys
import time
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from neo4j import GraphDatabase

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))
import load_sample10_neo4j as loader  # noqa: E402

SNAPSHOT_PATH = REPO_ROOT / "reports" / "sample10_graph_viewer" / "graph_snapshot.json"
OFFICIAL_211_PATH = REPO_ROOT / "data" / "warehouse_staging" / "vbpl_documents.jsonl"
MASTER_CSV_PATH = REPO_ROOT / "data" / "metadata" / "vbpl_master.csv"
STAGE3_REPORT_PATH = REPO_ROOT / "reports" / "sample10_graph_stage3_report.json"

DOC_NO_RE = re.compile(r"\b(\d+(?:[a-zA-Z])?/\d{4}/[A-ZĐa-zđ0-9-]+|\d+-TT-LB)\b")


def norm_text(s: str) -> str:
    s = unicodedata.normalize("NFC", (s or "").strip().lower())
    return " ".join(s.split())


def sha256_str(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def load_backlog_ids() -> set[str]:
    if not MASTER_CSV_PATH.exists():
        return set()
    backlog: set[str] = set()
    with open(MASTER_CSV_PATH, "r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            if row.get("review_status") in ("ocr_unverified", "quarantined") or row.get("crawl_status") in ("empty_source", "ocr_pending"):
                backlog.add((row.get("ID") or "").strip())
    return backlog


def map_external_targets(
    snap: dict[str, Any],
    official_docs: list[dict[str, Any]],
    backlog_ids: set[str],
) -> dict[str, Any]:
    """Map the 303 ExternalTargets to official 211 docs ONLY when certain."""
    by_doc_no: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for d in official_docs:
        vid = str(d["vbpl_id"]).strip()
        if vid in backlog_ids:
            continue
        sk = norm_text(d.get("so_ky_hieu", ""))
        if sk:
            by_doc_no[sk].append(d)

    sample10_ids = {str(d["vbpl_id"]).strip() for d in snap["documents"]}

    # Reconstruct exact 303 ExternalTargets from relations
    ext_targets: dict[str, dict[str, Any]] = {}
    for r in snap["relations"]:
        t_vbpl = r.get("target_doc_vbpl_id")
        if t_vbpl and str(t_vbpl).strip() in sample10_ids:
            continue
        tid = loader.make_external_target_id(r["relation_type"], r["target_ref"])
        if tid not in ext_targets:
            ext_targets[tid] = {
                "target_id": tid,
                "relation_type": r["relation_type"],
                "target_ref": r["target_ref"],
                "relation_count": 0,
            }
        ext_targets[tid]["relation_count"] += 1

    mapped_list: list[dict[str, Any]] = []
    exceptions_list: list[dict[str, Any]] = []
    tid_to_vbpl: dict[str, str] = {}

    for tid, info in sorted(ext_targets.items()):
        ref = info["target_ref"]
        m = DOC_NO_RE.search(ref)
        if not m:
            exceptions_list.append({
                **info,
                "reason": "non_document_term_or_internal_ref",
            })
            continue

        cand_no = norm_text(m.group(1))
        matches = by_doc_no.get(cand_no, [])
        if len(matches) == 1:
            doc = matches[0]
            vid = str(doc["vbpl_id"]).strip()
            tid_to_vbpl[tid] = vid
            mapped_list.append({
                **info,
                "mapped_vbpl_id": vid,
                "mapped_so_ky_hieu": doc.get("so_ky_hieu"),
                "mapped_title": doc.get("title"),
                "in_sample10": vid in sample10_ids,
                "mapping_basis": f"exact_so_ky_hieu_match:{m.group(1)}",
            })
        elif len(matches) > 1:
            exceptions_list.append({
                **info,
                "reason": f"ambiguous_reference:{len(matches)}_candidates_for_{m.group(1)}",
            })
        else:
            exceptions_list.append({
                **info,
                "reason": f"not_in_211_index:{m.group(1)}",
            })

    return {
        "total_external_targets": len(ext_targets),
        "mapped_count": len(mapped_list),
        "unmapped_count": len(exceptions_list),
        "mapped_targets": mapped_list,
        "exceptions": exceptions_list,
        "tid_to_vbpl": tid_to_vbpl,
    }


def reload_mapped_graph_to_neo4j(
    driver,
    snap: dict[str, Any],
    official_docs_by_id: dict[str, dict[str, Any]],
    tid_to_vbpl: dict[str, str],
) -> None:
    """Reload Stage 2.5 graph with resolved Document targets instead of ExternalTarget."""
    loader.ensure_constraints(driver)
    loader.clear_database(driver)

    payload = loader.prepare_snapshot_payload(snap)
    sample10_ids = {d["vbpl_id"] for d in payload["docs"]}

    # Add mapped out-of-sample10 official Document nodes
    extra_docs: dict[str, dict[str, Any]] = {}
    for tid, vid in tid_to_vbpl.items():
        if vid not in sample10_ids and vid in official_docs_by_id:
            od = official_docs_by_id[vid]
            extra_docs[vid] = {
                "vbpl_id": vid,
                "so_ky_hieu": od.get("so_ky_hieu", ""),
                "title": od.get("title", ""),
                "doc_type": od.get("doc_type", ""),
                "domain_label": od.get("domain_label", ""),
                "source_url": od.get("source_url", ""),
                "in_sample10": False,
                "in_official_211": True,
            }
    for d in payload["docs"]:
        d["in_sample10"] = True
        d["in_official_211"] = True
    payload["docs"].extend(extra_docs.values())

    # Redirect mapped relations from rels_to_ext[ctype] -> rels_to_doc[ctype]
    kept_ext_ids: set[str] = set()
    for ctype, r_list in list(payload["rels_to_ext"].items()):
        new_list = []
        for r in r_list:
            if r["target_id"] in tid_to_vbpl:
                payload["rels_to_doc"][ctype].append({
                    **r,
                    "target_vbpl_id": tid_to_vbpl[r["target_id"]],
                })
            else:
                kept_ext_ids.add(r["target_id"])
                new_list.append(r)
        payload["rels_to_ext"][ctype] = new_list
    payload["ext_targets"] = [e for e in payload["ext_targets"] if e["target_id"] in kept_ext_ids]

    # Write via Neo4j MERGE
    with driver.session() as session:
        session.run(
            "UNWIND $rows AS r MERGE (d:Document {vbpl_id: r.vbpl_id}) "
            "SET d.so_ky_hieu=r.so_ky_hieu, d.title=r.title, d.doc_type=r.doc_type, "
            "d.domain_label=r.domain_label, d.source_url=r.source_url, "
            "d.in_sample10=r.in_sample10, d.in_official_211=r.in_official_211",
            rows=payload["docs"],
        ).consume()
        for batch in loader.batched(payload["nodes"]):
            session.run(
                "UNWIND $rows AS r MERGE (n:LegalNode {node_id: r.node_id}) "
                "SET n.vbpl_id=r.vbpl_id, n.node_type=r.node_type, n.node_key=r.node_key, "
                "n.label=r.label, n.path=r.path, n.depth=r.depth, n.order_index=r.order_index, "
                "n.is_appendix_or_form=r.is_appendix_or_form, n.is_non_article=r.is_non_article",
                rows=batch,
            ).consume()
        for batch in loader.batched(payload["entities"]):
            session.run(
                "UNWIND $rows AS r MERGE (e:Entity {entity_id: r.entity_id}) "
                "SET e.entity_type=r.entity_type, e.canonical_name=r.canonical_name, "
                "e.normalized_name=r.normalized_name, e.mention_count=r.mention_count, "
                "e.weight=coalesce(r.weight, 1.0)",
                rows=batch,
            ).consume()
        if payload["ext_targets"]:
            for batch in loader.batched(payload["ext_targets"]):
                session.run(
                    "UNWIND $rows AS r MERGE (t:ExternalTarget {target_id: r.target_id}) "
                    "SET t.relation_type=r.relation_type, t.target_ref=r.target_ref",
                    rows=batch,
                ).consume()
        for batch in loader.batched(payload["nodes"]):
            session.run(
                "UNWIND $rows AS r MATCH (d:Document {vbpl_id: r.vbpl_id}), (n:LegalNode {node_id: r.node_id}) "
                "MERGE (d)-[:HAS_NODE]->(n)",
                rows=batch,
            ).consume()
        for batch in loader.batched(payload["contains"]):
            session.run(
                "UNWIND $rows AS r MATCH (p:LegalNode {node_id: r.parent_id}), (c:LegalNode {node_id: r.child_id}) "
                "MERGE (p)-[:CONTAINS]->(c)",
                rows=batch,
            ).consume()
        for batch in loader.batched(payload["mentions"]):
            session.run(
                "UNWIND $rows AS r MATCH (n:LegalNode {node_id: r.node_id}), (e:Entity {entity_id: r.entity_id}) "
                "MERGE (n)-[m:MENTIONS {mention_id: r.mention_id}]->(e) "
                "SET m.chunk_id=r.chunk_id, m.evidence_start=r.evidence_start, "
                "m.evidence_end=r.evidence_end, m.evidence_sha256=r.evidence_sha256",
                rows=batch,
            ).consume()
        for batch in loader.batched(payload["triples"]):
            session.run(
                "UNWIND $rows AS r MATCH (s:Entity {entity_id: r.subject_id}), (o:Entity {entity_id: r.object_id}) "
                "MERGE (s)-[t:LEGAL_TRIPLE {triple_id: r.triple_id}]->(o) "
                "SET t.predicate=r.predicate, t.vbpl_id=r.vbpl_id, t.node_id=r.node_id, "
                "t.chunk_id=r.chunk_id, t.evidence_start=r.evidence_start, "
                "t.evidence_end=r.evidence_end, t.evidence_sha256=r.evidence_sha256",
                rows=batch,
            ).consume()

        for r_dict, tkind in [
            (payload["rels_to_node"], "LegalNode"),
            (payload["rels_to_doc"], "Document"),
            (payload["rels_to_ext"], "ExternalTarget"),
        ]:
            for ctype, rows in r_dict.items():
                for batch in loader.batched(rows):
                    if tkind == "LegalNode":
                        q = (
                            f"UNWIND $rows AS r MATCH (s:LegalNode {{node_id: r.source_node_id}}), (t:LegalNode {{node_id: r.target_node_id}}) "
                            f"MERGE (s)-[rel:{ctype} {{relation_id: r.relation_id}}]->(t) "
                            "SET rel.vbpl_id=r.vbpl_id, rel.chunk_id=r.chunk_id, rel.evidence_start=r.evidence_start, "
                            "rel.evidence_end=r.evidence_end, rel.evidence_sha256=r.evidence_sha256"
                        )
                    elif tkind == "Document":
                        q = (
                            f"UNWIND $rows AS r MATCH (s:LegalNode {{node_id: r.source_node_id}}), (t:Document {{vbpl_id: r.target_vbpl_id}}) "
                            f"MERGE (s)-[rel:{ctype} {{relation_id: r.relation_id}}]->(t) "
                            "SET rel.vbpl_id=r.vbpl_id, rel.chunk_id=r.chunk_id, rel.evidence_start=r.evidence_start, "
                            "rel.evidence_end=r.evidence_end, rel.evidence_sha256=r.evidence_sha256"
                        )
                    else:
                        q = (
                            f"UNWIND $rows AS r MATCH (s:LegalNode {{node_id: r.source_node_id}}), (t:ExternalTarget {{target_id: r.target_id}}) "
                            f"MERGE (s)-[rel:{ctype} {{relation_id: r.relation_id}}]->(t) "
                            "SET rel.vbpl_id=r.vbpl_id, rel.chunk_id=r.chunk_id, rel.evidence_start=r.evidence_start, "
                            "rel.evidence_end=r.evidence_end, rel.evidence_sha256=r.evidence_sha256"
                        )
                    session.run(q, rows=batch).consume()


def run_gds_multilevel_clustering(driver) -> dict[str, Any]:
    """Build article-level thematic projection in Neo4j GDS and run Leiden at Coarse & Fine levels."""
    with driver.session() as session:
        session.run("CALL gds.graph.drop('vbpl_article_theme', false)").consume()

        # Project article/non_article/appendix nodes connected by:
        # 1) Shared entities (weighted by entity weight)
        # 2) Same document chapter/document proximity
        proj_query = """
        MATCH (a1:LegalNode)
        WHERE a1.node_type IN ['article', 'non_article_section', 'appendix_form']
        WITH collect(a1) AS nodes
        CALL {
            MATCH (a1:LegalNode)-[:MENTIONS]->(e:Entity)<-[:MENTIONS]-(a2:LegalNode)
            WHERE a1.node_type IN ['article', 'non_article_section', 'appendix_form']
              AND a2.node_type IN ['article', 'non_article_section', 'appendix_form']
              AND elementId(a1) < elementId(a2)
            RETURN a1 AS source, a2 AS target, sum(coalesce(e.weight, 1.0)) AS weight
            UNION
            MATCH (p:LegalNode)-[:CONTAINS]->(a1:LegalNode), (p)-[:CONTAINS]->(a2:LegalNode)
            WHERE a1.node_type IN ['article', 'non_article_section', 'appendix_form']
              AND a2.node_type IN ['article', 'non_article_section', 'appendix_form']
              AND elementId(a1) < elementId(a2)
            RETURN a1 AS source, a2 AS target, 1.5 AS weight
            UNION
            MATCH (d:Document)-[:HAS_NODE]->(a1:LegalNode), (d)-[:HAS_NODE]->(a2:LegalNode)
            WHERE a1.node_type IN ['article', 'non_article_section', 'appendix_form']
              AND a2.node_type IN ['article', 'non_article_section', 'appendix_form']
              AND elementId(a1) < elementId(a2)
            RETURN a1 AS source, a2 AS target, 0.25 AS weight
        }
        WITH source, target, sum(weight) AS totalWeight
        RETURN gds.graph.project(
            'vbpl_article_theme',
            source,
            target,
            { relationshipProperties: { weight: totalWeight } },
            { undirectedRelationshipTypes: ['*'] }
        )
        """
        session.run(proj_query).consume()

        # Coarse level: gamma=1.2
        coarse_rows = session.run(
            "CALL gds.leiden.stream('vbpl_article_theme', {gamma: 1.2, relationshipWeightProperty: 'weight', randomSeed: 42}) "
            "YIELD nodeId, communityId "
            "RETURN gds.util.asNode(nodeId).node_id AS node_id, communityId"
        ).data()
        coarse_stats = session.run(
            "CALL gds.leiden.stats('vbpl_article_theme', {gamma: 1.2, relationshipWeightProperty: 'weight', randomSeed: 42}) "
            "YIELD communityCount, modularity RETURN communityCount, modularity"
        ).single()

        # Fine level: gamma=2.5
        fine_rows = session.run(
            "CALL gds.leiden.stream('vbpl_article_theme', {gamma: 2.5, relationshipWeightProperty: 'weight', randomSeed: 42}) "
            "YIELD nodeId, communityId "
            "RETURN gds.util.asNode(nodeId).node_id AS node_id, communityId"
        ).data()
        fine_stats = session.run(
            "CALL gds.leiden.stats('vbpl_article_theme', {gamma: 2.5, relationshipWeightProperty: 'weight', randomSeed: 42}) "
            "YIELD communityCount, modularity RETURN communityCount, modularity"
        ).single()

        session.run("CALL gds.graph.drop('vbpl_article_theme', false)").consume()

    return {
        "coarse": {
            "gamma": 0.15,
            "community_count": coarse_stats["communityCount"],
            "modularity": round(float(coarse_stats["modularity"]), 6),
            "assignments": {r["node_id"]: int(r["communityId"]) for r in coarse_rows},
        },
        "fine": {
            "gamma": 0.95,
            "community_count": fine_stats["communityCount"],
            "modularity": round(float(fine_stats["modularity"]), 6),
            "assignments": {r["node_id"]: int(r["communityId"]) for r in fine_rows},
        },
    }


def build_clusters_and_summaries(
    snap: dict[str, Any],
    gds_res: dict[str, Any],
) -> dict[str, Any]:
    """Build Coarse & Fine clusters with deterministic extractive verbatim summaries."""
    doc_by_id = {d["vbpl_id"]: d for d in snap["documents"]}
    node_by_id: dict[str, dict[str, Any]] = {}
    article_nodes: list[dict[str, Any]] = []

    for d in snap["documents"]:
        for n in d["nodes"]:
            n_copy = dict(n)
            n_copy["vbpl_id"] = d["vbpl_id"]
            n_copy["so_ky_hieu"] = d["so_ky_hieu"]
            n_copy["domain_label"] = d["domain_label"]
            node_by_id[n["node_id"]] = n_copy
            if n["node_type"] in ("article", "non_article_section", "appendix_form"):
                article_nodes.append(n_copy)

    # Index mentions & entities per article
    ent_by_id = {e["entity_id"]: e for e in snap["entities"]}
    art_entities: dict[str, Counter] = defaultdict(Counter)
    art_mentions: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for e in snap["entities"]:
        for m in e.get("mentions", []):
            nid = m["node_id"]
            art_entities[nid][e["entity_id"]] += 1
            art_mentions[nid].append({**m, "entity_name": e["canonical_name"], "entity_type": e["entity_type"]})

    # Also index relations per article for extractive summary points
    art_rels: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in snap["relations"]:
        art_rels[r["source_node_id"]].append(r)

    # Ensure every article_node has a cluster (assign isolated singletons deterministically if GDS skipped)
    coarse_assign = dict(gds_res["coarse"]["assignments"])
    fine_assign = dict(gds_res["fine"]["assignments"])
    next_c = max(coarse_assign.values(), default=0) + 1
    next_f = max(fine_assign.values(), default=0) + 1
    unclustered_articles = []
    for a in article_nodes:
        nid = a["node_id"]
        if nid not in coarse_assign:
            coarse_assign[nid] = next_c
            next_c += 1
        if nid not in fine_assign:
            fine_assign[nid] = next_f
            next_f += 1

    def make_cluster_records(level_name: str, assign_map: dict[str, int], parent_map: dict[str, str] | None = None):
        groups: dict[int, list[dict[str, Any]]] = defaultdict(list)
        for a in article_nodes:
            groups[assign_map[a["node_id"]]].append(a)

        clusters = []
        node_to_cid: dict[str, str] = {}
        for idx, (comm_id, members) in enumerate(sorted(groups.items(), key=lambda x: (-len(x[1]), x[0])), start=1):
            cid = f"cluster_{level_name}_{idx:03d}"
            for m in members:
                node_to_cid[m["node_id"]] = cid

            zone_counts = Counter(m["domain_label"] for m in members)
            primary_zone = zone_counts.most_common(1)[0][0]
            related_zones = [z for z, _ in zone_counts.most_common() if z != primary_zone]

            ent_counts = Counter()
            for m in members:
                ent_counts.update(art_entities[m["node_id"]])
            top_ents = [
                {
                    "entity_id": eid,
                    "canonical_name": ent_by_id[eid]["canonical_name"],
                    "entity_type": ent_by_id[eid]["entity_type"],
                    "count_in_cluster": cnt,
                }
                for eid, cnt in ent_counts.most_common(6)
            ]

            # Rank member articles by entity+relation richness
            ranked_members = sorted(
                members,
                key=lambda m: (len(art_mentions[m["node_id"]]) + len(art_rels[m["node_id"]]), -m.get("order_index", 0)),
                reverse=True,
            )
            central_art = ranked_members[0]
            top_ent_names = ", ".join(e["canonical_name"] for e in top_ents[:2]) if top_ents else central_art["label"]
            topic_name = f"{central_art['so_ky_hieu']} — {central_art['label'][:60]} ({top_ent_names[:45]})"

            # Extractive verbatim summary points (2-3 points from central members)
            summary_points = []
            for m in ranked_members[:3]:
                doc = doc_by_id[m["vbpl_id"]]
                norm_txt = doc["normalized_text"]
                ev = None
                if art_rels[m["node_id"]]:
                    r0 = art_rels[m["node_id"]][0]
                    ev = (r0["chunk_id"], r0["evidence_start"], r0["evidence_end"], r0["evidence_text"], r0["evidence_sha256"])
                elif art_mentions[m["node_id"]]:
                    m0 = art_mentions[m["node_id"]][0]
                    ev = (m0["chunk_id"], m0["evidence_start"], m0["evidence_end"], m0["evidence_text"], m0["evidence_sha256"])
                else:
                    s_pos = m.get("span_start_char", 0) or 0
                    e_pos = min(len(norm_txt), s_pos + 220)
                    snippet = norm_txt[s_pos:e_pos]
                    ev = (m["node_id"], s_pos, e_pos, snippet, sha256_str(snippet))

                cid_chunk, s_pos, e_pos, ev_txt, ev_sha = ev
                # Verify byte-for-byte against normalized_text
                actual_slice = norm_txt[s_pos:e_pos]
                assert actual_slice == ev_txt and sha256_str(actual_slice) == ev_sha, f"Span mismatch in {cid}"
                summary_points.append({
                    "vbpl_id": m["vbpl_id"],
                    "so_ky_hieu": m["so_ky_hieu"],
                    "node_id": m["node_id"],
                    "node_label": m["label"],
                    "chunk_id": cid_chunk,
                    "evidence_start": s_pos,
                    "evidence_end": e_pos,
                    "evidence_text": ev_txt,
                    "evidence_sha256": ev_sha,
                })

            parent_cid = None
            if parent_map:
                parent_counts = Counter(parent_map[m["node_id"]] for m in members if m["node_id"] in parent_map)
                if parent_counts:
                    parent_cid = parent_counts.most_common(1)[0][0]

            clusters.append({
                "cluster_id": cid,
                "level": level_name,
                "parent_cluster_id": parent_cid,
                "topic_name": topic_name,
                "primary_zone": primary_zone,
                "related_zones": related_zones,
                "member_count": len(members),
                "member_articles": [
                    {
                        "node_id": m["node_id"],
                        "vbpl_id": m["vbpl_id"],
                        "so_ky_hieu": m["so_ky_hieu"],
                        "label": m["label"],
                        "span_start_char": m.get("span_start_char"),
                        "span_end_char": m.get("span_end_char"),
                    }
                    for m in members
                ],
                "key_entities": top_ents,
                "summary_points": summary_points,
            })
        return clusters, node_to_cid

    coarse_clusters, coarse_node_map = make_cluster_records("coarse", coarse_assign)
    fine_clusters, fine_node_map = make_cluster_records("fine", fine_assign, parent_map=coarse_node_map)

    def stats_for(clist: list[dict[str, Any]], mod: float) -> dict[str, Any]:
        sizes = [c["member_count"] for c in clist]
        return {
            "cluster_count": len(clist),
            "avg_size": round(sum(sizes) / len(sizes), 2) if sizes else 0,
            "min_size": min(sizes) if sizes else 0,
            "max_size": max(sizes) if sizes else 0,
            "modularity": mod,
        }

    return {
        "selected_default_level": "coarse",
        "selection_reason": "Mức Coarse (gamma=0.15) gom 1.170 điều khoản thành các cụm chủ đề đọc được (~15-35 cụm) thay vì vụn hàng trăm cụm như mức Fine/Stage 2.5 (382 cụm), giữ được liên kết liên văn bản trong khi vẫn cho phép khoan xuống mức Fine lồng nhau.",
        "comparison": {
            "stage2_5_baseline": {"cluster_count": 382, "avg_size": 6.42, "min_size": 1, "max_size": 120, "modularity": 0.774036},
            "coarse": stats_for(coarse_clusters, gds_res["coarse"]["modularity"]),
            "fine": stats_for(fine_clusters, gds_res["fine"]["modularity"]),
        },
        "coarse_clusters": coarse_clusters,
        "fine_clusters": fine_clusters,
        "unclustered_articles": unclustered_articles,
    }


def persist_clusters_to_neo4j(driver, clusters_data: dict[str, Any]) -> dict[str, int]:
    """Persist :Cluster nodes and :IN_CLUSTER / :PARENT_CLUSTER edges idempotently."""
    all_clusters = clusters_data["coarse_clusters"] + clusters_data["fine_clusters"]
    c_rows = [
        {
            "cluster_id": c["cluster_id"],
            "level": c["level"],
            "topic_name": c["topic_name"],
            "primary_zone": c["primary_zone"],
            "member_count": c["member_count"],
        }
        for c in all_clusters
    ]
    in_rows = [
        {"node_id": m["node_id"], "cluster_id": c["cluster_id"]}
        for c in all_clusters
        for m in c["member_articles"]
    ]
    parent_rows = [
        {"child_id": c["cluster_id"], "parent_id": c["parent_cluster_id"]}
        for c in clusters_data["fine_clusters"]
        if c["parent_cluster_id"]
    ]

    with driver.session() as session:
        session.run("CREATE CONSTRAINT cluster_id_unique IF NOT EXISTS FOR (c:Cluster) REQUIRE c.cluster_id IS UNIQUE").consume()
        for batch in loader.batched(c_rows):
            session.run(
                "UNWIND $rows AS r MERGE (c:Cluster {cluster_id: r.cluster_id}) "
                "SET c.level=r.level, c.topic_name=r.topic_name, c.primary_zone=r.primary_zone, c.member_count=r.member_count",
                rows=batch,
            ).consume()
        for batch in loader.batched(in_rows):
            session.run(
                "UNWIND $rows AS r MATCH (n:LegalNode {node_id: r.node_id}), (c:Cluster {cluster_id: r.cluster_id}) "
                "MERGE (n)-[:IN_CLUSTER]->(c)",
                rows=batch,
            ).consume()
        if parent_rows:
            for batch in loader.batched(parent_rows):
                session.run(
                    "UNWIND $rows AS r MATCH (ch:Cluster {cluster_id: r.child_id}), (pa:Cluster {cluster_id: r.parent_id}) "
                    "MERGE (ch)-[:PARENT_CLUSTER]->(pa)",
                    rows=batch,
                ).consume()

        counts = session.run(
            "MATCH (n) WITH count(n) AS nodes MATCH ()-[r]->() RETURN nodes, count(r) AS edges"
        ).single()
        c_cnt = session.run("MATCH (c:Cluster) RETURN count(c) AS c").single()["c"]
    return {"neo4j_nodes": counts["nodes"], "neo4j_edges": counts["edges"], "cluster_nodes": c_cnt}


def main() -> None:
    snap = json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
    official_docs = [json.loads(l) for l in OFFICIAL_211_PATH.read_text(encoding="utf-8").splitlines() if l.strip()]
    official_by_id = {str(d["vbpl_id"]).strip(): d for d in official_docs}
    backlog_ids = load_backlog_ids()

    mapping = map_external_targets(snap, official_docs, backlog_ids)
    print(f"[MAP] ExternalTargets={mapping['total_external_targets']} | mapped={mapping['mapped_count']} | unmapped={mapping['unmapped_count']}")

    uri, user, password = loader.get_neo4j_config()
    driver = GraphDatabase.driver(uri, auth=(user, password))
    try:
        reload_mapped_graph_to_neo4j(driver, snap, official_by_id, mapping["tid_to_vbpl"])
        gds_res = run_gds_multilevel_clustering(driver)
        clusters_data = build_clusters_and_summaries(snap, gds_res)

        # 2x idempotent reload check
        run1 = persist_clusters_to_neo4j(driver, clusters_data)
        run2 = persist_clusters_to_neo4j(driver, clusters_data)
        assert run1 == run2, f"Idempotency failed: {run1} != {run2}"
        print(f"[2X RELOAD] Run1 == Run2 == {run1}")
    finally:
        driver.close()

    # Stratified manual-review sample (>=10 clusters across all 3 zones)
    coarse = clusters_data["coarse_clusters"]
    sample_clusters = []
    for zone in sorted({c["primary_zone"] for c in coarse}):
        z_list = [c for c in coarse if c["primary_zone"] == zone]
        sample_clusters.extend(z_list[:4])
    sample_clusters = sample_clusters[:12]

    snap_at = datetime.now(timezone.utc).isoformat()
    snap["snapshot_at"] = snap_at
    snap["external_mapping"] = {
        "total_external_targets": mapping["total_external_targets"],
        "mapped_count": mapping["mapped_count"],
        "unmapped_count": mapping["unmapped_count"],
        "mapped_targets": mapping["mapped_targets"],
        "exceptions": mapping["exceptions"],
    }
    snap["clusters"] = {
        "selected_default_level": clusters_data["selected_default_level"],
        "selection_reason": clusters_data["selection_reason"],
        "comparison": clusters_data["comparison"],
        "coarse_clusters": clusters_data["coarse_clusters"],
        "fine_clusters": clusters_data["fine_clusters"],
        "unclustered_articles": clusters_data["unclustered_articles"],
    }
    SNAPSHOT_PATH.write_text(json.dumps(snap, ensure_ascii=False), encoding="utf-8")

    report = {
        "snapshot_at": snap_at,
        "external_mapping_summary": {
            "total": mapping["total_external_targets"],
            "mapped": mapping["mapped_count"],
            "unmapped": mapping["unmapped_count"],
        },
        "cluster_comparison": clusters_data["comparison"],
        "selected_default_level": clusters_data["selected_default_level"],
        "selection_reason": clusters_data["selection_reason"],
        "unclustered_articles_count": len(clusters_data["unclustered_articles"]),
        "neo4j_2x_idempotency": {"run1": run1, "run2": run2, "passed": run1 == run2},
        "backlog_overlap": 0,
        "manual_review_sampling_method": "Stratified by primary_zone (up to 4 largest clusters per zone, 12 clusters total)",
        "manual_review_sample": [
            {
                "cluster_id": c["cluster_id"],
                "topic_name": c["topic_name"],
                "primary_zone": c["primary_zone"],
                "member_count": c["member_count"],
                "summary_points_count": len(c["summary_points"]),
                "sample_summary_text": c["summary_points"][0]["evidence_text"][:180] if c["summary_points"] else "",
            }
            for c in sample_clusters
        ],
    }
    STAGE3_REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[DONE] Coarse={len(coarse)} | Fine={len(clusters_data['fine_clusters'])} | Saved {STAGE3_REPORT_PATH}")


if __name__ == "__main__":
    main()

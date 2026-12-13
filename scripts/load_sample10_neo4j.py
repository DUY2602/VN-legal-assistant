#!/usr/bin/env python3
"""Idempotent Neo4j loader for the Stage 2.5 pruned 10-document VBPL graph snapshot.

Loads `reports/sample10_graph_viewer/graph_snapshot.json` into a local Neo4j
Community Edition instance using uniqueness constraints and `MERGE`, storing
verbatim evidence provenance (`chunk_id`, `evidence_start`, `evidence_end`,
`evidence_sha256`) on edges.

Never prints or logs NEO4J_PASSWORD. Never touches live Supabase.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from neo4j import GraphDatabase

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SNAPSHOT = REPO_ROOT / "reports" / "sample10_graph_viewer" / "graph_snapshot.json"

RELATION_TYPE_MAP = {
    "amends": "AMENDS",
    "supplements": "SUPPLEMENTS",
    "supersedes": "SUPERSEDES",
    "guides": "GUIDES",
    "refers_to": "REFERS_TO",
    "defines": "DEFINES",
    "sanctions": "SANCTIONS",
}

BATCH_SIZE = 500


def get_neo4j_config() -> tuple[str, str, str]:
    """Load Neo4j connection settings from .env without ever logging secrets."""
    load_dotenv(REPO_ROOT / ".env")
    uri = os.environ.get("NEO4J_URI", "bolt://localhost:7687")
    user = os.environ.get("NEO4J_USER", "neo4j")
    password = os.environ.get("NEO4J_PASSWORD")
    if not password:
        raise RuntimeError("NEO4J_PASSWORD is not set in .env")
    return uri, user, password


def make_external_target_id(relation_type: str, target_ref: str) -> str:
    norm = " ".join((target_ref or "").strip().lower().split())
    digest = hashlib.sha256(f"{relation_type}::{norm}".encode("utf-8")).hexdigest()[:16]
    return f"ext::{relation_type}::{digest}"


def batched(items: list[dict[str, Any]], size: int = BATCH_SIZE):
    for i in range(0, len(items), size):
        yield items[i : i + size]


def ensure_constraints(driver) -> list[str]:
    statements = [
        "CREATE CONSTRAINT doc_vbpl_id_unique IF NOT EXISTS FOR (d:Document) REQUIRE d.vbpl_id IS UNIQUE",
        "CREATE CONSTRAINT legal_node_id_unique IF NOT EXISTS FOR (n:LegalNode) REQUIRE n.node_id IS UNIQUE",
        "CREATE CONSTRAINT entity_id_unique IF NOT EXISTS FOR (e:Entity) REQUIRE e.entity_id IS UNIQUE",
        "CREATE CONSTRAINT ext_target_id_unique IF NOT EXISTS FOR (t:ExternalTarget) REQUIRE t.target_id IS UNIQUE",
        "CREATE INDEX legal_node_vbpl IF NOT EXISTS FOR (n:LegalNode) ON (n.vbpl_id)",
        "CREATE INDEX legal_node_type IF NOT EXISTS FOR (n:LegalNode) ON (n.node_type)",
        "CREATE INDEX entity_norm_name IF NOT EXISTS FOR (e:Entity) ON (e.normalized_name)",
        "CREATE INDEX entity_type_idx IF NOT EXISTS FOR (e:Entity) ON (e.entity_type)",
        "CREATE INDEX doc_so_ky_hieu IF NOT EXISTS FOR (d:Document) ON (d.so_ky_hieu)",
    ]
    with driver.session() as session:
        for stmt in statements:
            session.run(stmt).consume()
    return statements


def clear_database(driver) -> None:
    with driver.session() as session:
        session.run("MATCH (n) DETACH DELETE n").consume()


def prepare_snapshot_payload(snap: dict[str, Any]) -> dict[str, Any]:
    docs_rows: list[dict[str, Any]] = []
    node_rows: list[dict[str, Any]] = []
    contains_rows: list[dict[str, Any]] = []
    valid_doc_ids: set[str] = set()
    valid_node_ids: set[str] = set()

    for doc in snap.get("documents", []):
        vbpl_id = str(doc["vbpl_id"])
        valid_doc_ids.add(vbpl_id)
        docs_rows.append(
            {
                "vbpl_id": vbpl_id,
                "version_id": doc.get("version_id"),
                "so_ky_hieu": doc.get("so_ky_hieu"),
                "title": doc.get("title"),
                "doc_type": doc.get("doc_type"),
                "issuing_agency": doc.get("issuing_agency"),
                "domain_label": doc.get("domain_label"),
                "source_url": doc.get("source_url"),
                "crawled_at": doc.get("crawled_at"),
                "normalized_sha256": doc.get("normalized_sha256"),
                "normalized_char_count": doc.get("normalized_char_count"),
                "status": doc.get("status", "active"),
            }
        )
        for n in doc.get("nodes", []):
            nid = str(n["node_id"])
            valid_node_ids.add(nid)
            node_rows.append(
                {
                    "node_id": nid,
                    "vbpl_id": vbpl_id,
                    "so_ky_hieu": doc.get("so_ky_hieu"),
                    "domain_label": doc.get("domain_label"),
                    "node_type": n.get("node_type"),
                    "parent_node_id": n.get("parent_node_id"),
                    "path": n.get("path"),
                    "label": n.get("label"),
                    "title": n.get("title"),
                    "article_number": n.get("article_number"),
                    "clause_number": n.get("clause_number"),
                    "span_start_char": n.get("span_start_char"),
                    "span_end_char": n.get("span_end_char"),
                }
            )

    for n in node_rows:
        pid = n.get("parent_node_id")
        if pid and pid in valid_node_ids:
            contains_rows.append({"parent_node_id": pid, "node_id": n["node_id"]})

    entity_rows: list[dict[str, Any]] = []
    mention_rows: list[dict[str, Any]] = []
    valid_entity_ids: set[str] = set()

    for ent in snap.get("entities", []):
        eid = str(ent["entity_id"])
        valid_entity_ids.add(eid)
        entity_rows.append(
            {
                "entity_id": eid,
                "entity_type": ent.get("entity_type"),
                "canonical_name": ent.get("canonical_name"),
                "normalized_name": ent.get("normalized_name"),
                "aliases": ent.get("aliases") or [],
                "domain_labels": ent.get("domain_labels") or [],
                "vbpl_ids": ent.get("vbpl_ids") or [],
                "mention_count": int(ent.get("mention_count", len(ent.get("mentions", [])))),
                "doc_freq": int(ent.get("doc_freq", len(ent.get("vbpl_ids") or []))),
                "weight": float(ent.get("relevance_weight", ent.get("weight", 1.0))),
                "pruning_status": ent.get("pruning_status", "kept"),
            }
        )
        for m in ent.get("mentions", []):
            evidence_node_id = m.get("node_id")
            nid = m.get("theme_node_id") or evidence_node_id
            if nid not in valid_node_ids:
                continue
            mention_rows.append(
                {
                    "mention_id": str(m["mention_id"]),
                    "node_id": str(nid),
                    "evidence_node_id": str(evidence_node_id) if evidence_node_id else None,
                    "entity_id": eid,
                    "vbpl_id": str(m["vbpl_id"]),
                    "so_ky_hieu": m.get("so_ky_hieu"),
                    "domain_label": m.get("domain_label"),
                    "node_path": m.get("node_path"),
                    "chunk_id": m.get("chunk_id"),
                    "evidence_start": int(m["evidence_start"]),
                    "evidence_end": int(m["evidence_end"]),
                    "evidence_text": m.get("evidence_text"),
                    "evidence_sha256": m.get("evidence_sha256"),
                }
            )

    ext_targets_by_id: dict[str, dict[str, Any]] = {}
    rels_to_node: dict[str, list[dict[str, Any]]] = defaultdict(list)
    rels_to_doc: dict[str, list[dict[str, Any]]] = defaultdict(list)
    rels_to_ext: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for rel in snap.get("relations", []):
        rtype = rel["relation_type"]
        neo_type = RELATION_TYPE_MAP.get(rtype)
        if not neo_type:
            raise ValueError(f"Unsupported relation_type: {rtype}")
        src = rel.get("source_node_id")
        if src not in valid_node_ids:
            continue
        row = {
            "relation_id": str(rel["relation_id"]),
            "relation_type": rtype,
            "vbpl_id": str(rel["vbpl_id"]),
            "so_ky_hieu": rel.get("so_ky_hieu"),
            "domain_label": rel.get("domain_label"),
            "source_node_id": str(src),
            "source_node_path": rel.get("source_node_path"),
            "target_ref": rel.get("target_ref"),
            "chunk_id": rel.get("chunk_id"),
            "evidence_start": int(rel["evidence_start"]),
            "evidence_end": int(rel["evidence_end"]),
            "evidence_text": rel.get("evidence_text"),
            "evidence_sha256": rel.get("evidence_sha256"),
        }
        tnid = rel.get("target_node_id")
        tdoc = rel.get("target_doc_vbpl_id")
        if tnid and tnid in valid_node_ids:
            row["target_node_id"] = str(tnid)
            rels_to_node[neo_type].append(row)
        elif tdoc and str(tdoc) in valid_doc_ids:
            row["target_doc_vbpl_id"] = str(tdoc)
            rels_to_doc[neo_type].append(row)
        else:
            tid = make_external_target_id(rtype, str(rel.get("target_ref") or ""))
            ext_targets_by_id[tid] = {
                "target_id": tid,
                "target_ref": rel.get("target_ref") or "",
                "relation_type": rtype,
            }
            row["target_id"] = tid
            rels_to_ext[neo_type].append(row)

    triple_rows: list[dict[str, Any]] = []
    skipped_triples = 0
    for tr in snap.get("triples", []):
        seid = str(tr["subject_entity_id"])
        oeid = str(tr["object_entity_id"])
        if seid not in valid_entity_ids or oeid not in valid_entity_ids:
            skipped_triples += 1
            continue
        triple_rows.append(
            {
                "triple_id": str(tr["triple_id"]),
                "subject_entity_id": seid,
                "object_entity_id": oeid,
                "subject": tr.get("subject"),
                "predicate": tr.get("predicate"),
                "object": tr.get("object"),
                "condition": tr.get("condition"),
                "vbpl_id": str(tr["vbpl_id"]),
                "so_ky_hieu": tr.get("so_ky_hieu"),
                "domain_label": tr.get("domain_label"),
                "source_node_id": tr.get("source_node_id"),
                "chunk_id": tr.get("chunk_id"),
                "evidence_start": int(tr["evidence_start"]),
                "evidence_end": int(tr["evidence_end"]),
                "evidence_text": tr.get("evidence_text"),
                "evidence_sha256": tr.get("evidence_sha256"),
            }
        )

    expected_rel_by_type: dict[str, int] = {}
    for neo_type in RELATION_TYPE_MAP.values():
        cnt = len(rels_to_node[neo_type]) + len(rels_to_doc[neo_type]) + len(rels_to_ext[neo_type])
        if cnt > 0:
            expected_rel_by_type[neo_type] = cnt

    expected_nodes = {
        "Document": len(docs_rows),
        "LegalNode": len(node_rows),
        "Entity": len(entity_rows),
        "ExternalTarget": len(ext_targets_by_id),
    }
    expected_edges = {
        "HAS_NODE": len(node_rows),
        "CONTAINS": len(contains_rows),
        "MENTIONS": len(mention_rows),
        "LEGAL_TRIPLE": len(triple_rows),
        **expected_rel_by_type,
    }
    return {
        "docs": docs_rows,
        "nodes": node_rows,
        "contains": contains_rows,
        "entities": entity_rows,
        "mentions": mention_rows,
        "ext_targets": list(ext_targets_by_id.values()),
        "rels_to_node": rels_to_node,
        "rels_to_doc": rels_to_doc,
        "rels_to_ext": rels_to_ext,
        "triples": triple_rows,
        "skipped_triples": skipped_triples,
        "expected": {
            "total_nodes": sum(expected_nodes.values()),
            "nodes_by_label": expected_nodes,
            "total_edges": sum(expected_edges.values()),
            "edges_by_type": expected_edges,
            "total_legal_relations": sum(expected_rel_by_type.values()),
        },
    }


def load_payload(driver, payload: dict[str, Any]) -> float:
    t0 = time.perf_counter()
    with driver.session() as session:
        # 1. Documents
        for batch in batched(payload["docs"]):
            session.run(
                """
                UNWIND $rows AS row
                MERGE (d:Document {vbpl_id: row.vbpl_id})
                SET d.version_id = row.version_id,
                    d.so_ky_hieu = row.so_ky_hieu,
                    d.title = row.title,
                    d.doc_type = row.doc_type,
                    d.issuing_agency = row.issuing_agency,
                    d.domain_label = row.domain_label,
                    d.source_url = row.source_url,
                    d.crawled_at = row.crawled_at,
                    d.normalized_sha256 = row.normalized_sha256,
                    d.normalized_char_count = row.normalized_char_count,
                    d.status = row.status
                """,
                rows=batch,
            ).consume()

        # 2. LegalNodes + HAS_NODE
        for batch in batched(payload["nodes"]):
            session.run(
                """
                UNWIND $rows AS row
                MATCH (d:Document {vbpl_id: row.vbpl_id})
                MERGE (n:LegalNode {node_id: row.node_id})
                SET n.vbpl_id = row.vbpl_id,
                    n.so_ky_hieu = row.so_ky_hieu,
                    n.domain_label = row.domain_label,
                    n.node_type = row.node_type,
                    n.parent_node_id = row.parent_node_id,
                    n.path = row.path,
                    n.label = row.label,
                    n.title = row.title,
                    n.article_number = row.article_number,
                    n.clause_number = row.clause_number,
                    n.span_start_char = row.span_start_char,
                    n.span_end_char = row.span_end_char
                MERGE (d)-[:HAS_NODE]->(n)
                """,
                rows=batch,
            ).consume()

        # 3. CONTAINS hierarchy
        for batch in batched(payload["contains"]):
            session.run(
                """
                UNWIND $rows AS row
                MATCH (p:LegalNode {node_id: row.parent_node_id})
                MATCH (c:LegalNode {node_id: row.node_id})
                MERGE (p)-[:CONTAINS]->(c)
                """,
                rows=batch,
            ).consume()

        # 4. Entities
        for batch in batched(payload["entities"]):
            session.run(
                """
                UNWIND $rows AS row
                MERGE (e:Entity {entity_id: row.entity_id})
                SET e.entity_type = row.entity_type,
                    e.canonical_name = row.canonical_name,
                    e.normalized_name = row.normalized_name,
                    e.aliases = row.aliases,
                    e.domain_labels = row.domain_labels,
                    e.vbpl_ids = row.vbpl_ids,
                    e.mention_count = row.mention_count,
                    e.doc_freq = row.doc_freq,
                    e.weight = row.weight,
                    e.pruning_status = row.pruning_status
                """,
                rows=batch,
            ).consume()

        # 5. MENTIONS edges
        for batch in batched(payload["mentions"]):
            session.run(
                """
                UNWIND $rows AS row
                MATCH (n:LegalNode {node_id: row.node_id})
                MATCH (e:Entity {entity_id: row.entity_id})
                MERGE (n)-[r:MENTIONS {mention_id: row.mention_id}]->(e)
                SET r.vbpl_id = row.vbpl_id,
                    r.so_ky_hieu = row.so_ky_hieu,
                    r.domain_label = row.domain_label,
                    r.node_path = row.node_path,
                    r.evidence_node_id = row.evidence_node_id,
                    r.chunk_id = row.chunk_id,
                    r.evidence_start = row.evidence_start,
                    r.evidence_end = row.evidence_end,
                    r.evidence_text = row.evidence_text,
                    r.evidence_sha256 = row.evidence_sha256
                """,
                rows=batch,
            ).consume()

        # 6. ExternalTargets
        for batch in batched(payload["ext_targets"]):
            session.run(
                """
                UNWIND $rows AS row
                MERGE (t:ExternalTarget {target_id: row.target_id})
                SET t.target_ref = row.target_ref,
                    t.relation_type = row.relation_type
                """,
                rows=batch,
            ).consume()

        # 7. Legal relations (to LegalNode, Document, ExternalTarget)
        for neo_type, rows in payload["rels_to_node"].items():
            for batch in batched(rows):
                session.run(
                    f"""
                    UNWIND $rows AS row
                    MATCH (s:LegalNode {{node_id: row.source_node_id}})
                    MATCH (t:LegalNode {{node_id: row.target_node_id}})
                    MERGE (s)-[r:{neo_type} {{relation_id: row.relation_id}}]->(t)
                    SET r.relation_type = row.relation_type,
                        r.vbpl_id = row.vbpl_id,
                        r.so_ky_hieu = row.so_ky_hieu,
                        r.domain_label = row.domain_label,
                        r.source_node_path = row.source_node_path,
                        r.target_ref = row.target_ref,
                        r.chunk_id = row.chunk_id,
                        r.evidence_start = row.evidence_start,
                        r.evidence_end = row.evidence_end,
                        r.evidence_text = row.evidence_text,
                        r.evidence_sha256 = row.evidence_sha256
                    """,
                    rows=batch,
                ).consume()

        for neo_type, rows in payload["rels_to_doc"].items():
            for batch in batched(rows):
                session.run(
                    f"""
                    UNWIND $rows AS row
                    MATCH (s:LegalNode {{node_id: row.source_node_id}})
                    MATCH (t:Document {{vbpl_id: row.target_doc_vbpl_id}})
                    MERGE (s)-[r:{neo_type} {{relation_id: row.relation_id}}]->(t)
                    SET r.relation_type = row.relation_type,
                        r.vbpl_id = row.vbpl_id,
                        r.so_ky_hieu = row.so_ky_hieu,
                        r.domain_label = row.domain_label,
                        r.source_node_path = row.source_node_path,
                        r.target_ref = row.target_ref,
                        r.chunk_id = row.chunk_id,
                        r.evidence_start = row.evidence_start,
                        r.evidence_end = row.evidence_end,
                        r.evidence_text = row.evidence_text,
                        r.evidence_sha256 = row.evidence_sha256
                    """,
                    rows=batch,
                ).consume()

        for neo_type, rows in payload["rels_to_ext"].items():
            for batch in batched(rows):
                session.run(
                    f"""
                    UNWIND $rows AS row
                    MATCH (s:LegalNode {{node_id: row.source_node_id}})
                    MATCH (t:ExternalTarget {{target_id: row.target_id}})
                    MERGE (s)-[r:{neo_type} {{relation_id: row.relation_id}}]->(t)
                    SET r.relation_type = row.relation_type,
                        r.vbpl_id = row.vbpl_id,
                        r.so_ky_hieu = row.so_ky_hieu,
                        r.domain_label = row.domain_label,
                        r.source_node_path = row.source_node_path,
                        r.target_ref = row.target_ref,
                        r.chunk_id = row.chunk_id,
                        r.evidence_start = row.evidence_start,
                        r.evidence_end = row.evidence_end,
                        r.evidence_text = row.evidence_text,
                        r.evidence_sha256 = row.evidence_sha256
                    """,
                    rows=batch,
                ).consume()

        # 8. Triples
        for batch in batched(payload["triples"]):
            session.run(
                """
                UNWIND $rows AS row
                MATCH (s:Entity {entity_id: row.subject_entity_id})
                MATCH (o:Entity {entity_id: row.object_entity_id})
                MERGE (s)-[r:LEGAL_TRIPLE {triple_id: row.triple_id}]->(o)
                SET r.predicate = row.predicate,
                    r.subject = row.subject,
                    r.object = row.object,
                    r.condition = row.condition,
                    r.vbpl_id = row.vbpl_id,
                    r.so_ky_hieu = row.so_ky_hieu,
                    r.domain_label = row.domain_label,
                    r.source_node_id = row.source_node_id,
                    r.chunk_id = row.chunk_id,
                    r.evidence_start = row.evidence_start,
                    r.evidence_end = row.evidence_end,
                    r.evidence_text = row.evidence_text,
                    r.evidence_sha256 = row.evidence_sha256
                """,
                rows=batch,
            ).consume()

    return round((time.perf_counter() - t0) * 1000.0, 2)


def query_graph_counts(driver) -> dict[str, Any]:
    with driver.session() as session:
        node_records = session.run(
            "MATCH (n) UNWIND labels(n) AS lbl RETURN lbl, count(*) AS cnt ORDER BY lbl"
        ).data()
        edge_records = session.run(
            "MATCH ()-[r]->() RETURN type(r) AS typ, count(*) AS cnt ORDER BY typ"
        ).data()
        total_nodes = session.run("MATCH (n) RETURN count(n) AS cnt").single()["cnt"]
        total_edges = session.run("MATCH ()-[r]->() RETURN count(r) AS cnt").single()["cnt"]
        missing_prov = session.run(
            """
            MATCH ()-[r]->()
            WHERE NOT type(r) IN ['HAS_NODE', 'CONTAINS']
              AND (r.chunk_id IS NULL OR r.evidence_start IS NULL OR r.evidence_end IS NULL OR r.evidence_sha256 IS NULL)
            RETURN count(r) AS cnt
            """
        ).single()["cnt"]

    nodes_by_label = {r["lbl"]: int(r["cnt"]) for r in node_records}
    edges_by_type = {r["typ"]: int(r["cnt"]) for r in edge_records}
    legal_rel_total = sum(edges_by_type.get(t, 0) for t in RELATION_TYPE_MAP.values())
    return {
        "total_nodes": int(total_nodes),
        "nodes_by_label": nodes_by_label,
        "total_edges": int(total_edges),
        "edges_by_type": edges_by_type,
        "total_legal_relations": int(legal_rel_total),
        "evidence_edges_missing_provenance": int(missing_prov),
    }


def run_idempotent_load(
    snapshot_path: Path = DEFAULT_SNAPSHOT,
    clear_first: bool = True,
    runs: int = 2,
) -> dict[str, Any]:
    snap = json.loads(snapshot_path.read_text(encoding="utf-8"))
    payload = prepare_snapshot_payload(snap)
    uri, user, password = get_neo4j_config()

    driver = GraphDatabase.driver(uri, auth=(user, password))
    try:
        driver.verify_connectivity()
        constraints = ensure_constraints(driver)
        if clear_first:
            clear_database(driver)

        run_results: list[dict[str, Any]] = []
        for idx in range(1, runs + 1):
            elapsed_ms = load_payload(driver, payload)
            counts = query_graph_counts(driver)
            run_results.append(
                {
                    "run_index": idx,
                    "elapsed_ms": elapsed_ms,
                    **counts,
                }
            )

        expected = payload["expected"]
        counts_match_snapshot = all(
            r["total_nodes"] == expected["total_nodes"]
            and r["nodes_by_label"] == expected["nodes_by_label"]
            and r["total_edges"] == expected["total_edges"]
            and r["edges_by_type"] == expected["edges_by_type"]
            and r["evidence_edges_missing_provenance"] == 0
            for r in run_results
        )
        runs_identical = (
            len(run_results) >= 2
            and all(
                r["total_nodes"] == run_results[0]["total_nodes"]
                and r["nodes_by_label"] == run_results[0]["nodes_by_label"]
                and r["total_edges"] == run_results[0]["total_edges"]
                and r["edges_by_type"] == run_results[0]["edges_by_type"]
                for r in run_results[1:]
            )
        )
        return {
            "snapshot_path": str(snapshot_path.relative_to(REPO_ROOT)),
            "snapshot_at": snap.get("snapshot_at"),
            "constraints_and_indexes_count": len(constraints),
            "skipped_triples_missing_pruned_entity": payload["skipped_triples"],
            "expected_from_snapshot": expected,
            "runs": run_results,
            "idempotent_across_runs": runs_identical,
            "matches_snapshot_exactly": counts_match_snapshot,
            "passed": bool(runs_identical and counts_match_snapshot),
        }
    finally:
        driver.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Idempotently load sample10 graph_snapshot.json into Neo4j.")
    parser.add_argument("--snapshot", type=Path, default=DEFAULT_SNAPSHOT)
    parser.add_argument("--no-clear", action="store_true", help="Do not clear DB before Run 1.")
    parser.add_argument("--runs", type=int, default=2, help="Number of back-to-back idempotent runs.")
    parser.add_argument("--json-out", type=Path, default=None)
    args = parser.parse_args()

    result = run_idempotent_load(
        snapshot_path=args.snapshot,
        clear_first=not args.no_clear,
        runs=args.runs,
    )
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps(result, ensure_ascii=False, indent=2))
    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

"""Idempotent sync from Supabase (source of truth) to Neo4j Aura cloud graph."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from neo4j import GraphDatabase
from supabase import create_client

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")


def _fetch_all(sb: Any, table: str, cols: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    offset = 0
    while True:
        batch = sb.table(table).select(cols).range(offset, offset + 999).execute().data or []
        rows.extend(batch)
        if len(batch) < 1000:
            break
        offset += 1000
    return rows


def main() -> None:
    sb = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"])
    docs = _fetch_all(sb, "vbpl_documents", "vbpl_id,so_ky_hieu,title,issuing_agency,domain_label,ngay_ban_hanh,tinh_trang_hieu_luc")
    provs = _fetch_all(sb, "vbpl_search_provisions", "node_id,vbpl_id,so_ky_hieu,label")
    rels = _fetch_all(sb, "vbpl_graph_relations", "relation_id,source_vbpl_id,target_vbpl_id,relation_type,evidence_text")

    uri = os.environ["NEO4J_URI"].replace("neo4j+s://", "neo4j+ssc://")
    db = os.getenv("NEO4J_DATABASE", "neo4j")
    driver = GraphDatabase.driver(uri, auth=(os.environ["NEO4J_USERNAME"], os.environ["NEO4J_PASSWORD"]))

    with driver.session(database=db) as s:
        s.run("CREATE CONSTRAINT doc_id IF NOT EXISTS FOR (d:Document) REQUIRE d.vbpl_id IS UNIQUE")
        s.run("CREATE CONSTRAINT prov_id IF NOT EXISTS FOR (p:Provision) REQUIRE p.node_id IS UNIQUE")
        s.run("CREATE CONSTRAINT agency_name IF NOT EXISTS FOR (a:Agency) REQUIRE a.name IS UNIQUE")

        s.run(
            """
            UNWIND $rows AS r
            MERGE (d:Document {vbpl_id: r.vbpl_id})
            SET d.so_ky_hieu = r.so_ky_hieu,
                d.title = r.title,
                d.domain_label = r.domain_label,
                d.ngay_ban_hanh = r.ngay_ban_hanh,
                d.tinh_trang_hieu_luc = r.tinh_trang_hieu_luc
            WITH d, r
            WHERE r.issuing_agency IS NOT NULL AND r.issuing_agency <> ''
            MERGE (a:Agency {name: r.issuing_agency})
            MERGE (a)-[:ISSUED]->(d)
            """,
            rows=docs,
        )

        for i in range(0, len(provs), 500):
            s.run(
                """
                UNWIND $rows AS r
                MERGE (p:Provision {node_id: r.node_id})
                SET p.vbpl_id = r.vbpl_id, p.label = r.label
                WITH p, r
                MATCH (d:Document {vbpl_id: r.vbpl_id})
                MERGE (d)-[:HAS_PROVISION]->(p)
                """,
                rows=provs[i:i + 500],
            )

        for i in range(0, len(rels), 500):
            s.run(
                """
                UNWIND $rows AS r
                MATCH (src:Document {vbpl_id: r.source_vbpl_id})
                MATCH (tgt:Document {vbpl_id: r.target_vbpl_id})
                MERGE (src)-[e:RELATES_TO {relation_id: r.relation_id}]->(tgt)
                SET e.relation_type = r.relation_type,
                    e.evidence_text = left(coalesce(r.evidence_text, ''), 300)
                """,
                rows=rels[i:i + 500],
            )

        n_docs = s.run("MATCH (d:Document) RETURN count(d) AS c").single()["c"]
        n_provs = s.run("MATCH (p:Provision) RETURN count(p) AS c").single()["c"]
        n_agencies = s.run("MATCH (a:Agency) RETURN count(a) AS c").single()["c"]
        rel_counts = {
            r["t"]: r["c"]
            for r in s.run("MATCH ()-[e:RELATES_TO]->() RETURN e.relation_type AS t, count(e) AS c")
        }
        sample_08 = [
            dict(r)
            for r in s.run(
                """
                MATCH (a:Document)-[e:RELATES_TO]->(b:Document)
                WHERE a.so_ky_hieu = '08/2026/TT-BVHTTDL' OR b.so_ky_hieu = '08/2023/TT-BVHTTDL'
                RETURN a.so_ky_hieu AS src, e.relation_type AS rel, b.so_ky_hieu AS tgt
                LIMIT 10
                """
            )
        ]

    driver.close()
    print(json.dumps({
        "supabase": {"docs": len(docs), "provs": len(provs), "rels": len(rels)},
        "neo4j": {"docs": n_docs, "provs": n_provs, "agencies": n_agencies, "rel_counts": rel_counts},
        "sample_08": sample_08,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

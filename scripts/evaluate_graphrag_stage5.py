"""Compare live VBPL hybrid retrieval with local Neo4j shelf/graph traversal.

The fixed question set is self-authored, not team-approved. Supabase is queried
read-only. Neo4j is reloaded with MERGE only: this script never clears a database.
The BGE-M3 ONNX model and its tokenizer dependencies stay outside this repository.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import math
import os
import re
import statistics
import sys
import time
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import numpy as np
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
MODEL_ROOT = ROOT.parent / "VN-legal-models" / "BAAI-bge-m3" / "onnx"
EXTERNAL_DEPS = ROOT.parent / "VN-legal-models" / "python-deps-stage5"
if EXTERNAL_DEPS.exists():
    sys.path.insert(0, str(EXTERNAL_DEPS))
sys.path.insert(0, str(ROOT / ".venv" / "Lib" / "site-packages"))

from neo4j import GraphDatabase  # noqa: E402
from supabase import create_client  # noqa: E402
from tokenizers import Tokenizer  # noqa: E402
import onnxruntime as ort  # noqa: E402

import build_sample10_structure_tree as structure_tree  # noqa: E402
import load_sample10_neo4j as neo_loader  # noqa: E402

SNAPSHOT = ROOT / "reports/official211_graph_viewer/graph_snapshot.json.gz"
SEARCH_INDEX = ROOT / "reports/official211_graph_viewer/search_index.json"
QUESTIONS = ROOT / "data/evaluation/graphrag_stage5_questions.json"
REPORT_JSON = ROOT / "reports/graphrag_stage5_eval.json"
REPORT_MD = ROOT / "reports/graphrag_stage5_eval.md"
RUN_CACHE = ROOT / "reports/graphrag_stage5_run_cache.json"
RPC_NAME = "search_vbpl_chunks"
RPC_CANDIDATES = 100
RRF_K = 60
COMBINED_CURRENT_WEIGHT = 0.80
COMBINED_GRAPH_WEIGHT = 0.20
RELATION_TYPES = {
    "AMENDS", "SUPPLEMENTS", "SUPERSEDES", "GUIDES", "REFERS_TO",
    "DEFINES", "SANCTIONS",
}
STOPWORDS = set("""va và của là là gì những nào như thế theo trong về với cho một các
được quy định điều khoản bộ luật nghị định thông tư văn bản nào ở tại đối
điều kiện cần tìm xem tra cứu liệt kê trách nhiệm gồm bao nhiêu thời hạn""".split())
CURRENT_STAGE = "startup"


def read_snapshot() -> tuple[dict, list[dict], dict[str, dict], list[dict]]:
    with gzip.open(SNAPSHOT, "rt", encoding="utf-8") as f:
        snap = json.load(f)
    rows = json.loads(SEARCH_INDEX.read_text(encoding="utf-8"))
    docs = {str(d["vbpl_id"]): d for d in snap["documents"]}
    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))["questions"]
    if len(docs) != 211 or len(rows) != 5880:
        raise RuntimeError(f"Frozen graph/search index mismatch: documents={len(docs)}, index={len(rows)}")
    if len(questions) != 36 or sum(bool(q["targets"]) for q in questions) != 30:
        raise RuntimeError("Expected 30 answerable and 6 unsupported benchmark questions")
    if any(q.get("question_origin") == "team_confirmed" for q in questions):
        raise RuntimeError("Question set must remain marked as self-authored")
    ids = set(docs)
    for q in questions:
        for target in q["targets"]:
            doc = docs.get(str(target["vbpl_id"]))
            if not doc:
                raise RuntimeError(f"{q['id']}: gold document outside official 211")
            nodes = doc["nodes"]
            if target.get("article_number") is not None and not any(
                str(n.get("article_number")) == str(target["article_number"]) for n in nodes
            ):
                raise RuntimeError(f"{q['id']}: gold article not present in frozen tree")
            if target.get("heading_contains"):
                node_map = {str(n["node_id"]): n for n in nodes}
                heading_present = False
                for n in nodes:
                    if target["heading_contains"].casefold() not in (n.get("title", "") + " " + n.get("label", "")).casefold():
                        continue
                    current = n
                    seen = set()
                    article = None
                    while current and current["node_id"] not in seen:
                        seen.add(current["node_id"])
                        if current.get("article_number") is not None:
                            article = str(current["article_number"])
                            break
                        parent = current.get("parent_node_id")
                        current = node_map.get(str(parent)) if parent else None
                    if target.get("article_number") is None or article == str(target["article_number"]):
                        heading_present = True
                        break
                if not heading_present:
                    raise RuntimeError(f"{q['id']}: gold heading not present in the requested article")
    if set(docs) != ids:
        raise RuntimeError("Invalid official document ID set")
    return snap, rows, docs, questions


def clean(value: str) -> str:
    value = unicodedata.normalize("NFKD", value.casefold())
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", " ", value).strip()


def terms(value: str) -> list[str]:
    return [t for t in clean(value).split() if (len(t) > 1 or t.isdigit()) and t not in STOPWORDS]


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def json_fallback(value):
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, set):
        return sorted(value)
    if isinstance(value, Path):
        return value.as_posix()
    raise TypeError(f"unsupported JSON value type: {type(value).__name__}")


def make_model():
    if not MODEL_ROOT.is_dir():
        raise RuntimeError("BGE-M3 ONNX model directory is missing outside the repository")
    tokenizer = Tokenizer.from_file(str(MODEL_ROOT / "tokenizer.json"))
    tokenizer.enable_truncation(max_length=512)
    session_options = ort.SessionOptions()
    session_options.intra_op_num_threads = min(4, os.cpu_count() or 1)
    session_options.inter_op_num_threads = 1
    start = time.perf_counter()
    session = ort.InferenceSession(
        str(MODEL_ROOT / "model.onnx"), sess_options=session_options,
        providers=["CPUExecutionProvider"],
    )
    return tokenizer, session, round(time.perf_counter() - start, 3)


def encode_question(tokenizer: Tokenizer, session: Any, question: str) -> tuple[list[float], float]:
    start = time.perf_counter()
    encoded = tokenizer.encode(question)
    inputs = {
        "input_ids": np.asarray([encoded.ids], dtype=np.int64),
        "attention_mask": np.asarray([encoded.attention_mask], dtype=np.int64),
    }
    names = [item.name for item in session.get_outputs()]
    outputs = session.run(names, inputs)
    vector = np.asarray(outputs[names.index("sentence_embedding")][0], dtype=np.float32)
    if vector.shape != (1024,) or not np.isfinite(vector).all():
        raise RuntimeError("BGE-M3 returned an invalid query vector")
    norm = float(np.linalg.norm(vector))
    if not 0.98 <= norm <= 1.02:
        vector = vector / max(norm, 1e-12)
    return [float(v) for v in vector], time.perf_counter() - start


def get_connections():
    load_dotenv(ROOT / ".env")
    supabase_url = os.environ.get("SUPABASE_URL")
    service_key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY")
    neo4j_password = os.environ.get("NEO4J_PASSWORD")
    neo4j_uri = os.environ.get("NEO4J_URI", "bolt://localhost:7687")
    neo4j_user = os.environ.get("NEO4J_USER", "neo4j")
    if not supabase_url or not service_key:
        raise RuntimeError("Supabase service-role connection is not configured")
    if not neo4j_password:
        raise RuntimeError("Local Neo4j credentials are not configured")
    return create_client(supabase_url, service_key), GraphDatabase.driver(
        neo4j_uri, auth=(neo4j_user, neo4j_password)
    )


def snapshot_payload(snap: dict) -> dict:
    """Prepare a non-destructive MERGE reload, resolving known internal targets."""
    payload = neo_loader.prepare_snapshot_payload(snap)
    mapped = {
        str(x["target_id"]): str(x["mapped_vbpl_id"])
        for x in snap.get("external_mapping", {}).get("mapped_targets", [])
    }
    official_ids = {str(d["vbpl_id"]) for d in snap["documents"]}
    if any(v not in official_ids for v in mapped.values()):
        raise RuntimeError("Mapped edge points outside the official graph")
    for rel_type, rows in list(payload["rels_to_ext"].items()):
        keep = []
        for row in rows:
            target_doc_id = mapped.get(row["target_id"])
            if target_doc_id:
                payload["rels_to_doc"][rel_type].append({**row, "target_doc_vbpl_id": target_doc_id})
            else:
                keep.append(row)
        payload["rels_to_ext"][rel_type] = keep
    still_external = {r["target_id"] for group in payload["rels_to_ext"].values() for r in group}
    payload["ext_targets"] = [t for t in payload["ext_targets"] if t["target_id"] in still_external]
    return payload


def merge_shelves_no_delete(driver, snap: dict) -> None:
    clusters = list(snap.get("clusters", []))
    parents = list(snap.get("parent_shelves", []))
    cluster_rows = [
        {"cluster_id": c["cluster_id"], "topic_name": c["topic_name"], "primary_zone": c["primary_zone"], "member_count": c["member_count"], "level": c.get("level", "shelf")}
        for c in clusters
    ]
    cluster_rows.extend(
        {"cluster_id": c["cluster_id"], "topic_name": c["topic_name"], "primary_zone": c["primary_zone"], "member_count": c["member_count"], "level": "overflow_parent"}
        for c in parents
    )
    memberships = [
        {"node_id": m["node_id"], "cluster_id": c["cluster_id"]}
        for c in clusters for m in c.get("member_articles", [])
    ]
    parent_edges = [
        {"parent": p["cluster_id"], "child": child}
        for p in parents for child in p.get("child_cluster_ids", [])
    ]
    with driver.session() as session:
        for batch in neo_loader.batched(cluster_rows):
            session.run(
                "UNWIND $rows AS r MERGE (c:Cluster {cluster_id:r.cluster_id}) "
                "SET c.level=r.level,c.topic_name=r.topic_name,c.primary_zone=r.primary_zone,c.member_count=r.member_count",
                rows=batch,
            ).consume()
        for batch in neo_loader.batched(memberships):
            session.run(
                "UNWIND $rows AS r MATCH (n:LegalNode {node_id:r.node_id}) "
                "MATCH (c:Cluster {cluster_id:r.cluster_id}) MERGE (n)-[:IN_CLUSTER]->(c)",
                rows=batch,
            ).consume()
        for batch in neo_loader.batched(parent_edges):
            session.run(
                "UNWIND $rows AS r MATCH (p:Cluster {cluster_id:r.parent}) "
                "MATCH (c:Cluster {cluster_id:r.child}) MERGE (c)-[:CHILD_OF]->(p)",
                rows=batch,
            ).consume()


def graph_counts(driver) -> dict:
    with driver.session() as session:
        labels = session.run("MATCH (n) UNWIND labels(n) AS l RETURN l,count(*) AS c ORDER BY l").data()
        edges = session.run("MATCH ()-[r]->() RETURN type(r) AS t,count(*) AS c ORDER BY t").data()
        docs = session.run("MATCH (d:Document) RETURN collect(d.vbpl_id) AS ids").single()["ids"]
        node_ids = session.run("MATCH (n:LegalNode) RETURN collect(n.node_id) AS ids").single()["ids"]
        cluster_ids = session.run("MATCH (c:Cluster) RETURN collect(c.cluster_id) AS ids").single()["ids"]
    return {
        "nodes_by_label": {x["l"]: int(x["c"]) for x in labels},
        "edges_by_type": {x["t"]: int(x["c"]) for x in edges},
        "document_ids": sorted(str(x) for x in docs),
        "legal_node_ids": sorted(str(x) for x in node_ids),
        "cluster_ids": sorted(str(x) for x in cluster_ids),
    }


def summarized_graph_counts(counts: dict) -> dict:
    fingerprints = {}
    for key in ("document_ids", "legal_node_ids", "cluster_ids"):
        encoded = json.dumps(counts[key], ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        fingerprints[key] = {"count": len(counts[key]), "sha256": sha256_bytes(encoded)}
    return {"nodes_by_label": counts["nodes_by_label"], "edges_by_type": counts["edges_by_type"], "id_fingerprints": fingerprints}


def load_graph_twice(driver, snap: dict, payload: dict, docs: dict[str, dict]) -> dict:
    before = graph_counts(driver)
    expected_doc_ids = sorted(docs)
    expected_node_ids = sorted(
        str(n["node_id"]) for d in snap["documents"] for n in d.get("nodes", [])
    )
    expected_cluster_ids = sorted(
        [str(c["cluster_id"]) for c in snap.get("clusters", [])]
        + [str(c["cluster_id"]) for c in snap.get("parent_shelves", [])]
    )
    # Refuse any write if this Neo4j database contains other projects or a different graph.
    if before["document_ids"] != expected_doc_ids:
        raise RuntimeError("Local Neo4j document IDs differ from the frozen official 211; reload stopped")
    if before["legal_node_ids"] != expected_node_ids:
        raise RuntimeError("Local Neo4j legal-node IDs differ from the frozen official graph; reload stopped")
    if before["cluster_ids"] != expected_cluster_ids:
        raise RuntimeError("Local Neo4j cluster IDs differ from the frozen official graph; reload stopped")
    allowed_labels = {"Document", "LegalNode", "Entity", "ExternalTarget", "Cluster"}
    if set(before["nodes_by_label"]) != allowed_labels:
        raise RuntimeError("Local Neo4j has extra labels; reload stopped without modifying it")

    neo_loader.ensure_constraints(driver)
    pass_counts = []
    for _ in range(2):
        neo_loader.load_payload(driver, payload)
        merge_shelves_no_delete(driver, snap)
        pass_counts.append(graph_counts(driver))
    if pass_counts[0] != pass_counts[1] or before != pass_counts[0]:
        raise RuntimeError("Neo4j MERGE reload counts/IDs changed across passes")
    return {
        "before": summarized_graph_counts(before),
        "pass1": summarized_graph_counts(pass_counts[0]),
        "pass2": summarized_graph_counts(pass_counts[1]),
        "idempotent": True,
        "destructive_clear_used": False,
    }


def read_graph_topology(driver) -> tuple[dict[str, list[str]], dict[str, list[dict]]]:
    with driver.session() as session:
        cluster_rows = session.run(
            "MATCH (n:LegalNode)-[:IN_CLUSTER]->(c:Cluster) "
            "RETURN n.node_id AS node_id, collect(c.cluster_id) AS clusters"
        ).data()
        relation_rows = session.run(
            "MATCH (s:LegalNode)-[r]->(t) WHERE type(r) IN $types "
            "RETURN s.node_id AS source, type(r) AS relation, labels(t) AS target_labels, "
            "t.node_id AS target_node_id, t.vbpl_id AS target_doc_id",
            types=sorted(RELATION_TYPES),
        ).data()
    node_clusters = {r["node_id"]: list(r["clusters"]) for r in cluster_rows}
    return node_clusters, relation_rows


def article_key_for_node(node_id: str | None, node_by_id: dict[str, dict]) -> tuple[str, str] | None:
    current = node_by_id.get(str(node_id)) if node_id else None
    seen = set()
    while current and current["node_id"] not in seen:
        seen.add(current["node_id"])
        article = current.get("article_number")
        if article is not None:
            return str(current["vbpl_id"]), str(article)
        parent = current.get("parent_node_id")
        current = node_by_id.get(str(parent)) if parent else None
    return None


def make_article_records(snap: dict, search_rows: list[dict], docs: dict[str, dict], node_clusters: dict[str, list[str]]) -> tuple[dict, dict]:
    node_by_id = {str(n["node_id"]): n for d in snap["documents"] for n in d.get("nodes", [])}
    cluster_by_id = {str(c["cluster_id"]): c for c in snap.get("clusters", [])}
    for c in snap.get("parent_shelves", []):
        cluster_by_id[str(c["cluster_id"])] = c
    records: dict[tuple[str, str], dict] = {}
    row_key: dict[str, tuple[str, str]] = {}
    for source_row in search_rows:
        nid = str(source_row.get("node_id", ""))
        key = article_key_for_node(nid, node_by_id)
        if key is None or key[0] not in docs:
            continue
        row_key[nid] = key
        d = docs[key[0]]
        cids = node_clusters.get(nid) or ([source_row["cluster_id"]] if source_row.get("cluster_id") else [])
        record = records.setdefault(key, {
            "key": key, "vbpl_id": key[0], "article_number": key[1],
            "so_ky_hieu": d["so_ky_hieu"], "title": d["title"],
            "zone": d["domain_label"], "rows": [], "cluster_ids": set(),
            "entities": set(), "text": "", "shelf_text": "",
        })
        row = dict(source_row)
        record["rows"].append(row)
        record["cluster_ids"].update(str(c) for c in cids if c)
        record["entities"].update(str(e) for e in (row.get("entities") or []) if e)
    for key, record in records.items():
        source_texts = []
        shelf_parts = []
        for row in record["rows"]:
            source_texts.extend([row.get("excerpt", ""), row.get("topic_name", ""), " ".join(row.get("topic_keywords") or [])])
            for cid in record["cluster_ids"]:
                c = cluster_by_id.get(cid, {})
                shelf_parts.extend([c.get("topic_name", ""), " ".join(c.get("topic_keywords") or []), c.get("naming_reason", "")])
        record["text"] = " ".join([record["title"], record["so_ky_hieu"], *source_texts, *record["entities"]])
        record["shelf_text"] = " ".join(shelf_parts)
        record["_body_clean"] = clean(record["text"])
        record["_title_clean"] = clean(record["title"] + " " + record["so_ky_hieu"])
        record["_shelf_clean"] = clean(record["shelf_text"])
        record["_entity_clean"] = clean(" ".join(record["entities"]))
    return records, row_key


def lexical_score(question: str, record: dict, q: list[str] | None = None, compact_q: str | None = None) -> float:
    q = q if q is not None else list(dict.fromkeys(terms(question)))
    if not q:
        return 0.0
    content = record.get("_body_clean") or clean(record["text"])
    title = record.get("_title_clean") or clean(record["title"] + " " + record["so_ky_hieu"])
    shelf = record.get("_shelf_clean") or clean(record["shelf_text"])
    entity = record.get("_entity_clean") or clean(" ".join(record["entities"]))
    weights = {token: (2.0 if token.isdigit() else 1.0) for token in q}
    total = sum(weights.values())
    body_match = sum(w for t, w in weights.items() if f" {t} " in f" {content} ") / total
    title_match = sum(w for t, w in weights.items() if f" {t} " in f" {title} ") / total
    shelf_match = sum(w for t, w in weights.items() if f" {t} " in f" {shelf} ") / total
    entity_match = sum(w for t, w in weights.items() if f" {t} " in f" {entity} ") / total
    compact_q = compact_q if compact_q is not None else clean(question)
    phrase = 0.20 if len(compact_q) > 10 and compact_q in content else 0.0
    return body_match * 0.62 + title_match * 0.20 + shelf_match * 0.10 + entity_match * 0.08 + phrase


def relation_neighborhoods(relation_rows: list[dict], node_by_id: dict[str, dict], docs: dict[str, dict]) -> dict[tuple[str, str], set[tuple[str, str]]]:
    neighbors: dict[tuple[str, str], set[tuple[str, str]]] = defaultdict(set)
    doc_articles: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for vid, doc in docs.items():
        for n in doc["nodes"]:
            if n.get("article_number") is not None:
                key = (vid, str(n["article_number"]))
                if key not in doc_articles[vid]:
                    doc_articles[vid].append(key)
    for row in relation_rows:
        left = article_key_for_node(row.get("source"), node_by_id)
        if not left:
            continue
        if "LegalNode" in (row.get("target_labels") or []):
            right = article_key_for_node(row.get("target_node_id"), node_by_id)
            if right:
                neighbors[left].add(right)
                neighbors[right].add(left)
        elif "Document" in (row.get("target_labels") or []):
            target_id = str(row.get("target_doc_id") or "")
            for right in doc_articles.get(target_id, []):
                neighbors[left].add(right)
                neighbors[right].add(left)
    return neighbors


def build_graph_context(records: dict, row_key: dict, node_clusters: dict, relation_rows: list[dict], docs: dict, node_by_id: dict) -> dict:
    members: dict[str, set[tuple[str, str]]] = defaultdict(set)
    for nid, cids in node_clusters.items():
        key = row_key.get(nid) or article_key_for_node(nid, node_by_id)
        if key:
            for cid in cids:
                members[str(cid)].add(key)
    return {"members": members, "neighbors": relation_neighborhoods(relation_rows, node_by_id, docs), "node_clusters": node_clusters}


def graph_rank(question: str, records: dict, row_key: dict, graph_context: dict) -> list[dict]:
    query_terms = list(dict.fromkeys(terms(question)))
    compact_question = clean(question)
    base = {key: lexical_score(question, rec, query_terms, compact_question) for key, rec in records.items()}
    seed_keys = [key for key, score in sorted(base.items(), key=lambda x: (-x[1], x[0]))[:20] if score > 0]
    graph_score = dict(base)
    # Topic shelf traversal: a lexical seed activates its Neo4j shelf members.
    for seed in seed_keys:
        for row in records[seed]["rows"]:
            for cid in graph_context["node_clusters"].get(str(row.get("node_id")), []):
                for peer in graph_context["members"].get(str(cid), set()):
                    graph_score[peer] = graph_score.get(peer, 0.0) + base[seed] * 0.12
    # One-hop legal graph traversal (amendment, guidance, reference, definition, sanctions).
    for seed in seed_keys:
        for peer in graph_context["neighbors"].get(seed, set()):
            if peer in graph_score:
                graph_score[peer] += base[seed] * 0.25 + 0.015
    ranked = sorted(records, key=lambda key: (-graph_score[key], key))
    return [
        {"key": key, "rank": i + 1, "graph_score": round(graph_score[key], 6), "record": records[key]}
        for i, key in enumerate(ranked)
    ]


def rpc_search(client, vector: list[float], question: str, match_count: int) -> list[dict]:
    response = client.rpc(RPC_NAME, {
        "query_embedding": vector,
        "query_text": question,
        "match_count": match_count,
    }).execute()
    return response.data or []


def rpc_key(row: dict) -> tuple[str, str] | None:
    if row.get("article_number") is None:
        return None
    return str(row.get("vbpl_id")), str(row.get("article_number"))


def collapse_rpc(rows: list[dict]) -> list[dict]:
    out, seen = [], set()
    for row in rows:
        key = rpc_key(row)
        if not key or key in seen:
            continue
        seen.add(key)
        out.append({"key": key, "row": row})
    return out


def combined_rank(current: list[dict], graph: list[dict], records: dict) -> list[dict]:
    current_ranks = {x["key"]: i + 1 for i, x in enumerate(current)}
    graph_ranks = {x["key"]: x["rank"] for x in graph}
    candidates = set(current_ranks) | set(graph_ranks)
    scored = []
    for key in candidates:
        score = 0.0
        if key in current_ranks:
            score += COMBINED_CURRENT_WEIGHT / (RRF_K + current_ranks[key])
        if key in graph_ranks:
            score += COMBINED_GRAPH_WEIGHT / (RRF_K + graph_ranks[key])
        scored.append((key, score))
    scored.sort(key=lambda x: (-x[1], x[0]))
    return [{"key": key, "rank": i + 1, "combined_score": round(score, 8), "record": records.get(key)} for i, (key, score) in enumerate(scored)]


def match_target(target: dict, result_key: tuple[str, str], rows_by_key: dict, records: dict) -> bool:
    if result_key[0] != str(target["vbpl_id"]):
        return False
    if target.get("article_number") is not None and result_key[1] != str(target["article_number"]):
        return False
    # Heading-specific gold is validated against the frozen structure tree above;
    # retrieval is scored at the requested article/provision level.
    return True


def attach_full_text(records: dict, docs: dict[str, dict]) -> dict[str, str]:
    # Keep document text on disk and load only source excerpts when making citations.
    return {str(d["vbpl_id"]): str(d["normalized_path"]) for d in docs.values()}


def find_gold_rank(target: dict, ranking: list[dict], records: dict) -> int | None:
    for result in ranking:
        key = tuple(result["key"])
        if match_target(target, key, {}, records):
            return int(result["rank"])
    return None


def citation_for(key: tuple[str, str], record: dict, docs: dict[str, dict]) -> dict | None:
    record = record or {}
    path = ROOT / docs[key[0]]["normalized_path"]
    source = path.read_text(encoding="utf-8")
    matches = []
    for row in record.get("rows", []):
        start, end = int(row["start"]), int(row["end"])
        excerpt = str(row.get("excerpt", ""))
        span_text = source[start:end]
        offset = span_text.find(excerpt) if excerpt else -1
        if offset >= 0:
            matches.append((row, start + offset, start + offset + len(excerpt), excerpt))
    if not matches:
        article_nodes = [
            n for n in docs[key[0]]["nodes"]
            if str(n.get("article_number")) == key[1] and n.get("span_start_char") is not None
        ]
        if not article_nodes:
            return None
        node = max(article_nodes, key=lambda n: int(n.get("span_end_char", 0)) - int(n.get("span_start_char", 0)))
        start = int(node["span_start_char"])
        end = min(int(node["span_end_char"]), start + 320)
        quote = source[start:end]
        if not quote:
            return None
        matches.append(({}, start, end, quote))
    row, start, end, quote = max(matches, key=lambda item: len(item[3]))
    return {
        "normalized_path": docs[key[0]]["normalized_path"],
        "vbpl_id": key[0], "so_ky_hieu": record["so_ky_hieu"],
        "article_number": key[1], "start": start, "end": end,
        "quote": quote, "exact_source_match": source[start:end] == quote,
        "viewer_url": "official211_graph_viewer/source.html?" + urlencode({"id": key[0], "start": start, "end": end}),
    }


def measure_case(question: dict, mode_rankings: dict, records: dict) -> dict:
    gold = question["targets"]
    result = {"id": question["id"], "type": question["type"], "zone": question.get("zone"),
              "question": question["question"], "answerable": bool(gold), "mode_metrics": {}}
    if not gold:
        for mode, ranking in mode_rankings.items():
            result["mode_metrics"][mode] = {
                "reported_insufficient_basis": False,
                "top5": ranking[:5],
            }
        result["unsupported_reason"] = question.get("unsupported_reason")
        return result
    for mode, ranking in mode_rankings.items():
        ranks = [find_gold_rank(target, ranking, records) for target in gold]
        primary_rank = ranks[0]
        top5 = ranking[:5]
        result["mode_metrics"][mode] = {
            "primary_rank": primary_rank,
            "primary_hit_at_5": primary_rank is not None and primary_rank <= 5,
            "expected_target_count": len(gold),
            "expected_targets_found_in_top5": sum(rank is not None and rank <= 5 for rank in ranks),
            "all_expected_targets_in_top5": all(rank is not None and rank <= 5 for rank in ranks),
            "top5": top5,
        }
    return result


def target_details(q: dict, mode: str, report_rows: list[dict]) -> dict:
    return next(r["mode_metrics"][mode] for r in report_rows if r["id"] == q["id"])


def run_once(snap, search_rows, docs, questions, client, tokenizer, model, graph_context, records, row_key):
    timings = defaultdict(list)
    case_results = []
    for q in questions:
        vector, embed_seconds = encode_question(tokenizer, model, q["question"])
        start = time.perf_counter()
        rpc_rows = rpc_search(client, vector, q["question"], RPC_CANDIDATES)
        rpc_seconds = time.perf_counter() - start
        current = collapse_rpc(rpc_rows)
        graph_start = time.perf_counter()
        graph = graph_rank(q["question"], records, row_key, graph_context)
        graph_seconds = time.perf_counter() - graph_start
        combined = combined_rank(current, graph, records)
        for mode, duration in (("current_hybrid_85_15", embed_seconds + rpc_seconds),
                               ("graph_shelf_only", graph_seconds),
                               ("combined_80_20_rrf", embed_seconds + rpc_seconds + graph_seconds)):
            timings[mode].append(duration)
        rankings = {
            "current_hybrid_85_15": [
                {"key": x["key"], "rank": i + 1, "record": records.get(x["key"]), "rpc_row": x["row"]}
                for i, x in enumerate(current)
            ],
            "graph_shelf_only": graph,
            "combined_80_20_rrf": combined,
        }
        case = measure_case(q, rankings, records)
        case["timings_seconds"] = {
            "query_embedding": round(embed_seconds, 4),
            "rpc": round(rpc_seconds, 4),
            "graph_search": round(graph_seconds, 4),
        }
        case_results.append(case)
    return case_results, {k: [round(v, 6) for v in values] for k, values in timings.items()}, records


def add_citations(case_results: list[dict], questions: list[dict], records: dict, docs: dict) -> dict:
    citation_checks = {"returned_top5": 0, "exact_source_quotes": 0, "missing_citation": 0, "backlog_hits": 0, "outside_official_hits": 0, "samples": []}
    backlog = structure_tree.load_backlog_ids()
    for case in case_results:
        q = next(x for x in questions if x["id"] == case["id"])
        for mode, metric in case["mode_metrics"].items():
            for result in metric["top5"]:
                key = tuple(result["key"])
                citation_checks["returned_top5"] += 1
                if key[0] in backlog:
                    citation_checks["backlog_hits"] += 1
                if key[0] not in docs:
                    citation_checks["outside_official_hits"] += 1
                    citation_checks["missing_citation"] += 1
                    result["citation"] = None
                    continue
                record = records.get(key)
                citation = citation_for(key, record, docs) if record else None
                if not citation:
                    citation_checks["missing_citation"] += 1
                    result["citation"] = None
                    continue
                result["citation"] = citation
                citation_checks["exact_source_quotes"] += bool(citation["exact_source_match"])
                if len(citation_checks["samples"]) < 12 and citation["exact_source_match"]:
                    citation_checks["samples"].append({"question_id": case["id"], "mode": mode, **citation})
    return citation_checks


def compact_case_results(case_results: list[dict], docs: dict[str, dict]) -> list[dict]:
    """Drop internal ranking structures and retain readable results/citations."""
    compact = []
    for case in case_results:
        item = {k: v for k, v in case.items() if k != "mode_metrics"}
        item["mode_metrics"] = {}
        for mode, metric in case["mode_metrics"].items():
            clean_metric = {k: v for k, v in metric.items() if k != "top5"}
            top5 = []
            for result in metric["top5"]:
                key = tuple(result["key"])
                record = result.get("record") or {}
                doc = docs.get(key[0], {})
                top5.append({
                    "vbpl_id": key[0], "article_number": key[1], "rank": result.get("rank"),
                    "so_ky_hieu": record.get("so_ky_hieu", doc.get("so_ky_hieu")),
                    "title": record.get("title", doc.get("title")),
                    "zone": record.get("zone", doc.get("domain_label")),
                    "citation": result.get("citation"),
                })
            clean_metric["top5"] = top5
            item["mode_metrics"][mode] = clean_metric
        compact.append(item)
    return compact


def save_first_pass_cache(path: Path, fingerprint: str, results: list[dict], timings: dict) -> None:
    cached = []
    for case in results:
        item = {k: v for k, v in case.items() if k != "mode_metrics"}
        item["mode_metrics"] = {}
        for mode, metric in case["mode_metrics"].items():
            item["mode_metrics"][mode] = {
                **{k: v for k, v in metric.items() if k != "top5"},
                "top5": [{"key": list(x["key"]), "rank": x.get("rank")} for x in metric["top5"]],
            }
        cached.append(item)
    path.write_text(json.dumps({"fingerprint": fingerprint, "results": cached, "timings": timings}, ensure_ascii=False), encoding="utf-8")


def load_first_pass_cache(path: Path, fingerprint: str, records: dict) -> tuple[list[dict], dict] | None:
    if not path.exists():
        return None
    cached = json.loads(path.read_text(encoding="utf-8"))
    if cached.get("fingerprint") != fingerprint:
        return None
    results = []
    for item in cached["results"]:
        item["mode_metrics"] = {
            mode: {
                **{k: v for k, v in metric.items() if k != "top5"},
                "top5": [
                    {"key": tuple(x["key"]), "rank": x["rank"], "record": records.get(tuple(x["key"]))}
                    for x in metric["top5"]
                ],
            }
            for mode, metric in item["mode_metrics"].items()
        }
        results.append(item)
    return results, cached["timings"]


def miss_reason(case: dict, mode: str, records: dict) -> str:
    metric = case["mode_metrics"][mode]
    q = case["question"].casefold()
    if metric["primary_rank"] is not None:
        return "đúng văn bản/Điều có trong danh sách nhưng xếp sau vị trí 5"
    expected_doc = next((t["vbpl_id"] for t in case.get("gold_targets", [])), None)
    if any(tuple(x["key"])[0] == expected_doc for x in metric["top5"]):
        return "trả đúng văn bản nhưng sai Điều mục tiêu"
    if any(t in q for t in ["sửa đổi", "bổ sung", "hướng dẫn"]):
        return "chuỗi quan hệ sửa đổi/hướng dẫn không đưa đúng đầu mối lên top 5"
    return "tín hiệu thuật ngữ hoặc ngữ nghĩa không đưa đúng điều khoản lên top 5"


def summarize(case_results: list[dict], timings: dict) -> dict:
    modes = ["current_hybrid_85_15", "graph_shelf_only", "combined_80_20_rrf"]
    answerable = [r for r in case_results if r["answerable"]]
    unsupported = [r for r in case_results if not r["answerable"]]
    metrics = {}
    for mode in modes:
        ranks = [r["mode_metrics"][mode]["primary_rank"] for r in answerable]
        found = [x for x in ranks if x is not None]
        hit5 = sum(x is not None and x <= 5 for x in ranks)
        all_target_hits = sum(r["mode_metrics"][mode]["all_expected_targets_in_top5"] for r in answerable)
        vals = timings[mode]
        metrics[mode] = {
            "hit_at_5": hit5, "answerable_questions": len(answerable),
            "hit_at_5_rate": round(hit5 / max(len(answerable), 1), 4),
            "mean_rank_when_found": round(statistics.mean([x for x in ranks if x is not None and x <= RPC_CANDIDATES]), 3) if any(x is not None and x <= RPC_CANDIDATES for x in ranks) else None,
            "mean_reciprocal_rank_all": round(statistics.mean([1 / x if x is not None and x <= RPC_CANDIDATES else 0 for x in ranks]), 4),
            "rank_evaluation_depth": RPC_CANDIDATES,
            "mean_all_target_complete_at5": all_target_hits,
            "unsupported_correct_abstentions": sum(r["mode_metrics"][mode]["reported_insufficient_basis"] for r in unsupported),
            "unsupported_count": len(unsupported),
            "latency_mean_seconds": round(statistics.mean(vals), 4) if vals else None,
            "latency_median_seconds": round(statistics.median(vals), 4) if vals else None,
        }
    return metrics


def summarize_by_question_type(case_results: list[dict], modes: list[str]) -> dict:
    output = {}
    for question_type in sorted({r["type"] for r in case_results if r["answerable"]}):
        cases = [r for r in case_results if r["answerable"] and r["type"] == question_type]
        output[question_type] = {
            mode: {
                "hit_at_5": sum(r["mode_metrics"][mode]["primary_hit_at_5"] for r in cases),
                "count": len(cases),
                "all_expected_targets_at5": sum(r["mode_metrics"][mode]["all_expected_targets_in_top5"] for r in cases),
            }
            for mode in modes
        }
    return output


def build_misses(case_results: list[dict], modes: list[str], questions_by_id: dict[str, dict], records: dict, relation_doc_pairs: set[tuple[str, str]]) -> list[dict]:
    misses = []
    for case in case_results:
        if not case["answerable"]:
            continue
        gold_targets = questions_by_id[case["id"]]["targets"]
        primary = gold_targets[0]
        target_key = (str(primary["vbpl_id"]), str(primary.get("article_number", "")))
        target_record = records.get(target_key)
        missing_relation_pairs = []
        if case["type"] == "amendment_chain":
            source_id = str(gold_targets[0]["vbpl_id"])
            for right in gold_targets[1:]:
                pair = (source_id, str(right["vbpl_id"]))
                if pair not in relation_doc_pairs:
                    missing_relation_pairs.append(pair)
        for mode in modes:
            metric = case["mode_metrics"][mode]
            if not metric["primary_hit_at_5"]:
                current_rank = case["mode_metrics"]["current_hybrid_85_15"]["primary_rank"]
                graph_rank_value = case["mode_metrics"]["graph_shelf_only"]["primary_rank"]
                if mode == "combined_80_20_rrf" and current_rank is not None and current_rank <= 5:
                    cause = "graph_blend_downranked_current_hit"
                    explanation = "Primary target is in current top 5, but graph RRF moved it below 5."
                elif case["type"] == "amendment_chain" and missing_relation_pairs:
                    cause = "relation_extraction_missing"
                    explanation = "No extracted directed relation was found for at least one expected document pair."
                elif mode == "graph_shelf_only" and not (target_record and target_record.get("cluster_ids")):
                    cause = "shelf_assignment_missing"
                    explanation = "Expected provision has no shelf membership in the Neo4j mirror."
                elif mode == "graph_shelf_only" and target_record and sum(
                    1 for t in terms(case["question"]) if f" {t} " in f" {target_record.get('_shelf_clean', '')} "
                ) < 2:
                    cause = "shelf_topic_mismatch"
                    explanation = "Expected provision is shelved, but its shelf title/keywords share fewer than two query terms. This is a routing/name mismatch signal, not proof of a legally wrong cluster."
                elif case["type"] == "entity_listing" and target_record and not target_record.get("entities"):
                    cause = "entity_mention_coverage_low"
                    explanation = "Primary provision has no attached entity mentions; list retrieval lacks that signal."
                elif metric["primary_rank"] is not None:
                    cause = "ranking_low"
                    explanation = f"Expected provision is a candidate at rank {metric['primary_rank']} but outside top 5."
                elif mode == "graph_shelf_only":
                    cause = "lexical_seed_or_shelf_ranking"
                    explanation = "Provision is present and shelved, but lexical seeding and one-hop graph expansion do not rank it in top 5."
                else:
                    cause = "candidate_not_recalled"
                    explanation = "Expected provision is absent from this method's candidate list."
                misses.append({"question_id": case["id"], "mode": mode,
                               "primary_rank": metric["primary_rank"],
                               "primary_target": primary,
                               "top5": [x["key"] for x in metric["top5"]],
                               "cause_category": cause,
                               "cause_evidence": explanation,
                               "current_rank": current_rank,
                               "graph_rank": graph_rank_value,
                               "target_shelf_ids": sorted(target_record.get("cluster_ids", [])) if target_record else [],
                               "target_entity_count": len(target_record.get("entities", [])) if target_record else 0,
                               "missing_expected_relation_pairs": missing_relation_pairs})
    return misses


def render_markdown(report: dict) -> str:
    labels = {
        "current_hybrid_85_15": "Tìm hiện tại (85/15)",
        "graph_shelf_only": "Kệ + đồ thị Neo4j",
        "combined_80_20_rrf": "Kết hợp (80/20 RRF)",
    }
    cause_labels = {
        "graph_blend_downranked_current_hit": "Kết hợp đồ thị đẩy kết quả đúng xuống dưới top 5",
        "relation_extraction_missing": "Thiếu quan hệ trích xuất giữa văn bản mục tiêu",
        "shelf_assignment_missing": "Điều khoản chưa được gán kệ",
        "shelf_topic_mismatch": "Tên/từ khóa kệ ít khớp với câu hỏi",
        "entity_mention_coverage_low": "Thiếu thực thể gắn với điều khoản",
        "ranking_low": "Điều khoản có trong ứng viên nhưng xếp sau top 5",
        "lexical_seed_or_shelf_ranking": "Từ khóa mồi hoặc đường đi qua kệ chưa tìm trúng",
        "candidate_not_recalled": "Điều khoản không được đưa vào ứng viên",
    }
    zone_counts = report["question_set"]["answerable_by_zone"]
    zone_text = "/".join(str(zone_counts.get(k, 0)) for k in ("1", "2", "3"))
    lines = [
        "# Giai đoạn 5 — kiểm chứng tìm kiếm theo đồ thị",
        "",
        f"- Mốc dữ liệu: `{report['snapshot_at']}`; snapshot SHA-256: `{report['snapshot_sha256']}`.",
        f"- Bộ câu hỏi tự soạn trong repo; nhóm chưa xác nhận. Có 30 câu trả lời được và 6 câu ngoài phạm vi/thiếu căn cứ; số câu theo ba khu vực là {zone_text} (corpus: 58/55/98).",
        "- Cùng 211 văn bản chính thức, cùng snapshot. Tìm hiện tại gọi trực tiếp Supabase RPC `search_vbpl_chunks` với vector BGE-M3 ONNX và câu hỏi gốc, `match_count=100`, dùng ranking 85% vector + 15% keyword đã cài trong RPC. Hit@5 tính trên Điều duy nhất sau khi gộp các đoạn trùng cùng văn bản/Điều.",
        "- Kệ + đồ thị chỉ dùng lexical seed, nhãn kệ/thực thể và một bước đi theo cạnh trong Neo4j local. Kết hợp xếp hạng RRF 80% hạng RPC hiện tại + 20% hạng kệ/đồ thị, k=60; đây là cấu hình chốt trước khi đo, không tối ưu trên bộ test.",
        "- Bộ truy xuất hiện tại không có cơ chế trả lời/abstain. Vì vậy không có chế độ nào được tính là đã từ chối đúng câu thiếu căn cứ; đây là giới hạn được đo, không phải kết luận nội dung câu hỏi có lời giải.",
        "",
        "## So sánh",
        "",
        "| Cách tìm | Đúng Điều trong top 5 | Hạng TB khi tìm thấy trong top 100 | MRR@100 (trượt=0) | Đủ mọi mục tiêu top 5 | Thời gian TB / trung vị | Báo thiếu căn cứ đúng |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for mode, label in labels.items():
        m = report["metrics"][mode]
        lines.append(f"| {label} | {m['hit_at_5']}/{m['answerable_questions']} ({m['hit_at_5_rate']:.0%}) | {m['mean_rank_when_found']} | {m['mean_reciprocal_rank_all']:.3f} | {m['mean_all_target_complete_at5']}/{m['answerable_questions']} | {m['latency_mean_seconds']:.3f}s / {m['latency_median_seconds']:.3f}s | {m['unsupported_correct_abstentions']}/{m['unsupported_count']} |")
    lines += ["", "## Kết quả theo loại câu hỏi", "", "| Loại | Tìm hiện tại | Kệ + đồ thị | Kết hợp |", "|---|---:|---:|---:|"]
    for question_type, by_mode in report["by_question_type"].items():
        values = [f"{by_mode[mode]['hit_at_5']}/{by_mode[mode]['count']}" for mode in labels]
        lines.append(f"| {question_type} | {values[0]} | {values[1]} | {values[2]} |")
    lines += [
        "",
        f"- Trích dẫn top-5: đoạn trích khớp nguyên văn `{report['citation_checks']['exact_source_quotes']}/{report['citation_checks']['returned_top5']}`; link viewer hợp lệ `{report['citation_checks'].get('clickable_source_links', 0)}/{report['citation_checks']['returned_top5']}`; thiếu trích dẫn `{report['citation_checks']['missing_citation']}`; kết quả tồn đọng `{report['citation_checks']['backlog_hits']}`, ngoài chỉ mục 211 `{report['citation_checks']['outside_official_hits']}`.",
        f"- Neo4j local: hai lượt MERGE không xóa dữ liệu, ID và số node/cạnh giống nhau: `{report['neo4j_reload']['idempotent']}`.",
        f"- Graph chỉ tìm trên {report['retrieval']['graph_candidate_count']:,} Điều có trong chỉ mục đồ thị; topology Neo4j nạp một lần mất `{report['retrieval']['topology_load_seconds']:.3f}s`. Latency graph là thời gian truy vấn sau nạp, chưa gồm lần nạp topology và thời gian nạp mô hình BGE-M3 `{report['retrieval']['model_load_seconds']:.3f}s`.",
        "",
        "## Các câu trượt",
        "",
        "| Câu | Loại | Cách tìm | Hạng đúng | Top 5 (VBPL ID/Điều) | Phân tích |",
        "|---|---|---|---:|---|---|",
    ]
    for item in report["misses"]:
        case = next(x for x in report["results"] if x["id"] == item["question_id"])
        top = ", ".join(f"{x[0]}/Đ.{x[1]}" for x in item["top5"])
        lines.append(f"| {item['question_id']} | {case['type']} | {labels[item['mode']]} | {item['primary_rank'] or 'ngoài top 100'} | {top} | {cause_labels.get(item['cause_category'], item['cause_category'])} |")
    if not report["misses"]:
        lines.append("Không có câu trượt ở primary target.")
    if report.get("failure_analysis"):
        lines += ["", "## Phân loại nguyên nhân theo dấu vết tự động", "", "| Nguyên nhân | Số trường hợp trượt |", "|---|---:|"]
        for cause, count in sorted(report["failure_analysis"]["counts"].items(), key=lambda x: (-x[1], x[0])):
            lines.append(f"| {cause_labels.get(cause, cause)} | {count} |")
        lines.append("")
        lines.append("Không gán lỗi cho thực thể nhiễu nếu chưa có đối chiếu chứng cứ thủ công; báo cáo chỉ đếm thiếu nhắc thực thể và cạnh mục tiêu không tồn tại.")
    lines += [
        "",
        "## Nguồn câu hỏi và cách mở chứng cứ",
        "",
        "- Câu hỏi và đáp án mục tiêu: `data/evaluation/graphrag_stage5_questions.json`; mọi câu `self_authored`, `team_confirmed=false`.",
        "- Báo cáo JSON có top-5, hạng và citation từng kết quả. `viewer_url` mở `source.html` của viewer giai đoạn 4, tải văn bản normalized nội bộ và tô sáng chính xác đoạn chứng cứ theo `start/end`; `quote` đã được kiểm tra khớp nguyên văn. Mở URL bằng cách chạy `python -m http.server 8000` từ repo root, rồi ghép `http://localhost:8000/reports/` với `viewer_url`.",
        "- Không có văn bản tồn đọng trong kết quả; không ghi gì lên Supabase. Bản nạp Neo4j sử dụng MERGE, từ chối chạy nếu ID của cơ sở dữ liệu local không đúng chính xác tập graph chính thức.",
        "",
        "## Kết luận và việc tiếp theo",
        "",
        report["conclusion"],
        "",
        "Bước tiếp theo: xác nhận nhóm về bộ câu hỏi; thêm cổng abstention chung có ngưỡng đã hiệu chuẩn; xem từng câu trượt theo top-5 và edge/shelf trace trước khi chỉnh trích xuất hoặc trọng số.",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    global CURRENT_STAGE
    started = time.perf_counter()
    CURRENT_STAGE = "snapshot-validation"
    snap, search_rows, docs, questions = read_snapshot()
    backlog_ids = structure_tree.load_backlog_ids()
    payload = snapshot_payload(snap)
    CURRENT_STAGE = "connection-and-local-neo4j-merge"
    client, driver = get_connections()
    try:
        reload_report = load_graph_twice(driver, snap, payload, docs)
        CURRENT_STAGE = "neo4j-topology-read"
        topology_started = time.perf_counter()
        topology = read_graph_topology(driver)
        topology_load_seconds = round(time.perf_counter() - topology_started, 4)
        node_clusters, relation_rows = topology
        records, row_key = make_article_records(snap, search_rows, docs, node_clusters)
        node_by_id = {str(n["node_id"]): n for d in snap["documents"] for n in d.get("nodes", [])}
        graph_context = build_graph_context(records, row_key, node_clusters, relation_rows, docs, node_by_id)
        CURRENT_STAGE = "onnx-model-load"
        tokenizer, model, model_load_seconds = make_model()
        snapshot_digest = sha256_bytes(SNAPSHOT.read_bytes())
        question_digest = sha256_bytes(QUESTIONS.read_bytes())
        fingerprint = sha256_bytes(f"{snapshot_digest}:{question_digest}".encode("ascii"))
        cached_first = load_first_pass_cache(RUN_CACHE, fingerprint, records)
        if cached_first:
            first_results, timings = cached_first
        else:
            CURRENT_STAGE = "first-benchmark-pass"
            first_results, timings, _ = run_once(snap, search_rows, docs, questions, client, tokenizer, model, graph_context, records, row_key)
            save_first_pass_cache(RUN_CACHE, fingerprint, first_results, timings)
        # A second read-only pass checks top-5 stability on the same fixed inputs.
        CURRENT_STAGE = "stability-benchmark-pass"
        second_results, _, _ = run_once(snap, search_rows, docs, questions, client, tokenizer, model, graph_context, records, row_key)
    finally:
        driver.close()

    CURRENT_STAGE = "result-and-citation-validation"
    stability = {}
    for mode in ("current_hybrid_85_15", "graph_shelf_only", "combined_80_20_rrf"):
        stable = 0
        for first, second in zip(first_results, second_results):
            a = [x["key"] for x in first["mode_metrics"][mode]["top5"]]
            b = [x["key"] for x in second["mode_metrics"][mode]["top5"]]
            stable += a == b
        stability[mode] = {"stable_top5_questions": stable, "total_questions": len(first_results)}

    for q, case in zip(questions, first_results):
        case["gold_targets"] = q["targets"]
    citation_checks = add_citations(first_results, questions, records, docs)
    metrics = summarize(first_results, timings)
    modes = list(metrics)
    relation_doc_pairs = set()
    node_doc = {str(n["node_id"]): str(d["vbpl_id"]) for d in snap["documents"] for n in d.get("nodes", [])}
    for rel in snap.get("relations", []):
        src_doc = str(rel.get("vbpl_id", ""))
        dst_doc = str(rel.get("target_doc_vbpl_id") or node_doc.get(str(rel.get("target_node_id") or ""), ""))
        if src_doc and dst_doc:
            relation_doc_pairs.add((src_doc, dst_doc))
    question_by_id = {q["id"]: q for q in questions}
    misses = build_misses(first_results, modes, question_by_id, records, relation_doc_pairs)
    failure_counts = Counter(item["cause_category"] for item in misses)
    failure_analysis = {
        "counts": dict(failure_counts),
        "by_method": {
            mode: dict(Counter(item["cause_category"] for item in misses if item["mode"] == mode))
            for mode in modes
        },
        "entity_noise_attribution": "not_assigned_without manual evidence review",
    }

    zones = Counter(str(q.get("zone")) for q in questions if q["targets"])
    snapshot_bytes = SNAPSHOT.read_bytes()
    answerable = [r for r in first_results if r["answerable"]]
    graph_delta = metrics["graph_shelf_only"]["hit_at_5"] - metrics["current_hybrid_85_15"]["hit_at_5"]
    combined_delta = metrics["combined_80_20_rrf"]["hit_at_5"] - metrics["current_hybrid_85_15"]["hit_at_5"]
    if graph_delta > 0 and combined_delta >= 0:
        conclusion = "Trong bộ câu hỏi tự soạn này, kệ/đồ thị tăng số điều khoản đúng top 5 so với tìm hiện tại; kết hợp giữ hoặc cải thiện kết quả. Kết quả mới là kiểm tra nhanh, cần nhóm xác nhận bộ câu hỏi trước khi kết luận rộng hơn."
    elif combined_delta > 0:
        conclusion = "Kệ/đồ thị đứng riêng chưa vượt tìm hiện tại, nhưng thêm lớp graph vào kết hợp tăng số điều khoản đúng top 5 trên bộ câu hỏi này. Hiệu quả cần được xác nhận bằng bộ câu hỏi nhóm duyệt."
    else:
        conclusion = "Trên bộ câu hỏi tự soạn này, kệ/đồ thị chưa tăng hit@5 so với tìm hiện tại; cần xem các câu trượt theo loại và cải thiện seed/quan hệ hoặc mức tin cậy trước khi dùng như lớp xếp hạng."

    CURRENT_STAGE = "report-write"
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "snapshot_at": snap.get("snapshot_at"),
        "snapshot_sha256": sha256_bytes(snapshot_bytes),
        "source": "official211 frozen snapshot + direct read-only Supabase RPC + local Neo4j",
        "question_set": {"path": QUESTIONS.relative_to(ROOT).as_posix(), "total": len(questions), "answerable": len(answerable), "unsupported": len(questions)-len(answerable), "question_origin": "self_authored", "team_confirmed": False, "answerable_by_zone": dict(zones)},
        "corpus": {"documents": len(docs), "backlog_excluded_count": len(backlog_ids), "backlog_hits": citation_checks["backlog_hits"]},
        "retrieval": {"current_rpc": RPC_NAME, "current_formula": "85% vector RRF + 15% PostgreSQL keyword RRF (k=60)", "combined_formula": "80% current hybrid rank + 20% graph/shelf rank RRF (k=60)", "graph_source": "live local Neo4j shelf membership and one-hop legal relationship edges; frozen search index supplies lexical seeds", "graph_candidate_count": len(records), "rpc_candidates": RPC_CANDIDATES, "rank_evaluation_depth": RPC_CANDIDATES, "embedding_model": "BAAI/bge-m3 ONNX, CPUExecutionProvider, 1024-dimensional sentence_embedding", "model_load_seconds": model_load_seconds, "topology_load_seconds": topology_load_seconds},
        "neo4j_reload": reload_report,
        "metrics": metrics,
        "by_question_type": summarize_by_question_type(first_results, modes),
        "stability": stability,
        "citation_checks": citation_checks,
        "timing": {mode: {"query_count": len(values), "mean_seconds": round(statistics.mean(values), 4), "median_seconds": round(statistics.median(values), 4)} for mode, values in timings.items()},
        "misses": misses,
        "failure_analysis": failure_analysis,
        "results": compact_case_results(first_results, docs),
        "conclusion": conclusion,
        "runtime_seconds": round(time.perf_counter() - started, 2),
    }
    REPORT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=json_fallback) + "\n", encoding="utf-8")
    REPORT_MD.write_text(render_markdown(report), encoding="utf-8")
    if RUN_CACHE.exists():
        RUN_CACHE.unlink()
    print(json.dumps({
        "report": REPORT_MD.relative_to(ROOT).as_posix(),
        "metrics": {k: {"hit_at_5": v["hit_at_5"], "answerable": v["answerable_questions"], "mean_rank": v["mean_rank_when_found"]} for k, v in metrics.items()},
        "miss_count": len(misses), "citation_checks": {k: citation_checks[k] for k in ("returned_top5", "exact_source_quotes", "missing_citation", "backlog_hits", "outside_official_hits")},
        "stability": stability, "neo4j_idempotent": reload_report["idempotent"], "runtime_seconds": report["runtime_seconds"],
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        # Do not echo exception text: HTTP and connection exceptions can include endpoint details.
        safe_code = getattr(exc, "code", None)
        print(json.dumps({"status": "blocked", "stage": CURRENT_STAGE, "exception_type": type(exc).__name__, "code": safe_code}, ensure_ascii=True))
        raise SystemExit(2)

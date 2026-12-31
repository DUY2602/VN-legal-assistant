# Local Neo4j Community Edition Setup (Stage 2.5 GraphRAG)

This document describes how teammates can start, restart, load, and verify the local **Neo4j Community Edition** instance used for Stage 2.5 GraphRAG benchmarking on the 10-document VBPL sample.

> **Security rule**: Never hardcode or commit `NEO4J_PASSWORD` in `docker-compose.neo4j.yml`, scripts, reports, or git history. Always store it in `.env` (which is gitignored).

---

## Verified Runtime Versions

| Component | Verified Version |
|---|---|
| Docker Image | `neo4j:5.26-community` |
| Neo4j Kernel | `5.26.35` (`community` edition) |
| Graph Data Science (GDS) Plugin | `2.13.16` (auto-installed via `NEO4J_PLUGINS=["graph-data-science"]`) |
| Python Driver (`neo4j`) | `6.4.1` (in `.venv`) |
| Bolt Endpoint | `bolt://localhost:7687` |
| Neo4j Browser | `http://localhost:7474` |

---

## 1. Environment Configuration (`.env`)

Add the following variables to your local `.env` file (replace `<your-strong-local-password>` with a local password of at least 8 characters):

```dotenv
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=<your-strong-local-password>
```

---

## 2. Start / Restart / Stop Commands

Make sure Docker Desktop is running (`docker info` succeeds), then run from the repository root:

```powershell
# Start Neo4j + GDS plugin in background
docker compose -f docker-compose.neo4j.yml up -d

# Check container health & status
docker compose -f docker-compose.neo4j.yml ps

# View startup logs (wait until "Started." appears)
docker logs --tail 30 vn-legal-neo4j

# Restart Neo4j (keeps data volume intact)
docker compose -f docker-compose.neo4j.yml restart

# Stop Neo4j (keeps data volume intact)
docker compose -f docker-compose.neo4j.yml down

# Full wipe & reset (deletes local Neo4j volumes)
docker compose -f docker-compose.neo4j.yml down -v
```

---

## 3. Load the Pruned 10-Doc Graph Snapshot (Idempotent)

Install the Python driver inside the project virtual environment (never globally):

```powershell
python -m venv .venv
.\.venv\Scripts\pip install neo4j python-dotenv rank_bm25
```

Run the idempotent loader (runs `MERGE` twice back-to-back and verifies identical node/edge counts against `reports/sample10_graph_viewer/graph_snapshot.json`):

```powershell
.\.venv\Scripts\python scripts/load_sample10_neo4j.py
```

---

## 4. Run the Stage 2.5 Benchmark, Incremental/Drift & GDS Suite

```powershell
.\.venv\Scripts\python scripts/benchmark_stage2_5_neo4j.py
```

This writes the full structured report to `reports/sample10_neo4j_stage2_5_report.json`, covering:
- 2x idempotent load check (exact match to `graph_snapshot.json`, `0` missing provenance fields)
- 2-method benchmark: **(A)** local BM25 + lexical RRF baseline vs **(B)** Neo4j Cypher graph retrieval across single-hop, multi-hop chains, exhaustive entity-clause recall, and shortest connecting paths
- Incremental update test (add doc, edit relation, delete relation, expire version) + intentional drift detection + cleanup
- Verbatim citation traceability from Neo4j edges back to `data/crawl_manifests/<vbpl_id>/*/normalized.txt` (`0/24` backlog docs)
- Fallback behavior verification when Neo4j is unreachable
- Neo4j GDS clustering (`gds.louvain.stats` and `gds.leiden.stats`)

---

## 5. Fallback Behavior When Neo4j Is Down

Neo4j is a **projection layer** over the source of truth (`normalized.txt` + `graph_snapshot.json` / Supabase chunks). If Neo4j is stopped or unreachable:
1. Connection attempts fail fast with `neo4j.exceptions.ServiceUnavailable` (configured with a short `connection_timeout`).
2. Retrieval catches `ServiceUnavailable` / `OSError` and automatically falls back to the local hybrid/BM25 chunk retriever (or Supabase hybrid RPC in production), setting `fallback_used=True` so user queries still return grounded legal passages with zero downtime.
3. Once Neo4j is restarted (`docker compose -f docker-compose.neo4j.yml up -d`), run `scripts/load_sample10_neo4j.py` to resynchronize idempotently.

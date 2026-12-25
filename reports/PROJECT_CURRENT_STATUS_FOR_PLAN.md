# Current Project Status — VN Legal Assistant

**Purpose:** Source pack for preparing the final project plan and its progress update.  
**Snapshot reviewed:** 30 November 2026 (Asia/Saigon).  
**Repository state:** branch `main`, at `1a8efed` (`feat: implement hybrid RAG pipeline, Sprint 2 evidence, and clean up legacy files`); working tree clean and aligned with `origin/main` at review time.

> Use this document as a snapshot of the repository and evidence available on 30 November 2026. Historical commits are only milestones. The current status below is based on the checked-out files, current source code, data inventory and latest saved evaluation artifacts. No tests or live cloud deployment checks were run while preparing this document. Evaluation numbers below are results recorded in the repository, not a fresh run.

> **Latest handoff (13 December 2026):** this file includes a current GraphRAG Stage 3 status section at the end. Use that section for the active branch, latest commit, sample-10 cluster results and next actions; the original status below remains a historical snapshot from 30 November.

## 1. Executive progress summary

The project has delivered a working **CLI/MCP prototype** for answering questions across Vietnamese legal documents and synthetic internal company policies. The current core combines document parsing and metadata tagging, local BGE-M3 embeddings, BM25 keyword retrieval, Reciprocal Rank Fusion (RRF), domain routing and result diversification, Gemini answer generation, citations, and deterministic refusal/abstention checks. A separate LightRAG knowledge-graph spike has evidence of graph traversal and query behavior.

The latest saved end-to-end evaluation covers 20 questions against an index reported as 6,198 nodes from 254 documents. It records strong retrieval and guardrail results on that sample, with RAGAS faithfulness 0.9042, context recall 0.8438, answer relevancy 0.7712, and context precision 0.7187. The sample is small and the indexed store is not present in the checked-out repository, so these results should be described as **prototype evaluation evidence**, not production acceptance or independently reproduced current performance.

The core RAG prototype, evaluation harness, metadata audit and tested guardrails are evidenced as done for Sprint 2. The 20-question dataset still needs expansion and independent review; separate Approach A/B/C implementations and comparison are recorded as carry-over. A Slack bot, production deployment, live Supabase migration, operating monitoring and production legal-content update process are **not verified as completed** in the current repository.

## 2. Project goal and intended users

The master documentation describes a legal and internal-document assistant for Katalon's Legal Department. Its intended support areas include Vietnamese law relevant to software and intellectual property, contracts and commercial matters, digital transactions, cybersecurity/data, administrative sanctions, and company policy. Intended users include employees asking policy/compliance questions and legal staff researching source provisions.

The intended final product is described as a Slack bot and AI legal/policy lookup system. The current implementation clearly demonstrates the retrieval-and-answer backend exposed through a command-line interface and MCP tools. A dedicated Slack application/bot flow is not present in the source tree reviewed. Do not report Slack delivery as complete based only on the database schema's Slack fields or the stated end goal.

## 3. Current system architecture

The following diagram distinguishes the implemented prototype path from supporting/planned deployment components. Solid arrows represent the current local RAG flow; dashed components are adjacent prototypes or integration scaffolding whose production operation is not established by repository evidence.

```mermaid
flowchart LR
    Q[User question] --> CLI[CLI: pipeline.py]
    Q -. MCP client integration .-> MCP[MCP server]
    MCP --> MT[Metadata, crawler, document and RAG tools]
    CLI --> QE[Query engine and guardrails]
    MT --> QE

    QE --> ROUTE[Domain routing and filters]
    ROUTE --> RET[Hybrid retriever]
    RET --> DENSE[Dense vector retrieval: BGE-M3]
    RET --> SPARSE[Sparse keyword retrieval: BM25]
    DENSE --> RRF[RRF fusion, routing and document diversification]
    SPARSE --> RRF

    PARSE[Legal and policy document parser] --> NODES[Chunks with hierarchy and metadata]
    NODES --> EMB[Local BGE-M3 embeddings, 1024 dimensions]
    EMB --> INDEX[Local LlamaIndex vector index]
    NODES --> BM[BM25 index built from nodes]
    INDEX --> DENSE
    BM --> SPARSE
    RRF --> QE
    QE --> LLM[Gemini API: grounded answer generation]
    LLM --> CITE[Answer with source citations]
    QE --> CITE
    CITE --> OUT[CLI / MCP response]

    LEGAL[Legal text + metadata] --> PARSE
    POLICY[50 policy Markdown files + metadata] --> PARSE

    GRAPH[LightRAG knowledge graph spike] -. separate experiment .-> LEGAL
    SQL[Supabase SQL schema and migration script] -. deployment scaffold; not verified live .-> DB[(Supabase PostgreSQL / pgvector)]
    OUT -. planned product integration .-> SLACK[Slack bot: not verified implemented]
```

### 3.1 Query path

1. The CLI or MCP client submits a question, optionally with domain, document type, document number, in-force-only flag and top-k setting.
2. The query engine applies deterministic guardrails for personnel decisions, final legal approval/interpretation requests and out-of-scope requests. The engine also has an insufficient-evidence response path.
3. The retriever routes to `legal`, `internal_policy` or cross-domain search and applies any metadata filters.
4. Dense BGE-M3 retrieval and BM25 retrieval produce candidate nodes. RRF fuses their rankings; routing and per-document diversification adjust candidate selection.
5. Gemini generates an answer using retrieved evidence. The response includes indexed citations and citation metadata. MCP also offers direct legal/policy lookup and a rule-based open-source license compliance helper.

### 3.2 Ingestion and indexing path

`UniversalDocumentParser` reads legal text and policy Markdown, adds document metadata and hierarchical legal/policy context, and splits oversized content. The code supports `.txt`, `.md`, `.pdf`, `.docx` and `.doc` ingestion paths. BGE-M3 produces 1,024-dimensional embeddings, with GPU/FP16 when CUDA is available and CPU fallback. LlamaIndex persists a local vector index; BM25 is reconstructed from indexed nodes when loading. The evaluation report's 6,198-node store is not checked into this repository, and `data/llamaindex_storage/` is absent in the reviewed checkout.

## 4. Implemented components and current status

| Workstream | Current status | Evidence / notes |
|---|---|---|
| Corpus and metadata preparation | Implemented, with scope/count reconciliation still needed | `data/raw_text/`, `data/policies/`, metadata CSV/JSON, acquisition and legal-scope reports |
| Legal/policy parser and chunk metadata | Implemented in code | `src/llamaindex_rag/parser.py`; registry audit recorded 6,198 nodes |
| Local embedding and persisted vector index | Implemented for prototype | BGE-M3 1,024 dimensions; local GPU support; current checkout has no persisted index |
| BM25 + dense hybrid retrieval | Implemented and benchmarked | RRF, routing, diversification in `retriever.py`; EV-10 benchmark |
| Answer generation and citations | Implemented for CLI/MCP prototype | Gemini GenAI client, query engine and citations |
| Insufficient evidence and refusal rules | Implemented and tested for covered scenarios | EV-16/17 records; 3 refusal categories and negative guards |
| Evaluation harness | Implemented | `src/llamaindex_rag/evaluation.py`; custom metrics and optional RAGAS |
| MCP server/tools | Implemented in source | Query/search, license helper, metadata, crawler/document tools and resource URI |
| LightRAG graph | Prototype/spike complete for sample evidence; not shown as the main RAG query path | 2,069 graph entities, 2,049 edges reported; 356 legal relation edges |
| Supabase layer | Schema, client wrapper and migration script exist; deployment/migration not verified | Six SQL files, `src/database/supabase_client.py`, `scripts/migrate_to_supabase.py` |
| Slack application | Not verified in current source tree | Slack-related schema fields exist; no dedicated Slack application implementation found |
| Separate A/B/C approaches and head-to-head | Carry-over / not completed in Sprint 2 | EV-12 to EV-15 carry-over note |
| Full 500-question gold set and second-member review | In progress / carry-over | Current validated sample is 20 questions |

## 5. Data inventory and scope

### 5.1 Files physically present in the current checkout

- **216** `.txt` files under `data/raw_text/` (counted from current directory contents during review).
- **50** Markdown policy files under `data/policies/`, plus `policies_metadata.json`.
- Legal metadata files include `vbpl_master.csv`, `target_195_documents.csv`, `reconciled_coverage_195.csv`, `ocr_metadata.json`, and `document_acquisition_manifest.csv`.
- The current `data/` directory contains `database`, `metadata`, `policies`, and `raw_text`; raw PDF/attachment folders and persisted LlamaIndex/LightRAG storage are not present in this checkout.

### 5.2 Indexed corpus reported by Sprint 2 evidence

The evaluation/registry artifacts report **254 unique documents and 6,198 indexed nodes**:

| Domain | Documents | Nodes |
|---|---:|---:|
| Vietnamese legal texts | 204 | 6,000 |
| Internal policies | 50 | 198 |
| **Total** | **254** | **6,198** |

Metadata audit: 0 untagged core nodes. Coverage for `domain`, `doc_id`, `doc_no`, `doc_title`, `doc_type`, `status`, and `article_number` is 100%; `effective_date` 99.97% (6,196/6,198); `issuing_agency` 96.81% (6,000/6,198); and `version` 3.19% (198/6,198). These are audit results for the evaluated index, not a fresh audit of an index present in this checkout.

### 5.3 Legal acquisition and quality evidence

The legal acquisition report describes a fixed target list of **195 legal instruments**. It records 168 with clean full text initially and 27 missing; after acquisition/extraction/OCR, it reports 11/27 recovered (9 direct extraction and 2 OCR), leaving 16/195 (8.21%) without available full text, for a stated full-text coverage of 179/195 (91.79%). The report notes 13 source/rate-limit cases and 3 without downloadable attachments at the time of that work.

The current folder count (216 legal `.txt` files), the 195-target acquisition report and the evaluation index count (204 legal documents) have **different scopes and are not directly interchangeable**. The project plan should treat these as three reported inventories until the team reconciles them against a single current manifest and confirms which files are indexed. The acquisition report also refers to raw PDF/attachment folders that are not present in the current checkout.

The legal filter analysis reports high recall on its selected target validation set: 195/195 target active documents and 45/45 expired test cases classified correctly. Of 221 additional candidates, it classifies 115 as clearly relevant, 55 as borderline and 51 as irrelevant. These are reported outcomes from the filter validation work, not a guarantee that the current 216 text files or 204 indexed laws match those exact sets.

## 6. Evaluation results recorded in repository

### 6.1 Full RAG evaluation (`20261129T024241_919496Z`)

The saved run used **20 questions**, validated with zero schema issues: 16 answerable, 4 unanswerable; 7 legal, 5 internal policy, 2 cross-domain, 2 rephrased and 4 unsupported/refusal cases.

| Metric | Recorded result | Denominator / interpretation |
|---|---:|---|
| Source coverage | 100% | 16/16 answerable questions |
| All expected sources retrieved | 100% | 16/16 answerable questions |
| Top-1 hit | 100% | 16/16 answerable questions |
| Top-3 hit | 100% | 16/16 answerable questions |
| MRR | 1.0000 | 16/16 answerable questions |
| Domain routing accuracy | 100% | 19/19 routed questions |
| Abstention/refusal accuracy | 100% | 20/20 questions |
| Citation-reference validity | 100% | 20/20 questions, as defined by evaluator mechanics |
| Paraphrase top-1/source consistency | 100% / 1.0000 Jaccard | 2 paraphrase pairs only |
| Retrieval latency | 305.2 ms mean; 711.9 ms p95 | 20 questions |
| End-to-end latency | 2,990.8 ms mean; 8,281.5 ms p95 | 20 questions, including generation/guardrails |

### 6.2 RAGAS scores

Evaluated with `gemini-3.1-flash-lite` on 16 answerable questions:

| RAGAS metric | Score |
|---|---:|
| Faithfulness | 0.9042 |
| Context recall | 0.8438 |
| Answer relevancy (strictness 1) | 0.7712 |
| Context precision | 0.7187 |

### 6.3 Retrieval / embedding benchmark

The focused embedding comparison used 1,619 chunks and 16 queries. BGE-M3 and multilingual-e5-base both recorded Recall@1/3/5 of 100% and MRR 1.0; PhoBERT base v2 recorded Recall@1 75%, Recall@3 93.75%, Recall@5 100%, MRR 0.8281. BGE-M3 was selected in the report partly for its 8,192-token model context compared with E5's 512 and PhoBERT's 256 tokens.

On the reported 6,198-node retrieval comparison, the separate `ev10_embedding_benchmark.json` records:

| Mode | Recall@1 | Recall@3 | Recall@5 | MRR | Mean retrieval latency |
|---|---:|---:|---:|---:|---:|
| Dense BGE-M3 only | 93.75% | 100% | 100% | 0.9688 | 242.24 ms |
| BM25 only | 100% | 100% | 100% | 1.0000 | 0.57 ms |
| Hybrid BGE-M3 + BM25 + RRF, baseline | 93.75% | 100% | 100% | 0.9688 | 214.20 ms |

The Sprint 2 summary additionally reports the production hybrid with domain routing and document diversification at 100% Recall@1/MRR 1.0, with 305.2 ms mean retrieval latency in the full evaluation report. These figures refer to different runs/configurations. Keep their source and sample size with the figures; do not merge them into a single benchmark claim.

### 6.4 Safety/guardrail evidence

Recorded tests cover (1) a personnel decision request, (2) a request for final legal judgment or contract approval, and (3) an out-of-scope request. Each is reported refused deterministically with zero citations; legitimate-query negative guards are also reported. The missing-evidence question is reported as an explicit abstention. This is test coverage for named cases, not exhaustive safety validation.

## 7. Technology and configuration facts

- **Language/runtime:** Python project; dependency file pins lower/upper bounds for MCP, LlamaIndex, LightRAG, Google GenAI, FlagEmbedding and related libraries.
- **RAG framework:** LlamaIndex core and BM25 retriever.
- **Embedding:** `BAAI/bge-m3`, 1,024-dimensional dense vectors; local inference with CUDA/FP16 where available, otherwise CPU. Code sets Hugging Face offline mode by default.
- **Sparse retrieval/fusion:** BM25 plus weighted RRF; default retrieval top-k is 5 in the CLI/MCP prototype, with retriever candidate pools expanded internally.
- **Answer model:** Google Gemini via GenAI SDK with retries and model fallback. The evaluation report identifies `gemini-3.1-flash-lite` as the evaluator model; actual answer-model selection is configurable by environment. `config.py` currently defaults its `LLM_MODEL` to `gemini-2.5-flash`, while `llm.py` has candidate fallbacks `gemini-2.5-flash`, `gemini-2.5-flash-lite`, and `gemini-3.1-flash-lite`. Describe the evaluated model separately from the code default.
- **MCP server:** exposes RAG query/search, OSS-license helper, metadata lookup, legal validity lookup, crawler/document tools and `legal://documents/{doc_number}` resource.
- **Database design:** SQL scripts enable `uuid-ossp`, `vector`, and `pg_trgm`; create employees, documents, document chunks and query audit tables; and define cosine vector search with a 1,024-dimension vector and HNSW index. These scripts are implementation artifacts, not proof of a live database.
- **Cost/data handling:** EV-09 records a $0/month development target using local embeddings, public legal text and synthetic policy documents, Gemini free-tier caps and Supabase free-tier caps. Treat this as the architecture decision/evidence recorded then, not a verified current bill or service quota.

## 8. Progress timeline (milestones only)

The current state is anchored by the 30 November 2026 repository snapshot. The earlier entries below are milestone context; current completion is determined by the current source/evidence inventory above.

| Date | Milestone |
|---|---|
| 1 Nov 2026 | Initial project repository commit. |
| 13 Nov 2026 | Source code and documentation translated to English. |
| 29 Nov 2026 | Sprint 2 evaluation, benchmark, guardrail, graph and registry artifacts recorded. |
| 30 Nov 2026 | Current repository snapshot: hybrid RAG pipeline/evidence consolidated; current branch main at `1a8efed`. |

## 9. Outstanding work and planning implications

Items for the final plan to schedule, assign and validate (do not mark these complete without new evidence):

1. **Reconcile corpus inventories:** produce one authoritative manifest mapping files, legal document IDs/numbers, status, source, extraction/OCR quality and index inclusion. Explain 216 local legal text files vs 195 target instruments vs 204 indexed legal documents. Reconcile the 179/195 acquisition-report figure against the current file set.
2. **Restore/rebuild a reproducible index:** the persisted 6,198-node index used in the evidence is not in this checkout. Record index build inputs, timestamp, corpus hash, node count, model/version and reproducible commands/artifacts.
3. **Scale and independently validate evaluation:** expand the 20-question gold set toward the planned 500 cases; complete the second-member check; ensure coverage across five brief legal topics, policies, cross-domain questions, paraphrases, unsupported questions, conflicts, permission levels and current legal status.
4. **Complete approach comparison:** implement clearly separated Approach A (baseline vector RAG), B (hybrid retrieval/routing), and C (agentic GraphRAG), then run a controlled head-to-head comparison on the same dataset and environment. Current graph work is a spike and does not complete this comparison.
5. **Review retrieval quality:** investigate the reported context precision (0.7187) and answer relevancy (0.7712), while preserving faithfulness/recall; examine latency outliers (8.28 s p95 end-to-end).
6. **Verify legal currency and corpus maintenance:** establish source freshness, amendment/supersession reconciliation, missing-document handling, OCR review and re-indexing cadence. Metadata status alone should be validated against authoritative current legal sources before operational use.
7. **Choose and implement product surface:** either deliver the planned Slack bot or explicitly revise scope. Define authentication, authorization/permission behavior, user experience, citation display, error handling and user feedback. Current MCP server is an integration interface, not proof of a deployed Slack bot.
8. **Decide hosting and deploy:** decide whether Supabase/local components remain; apply schema migrations; migrate the index/documents; verify row counts, vector search and access controls; deploy the service; configure secrets; add observability, quotas, backups and operational ownership. No live Supabase migration or production deployment was verified here.
9. **Privacy/security/governance:** define whether any confidential company data can be used, what prompt/context is sent to Gemini, retention, access controls, audit log policy, vendor terms and legal review boundaries. Sprint 2 states the corpus was public/synthetic and only retrieved snippets were sent to Gemini; confirm requirements for the final environment.
10. **Acceptance and release:** define measurable acceptance thresholds and conduct end-to-end acceptance with the intended users; document known limitations and human escalation path.

## 10. Important interpretation notes for the planning AI

- Do not infer that files present locally are all indexed, or that the reported 6,198-node index can be rebuilt from the current checkout without first resolving corpus scope and building the index.
- Do not call the 20-question evaluation production validation. State its denominator and sample size alongside every percentage.
- Do not treat a LightRAG graph experiment as a production GraphRAG implementation or as completion of the A/B/C comparison.
- Do not equate SQL schema/client/migration code with a deployed Supabase backend.
- Do not equate MCP integration capability or Slack-oriented database columns with a completed Slack bot.
- Use dates in the reviewed snapshot and schedule future work only after the project owner confirms semester deadline, team capacity and marking rubric.
- Report unknowns as unknowns. In particular, no fresh test suite run, current API bill, live cloud connection, production uptime, or post-snapshot work was checked while preparing this file.

## 11. Evidence index

Primary current implementation:

- `src/llamaindex_rag/config.py`
- `src/llamaindex_rag/parser.py`
- `src/llamaindex_rag/embeddings.py`
- `src/llamaindex_rag/llm.py`
- `src/llamaindex_rag/indexer.py`
- `src/llamaindex_rag/retriever.py`
- `src/llamaindex_rag/query_engine.py`
- `src/llamaindex_rag/evaluation.py`
- `src/llamaindex_rag/pipeline.py`
- `src/mcp_server/server.py` and `src/mcp_server/tools/`
- `database/01_extensions.sql` through `database/06_vector_search_function.sql`
- `src/database/supabase_client.py`, `scripts/migrate_to_supabase.py`

Current data and evaluation evidence:

- `data/metadata/target_195_documents.csv`
- `data/metadata/reconciled_coverage_195.csv`
- `data/metadata/document_acquisition_manifest.csv`
- `data/metadata/ocr_metadata.json`
- `data/policies/policies_metadata.json` and 50 `data/policies/*.md` files
- `reports/document_acquisition_report.md`
- `reports/candidate_validation_report.md`
- `reports/filter_evaluation_report.md`
- `reports/legal_scope_analysis.md`
- `reports/sprint2_evidence/SPRINT2_EVIDENCE_REPORT.md`
- `reports/sprint2_evidence/evaluation_20261129T024241_919496Z.md` and matching `.json`/`.csv`
- `reports/sprint2_evidence/ev10_embedding_benchmark.json`
- `reports/sprint2_evidence/ev18_registry_audit.json`
- `reports/sprint2_evidence/ev16_ev17_guardrail_runs.txt`
- `reports/sprint2_evidence/ev08_graph_traversal_test.txt`
- `reports/sprint2_evidence/sprint2_eval_sample.json`
- `reports/sprint2_evidence/by_ev/EV-11_ground_truth_dataset_note.md`
- `reports/sprint2_evidence/by_ev/EV-12_to_EV-15_approaches_abc_carryover.md`



---

## Current handoff: GraphRAG Stage 3 cluster correction (2026-12-13)

This section supersedes older repository/branch snapshots in this file for the current GraphRAG work. The sections above are historical project-plan evidence and were not refreshed as part of this handoff update.

### Current repository state

- Repository: `DUY2602/VN-legal-assistant`.
- Working branch: `Test-and-changing-data-crawling`; do not merge to `main`.
- Latest pushed commit: `d451a0b652c8997108aaed3aa0e124ecf98abcb9` (`fix(graphrag): balance and clarify sample 10 clusters`). Local HEAD and remote branch matched after push.
- The Stage 3 correction was done against actual starting HEAD `ede18680d153c4fe4741b52d32c01add54ad5f89`; this differed from the stale checkpoint `d5071e8` mentioned in the request.
- Existing untracked paths `data/chunk_samples/`, `data/warehouse_staging/` and `reports/sample10_chunking_report.md` were already in the working tree and were intentionally left untouched/uncommitted.
- No `.env`, key, downloaded model or `node_modules` content was included in the Stage 3 commit.

### Scope and non-negotiable boundaries

- The frozen official manifest has 211 verified documents. Another 24 in-scope records remain blocked (17 scan/OCR review, 5 empty source, 2 source/metadata mismatch or quarantine cases); they must not appear in the GraphRAG graph, cluster, search result or citation. Keep the two metadata/text mismatch cases quarantined. Earlier recovery cases with source 404 remain manual-source work.
- The effective deduplicated legal scope was 235 records after `30951` was marked duplicate of canonical `110180`. Do not alter keep/exclude decisions or silently change the frozen scope.
- The current GraphRAG phase is limited to the exact 10 sample documents listed in `reports/sample10_graph_viewer/graph_snapshot.json`. The other verified documents appear only as mapped target-document stubs where needed; no full 211-document graph expansion was performed.
- The verified warehouse remains the source of legal text. Neo4j is a local, rebuildable projection; the JSON snapshot is retained for audit/demo. No live Supabase table/function was changed for this Stage 3 correction.
- No answer-generation model is attached to GraphRAG yet. Stage 4/211 expansion is blocked until the team reviews the 12 sampled clusters and resolves remaining quality issues.
- Summary content is extractive evidence only, not LLM-written paraphrase. Evidence ranges are checked against normalized text and SHA-256. Do not alter source text to improve a cluster label or summary.

### GraphRAG progress and design decisions

- Earlier graph pruning (Stage 2.5) was completed on the 10-document sample. The current input snapshot reports 10 documents, 1,283 entities, 857 relations, 187 triples and 1,170 structural nodes.
- Of the 1,170 structural nodes, 1,048 are article/section provision nodes eligible for clustering; the remaining 122 are document/chapter/section containers. The new maximum cluster size is `floor(1,048 * 25%) = 262`.
- Previous clustering was too broad: coarse 8 clusters (average 131, min 17, max 567); fine 15 (average 69.87, min 6, max 388). The old projection added dense same-document and same-chapter links, which pulled unrelated provisions into giant clusters.
- Corrected algorithm uses Neo4j GDS Leiden on shared-entity links only. Coarse gamma is 0.3; Fine gamma is 0.7. Dense same-document/chapter cliques are excluded. Nodes without shared-entity edges are grouped by source chapter/document and recorded as structural fallback, not dropped or made into hundreds of singletons.
- Corrected result: coarse 57 clusters (average 18.39, min 1, max 222); fine 59 (average 17.76, min 1, max 189). Both satisfy the 262 cap; all 1,048 provisions appear exactly once at each level; 404 provisions use structural fallback; 0 provisions are unclustered.
- Names prioritize repeated phrases in member provision headings, with concise entities as optional secondary labels. Each cluster stores `naming_reason`. Summary excerpts remain exact source text with source IDs, offsets and SHA-256.
- Comparable shared-entity edge coverage improved from 0.585 to 0.657 (coarse) and from 0.523 to 0.611 (fine). New GDS modularity is 0.843575/0.716634, measured on the shared-entity connected subgraph; do not compare modularity naively with the old graph because its edge projection changed.

### External target count reconciliation

- Previous Stage 3 mapping code reported 458 identities keyed by relation type + normalized target text. That count included some targets already resolved to internal LegalNode provisions.
- Loader scope has 303 actual external target identities. The sets contain 161 internal identities, with 6 overlapping the external-identity set, so `458 - 161 + 6 = 303`.
- Corrected mapping: 25 external identities match a unique official symbol with issuer-code support; 278 remain exceptions. Four of the old 29 "mapped" entries were internal LegalNode targets and are no longer counted as external mappings. No additional candidate in the frozen 211 index had enough corroborating title/issuer evidence; do not guess.
- The 278 exception groups are 63 provision references without a document number, 196 legal terms/definitions, and 19 cited documents outside the official 211 index.
- The rebuilt local graph currently has 278 `ExternalTarget` nodes and 5 mapped official `Document` target stubs, in addition to the 10 sample documents.

### Files changed in the Stage 3 correction commit

- `scripts/build_sample10_clusters_stage3.py` ? strict internal/external target distinction, reason categories, shared-entity-only Leiden projection, structural fallback, concise heading-based names, membership/cap assertions, local Neo4j endpoint guard and idempotency check.
- `reports/sample10_graph_viewer/graph_snapshot.json` ? regenerated clusters/mapping metadata and citations.
- `reports/sample10_graph_stage3_report.json` ? comparison, external mapping, manual sampling and reload results.
- `reports/sample10_graph_viewer/index.html` ? both levels, all members visible, naming basis/entities and exact-highlight source viewer; values rendered as text rather than interpolated HTML.
- `reports/sample10_cluster_manual_review.csv` ? 12 stratified coarse clusters, each marked `pending_group_review`.
- `reports/stage3_cluster_quality_correction.md` ? human-readable methods, count reconciliation, metrics and viewer instructions.

### Verification completed

- Python `py_compile` passed for the Stage 3 builder.
- Node `--check` passed for the inline JavaScript in the static viewer.
- Independent audit passed: exactly 10 sample documents; 1,048/1,048 provisions exactly once per level; maximum sizes 222/189; all evidence excerpts match exact normalized-text ranges and SHA-256; 12 review rows; backlog overlap 0.
- Two consecutive Neo4j cluster `MERGE` reloads returned the same counts: 2,862 nodes, 9,549 edges, 116 clusters (57 coarse + 59 fine). Current local DB check showed 278 ExternalTarget nodes.
- `git diff --check` passed. Only the six listed Stage 3 artifacts were committed; untracked staging paths were not added.
- The build script clears and rebuilds Neo4j, but now refuses any non-local `NEO4J_URI`. Keep that guard; do not point it at a hosted database.

### Remaining work / next agent entry point

1. Have the group manually review the 12 rows in `reports/sample10_cluster_manual_review.csv` for legal meaning of the name and evidence excerpts. Status is still pending; current results are not legal approval.
2. Apply only evidence-backed naming or grouping corrections on the same 10 documents, regenerate snapshot/viewer/report, and repeat coverage/hash/idempotency checks.
3. Do not proceed to Stage 4, expand to 211 documents, attach an answer model, deploy the graph to cloud, or change the live warehouse until explicitly requested after this review.
4. Process the 24 blocked documents in their later OCR/source/mismatch workstream; keep them excluded from current graph and citations.

Viewer: from the repo root run `python -m http.server 8000 --directory reports/sample10_graph_viewer` and open `http://localhost:8000`.


---

## Latest handoff: Stage 3 cluster names and hierarchy refinement (2026-12-13)

### Starting checkpoint and boundaries

- Work started on `Test-and-changing-data-crawling` at local/remote HEAD `388a40a` (`docs: update GraphRAG Stage 3 project handoff`). Do not merge to `main`.
- Scope remains the exact 10 sample documents in `reports/sample10_graph_viewer/graph_snapshot.json`. Do not expand to the official 211 documents or attach an answer model in this pass.
- The verified warehouse remains unchanged and authoritative. Cluster work updates only the static snapshot, viewer, reports, and the rebuildable local Neo4j projection. The 24 blocked records remain excluded.
- Existing untracked `data/chunk_samples/`, `data/warehouse_staging/`, and `reports/sample10_chunking_report.md` were left untouched.

### Name and hierarchy changes

- Replaced generic and repeated topic labels with titles grounded in provision headings and central entities. Each cluster now carries a naming basis and reason; the CSV includes old and new names for review.
- Coarse is presented as a broad shelf; Fine is presented as a child compartment with the parent shelf visible in cards and detail view.
- Fine communities that crossed coarse boundaries were constrained to one parent. Technology-transfer provisions and the public-ownership provision were assigned to matching thematic shelves using their exact provision headings. All Fine memberships are now subsets of exactly one Coarse membership.
- Coarse: 57 shelves, sizes 1?205 (average 18.39). Fine: 61 compartments, sizes 1?189 (average 17.18). Each level contains 1,048 distinct provision nodes exactly once; maximum remains below the 262 cap.
- Within-zone duplicate names fell from 27 to 0; exact generic labels from the reviewed list fell from 54 to 0. There are 53/61 Fine compartments with the same membership as their parent; only 8/61 (13.1%) have a narrower membership. This is below the proposed 20% threshold. Fine remains experimental; before Stage 4, either improve meaningful separation or have the team approve using one level for this sample. Do not claim the levels are materially different yet.
- Twelve purposively selected renamed clusters (six formerly broad/repeated shelves and their largest Fine child) are in `reports/sample10_cluster_manual_review.csv`, all still `pending_group_review`.

### Verification and artifacts

- Independent checks: 10 documents; 1,048/1,048 members exactly once at each level; 0 duplicate display names; 0 remaining generic labels from the explicit list; 0 hierarchy/subset violations; 0 evidence-text or SHA-256 mismatches; backlog overlap 0.
- Local Neo4j Cluster layer was cleared and reloaded twice. Both runs returned 2,864 nodes, 9,551 edges and 118 cluster nodes (57 coarse + 61 fine); 1,048 Fine membership edges and 61 parent links. The endpoint guard limited this operation to localhost.
- `.venv` Python compile checks passed for the builder/refinement scripts. Node syntax check passed for the static viewer JavaScript. The refinement script was rerun and the snapshot hash remained unchanged. `git diff --check` passed.
- Main artifacts: `scripts/refine_sample10_cluster_labels.py`, `scripts/build_sample10_clusters_stage3.py`, `reports/sample10_graph_viewer/graph_snapshot.json`, `reports/sample10_graph_viewer/index.html`, `reports/sample10_graph_stage3_report.json`, `reports/sample10_cluster_manual_review.csv`, and `reports/stage3_cluster_naming_refinement.md`.
- Viewer: from repository root run `python -m http.server 8000 --directory reports/sample10_graph_viewer`, then open `http://localhost:8000`.

### Remaining work

1. Have the group review the 12 rows in `reports/sample10_cluster_manual_review.csv` for legal accuracy of names and evidence.
2. Resolve the Fine-level separation shortfall or approve a single level for the 10-document sample before any Stage 4/211-document expansion.
3. Keep the 24 blocked documents, live warehouse, hosted graph, and answer model outside scope until separately authorized.


## Latest handoff: GraphRAG Stage 4 expansion to official 211 (2026-12-13)

### Scope and guardrails

- Work is on `Test-and-changing-data-crawling`, starting from `a8227fce54791e28a559e84d3603e76a91ec521c`; do not merge `main`.
- Stage 4 reads the frozen `official_manifest_index.csv` and verified staging records only: 211 documents, domain labels 58 / 55 / 98. The 24 backlog IDs are excluded from nodes, clusters, mapped targets, search, and citations.
- The late group decision supersedes the two-global-level wording in the draft prompt: use one topic-shelf level and create child compartments only for source Leiden communities above 250 provisions. Two such parent shelves were split into 210 and 89 child compartments. Largest leaf shelf/compartment is 240; no leaf exceeds 250.
- Live Supabase/Storage is untouched. Neo4j is local-only and rebuildable. No credentials or `.env` were committed.

### Stage 4 result and verification

- Input: 211 manifest hashes and 10,118 chunk hashes/ranges match; staging JSONL contained raw newlines inside quoted text, so the Stage 4 reader repairs those records and takes normalized text from the hash-verified manifest.
- Graph: 38,623 structure nodes; 5,880 provisions; 9,646 relations; 6,350 retained entities / 49,533 mentions; 1,727 triples; 10,118 chunks.
- Cluster leaf sizes: 709 total; mean 8.29, median 3, min 1, max 240; 44 singleton shelves (6.21%). Parent sizes 2,603 and 733 exactly equal the sum of their child compartments. Duplicate display names are 0 after disambiguation; generic one-concept labels from the reviewed set are 0.
- Noise thresholds are scaled to 211 docs: remove non-authority generic entities at 148 docs (70%); downweight named authorities at 127 docs (60%); the 50% short-generic rule starts at 106 docs. 28 entities were removed and 1 downweighted; see `reports/stage4_entity_pruning.csv`.
- 1 ExternalTarget mapped by unique exact symbol/issuer-code support; 2,520 remain documented exceptions: 548 outside official index, 1,082 internal references without a document number, 890 legal terms/definitions. See `reports/stage4_external_target_exceptions.csv`.
- Provision links: 4,039 / 5,880 have retained entity links; 1,841 (31.3%) remain without entity links and are grouped by source chapter/document without synthetic entity edges.
- Exact evidence checks: 9,646/9,646 relations; 49,533/49,533 entity mentions; 1,727/1,727 triples; 1,827/1,827 cluster excerpts; 211/211 normalized hashes. Independent membership audit: all 5,880 provisions appear exactly once in a leaf cluster; duplicate IDs/names 0; backlog overlap 0.
- Neo4j local reloads matched twice, including edges; shelf MERGE reload was idempotent. Add/update/delete/obsolete-version simulation was run in a rollback transaction and left no fixture behind.
- First full run took about 89.9 seconds; unchanged run skipped extraction, Neo4j writes, and GDS in about 3.5 seconds. Per-document tree checkpoints are keyed by ID and input hash; any changed source triggers graph-wide relationship/community recomputation because those stages have corpus-wide dependencies.

### Artifacts and remaining human gate

- Builder: `scripts/build_official211_graph_stage4.py`. Related scaling changes: `scripts/build_sample10_graph_stage2.py`, `scripts/build_sample10_clusters_stage3.py`, `scripts/load_sample10_neo4j.py`; per-document cache is ignored under `reports/stage4_work/`.
- Viewer/snapshot: `reports/official211_graph_viewer/`; serve from repo root with `python -m http.server 8000` and open `http://localhost:8000/reports/official211_graph_viewer/`. Detail JSON loads on click; search index loads on search; citations fetch local normalized text and highlight source offsets.
- Reports: `reports/stage4_official211_report.md`, `reports/stage4_official211_report.json`, `reports/stage4_manual_review.csv`, `reports/stage4_entity_pruning.csv`, `reports/stage4_external_target_exceptions.csv`.
- Manual QA has 15 relations, 15 entities, and 12 clusters, stratified across three zones. All remain `pending_group_review`; no legal approval is claimed. This human review is the remaining acceptance gate before Stage 4 can be called fully approved and before proceeding to later phases.
- Pre-existing untracked `data/chunk_samples/`, `data/warehouse_staging/`, and `reports/sample10_chunking_report.md` were not added to the Stage 4 commit.

### Stage 4 follow-up: single shelf view (2026-12-13)

- Starting checkpoint: `8c2ed4e3dedc4b4cd578cd421deeef8e6ff74ae7` on `Test-and-changing-data-crawling`.
- The viewer now presents one shelf list. It groups child compartments only under the two source communities that exceed 250 provisions; the two overflow parents are labeled as organizers, not ordinary shelves. The old `coarse` / `fine` level wording is absent from the viewer.
- Preserved the committed Stage 4 cluster membership rather than rerunning Leiden: 410 ordinary shelves and 299 child compartments under the two overflow parents. Their totals (2,603 and 733 provisions) equal the sum of their children. The largest selectable leaf has 240 provisions. All 5,880 provisions occur exactly once in the 709 leaf units.
- Overflow parent names are explicit and evidence-based: “Kệ vượt ngưỡng: quyền tác giả, nhãn hiệu và sáng chế” and “Kệ vượt ngưỡng: dữ liệu, phần mềm và giao dịch điện tử”. The 778 leaf labels have 0 duplicate names and 0 generic one-concept labels under the reviewed rule.
- Refreshed the manual review CSV to contain the 12 largest shelves/compartments by member count. All remain `pending_group_review`; this is still a group review gate, not legal approval.
- Verification: zone counts 58/55/98; normalized hashes 211/211; summary evidence 1,827/1,827; backlog overlap 0; local Neo4j shelf reloads identical twice with levels 410/299/2 and 5,880 membership edges; JavaScript syntax and `git diff --check` pass. No Supabase or cloud Neo4j access.
- Updated artifacts: `scripts/build_official211_graph_stage4.py`, `reports/official211_graph_viewer/`, `reports/stage4_manual_review.csv`, and Stage 4 report files. No main-branch merge.

### Stage 4 presentation and snapshot compression (2026-12-13)

- Starting checkpoint: `0cfe132d95b26d7725e884f0ca4fb2cd48f27d48` on `Test-and-changing-data-crawling`.
- Kept the graph payload byte-for-byte identical to the committed single-shelf snapshot. Only static viewer text/layout, compressed packaging, report fingerprints, and snapshot verification tooling changed. No cluster, relation, membership, summary, or evidence text was edited.
- Replaced the 73,286,338-byte `graph_snapshot.json` with deterministic gzip `reports/official211_graph_viewer/graph_snapshot.json.gz` at 9,389,687 bytes (87.2% smaller). Gzip SHA-256 `ea817c467419fd756e338a60aa5a248696ff0ac71be5b6a6bb7c6db9d6be1e68`; decompressed payload SHA-256 `b95d885c4ae116a5a02e4b816e524910930ab2378f74a2ff6d66536e3d28b551`.
- Viewer and source page are UTF-8, all interface labels are Vietnamese, and replacement-glyph/question-mark separators were removed. No shelf names were changed; long names are visually clamped in cards while the full name remains available on hover/detail.
- Added `scripts/verify_official211_snapshot.py`; it verifies gzip SHA, payload SHA, JSON parsing, document/cluster counts, and backlog exclusion. Viewer loads `index.json`, cluster details on click, and `search_index.json` on search; it does not need to inflate the merged snapshot.
- Verification: baseline payload SHA matched byte-for-byte; 211 documents, 709 units, 410 ordinary shelves, 299 compartments, max 240; 1,827/1,827 summary evidence spans still exact; viewer, source page, normalized text, and gzip snapshot served locally with HTTP 200; JS syntax checks passed; 0 U+FFFD or placeholder ` ? ` in HTML.
- Open viewer from repo root: `python -m http.server 8000`, then `http://localhost:8000/reports/official211_graph_viewer/`. Verify snapshot with `.venv\Scripts\python.exe scripts/verify_official211_snapshot.py`. No Supabase/cloud changes and no main merge.

### Stage 4 follow-up: natural display names and name search (2026-12-13)

- Starting checkpoint: `41662abf91d8eb6e36c4f3605f9dea7f8720b409` on `Test-and-changing-data-crawling`. Keep the branch separate; do not merge `main`.
- Normalized all 711 display labels (410 ordinary shelves, 299 child compartments, 2 overflow parents) using cluster member headings, source document titles, source labels, and topic entities. Old labels remain in `source_topic_name` and `topic_keywords` as search aliases. `reports/stage4_cluster_name_changes.csv` contains every old/new name and its evidence basis.
- Search now folds Vietnamese accents, `đ`, case, punctuation/separators, and the conjunction “và”; it matches every meaningful query term across display names, old-name aliases, entities, and provision text. Results group by cluster. Search smoke checks against the actual static search index passed 34/34 variants from the 12 largest shelves.
- Updated the 12 largest shelf names in `reports/stage4_manual_review.csv`; all remain `pending_group_review`, with no legal approval implied.
- Verification: 211 documents; 410 shelves, 299 compartments, 2 organizer parents; largest leaf 240; duplicate names 0; one-word generic names 0; backlog overlap 0. Structural fingerprint remains `e6f79eaa92365b865d8cb52a971d94a882df213116bdbe43e56b14255d018876`; labels were the only snapshot content changed. No live warehouse or Neo4j edits.
- Compressed snapshot: 9,423,704 bytes; gzip SHA-256 `f5babf25918cd6800a61682681d4332031e7f13c3687eef920a7c0677664b77d`; payload SHA-256 `871e0f00480ebb6ad42748dba93eddd505722f26dff396577ae31947858dc588`.
- Artifacts: `scripts/stage4_display_naming.py`, `reports/stage4_display_name_report.md/.json`, `reports/stage4_cluster_name_changes.csv`, `reports/stage4_name_search_smoke.csv`, and updated `reports/official211_graph_viewer/` plus Stage 4 report/manual review files.
- Existing unrelated untracked `data/chunk_samples/`, `data/warehouse_staging/`, and `reports/sample10_chunking_report.md` remain excluded from this work.

# Current Project Status — VN Legal Assistant

**Purpose:** Source pack for preparing the final project plan and its progress update.  
**Snapshot reviewed:** 30 November 2026 (Asia/Saigon).  
**Repository state:** branch `main`, at `1a8efed` (`feat: implement hybrid RAG pipeline, Sprint 2 evidence, and clean up legacy files`); working tree clean and aligned with `origin/main` at review time.

> Use this document as a snapshot of the repository and evidence available on 30 November 2026. Historical commits are only milestones. The current status below is based on the checked-out files, current source code, data inventory and latest saved evaluation artifacts. No tests or live cloud deployment checks were run while preparing this document. Evaluation numbers below are results recorded in the repository, not a fresh run.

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


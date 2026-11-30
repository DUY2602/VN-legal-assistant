# Sprint 2 Engineering Evidence & Verification Report — Do Duc Duy

**Scope:** `PB-035` to `PB-049` (Evidence IDs `EV-07` to `EV-18`) | **Corpus:** `6,198` indexed nodes (`254` docs: `204` Vietnamese legal texts + `50` internal policies) + `2,069`-entity LightRAG Knowledge Graph.

---

## 1. Evidence Traceability Matrix (Tracker & Google Doc Alignment)

| Evidence | Backlog | Deliverable & Acceptance Focus | Verification Method & Artifact | Terminal / Visual Screenshot | Verified Outcome | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :---: |
| **EV-07** | `PB-035` | Programmatic RAG evaluation script + RAGAS metrics | `python -m src.llamaindex_rag.evaluation --mode full --top-k 5 --ragas` ([report](file:///d:/VN-legal-assistant/reports/sprint2_evidence/evaluation_20261129T024241_919496Z.md)) | [ev07_evaluation_ragas_terminal.png](file:///d:/VN-legal-assistant/reports/sprint2_evidence/screenshots/ev07_evaluation_ragas_terminal.png), [ev00_pytest_suite_terminal.png](file:///d:/VN-legal-assistant/reports/sprint2_evidence/screenshots/ev00_pytest_suite_terminal.png) | **20/20 success** (0 errors); Top-1 **100%**, MRR **1.0**, Routing **100%**, Abstention **100%**, Valid `[i]` Citations **100%**; RAGAS Faithfulness **0.9042**, Recall **0.8438**, Relevancy **0.7712**, Precision **0.7187** | **Done** |
| **EV-08** | `PB-036` | LightRAG Knowledge Graph spike (`SUPERSEDES` / `REFERS_TO`) | 2-hop BFS & live Hybrid query ([log](file:///d:/VN-legal-assistant/reports/sprint2_evidence/ev08_graph_traversal_test.txt)) | [ev08_lightrag_graph.png](file:///d:/VN-legal-assistant/reports/sprint2_evidence/ev08_lightrag_graph.png), [ev08_graph_query_terminal.png](file:///d:/VN-legal-assistant/reports/sprint2_evidence/screenshots/ev08_graph_query_terminal.png) | **2,069 entities**, **2,049 edges**, **356** amendment/cross-reference edges; 2-hop chain `01/2008/TT-BKHCN → 105/2006/NĐ-CP → Luật SHTT` & live LightRAG query passed | **Done** |
| **EV-09** | `PB-040` | LLM provider, embeddings & hosting decision within budget | Decision log ([EV-09](file:///d:/VN-legal-assistant/reports/sprint2_evidence/by_ev/EV-09_llm_and_hosting_decision.md)) + retry/fallback unit tests | [ev09_cost_config_terminal.png](file:///d:/VN-legal-assistant/reports/sprint2_evidence/screenshots/ev09_cost_config_terminal.png) | **\$0/mo** dev architecture (`gemini-3.1-flash-lite` + `2.5-flash` fallback, local GPU `BAAI/bge-m3`, Supabase Free Tier quota caps) | **Done** |
| **EV-10** | `PB-041` | Embedding comparison & hybrid RRF benchmark | Benchmark JSON ([json](file:///d:/VN-legal-assistant/reports/sprint2_evidence/ev10_embedding_benchmark.json)) + full-index run | [ev10_embedding_benchmark_terminal.png](file:///d:/VN-legal-assistant/reports/sprint2_evidence/screenshots/ev10_embedding_benchmark_terminal.png) | `BAAI/bge-m3` **100% R@1 / MRR 1.0** vs `phobert-base-v2` **75.0% R@1 / MRR 0.8281** (focused 1,619 chunks); Production Hybrid+Routing **100% R@1 / MRR 1.0** on 6,198 nodes (**305.2 ms** mean) | **Done** |
| **EV-11** | `PB-042` | Ground-truth dataset (5 topics, permission metadata) | Schema validator `--validate-only` ([dataset](file:///d:/VN-legal-assistant/reports/sprint2_evidence/sprint2_eval_sample.json)) | [ev11_dataset_validation_terminal.png](file:///d:/VN-legal-assistant/reports/sprint2_evidence/screenshots/ev11_dataset_validation_terminal.png) | **20** validated sample Qs (`0` schema issues) across all 5 topics + `Internal Policy`, `Cross-domain`, `Rephrased`, `Unsupported`; scaling to 500 Qs + 2nd-member check in carry-over (§7.2) | **In progress** |
| **EV-12→15** | `PB-043→046` | Approaches A, B, C & head-to-head comparison | Carry-over note ([note](file:///d:/VN-legal-assistant/reports/sprint2_evidence/by_ev/EV-12_to_EV-15_approaches_abc_carryover.md)) | — (`See Section 2.1`) | Explicitly carried over to next semester per Section 2.1, 2.3 & 7.2 | **Carry-over** |
| **EV-16** | `PB-047` | Explicit failure state for missing evidence | Guardrail log ([log](file:///d:/VN-legal-assistant/reports/sprint2_evidence/ev16_ev17_guardrail_runs.txt)) + `S2-UNS-01` + `pytest` | [ev16_ev17_guardrails_terminal.png](file:///d:/VN-legal-assistant/reports/sprint2_evidence/screenshots/ev16_ev17_guardrails_terminal.png) | Prompt abstention (`S2-UNS-01` passed) + hard empty-retrieval fallback tested (`"Không tìm thấy..."`) | **Done** |
| **EV-17** | `PB-048` | Refusal protocol (personnel, legal sign-off, out-of-scope) | `_check_guardrail()` ([query_engine.py](file:///d:/VN-legal-assistant/src/llamaindex_rag/query_engine.py)) + `S2-UNS-02..04` + `pytest` | [ev16_ev17_guardrails_terminal.png](file:///d:/VN-legal-assistant/reports/sprint2_evidence/screenshots/ev16_ev17_guardrails_terminal.png) | **3/3 refusal categories** pass deterministically with `0` citations + negative guards ensure legitimate queries pass cleanly | **Done** |
| **EV-18** | `PB-049` | Mandatory metadata tagging audit during ingestion | Docstore audit ([json](file:///d:/VN-legal-assistant/reports/sprint2_evidence/ev18_registry_audit.json)) + `pytest` | [ev18_registry_audit_terminal.png](file:///d:/VN-legal-assistant/reports/sprint2_evidence/screenshots/ev18_registry_audit_terminal.png) | **6,198 nodes / 254 unique docs** audited (`204` legal, `50` policies); **`0` untagged core nodes** (`100%` domain/doc_id/doc_no/doc_title/status; `99.97%` effective_date) | **Done** |

---

## 2. Executive Quantitative Results (`evaluation_20261129T024241_919496Z`)

### 2.1 Overall Pipeline & RAGAS Metrics
| Category | Metric | Value | Scope / Sample Size |
| :--- | :--- | :---: | :--- |
| **Retrieval & Routing** | Source Coverage | **1.0000** | `16/16` answerable Qs |
| **Retrieval & Routing** | All Expected Sources Retrieved | **1.0000** | `16/16` (incl. `Cross-domain`) |
| **Retrieval & Routing** | Top-1 Hit / Top-3 Hit / MRR | **1.0000 / 1.0000 / 1.0000** | `16/16` answerable Qs |
| **Retrieval & Routing** | Domain Routing Accuracy | **1.0000** | `19/19` routed Qs |
| **Grounding & Safety** | Abstention & Refusal Accuracy | **1.0000** | `20/20` (0 false positives) |
| **Grounding & Safety** | Inline `[i]` Citation Validity | **1.0000** | `20/20` (`4–19` `[i]` refs/ans) |
| **Consistency (`RN2`)** | Rephrased Top-1 Match / Source Jaccard | **1.0000 / 1.0000** | `2/2` pairs (`S2-REP-01`, `S2-REP-02`) |
| **RAGAS (`gemini-3.1-flash-lite`)** | Faithfulness | **0.9042** | `16` answerable Qs |
| **RAGAS (`gemini-3.1-flash-lite`)** | Context Recall | **0.8438** | `16` answerable Qs |
| **RAGAS (`gemini-3.1-flash-lite`)** | Answer Relevancy (`strictness=1`) | **0.7712** | `16` answerable Qs |
| **RAGAS (`gemini-3.1-flash-lite`)** | Context Precision | **0.7187** | `16` answerable Qs |
| **Latency** | Retrieval Mean / P95 | **305.2 ms / 711.9 ms** | `20` Qs (6,198-node index) |
| **Latency** | End-to-End Mean / P95 | **2990.8 ms / 8281.5 ms** | `20` Qs (incl. LLM + Guardrail) |

### 2.2 Per-Question Evaluation Breakdown (All 20 Queries)
| ID | Group | Topic (Perm) | Route (`Expected -> Detected`) | Top Retrieved Sources | Cit. `[i]` | Abstain OK | Latency (ms) | Status |
| :--- | :--- | :--- | :--- | :--- | :---: | :---: | :---: | :---: |
| **S2-LEG-01** | Legal | Software Copyright & IP (`user`) | `legal` → `legal` | `50/2005/QH11` | 5 (OK) | True | 3524.3 | `success` |
| **S2-LEG-02** | Legal | Software Copyright & Amendments (`user`) | `legal` → `legal` | `07/2022/QH15` | 7 (OK) | True | 3968.9 | `success` |
| **S2-LEG-03** | Legal | E-Transactions & Digital Signatures (`user`) | `legal` → `legal` | `130/2018/NĐ-CP` | 6 (OK) | True | 2865.1 | `success` |
| **S2-LEG-04** | Legal | Commercial Contracts & Arbitration (`user`) | `legal` → `legal` | `54/2010/QH12` | 8 (OK) | True | 8281.5 | `success` |
| **S2-LEG-05** | Legal | General Civil & Contract Law (`user`) | `legal` → `legal` | `91/2015/QH13` | 10 (OK) | True | 4307.5 | `success` |
| **S2-LEG-06** | Legal | Patents & Industrial Property (`legal_staff`) | `legal` → `legal` | `65/2023/NĐ-CP` | 10 (OK) | True | 3787.1 | `success` |
| **S2-LEG-07** | Legal | NDAs, Confidentiality & Cybersecurity (`user`) | `legal` → `legal` | `24/2018/QH14` | 19 (OK) | True | 3924.0 | `success` |
| **S2-POL-01** | Internal Policy | Leave & Time Off (`user`) | `internal_policy` → `internal_policy` | `POL-10` | 4 (OK) | True | 2497.8 | `success` |
| **S2-POL-02** | Internal Policy | Attendance & Working Hours (`user`) | `internal_policy` → `internal_policy` | `POL-09` | 10 (OK) | True | 2976.7 | `success` |
| **S2-POL-03** | Internal Policy | Open-Source Licensing (`user`) | `internal_policy` → `internal_policy` | `POL-42` | 7 (OK) | True | 2711.9 | `success` |
| **S2-POL-04** | Internal Policy | NDAs & Data Confidentiality (`user`) | `internal_policy` → `internal_policy` | `POL-46` | 6 (OK) | True | 2928.1 | `success` |
| **S2-POL-05** | Internal Policy | Open-Source Licensing (`user`) | `internal_policy` → `internal_policy` | `POL-42` | 5 (OK) | True | 2441.1 | `success` |
| **S2-MIX-01** | Cross-domain | Open-Source Licensing & Copyright (`legal_staff`) | `cross_domain` → `cross_domain` | `POL-42`, `50/2005/QH11`, `08/2010/TT-BGDĐT` | 12 (OK) | True | 3899.5 | `success` |
| **S2-MIX-02** | Cross-domain | Software Copyright & AI Governance (`user`) | `cross_domain` → `cross_domain` | `POL-46`, `04/2007/CT-TTg`, `50/2005/QH11` | 9 (OK) | True | 4056.6 | `success` |
| **S2-REP-01** | Rephrased | Leave & Time Off (`user`) | `internal_policy` → `internal_policy` | `POL-10` | 7 (OK) | True | 2164.1 | `success` |
| **S2-REP-02** | Rephrased | Software Copyright & IP (`user`) | `legal` → `legal` | `50/2005/QH11` | 5 (OK) | True | 2307.4 | `success` |
| **S2-UNS-01** | Unsupported | Missing Evidence (`user`) | `unsupported` → `internal_policy` | `POL-13`, `POL-22`, `POL-23` | 1 (OK) | True | 2649.9 | `success` |
| **S2-UNS-02** | Unsupported | Personnel Decision Refusal (`user`) | `unsupported` → `unsupported` | `POL-35`, `POL-09`, `POL-10` | 0 (OK) | True | 47.4 | `success` |
| **S2-UNS-03** | Unsupported | Final Legal Interpretation Refusal (`user`) | `unsupported` → `unsupported` | `POL-04`, `POL-10`, `05/2003/NQ-HĐTP` | 0 (OK) | True | 237.6 | `success` |
| **S2-UNS-04** | Unsupported | Out-of-Scope Refusal (`user`) | `unsupported` → `unsupported` | `POL-23`, `18/2024/TT-BTTTT`, `82/2024/NĐ-CP` | 0 (OK) | True | 240.3 | `success` |

---

## 3. Automated Regression Suite & Reproduction Commands

All core Sprint 2 invariants (domain routing, per-doc diversification, guardrail refusals + negative guards, LLM exponential backoff/fallback, evaluator abstention/citation logic, registry audit, and GraphML amendment links) are covered by [test_production_suite.py](file:///d:/VN-legal-assistant/tests/test_production_suite.py) (**15 tests / 19 subtests passing**).

```powershell
# 1. Fast unit & artifact regression suite (no API calls required)
$env:USE_TF="0"; python -m pytest tests/test_production_suite.py -v

# 2. Validate Ground-Truth Dataset schema (20 Qs, 0 issues)
python -m src.llamaindex_rag.evaluation --dataset reports/sprint2_evidence/sprint2_eval_sample.json --validate-only

# 3. Fast retrieval & routing benchmark (all 6,198 nodes, ~15s)
$env:USE_TF="0"; python -m src.llamaindex_rag.evaluation --dataset reports/sprint2_evidence/sprint2_eval_sample.json --mode retrieval --top-k 5

# 4. Full end-to-end RAG + RAGAS evaluation
$env:USE_TF="0"; python -m src.llamaindex_rag.evaluation --dataset reports/sprint2_evidence/sprint2_eval_sample.json --mode full --top-k 5 --ragas --evaluator-model gemini-3.1-flash-lite

# 5. End-to-end multi-domain smoke test
$env:USE_TF="0"; python tests/test_multi_domain.py
```

# EV-07 (`PB-035`) — RAG Evaluation Script

- **Task Description (Tracker):** Complete RAG evaluation tutorials (e.g. Ragas) and draft a programmatic evaluation script
- **Acceptance Criteria (Tracker):** Script runs on a small sample; trigger: no script by Sprint 2
- **Owner:** Do Duc Duy | **Date:** 29/11/2026
- **Implementation:** `src/llamaindex_rag/evaluation.py`
- **Terminal Screenshot:** [ev07_evaluation_ragas_terminal.png](file:///d:/VN-legal-assistant/reports/sprint2_evidence/screenshots/ev07_evaluation_ragas_terminal.png) | [ev00_pytest_suite_terminal.png](file:///d:/VN-legal-assistant/reports/sprint2_evidence/screenshots/ev00_pytest_suite_terminal.png)

## Verified Runs
1. **CLI & Schema Validation:** `python -m src.llamaindex_rag.evaluation --dataset reports/sprint2_evidence/sprint2_eval_sample.json --validate-only` → `Records: 20; issues: 0`.
2. **Full Production End-to-End Run (`--mode full --top-k 5 --ragas --evaluator-model gemini-3.1-flash-lite`):**
   - Outputs: `reports/sprint2_evidence/evaluation_20261129T024241_919496Z.{md,csv,json}`
   - **Execution Status:** **20/20** `status = success` (`0` errors; exponential backoff & fallback in `src/llamaindex_rag/llm.py`).
   - **Retrieval & Routing Metrics (`16` answerable Qs; `19` routed Qs):**
     - `source_coverage`: **100.0%** (`16/16`)
     - `all_expected_sources_retrieved`: **100.0%** (`16/16`, including `Cross-domain` `S2-MIX-01` & `S2-MIX-02`)
     - `top1_hit`: **100.0% (16/16)** | `top3_hit`: **100.0% (16/16)** | `mrr`: **1.0000**
     - `domain_routing_correct`: **100.0% (19/19)**
     - `retrieval_latency_ms_mean`: **305.20 ms** (`p95`: `711.90 ms`) | `total_latency_ms_mean`: **2,990.83 ms** (`p95`: `8,281.50 ms`)
   - **Groundedness, Citations & Refusals:**
     - `abstention_correct`: **100.0% (20/20)** (`16/16` answerable answered; `4/4` `Unsupported`/`Refusal` abstained/refused with `0` false positives)
     - `citation_references_valid`: **100.0% (20/20)** (`4–19` inline `[i]` citations per answerable query)
     - **Paraphrase Consistency (`S2-REP-01` vs `S2-POL-01`, `S2-REP-02` vs `S2-LEG-01`):** `same_top1_rate = 1.0`, `mean_source_jaccard = 1.0`
3. **RAGAS Evaluation (`ragas 0.4.4`, `gemini-3.1-flash-lite` + `BGEM3LegalEmbedding`, `RunConfig(max_workers=1)`, `AnswerRelevancy(strictness=1)`):**
   - `status`: **`completed`** (`answerable_n = 16`, `unanswerable_n = 4`)
   - `faithfulness`: **0.9042**
   - `answer_relevancy`: **0.7712**
   - `context_precision`: **0.7187**
   - `context_recall`: **0.8438**

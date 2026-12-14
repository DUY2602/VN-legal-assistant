# EV-09 (`PB-040`) — Decision Log: LLM Provider & Hosting Within Student Budget

- **Task Description (Tracker):** Select LLM provider and hosting/monitoring approach within the student budget
- **Acceptance Criteria (Tracker):** Choice recorded with cost, data-location and retention reasons; billing alert set
- **Owner:** Do Duc Duy | **Date:** 29/11/2026
- **Config / Code:** `src/llamaindex_rag/llm.py`, `src/llamaindex_rag/embeddings.py`, `src/database/supabase_client.py`, `.env.example`
- **Terminal Screenshot:** [ev09_cost_config_terminal.png](file:///d:/VN-legal-assistant/reports/sprint2_evidence/screenshots/ev09_cost_config_terminal.png)

## Decision Record
1. **Selected Architecture:**
   - **LLM Inference:** Google Gemini API (`gemini-3.1-flash-lite` primary with exponential-backoff retry & fallback chain `gemini-2.5-flash` → `gemini-2.5-flash-lite` in `src/llamaindex_rag/llm.py`) for development, with local Ollama open-weight alternative documented for sensitive/offline runs.
   - **Embeddings:** Local GPU `BAAI/bge-m3` (`1024-dim`, FP16 on RTX 4060) — **$0 API cost**.
   - **Vector & File Storage / Logging:** Local LlamaIndex (`6,198` nodes) + LightRAG (`2,069` nodes) for Sprint 2 prototype, paired with **Supabase Free Tier** (PostgreSQL + pgvector + Storage; 500 MB DB / 1 GB Storage cap).
2. **Cost & Budget:** **$0/month target** across student development (observed in `ev09_cost_config_terminal.png` and full 20-query RAGAS evaluation run `evaluation_20261129T024241_919496Z.json`).
3. **Data-Location & Retention Reasons:**
   - Only public Vietnamese legal texts (`vbpl.vn`) and synthetic/public internal policies (`POL-01`..`POL-50`) are processed in Sprint 2 (no real confidential Katalon IP or employee PII).
   - Document embeddings run **100% locally** (`HF_HUB_OFFLINE=1`), preventing bulk corpus transfer to external embedding APIs.
   - Only top-k retrieved context snippets are sent to Gemini API per query.
4. **Billing Alert / Quota Cap:**
   - Gemini Free Tier enforces hard RPM/TPM caps without attached credit card (`0 USD` spend ceiling; sequential `RunConfig(max_workers=1)` + `AnswerRelevancy(strictness=1)` cleanly completed 64 RAGAS evaluations under Free Tier limits).
   - Supabase Free Tier project enforces 500 MB DB / 1 GB storage quota without auto-overage billing.

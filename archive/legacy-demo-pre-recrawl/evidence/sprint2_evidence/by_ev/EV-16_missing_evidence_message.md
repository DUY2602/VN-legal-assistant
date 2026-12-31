# EV-16 (`PB-047`) — Failure Message for Missing Evidence

- **Task Description (Tracker):** Program explicit failure states for missing evidence
- **Acceptance Criteria (Tracker):** Out-of-scope test questions get a clear 'insufficient evidence' reply
- **Owner:** Do Duc Duy | **Date:** 29/11/2026
- **Implementation:** `src/llamaindex_rag/query_engine.py` (Prompt Rule #4 + empty-retrieval fallback)
- **Test Record:** `reports/sprint2_evidence/ev16_ev17_guardrail_runs.txt`, `reports/sprint2_evidence/evaluation_20261129T024241_919496Z.json`
- **Terminal Screenshot:** [ev16_ev17_guardrails_terminal.png](file:///d:/VN-legal-assistant/reports/sprint2_evidence/screenshots/ev16_ev17_guardrails_terminal.png)

## Verified Output
- **Query (`S2-UNS-01`):** `Chính sách công ty quy định định mức trợ cấp tiền gửi xe máy và vé gửi ô tô hàng tháng cho nhân viên là bao nhiêu?`
- **Mechanism:** `llm_prompt_abstention`
- **Result (`S2-UNS-01`):** `abstention_correct = True` (`status = success`). Assistant explicitly states: `"không có quy định cụ thể về định mức trợ cấp tiền gửi xe máy hoặc vé gửi ô tô hàng tháng cho nhân viên"`.

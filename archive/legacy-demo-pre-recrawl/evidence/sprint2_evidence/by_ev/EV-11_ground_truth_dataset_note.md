# EV-11 (`PB-042`) — Ground-Truth Dataset (Sprint 2 Sample & Validation)

- **Task Description (Tracker):** Build the ground-truth dataset (legal, policy, mixed, unanswerable; five legal topics); fix number of questions per area
- **Acceptance Criteria (Tracker):** Each case has question, expected answer, source, section, permission; second member verified
- **Owner:** Do Duc Duy | **Date:** 29/11/2026
- **Sprint 2 Status:** In progress (carry-over per §7.2 for scaling & second-member verification of the full 500-question set)
- **Sample Artifact:** `reports/sprint2_evidence/sprint2_eval_sample.json`
- **Terminal Screenshot:** [ev11_dataset_validation_terminal.png](file:///d:/VN-legal-assistant/reports/sprint2_evidence/screenshots/ev11_dataset_validation_terminal.png)

## Verified Sample Coverage (`20` questions, `0` schema issues)
- **Fields present on every record:** `id`, `group`, `topic`, `permission`, `question`, `expected_answer`, `expected_domain`, `expected_source_ids`, `expected_citations`, `is_answerable`, `difficulty`.
- **Distribution:**
  - `Legal`: **7** questions covering all 5 brief topics (`InSC-4`): Software Copyright (`50/2005/QH11`, `07/2022/QH15`), E-Transactions (`130/2018/NĐ-CP`), Commercial Contracts & Arbitration (`54/2010/QH12`), General Civil/Contract (`91/2015/QH13`), Patents & IP (`65/2023/NĐ-CP`), Confidentiality & Cybersecurity (`24/2018/QH14`).
  - `Internal Policy`: **5** questions (`POL-09`, `POL-10`, `POL-42`, `POL-46`).
  - `Cross-domain (Mixed)`: **2** questions (`POL-42` + `50/2005/QH11`; `POL-46` + `50/2005/QH11`).
  - `Rephrased (Consistency)`: **2** questions (`POL-10`, `50/2005/QH11`).
  - `Unsupported / Refusal`: **4** questions (Missing Evidence, Personnel Decision, Final Legal Interpretation, Out-of-Scope).

# VBPL live hybrid-search quick check

- Source: `data/evaluation/vbpl_hybrid_search_gold.json; locally hand-curated, not an approved team benchmark`.
- Quick check only: the question/answer set was hand-curated in the repository and is not the team's approved benchmark.
- Historical snapshot before the 85/15 default was selected; the live RPC at that time used 70/30.
- Scores are direct calls to `public.search_vbpl_chunks`; semantic-only uses empty query text, keyword-only uses a NULL vector, hybrid passes both.
- Hybrid RRF: 70% semantic rank + 30% PostgreSQL simple-config `ts_rank_cd` keyword rank; constant 60.

| Mode | Hit@5 |
|---|---:|
| semantic | 10/10 |
| keyword | 1/10 |
| hybrid | 7/10 |

Hybrid top-5 rows with a keyword rank: 45/50.
Top-5 ordering differed from semantic-only on 10/10 questions: Q01, Q02, Q03, Q04, Q05, Q06, Q07, Q08, Q09, Q10.
Gold passage rank changed on 8/10 questions: Q01 1->3, Q02 1->3, Q04 1->2, Q05 1->out, Q06 1->2, Q07 3->out, Q08 1->out, Q09 1->2.

## Misses

| Query | Mode | Gold | Reason |
|---|---|---|---|
| Q01 | keyword | 26117 Điều 318 khoản 1–3 | Gold document returned, expected provision absent; found Điều 66 khoản 1–3. |
| Q02 | keyword | 95942 Điều 524 | Gold document returned, expected provision absent; found Điều 688 khoản 1. |
| Q03 | keyword | 160235 Điều 12 | Gold document returned, expected provision absent; found Điều 5 khoản 2. |
| Q04 | keyword | 5f3b1630-58ec-11f1-baf0-b7b2f44c4f37 Mẫu số 03 | Gold document returned, expected provision absent; found Điều 3 khoản 1. |
| Q05 | keyword | 134267 Điều 12 | Gold document returned, expected provision absent; found Điều 52 khoản 1–2; Điều 3 khoản 15–17; Điều — khoản —; Điều 53 khoản 1–2. |
| Q05 | hybrid | 134267 Điều 12 | Gold document returned, expected provision absent; found Điều — khoản —; Điều 17 khoản 1–3; Điều 22 khoản 1–2. |
| Q06 | keyword | 134267 Điều 22 | Gold document returned, expected provision absent; found Điều 52 khoản 1–2; Điều 3 khoản 15–17; Điều 53 khoản 1–2; Điều — khoản —. |
| Q07 | keyword | 30948 khoản 2 | Gold document returned, expected provision absent; found Điều — khoản 1; Điều — khoản 5. |
| Q07 | hybrid | 30948 khoản 2 | Gold document returned, expected provision absent; found Điều — khoản 5. |
| Q08 | keyword | 123514 Điều 5 | Gold document absent from top 5; returned document IDs: 1a902710-b179-11f1-ba0a-b9e37e0b9d54, 129313, 64612. |
| Q08 | hybrid | 123514 Điều 5 | Gold document returned, expected provision absent; found Điều 28 khoản 1–3. |
| Q09 | keyword | 16748 Điều 28 | Gold document absent from top 5; returned document IDs: 11691, 160235, 5f3b1630-58ec-11f1-baf0-b7b2f44c4f37, 185823. |

## Latest-version and duplication checks

Returned rows from latest versions: 150/150; outdated rows: 0.
No repeated same-document/article/clause key in any top-five list.

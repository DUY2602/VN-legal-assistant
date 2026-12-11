# VBPL live hybrid-search quick check

- Source: `data/evaluation/vbpl_hybrid_search_gold.json; locally hand-curated, not an approved team benchmark`.
- Quick check only; this hand-curated question/answer set is not an approved team benchmark.
- Directly called the deployed `public.search_vbpl_chunks` RPC for semantic-only, attempted keyword-only, and hybrid modes.
- Hit@5 checks exact document ID plus expected article/clause or heading marker. Intended hybrid weighting: 70% semantic RRF + 30% PostgreSQL simple-config `ts_rank_cd`, RRF constant 60.
- Snapshot is from the deployed function before current edits to `database/08_vbpl_hybrid_search.sql`; the revised migration has not been applied.

| Method | Hit@5 / status |
|---|---:|
| Semantic | 10/10 |
| Keyword-only | unavailable |
| Hybrid | 10/10; no lexical contribution observed |

## Misses / unavailable mode

| Queries | Method | Reason |
|---|---|---|
| Q01, Q02, Q03, Q04, Q05, Q06, Q07, Q08, Q09, Q10 | Keyword-only | Passing a NULL vector still returned semantic ranks; all 50 returned top-five rows had `keyword_rank = NULL`, so this was not an isolated keyword-only ranking. |

## Interpretation

The tested hybrid result lists matched semantic-only results on all ten questions. This does not validate hybrid retrieval: the live RPC returned no keyword-ranked rows in the top five. The revised SQL separates semantic and keyword-only modes, tokenizes natural-language terms with OR, selects only each document latest version, and returns at most one chunk for a given document/article/clause. Apply that SQL migration and rerun the live script before using the new behavior.

The captured hybrid top-five lists had no repeated `(vbpl_id, article_number, clause_number)` key. Different clauses from the same article remain separate provisions and may both appear.

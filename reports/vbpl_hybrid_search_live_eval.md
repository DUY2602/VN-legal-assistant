# VBPL live hybrid-search quick check

- Source: `data/evaluation/vbpl_hybrid_search_gold.json; locally hand-curated, not an approved team benchmark`.
- This is a quick check, not an official evaluation: the question/answer set was hand-curated in this repository.
- Modes call the live RPC separately: semantic (empty text), keyword (NULL vector), and hybrid (both).
- Hybrid weighting: 70% semantic RRF + 30% PostgreSQL simple-config `ts_rank_cd`, RRF constant 60.
- The script only calls the live RPC; it does not apply SQL migrations. The migration in `database/08_vbpl_hybrid_search.sql` must match the deployed function.

| Method | Hit@5 |
|---|---:|
| semantic | unavailable |
| keyword | unavailable |
| hybrid | unavailable |

## Misses

No question completed; misses cannot be classified.

## Blocker

Live RPC stopped at the first call (mode `semantic`, APIError, code `57014`). The database cancelled the query, so no hit rate is claimed and this comparison is incomplete. The in-repo migration now skips keyword scoring when the query text is empty; apply the latest SQL in `database/08_vbpl_hybrid_search.sql` and rerun this script.

## Result

The RPC call did not return rows, so this run cannot confirm the latest-version filter, keyword contribution, or duplicate-provision behavior.

## Previous direct snapshot (before this reported reapplication)

The prior live RPC snapshot recorded semantic 10/10, hybrid 10/10 with no lexical ranks among returned top-five rows, and keyword-only unavailable. Those numbers describe the earlier deployed RPC and must not be presented as results for the latest database revision.

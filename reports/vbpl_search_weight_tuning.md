# VBPL hybrid-search weight quick check

- Source: Direct live RPC ranks for semantic-only and keyword-only, top 100 each; gold set is hand-curated in data/evaluation/vbpl_hybrid_search_gold.json.
- This is a quick check, not an official group benchmark.
- Measurement: direct semantic-only and keyword-only RPC calls (top 100 per mode), then local RRF reranking of their union. Duplicate document/article/clause passages are collapsed after scoring. This is a rank-data simulation, not a direct SQL call at each weight.
- Calibration: simulated 30% result 7/10; prior live 30% RPC result 7/10; match: True.
- Exact-reference experiment: with a 15% RRF base, prioritize candidates matching an exact document number or explicit Điều/Khoản; no arbitrary numeric bonus is used.

| Keyword weight | Hit@5 |
|---:|---:|
| 0% | 10/10 |
| 10% | 10/10 |
| 15% | 10/10 |
| 30% | 7/10 |
| Exact-reference gate | 10/10 |

## Misses by weight

| Weight | Query | Gold rank | Top-five reason |
|---:|---|---:|---|
| 30% | Q05 | out | Gold passage outside top 5; returned documents: 134267, 26001, 168208. |
| 30% | Q07 | out | Gold passage outside top 5; returned documents: 8588, 107727, 30948. |
| 30% | Q08 | out | Gold passage outside top 5; returned documents: 1a902710-b179-11f1-ba0a-b9e37e0b9d54, 129313, 123514, 5cd10f40-b179-11f1-9f95-4b11c946190b. |

## Exact-reference gating

Questions containing an explicit citation/article/clause number: none (0/10).
Questions where an exact match was available in the returned candidates: none (0/10).
With no explicit references in this set, exact-reference gating falls back to semantic-only ranking; this set cannot validate the boost on a query that actually names a provision.

## Selection

Selected configuration: 15% keyword / 85% semantic. It is the highest tested keyword weight that did not reduce hit@5 versus the 0% baseline. Reapply `database/08_vbpl_hybrid_search.sql` for this choice to become the live default.

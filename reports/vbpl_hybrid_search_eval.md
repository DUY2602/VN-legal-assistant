# VBPL hybrid-search gold-set evaluation

- Historical 70/30 local shadow run, superseded by the direct RPC measurements in `reports/vbpl_hybrid_search_live_eval.md` and the weight tuning in `reports/vbpl_search_weight_tuning.md`.
- Shadow evaluation reads only rows whose version has `index_eligible=true`; corpus checked: 211 versions / 10,118 chunks.
- Hybrid score: weighted reciprocal-rank fusion, 70% semantic rank + 30% keyword rank, RRF constant 60. SQL keyword ranking is PostgreSQL `ts_rank_cd` with `simple` text configuration; it is not BM25 or the original keyword ranking algorithm.
- This run evaluates a local shadow implementation because `search_vbpl_chunks` is not yet installed in Supabase. Its token-overlap keyword rank approximates, but does not exactly reproduce, PostgreSQL `ts_rank_cd`.
- Hit@5: 9/10 (90.0%).

## Gold queries

| ID | Gold key | Rank | Result |
|---|---|---:|---|
| Q01 | 26117 Điều 318 khoản 1–3 | 1 | đạt |
| Q02 | 95942 Điều 524 | 1 | đạt |
| Q03 | 160235 Điều 12 | 1 | đạt |
| Q04 | 5f3b1630-58ec-11f1-baf0-b7b2f44c4f37 Mẫu số 03 | 1 | đạt |
| Q05 | 134267 Điều 12 | — | trượt |
| Q06 | 134267 Điều 22 | 1 | đạt |
| Q07 | 30948 khoản 2 | 2 | đạt |
| Q08 | 123514 Điều 5 | 1 | đạt |
| Q09 | 16748 Điều 28 | 1 | đạt |
| Q10 | 15694 | 1 | đạt |

## Câu trượt

| ID | Câu hỏi | Gold | Lý do |
|---|---|---|---|
| Q05 | Giấy phép cấp cho tổ chức cung cấp dịch vụ chứng thực chữ ký số công cộng có thời hạn bao nhiêu năm? | 134267 | Gold văn bản có trong top 5 nhưng điều khoản gold không vào top 5; các đoạn xếp trước/đi kèm: 134267 Điều 17 khoản 1–3; 134267 Điều — khoản —; 134267 Điều 18 khoản 1–2; 26001 Điều 1 khoản 1–6; 134267 Điều 22 khoản 1–2. |

## Giới hạn triển khai

Migration `database/08_vbpl_hybrid_search.sql` và client RPC đã được chuẩn bị. Máy hiện chỉ có Supabase URL + service-role key; không có quyền thực thi DDL, DB password, Management API token, hoặc RPC SQL executor. Vì vậy migration chưa được áp dụng và hit@5 trên đây là shadow test, chưa phải đo RPC đang chạy trong Supabase.

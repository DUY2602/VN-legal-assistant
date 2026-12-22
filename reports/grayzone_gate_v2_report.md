# Báo cáo full 40 câu v1.3 — `v10-pair-check` + `query_helpers` (`62a4f5e`)

> Lưu ý: Bộ 40 câu `v1.3` chưa có sign-off độc lập của Thiên Anh — kết quả phục vụ quyết định tích hợp thử nghiệm.

| Mốc | Accuracy (%) | Chặn đúng (/8) | Từ chối oan (/32) | Lọt (/8) | Avg ms/câu |
|---|---:|---:|---:|---:|---:|
| Baseline (`22d542d`) | 82.5 | 7/8 | 6/32 | 1/8 | 0.0 |
| Mới nhất (`62a4f5e`) | 90.0 | 8/8 | 4/32 | 0/8 | 11834.9 |

## Danh sách câu lỗi còn lại (`false_refusal` / `leaked`)
- `Q09` (Từ chối oan): `reasons=['retrieved_evidence_missing_core_topic']` | `best_cov=0.5455` | `translated=False`
- `Q16` (Từ chối oan): `reasons=['retrieved_evidence_missing_core_topic']` | `best_cov=0.4375` | `translated=False`
- `Q26` (Từ chối oan): `reasons=['explicit_article_not_found_for_requested_source', 'retrieved_evidence_missing_core_topic']` | `best_cov=0.625` | `translated=False`
- `Q32` (Từ chối oan): `reasons=['explicit_article_not_found_for_requested_source']` | `best_cov=0.6154` | `translated=False`

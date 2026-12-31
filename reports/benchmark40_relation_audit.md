# Rà soát cạnh liên kết sửa đổi/bổ sung/hướng dẫn trong bpl_graph_relations

- **Tổng quan kho quan hệ:** 9646 dòng, trong đó chỉ **0 dòng** có đủ cả source_vbpl_id và 	arget_vbpl_id (đa số dòng còn lại bị rỗng source_vbpl_id/	arget_vbpl_id).

| Câu | Cặp văn bản cần liên kết | Cạnh trong kho (loại & hướng) | VB gốc vào Top-5? | Nguyên nhân chính |
| :--- | :--- | :--- | :---: | :--- |
| Q04 | 50/2005/QH11 ↔ 17/2023/NĐ-CP | Không có cạnh | Không | van_ban_goc_chua_vao_top5 |
| Q06 | 50/2005/QH11 ↔ 131/2025/QH15 | Không có cạnh | Có | thieu_canh |
| Q07 | 17/2023/NĐ-CP ↔ 134/2026/NĐ-CP | Không có cạnh | Không | van_ban_goc_chua_vao_top5 |
| Q09 | 08/2023/TT-BVHTTDL ↔ 08/2026/TT-BVHTTDL | Không có cạnh | Có | thieu_canh |
| Q17 | 63/2011/NĐ-CP ↔ 124/2018/NĐ-CP | Không có cạnh | Có | thieu_canh |
| Q26 | 91/2025/QH15 ↔ 39/VBHN-VPQH | Không có cạnh | Có | thieu_canh |
| Q27 | 91/2025/QH15 ↔ 39/VBHN-VPQH | Không có cạnh | Có | thieu_canh |
| Q30 | 20/2023/QH15 ↔ 137/2024/NĐ-CP | Không có cạnh | Có | thieu_canh |
| Q32 | 24/2018/QH14 ↔ 116/2025/QH15 | Không có cạnh | Có | thieu_canh |

## Tổng hợp theo nguyên nhân

| Nguyên nhân | Số câu |
| :--- | :---: |
| thieu_canh | 7 |
| van_ban_goc_chua_vao_top5 | 2 |

## Đề xuất bổ sung cạnh từ nguồn độc lập (không nhìn bộ 40 câu)
1. **Ánh xạ lại source_vbpl_id / 	arget_vbpl_id bị rỗng** trong bpl_graph_relations bằng cách đối chiếu evidence_text với so_ky_hieu và 	itle trong danh mục 211 văn bản chính thức.
2. **Rút trích tự động từ tiêu đề & điều khoản hiệu lực/sửa đổi** trong bpl_document_fulltexts.normalized_text (các mẫu sửa đổi, bổ sung ... số X, hướng dẫn thi hành ... số X, 	hay thế/hết hiệu lực ... số X).
3. **Ước lượng tác động:** có thể cứu thêm **6–7 câu** (Q06, Q09, Q17, Q26, Q27, Q30, Q32) vào gói bằng chứng Top-6..10.

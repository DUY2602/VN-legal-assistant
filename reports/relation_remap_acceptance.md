# Nghiệm thu ánh xạ cạnh liên kết (vbpl_graph_relations)

- **Bản chụp khôi phục trước khi ghi:** Phần 2 chưa lưu bản chụp danh sách dòng riêng trước khi ghi; bản chạy thử a607111 đã ghi nhận trạng thái nền 0/9.646 dòng có đủ nguồn & đích.
- **Trạng thái kho chung hiện tại:** 9646 dòng tổng cộng; **668 dòng** đủ nguồn & đích (mapped_both); **0 dòng** chỉ có mã nguồn được ghi (8.969 dòng source_only chưa ghi mã nguồn lên kho chung); **9 dòng mơ hồ** giữ nguyên để trống; chạy lại lần 2 đổi **0 dòng** (idempotent).

## 1. Phân bố 668 dòng đủ nguồn & đích theo loại quan hệ

| Loại quan hệ | Số dòng | Dùng được cho kéo sửa đổi/hướng dẫn? |
| :--- | :---: | :---: |
| refers_to | 352 | Không (tham chiếu/định nghĩa/chế tài) |
| amends | 230 | Có |
| guides | 79 | Có |
| supplements | 5 | Có |
| supersedes | 2 | Có |

## 2. Trạng thái 9 câu sửa đổi/bổ sung/hướng dẫn/đối chiếu

| Câu | Cặp văn bản | Cạnh hiện có (loại & hướng) | VB gốc Top-5? | Khâu hỏng |
| :--- | :--- | :--- | :---: | :--- |
| Q04 | 50/2005/QH11 ↔ 17/2023/NĐ-CP | Không có cạnh | Không | chua_co_canh |
| Q06 | 50/2005/QH11 ↔ 131/2025/QH15 | Không có cạnh | Có | chua_co_canh |
| Q07 | 17/2023/NĐ-CP ↔ 134/2026/NĐ-CP | fwd:[] rev:['amends', 'amends'] | Không | van_ban_goc_chua_vao_top5 |
| Q09 | 08/2023/TT-BVHTTDL ↔ 08/2026/TT-BVHTTDL | Không có cạnh | Có | chua_co_canh |
| Q17 | 63/2011/NĐ-CP ↔ 124/2018/NĐ-CP | fwd:[] rev:['amends', 'amends', 'amends'] | Có | da_keo_nhung_khong_phai_doan_bat_buoc |
| Q26 | 91/2025/QH15 ↔ 39/VBHN-VPQH | Không có cạnh | Có | chua_co_canh |
| Q27 | 91/2025/QH15 ↔ 39/VBHN-VPQH | Không có cạnh | Có | chua_co_canh |
| Q30 | 20/2023/QH15 ↔ 137/2024/NĐ-CP | Không có cạnh | Có | chua_co_canh |
| Q32 | 24/2018/QH14 ↔ 116/2025/QH15 | Không có cạnh | Có | chua_co_canh |

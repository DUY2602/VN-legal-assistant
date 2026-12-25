# Tự chẩn đoán điểm yếu bộ 40 câu (v1.2)

## 1. Bảng chẩn đoán 26 câu chưa đạt đủ điều khoản bắt buộc (Combined)

> **Định nghĩa đếm:** Số câu có `Recall@5 < 1.0` ở chế độ `Combined` (tính cả câu trượt hẳn Top-5 lẫn câu thiếu 1 phần điều khoản bắt buộc; `32 - 6 đạt 100% = 26` câu).

| Câu | Vùng | Loại | Hit@5 | Recall@5 | MRR | Nguyên nhân chính | Nguyên nhân phụ | Điều khoản thiếu trong Top-5 (số đoạn) |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- | :--- | :--- |
| Q03 | V1 | A1 | 0 | 0.00 | 0.000 | xep_hang_thap | viet_tat_chua_mo_rong | 160235:Điều 12 (1) |
| Q04 | V1 | A2 | 1 | 0.50 | 0.200 | thieu_lien_ket_sua_doi_huong_dan | xep_hang_thap | 16748:Điều 39 (1) |
| Q05 | V1 | A2 | 0 | 0.00 | 0.000 | viet_tat_chua_mo_rong | thieu_lien_ket_sua_doi_huong_dan | 147004:Điều 17, 95942:Điều 115 (2) |
| Q06 | V1 | A3 | 1 | 0.33 | 0.200 | thieu_hieu_luc_chuyen_tiep | xep_hang_thap | 16748:Điều 6, 187492:Điều 2 (2) |
| Q07 | V1 | A3 | 0 | 0.00 | 0.000 | timeout_ky_thuat | thieu_hieu_luc_chuyen_tiep | 160235:Điều 22, 2e11a490-607e-11f1-8ef2-132418de204d:Điều 36, 2e11a490-607e-11f1-8ef2-132418de204d:Điều 7 (3) |
| Q09 | V1 | A5 | 0 | 0.00 | 0.062 | thieu_lien_ket_sua_doi_huong_dan | khong_vao_ung_vien | 160708:Điều 1, 5f3b1630-58ec-11f1-baf0-b7b2f44c4f37:Điều 4, 5f3b1630-58ec-11f1-baf0-b7b2f44c4f37:Điều 5, 5f3b1630-58ec-11f1-baf0-b7b2f44c4f37:Đầu văn bản (5) |
| Q15 | V2 | A2 | 0 | 0.00 | 0.000 | thieu_lien_ket_sua_doi_huong_dan | khong_vao_ung_vien | 165913:Điều 52, 165913:Điều 9, 95942:Điều 119 (4) |
| Q16 | V2 | A2 | 0 | 0.00 | 0.000 | viet_tat_chua_mo_rong | thieu_lien_ket_sua_doi_huong_dan | 147004:Điều 17, 95942:Điều 295 (3) |
| Q17 | V2 | A3 | 1 | 0.50 | 0.500 | thieu_lien_ket_sua_doi_huong_dan | xep_hang_thap | 131266:Điều 1 (4) |
| Q18 | V2 | A4 | 0 | 0.00 | 0.062 | viet_tat_chua_mo_rong | khong_vao_ung_vien | 95942:Điều 117 (4) |
| Q19 | V2 | A5 | 1 | 0.50 | 0.333 | thieu_lien_ket_sua_doi_huong_dan | xep_hang_thap | 95942:Điều 418 (1) |
| Q22 | V3 | A1 | 1 | 0.50 | 0.500 | thieu_hieu_luc_chuyen_tiep | xep_hang_thap | 179252:Điều 38 (1) |
| Q23 | V3 | A1 | 1 | 0.50 | 0.500 | thieu_hieu_luc_chuyen_tiep | xep_hang_thap | 179252:Điều 38 (1) |
| Q24 | V3 | A1 | 1 | 0.50 | 1.000 | thieu_hieu_luc_chuyen_tiep | xep_hang_thap | 165913:Điều 52 (1) |
| Q25 | V3 | A1 | 1 | 0.50 | 1.000 | thieu_hieu_luc_chuyen_tiep | xep_hang_thap | 165913:Điều 52 (1) |
| Q26 | V3 | A2 | 1 | 0.33 | 0.333 | thieu_hieu_luc_chuyen_tiep | xep_hang_thap | 165770:Điều 21, 179252:Điều 38 (4) |
| Q27 | V3 | A2 | 1 | 0.75 | 1.000 | thieu_hieu_luc_chuyen_tiep | xep_hang_thap | 179252:Điều 38 (1) |
| Q28 | V3 | A2 | 0 | 0.00 | 0.062 | viet_tat_chua_mo_rong | thieu_lien_ket_sua_doi_huong_dan | 165913:Điều 10, 165913:Điều 52, 95942:Điều 119 (4) |
| Q29 | V3 | A2 | 1 | 0.67 | 0.500 | thieu_hieu_luc_chuyen_tiep | xep_hang_thap | 168208:Điều 41 (1) |
| Q30 | V3 | A3 | 1 | 0.25 | 1.000 | thieu_hieu_luc_chuyen_tiep | xep_hang_thap | 165913:Điều 12, 171147:Điều 22, 171147:Đầu văn bản (6) |
| Q31 | V3 | A3 | 1 | 0.50 | 0.250 | thieu_lien_ket_sua_doi_huong_dan | xep_hang_thap | 132957:Điều 26 (1) |
| Q32 | V3 | A3 | 1 | 0.67 | 1.000 | thieu_hieu_luc_chuyen_tiep | xep_hang_thap | 132957:Điều 43 (1) |
| Q33 | V3 | A4 | 1 | 0.50 | 1.000 | thieu_hieu_luc_chuyen_tiep | xep_hang_thap | 165913:Điều 52 (1) |
| Q34 | V3 | A4 | 1 | 0.50 | 1.000 | thieu_hieu_luc_chuyen_tiep | xep_hang_thap | 179252:Điều 38 (3) |
| Q35 | V3 | A5 | 1 | 0.50 | 1.000 | thieu_hieu_luc_chuyen_tiep | xep_hang_thap | 165913:Điều 52 (2) |
| Q36 | V3 | A5 | 0 | 0.00 | 0.071 | thieu_lien_ket_sua_doi_huong_dan | khong_vao_ung_vien | 179252:Điều 3, 179252:Điều 38 (2) |

## 2. Chẩn đoán lỗi cổng báo thiếu căn cứ (0.40 mặc định / 0.45 đề xuất)

| Nhóm câu | Vùng | Lỗi cổng | Nguyên nhân | Bằng chứng bề mặt |
| :--- | :---: | :--- | :--- | :--- |
| Q37 (R1) | V3 | Từ chối sót (0.40/0.45) | cong_dem_tu_neo_be_mat | Trùng từ khóa Luật 91/2025 (dữ liệu cá nhân) |
| Q39 (R3) | V3 | Từ chối sót (0.40/0.45) | cong_dem_tu_neo_be_mat | Trùng từ khóa dữ liệu cá nhân/vi phạm |
| Q38/Q40 (R2/R4) | V3 | Từ chối sót (0.40) | cong_dem_tu_neo_be_mat | Điểm bao phủ >= 0.40 do từ khóa chung |
| Q01,Q03,Q16,Q18,Q26,Q27 | V1 | Từ chối nhầm (0.45) | cong_dem_tu_neo_be_mat | Ngưỡng 0.45 chặn nhầm câu tên viết tắt/tiếng Anh |

## 3. Xếp hạng mảng yếu theo số câu & số đoạn căn cứ ảnh hưởng

| Hạng | Nhóm nguyên nhân | Số câu | Số đoạn thiếu | Vùng 1 / 2 / 3 |
| :---: | :--- | :---: | :---: | :---: |
| 1 | thieu_hieu_luc_chuyen_tiep | 13 | 25 | 1 / 0 / 12 |
| 2 | `cong_dem_tu_neo_be_mat` | 10 | 0 | 2 / 2 / 6 |

> **Định nghĩa đếm lỗi cổng:** `10` câu duy nhất bị cổng quyết định sai ở ít nhất một trong hai ngưỡng `0.40` hoặc `0.45` (`Q37, Q38, Q39, Q40` từ chối sót; `Q01, Q03, Q16, Q18, Q26, Q27` từ chối nhầm).
| 3 | thieu_lien_ket_sua_doi_huong_dan | 7 | 18 | 2 / 3 / 2 |
| 4 | viet_tat_chua_mo_rong | 4 | 13 | 1 / 2 / 1 |
| 5 | timeout_ky_thuat | 1 | 3 | 1 / 0 / 0 |
| 6 | xep_hang_thap | 1 | 1 | 1 / 0 / 0 |

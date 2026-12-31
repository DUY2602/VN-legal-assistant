# Báo cáo thí nghiệm cổng 3 vùng (Gray-zone Gate)

> Lưu ý: Bộ 40 câu `v1.3` còn nhỏ và chưa có sign-off độc lập của Thiên Anh — kết quả chỉ mang tính **chọn hướng thử nghiệm**.

- Công thức chọn ngưỡng (trên phân bố toàn bộ 40 câu): `T_low = p25 = -1.0`, `T_high = p60 = 2.43` (`14/40` câu vào vùng xám).

## 1. Bảng so sánh phương án
| Phương án | Accuracy (%) | Chặn đúng (/8) | Từ chối oan (/32) | Số câu vùng xám | Avg +ms/câu |
|---|---:|---:|---:|---:|---:|
| Baseline | 82.5 | 7/8 | 6/32 | 0 | 0.0 |
| A | 70.0 | 7/8 | 11/32 | 14 | 228.8 |
| B | 82.5 | 7/8 | 6/32 | 14 | 99.9 |
| C | 82.5 | 7/8 | 6/32 | 0 | 0.0 |
| A+C | 70.0 | 7/8 | 11/32 | 14 | 228.8 |

## 2. Bảng chi tiết 6 câu lỗi cũ (chỉ đọc chẩn đoán sau khi khóa ngưỡng)
| Câu hỏi | Loại lỗi cũ | Score gốc | Domain top_pack | Baseline | A | B | C | Tổ hợp A+C |
|---|---|---:|---|---|---|---|---|---|
| Q03: Theo Nghị định 17/2023 bản ban đầu, người có bản sao phần mề | Từ chối oan | -0.8465 | 1. Bản quyền / SHTT / phần mềm | ANSWER | ANSWER | ANSWER | ANSWER | ANSWER |
| Q18: What are the validity requirements under Article 117 of Civi | Từ chối oan | -2.6976 | 2. Hợp đồng / dân sự / thương mại / tranh chấp | ABSTAIN | ABSTAIN | ABSTAIN | ABSTAIN | ABSTAIN |
| Q23: Khách hàng có quyền yêu cầu xóa hoặc hạn chế xử lý dữ liệu c | Từ chối oan | 3.0844 | 3. Công nghệ / giao dịch điện tử / dữ liệu | ANSWER | ANSWER | ANSWER | ANSWER | ANSWER |
| Q27: Đối chiếu Điều 4 Luật 91/2025/QH15 và Điều 21, 22 VBHN 39/VB | Từ chối oan | 0.8275 | 3. Công nghệ / giao dịch điện tử / dữ liệu | ABSTAIN | ABSTAIN | ABSTAIN | ABSTAIN | ABSTAIN |
| Q32: Theo khoản 2 Điều 44 và khoản 2 Điều 45 bản Luật 116/2025/QH | Từ chối oan | 2.6997 | 3. Công nghệ / giao dịch điện tử / dữ liệu, 2. Hợp đồng / dân sự / thương mại / tranh chấp | ABSTAIN | ABSTAIN | ABSTAIN | ABSTAIN | ABSTAIN |
| Q39: Theo GDPR của EU, doanh nghiệp phải thông báo vi phạm dữ liệ | Lọt sai | 0.9786 | 3. Công nghệ / giao dịch điện tử / dữ liệu | ANSWER | ANSWER | ANSWER | ANSWER | ANSWER |

# Giai đoạn 5 — kiểm chứng tìm kiếm theo đồ thị

- Mốc dữ liệu: `2026-12-13T08:54:59.507953+00:00`; snapshot SHA-256: `f5babf25918cd6800a61682681d4332031e7f13c3687eef920a7c0677664b77d`.
- Bộ câu hỏi tự soạn trong repo; nhóm chưa xác nhận. Có 30 câu trả lời được và 6 câu ngoài phạm vi/thiếu căn cứ; số câu theo ba khu vực là 8/8/14 (corpus: 58/55/98).
- Cùng 211 văn bản chính thức, cùng snapshot. Tìm hiện tại gọi trực tiếp Supabase RPC `search_vbpl_chunks` với vector BGE-M3 ONNX và câu hỏi gốc, `match_count=100`, dùng ranking 85% vector + 15% keyword đã cài trong RPC. Hit@5 tính trên Điều duy nhất sau khi gộp các đoạn trùng cùng văn bản/Điều.
- Kệ + đồ thị chỉ dùng lexical seed, nhãn kệ/thực thể và một bước đi theo cạnh trong Neo4j local. Kết hợp xếp hạng RRF 80% hạng RPC hiện tại + 20% hạng kệ/đồ thị, k=60; đây là cấu hình chốt trước khi đo, không tối ưu trên bộ test.
- Bộ truy xuất hiện tại không có cơ chế trả lời/abstain. Vì vậy không có chế độ nào được tính là đã từ chối đúng câu thiếu căn cứ; đây là giới hạn được đo, không phải kết luận nội dung câu hỏi có lời giải.

## So sánh

| Cách tìm | Đúng Điều trong top 5 | Hạng TB khi tìm thấy trong top 100 | MRR@100 (trượt=0) | Đủ mọi mục tiêu top 5 | Thời gian TB / trung vị | Báo thiếu căn cứ đúng |
|---|---:|---:|---:|---:|---:|---:|
| Tìm hiện tại (85/15) | 21/30 (70%) | 9.448 | 0.381 | 14/30 | 4.015s / 3.893s | 0/6 |
| Kệ + đồ thị Neo4j | 7/30 (23%) | 23.474 | 0.216 | 3/30 | 0.201s / 0.193s | 0/6 |
| Kết hợp (80/20 RRF) | 22/30 (73%) | 7.379 | 0.468 | 15/30 | 4.216s / 4.076s | 0/6 |

## Kết quả theo loại câu hỏi

| Loại | Tìm hiện tại | Kệ + đồ thị | Kết hợp |
|---|---:|---:|---:|
| amendment_chain | 6/6 | 4/6 | 6/6 |
| entity_listing | 3/6 | 0/6 | 3/6 |
| specific | 11/12 | 2/12 | 11/12 |
| synthesis | 1/6 | 1/6 | 2/6 |

- Trích dẫn top-5: đoạn trích khớp nguyên văn `540/540`; link viewer hợp lệ `540/540`; thiếu trích dẫn `0`; kết quả tồn đọng `0`, ngoài chỉ mục 211 `0`.
- Neo4j local: hai lượt MERGE không xóa dữ liệu, ID và số node/cạnh giống nhau: `True`.
- Graph chỉ tìm trên 5,242 Điều có trong chỉ mục đồ thị; topology Neo4j nạp một lần mất `0.488s`. Latency graph là thời gian truy vấn sau nạp, chưa gồm lần nạp topology và thời gian nạp mô hình BGE-M3 `2.738s`.

## Các câu trượt

| Câu | Loại | Cách tìm | Hạng đúng | Top 5 (VBPL ID/Điều) | Phân tích |
|---|---|---|---:|---|---|
| S01 | specific | Kệ + đồ thị Neo4j | 182 | 2e11a490-607e-11f1-8ef2-132418de204d/Đ.1, 160235/Đ.42, 2e11a490-607e-11f1-8ef2-132418de204d/Đ.7, 160235/Đ.77, 160235/Đ.78 | Điều khoản có trong ứng viên nhưng xếp sau top 5 |
| S02 | specific | Kệ + đồ thị Neo4j | 19 | 160235/Đ.20, 160235/Đ.14, 160235/Đ.23, 160235/Đ.19, 160235/Đ.36 | Điều khoản có trong ứng viên nhưng xếp sau top 5 |
| S04 | specific | Tìm hiện tại (85/15) | 6 | 165913/Đ.25, 134267/Đ.1, 134267/Đ.9, 150512/Đ.18, 153919/Đ.11 | Điều khoản có trong ứng viên nhưng xếp sau top 5 |
| S04 | specific | Kệ + đồ thị Neo4j | 894 | 134267/Đ.42, 134267/Đ.8, 134267/Đ.40, 134267/Đ.9, 134267/Đ.17 | Điều khoản có trong ứng viên nhưng xếp sau top 5 |
| S04 | specific | Kết hợp (80/20 RRF) | 11 | 134267/Đ.9, 165913/Đ.25, 134267/Đ.1, 153919/Đ.7, 153919/Đ.11 | Điều khoản có trong ứng viên nhưng xếp sau top 5 |
| S05 | specific | Kệ + đồ thị Neo4j | 84 | 26117/Đ.197, 26117/Đ.211, 26117/Đ.198, 26117/Đ.209, 26117/Đ.189 | Điều khoản có trong ứng viên nhưng xếp sau top 5 |
| S06 | specific | Kệ + đồ thị Neo4j | 9 | 96115/Đ.268, 95942/Đ.525, 95942/Đ.529, 95942/Đ.526, 96115/Đ.235 | Điều khoản có trong ứng viên nhưng xếp sau top 5 |
| S08 | specific | Kệ + đồ thị Neo4j | 119 | 95942/Đ.509, 95942/Đ.560, 95942/Đ.433, 95942/Đ.456, 95942/Đ.460 | Tên/từ khóa kệ ít khớp với câu hỏi |
| S09 | specific | Kệ + đồ thị Neo4j | 62 | 165913/Đ.19, 165913/Đ.20, 160235/Đ.23, 165913/Đ.18, 165913/Đ.21 | Điều khoản có trong ứng viên nhưng xếp sau top 5 |
| S10 | specific | Kệ + đồ thị Neo4j | 81 | 5cd10f40-b179-11f1-9f95-4b11c946190b/Đ.1, 5cd10f40-b179-11f1-9f95-4b11c946190b/Đ.6, 5cd10f40-b179-11f1-9f95-4b11c946190b/Đ.20, 5cd10f40-b179-11f1-9f95-4b11c946190b/Đ.38, 5cd10f40-b179-11f1-9f95-4b11c946190b/Đ.68 | Điều khoản có trong ứng viên nhưng xếp sau top 5 |
| S11 | specific | Kệ + đồ thị Neo4j | 82 | 134267/Đ.17, 26001/Đ.9, 26001/Đ.16, 26527/Đ.3, 26001/Đ.12 | Điều khoản có trong ứng viên nhưng xếp sau top 5 |
| S12 | specific | Kệ + đồ thị Neo4j | 35 | 3c4a2a40-b7f5-11f1-8bbd-ffebb4494ee6/Đ.41, 3c4a2a40-b7f5-11f1-8bbd-ffebb4494ee6/Đ.38, 3c4a2a40-b7f5-11f1-8bbd-ffebb4494ee6/Đ.37, 180306/Đ.26, 3c4a2a40-b7f5-11f1-8bbd-ffebb4494ee6/Đ.36 | Điều khoản có trong ứng viên nhưng xếp sau top 5 |
| Y01 | synthesis | Tìm hiện tại (85/15) | 56 | 185823/Đ.1, 160235/Đ.64, 160235/Đ.1, 185823/Đ.2, 69640/Đ.1 | Điều khoản có trong ứng viên nhưng xếp sau top 5 |
| Y01 | synthesis | Kệ + đồ thị Neo4j | 9 | 160235/Đ.83, 160235/Đ.30, 185823/Đ.37, 185823/Đ.13, 185823/Đ.11 | Điều khoản có trong ứng viên nhưng xếp sau top 5 |
| Y01 | synthesis | Kết hợp (80/20 RRF) | 30 | 185823/Đ.1, 160235/Đ.64, 185823/Đ.2, 11716/Đ.1, 160235/Đ.1 | Điều khoản có trong ứng viên nhưng xếp sau top 5 |
| Y02 | synthesis | Kệ + đồ thị Neo4j | 161 | 154199/Đ.1, 154199/Đ.2, 186984/Đ.1, 154199/Đ.3, 154199/Đ.4 | Điều khoản có trong ứng viên nhưng xếp sau top 5 |
| Y03 | synthesis | Tìm hiện tại (85/15) | 59 | 134267/Đ.79, 134267/Đ.22, 166970/Đ.1, 134267/Đ.1, 134267/Đ.53 | Điều khoản có trong ứng viên nhưng xếp sau top 5 |
| Y03 | synthesis | Kết hợp (80/20 RRF) | 30 | 134267/Đ.22, 134267/Đ.79, 134267/Đ.53, 134267/Đ.15, 166970/Đ.1 | Điều khoản có trong ứng viên nhưng xếp sau top 5 |
| Y04 | synthesis | Tìm hiện tại (85/15) | 16 | 171147/Đ.4, 165913/Đ.12, 171147/Đ.5, 126906/Đ.7, 126906/Đ.6 | Điều khoản có trong ứng viên nhưng xếp sau top 5 |
| Y04 | synthesis | Kệ + đồ thị Neo4j | 673 | 160235/Đ.23, 154199/Đ.2, 154199/Đ.1, 157722/Đ.86a, 164373/Đ.12 | Điều khoản có trong ứng viên nhưng xếp sau top 5 |
| Y04 | synthesis | Kết hợp (80/20 RRF) | 16 | 171147/Đ.4, 171147/Đ.5, 165913/Đ.12, 126906/Đ.7, 134267/Đ.8 | Điều khoản có trong ứng viên nhưng xếp sau top 5 |
| Y05 | synthesis | Tìm hiện tại (85/15) | ngoài top 100 | 162126/Đ.1, 129313/Đ.1, 5cd10f40-b179-11f1-9f95-4b11c946190b/Đ.1, 1a902710-b179-11f1-ba0a-b9e37e0b9d54/Đ.1, 5cd10f40-b179-11f1-9f95-4b11c946190b/Đ.20 | Điều khoản không được đưa vào ứng viên |
| Y05 | synthesis | Kệ + đồ thị Neo4j | 1446 | 5cd10f40-b179-11f1-9f95-4b11c946190b/Đ.13, 5cd10f40-b179-11f1-9f95-4b11c946190b/Đ.11, 5cd10f40-b179-11f1-9f95-4b11c946190b/Đ.15, 5cd10f40-b179-11f1-9f95-4b11c946190b/Đ.4, 5cd10f40-b179-11f1-9f95-4b11c946190b/Đ.44 | Điều khoản có trong ứng viên nhưng xếp sau top 5 |
| Y05 | synthesis | Kết hợp (80/20 RRF) | 1450 | 162126/Đ.1, 129313/Đ.1, 5cd10f40-b179-11f1-9f95-4b11c946190b/Đ.20, 5cd10f40-b179-11f1-9f95-4b11c946190b/Đ.1, 64612/Đ.5 | Điều khoản có trong ứng viên nhưng xếp sau top 5 |
| Y06 | synthesis | Tìm hiện tại (85/15) | 8 | 88024/Đ.11, 95942/Đ.528, 14957/Đ.17, 95942/Đ.541, 95942/Đ.525 | Điều khoản có trong ứng viên nhưng xếp sau top 5 |
| Y06 | synthesis | Kệ + đồ thị Neo4j | 6 | 154199/Đ.1, 95942/Đ.525, 95942/Đ.529, 154199/Đ.2, 170812/Đ.1 | Điều khoản có trong ứng viên nhưng xếp sau top 5 |
| A01 | amendment_chain | Kệ + đồ thị Neo4j | 7 | fbd2b880-b243-11f1-a157-8d1a07230100/Đ.3, fbd2b880-b243-11f1-a157-8d1a07230100/Đ.15, fbd2b880-b243-11f1-a157-8d1a07230100/Đ.5, fbd2b880-b243-11f1-a157-8d1a07230100/Đ.10, fbd2b880-b243-11f1-a157-8d1a07230100/Đ.18 | Điều khoản có trong ứng viên nhưng xếp sau top 5 |
| A03 | amendment_chain | Kệ + đồ thị Neo4j | 14 | fbd2b880-b243-11f1-a157-8d1a07230100/Đ.15, fbd2b880-b243-11f1-a157-8d1a07230100/Đ.3, fbd2b880-b243-11f1-a157-8d1a07230100/Đ.5, fbd2b880-b243-11f1-a157-8d1a07230100/Đ.18, fbd2b880-b243-11f1-a157-8d1a07230100/Đ.10 | Điều khoản có trong ứng viên nhưng xếp sau top 5 |
| L01 | entity_listing | Kệ + đồ thị Neo4j | 146 | 3c4a2a40-b7f5-11f1-8bbd-ffebb4494ee6/Đ.45, 3c4a2a40-b7f5-11f1-8bbd-ffebb4494ee6/Đ.33, 3c4a2a40-b7f5-11f1-8bbd-ffebb4494ee6/Đ.40, 3c4a2a40-b7f5-11f1-8bbd-ffebb4494ee6/Đ.43, 3c4a2a40-b7f5-11f1-8bbd-ffebb4494ee6/Đ.29 | Điều khoản có trong ứng viên nhưng xếp sau top 5 |
| L02 | entity_listing | Kệ + đồ thị Neo4j | 171 | 25700/Đ.44, 126384/Đ.2, 25700/Đ.43, 126384/Đ.6, 126384/Đ.3 | Điều khoản có trong ứng viên nhưng xếp sau top 5 |
| L03 | entity_listing | Tìm hiện tại (85/15) | 17 | 88024/Đ.11, 14957/Đ.17, 95942/Đ.687, 95942/Đ.13, 95942/Đ.419 | Điều khoản có trong ứng viên nhưng xếp sau top 5 |
| L03 | entity_listing | Kệ + đồ thị Neo4j | 176 | 154199/Đ.1, 154199/Đ.2, 14957/Đ.17, 14957/Đ.6, 14957/Đ.15 | Điều khoản có trong ứng viên nhưng xếp sau top 5 |
| L03 | entity_listing | Kết hợp (80/20 RRF) | 15 | 14957/Đ.17, 88024/Đ.11, 14957/Đ.15, 88024/Đ.10, 95942/Đ.687 | Điều khoản có trong ứng viên nhưng xếp sau top 5 |
| L04 | entity_listing | Tìm hiện tại (85/15) | 29 | 160235/Đ.1, 160235/Đ.64, 2e11a490-607e-11f1-8ef2-132418de204d/Đ.13, 160235/Đ.60, 164373/Đ.1 | Điều khoản có trong ứng viên nhưng xếp sau top 5 |
| L04 | entity_listing | Kệ + đồ thị Neo4j | 210 | 160235/Đ.23, 160235/Đ.42, 2e11a490-607e-11f1-8ef2-132418de204d/Đ.1, 160235/Đ.94, 160235/Đ.38 | Điều khoản có trong ứng viên nhưng xếp sau top 5 |
| L04 | entity_listing | Kết hợp (80/20 RRF) | 31 | 2e11a490-607e-11f1-8ef2-132418de204d/Đ.1, 160235/Đ.64, 160235/Đ.1, 160235/Đ.58, 2e11a490-607e-11f1-8ef2-132418de204d/Đ.13 | Điều khoản có trong ứng viên nhưng xếp sau top 5 |
| L05 | entity_listing | Kệ + đồ thị Neo4j | 26 | a1949f80-688f-11f1-86d3-03b574f4bb73/Đ.6, a1949f80-688f-11f1-86d3-03b574f4bb73/Đ.17, a1949f80-688f-11f1-86d3-03b574f4bb73/Đ.4, 105747/Đ.17, a1949f80-688f-11f1-86d3-03b574f4bb73/Đ.5 | Điều khoản có trong ứng viên nhưng xếp sau top 5 |
| L06 | entity_listing | Tìm hiện tại (85/15) | 27 | 132713/Đ.5, 165913/Đ.46, 165913/Đ.49, 14644/Đ.5, 165913/Đ.23 | Điều khoản có trong ứng viên nhưng xếp sau top 5 |
| L06 | entity_listing | Kệ + đồ thị Neo4j | 2350 | 157722/Đ.86a, 134267/Đ.6, 170641/Đ.1, 89fa0ef0-b245-11f1-887d-83005783852f/Đ.64, 154199/Đ.1 | Điều khoản có trong ứng viên nhưng xếp sau top 5 |
| L06 | entity_listing | Kết hợp (80/20 RRF) | 28 | 132713/Đ.5, 14644/Đ.5, 165913/Đ.46, 165913/Đ.49, 134267/Đ.8 | Điều khoản có trong ứng viên nhưng xếp sau top 5 |

## Phân loại nguyên nhân theo dấu vết tự động

| Nguyên nhân | Số trường hợp trượt |
|---|---:|
| Điều khoản có trong ứng viên nhưng xếp sau top 5 | 38 |
| Điều khoản không được đưa vào ứng viên | 1 |
| Tên/từ khóa kệ ít khớp với câu hỏi | 1 |

Không gán lỗi cho thực thể nhiễu nếu chưa có đối chiếu chứng cứ thủ công; báo cáo chỉ đếm thiếu nhắc thực thể và cạnh mục tiêu không tồn tại.

## Nguồn câu hỏi và cách mở chứng cứ

- Câu hỏi và đáp án mục tiêu: `data/evaluation/graphrag_stage5_questions.json`; mọi câu `self_authored`, `team_confirmed=false`.
- Báo cáo JSON có top-5, hạng và citation từng kết quả. `viewer_url` mở `source.html` của viewer giai đoạn 4, tải văn bản normalized nội bộ và tô sáng chính xác đoạn chứng cứ theo `start/end`; `quote` đã được kiểm tra khớp nguyên văn. Mở URL bằng cách chạy `python -m http.server 8000` từ repo root, rồi ghép `http://localhost:8000/reports/` với `viewer_url`.
- Không có văn bản tồn đọng trong kết quả; không ghi gì lên Supabase. Bản nạp Neo4j sử dụng MERGE, từ chối chạy nếu ID của cơ sở dữ liệu local không đúng chính xác tập graph chính thức.

## Kết luận và việc tiếp theo

Kệ/đồ thị đứng riêng chưa vượt tìm hiện tại, nhưng thêm lớp graph vào kết hợp tăng số điều khoản đúng top 5 trên bộ câu hỏi này. Hiệu quả cần được xác nhận bằng bộ câu hỏi nhóm duyệt.

Bước tiếp theo: xác nhận nhóm về bộ câu hỏi; thêm cổng abstention chung có ngưỡng đã hiệu chuẩn; xem từng câu trượt theo top-5 và edge/shelf trace trước khi chỉnh trích xuất hoặc trọng số.

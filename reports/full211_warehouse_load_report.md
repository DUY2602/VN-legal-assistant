# Official VBPL corpus warehouse preparation

- Văn bản: 211; phiên bản: 211; phần nhỏ: 10118.
- Độ dài ký tự: nhỏ nhất 8; trung vị 894.0; lớn nhất 2000.
- Dưới 100 ký tự: 189 (điều độc lập ngắn hoặc mục nguồn ngắn, chi tiết trong staging exception CSV); trên 2.000: 0.
- Duyệt ngoại lệ cấu trúc có đủ lý do/người duyệt/thời điểm: 9.
- Kiểm chứng hash: raw archive 211/211, extracted 211/211, normalized 211/211; 211/211 ghép offset liên tục, nguyên văn; URL nguồn hợp lệ; mỗi chunk có SHA-256; embedding đều null.
- Ghi dữ liệu: đã nạp và kiểm tra qua Supabase

## Ngoại lệ phần dưới 100 ký tự

| ID | Số ký hiệu | Điều | Khoản | Ký tự | Lý do |
|---|---|---:|---|---:|---|
| fbd2b880-b243-11f1-a157-8d1a07230100 | 186/2026/NĐ-CP | 5 |  | 34 | Điều độc lập ngắn có nội dung bãi bỏ; không có khoản cùng điều để gộp. |
| fbd2b880-b243-11f1-a157-8d1a07230100 | 186/2026/NĐ-CP | 15 |  | 37 | Điều độc lập ngắn có nội dung bãi bỏ; không có khoản cùng điều để gộp. |
| 5f3b1630-58ec-11f1-baf0-b7b2f44c4f37 | 08/2026/TT-BVHTTDL |  |  | 98 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 5f3b1630-58ec-11f1-baf0-b7b2f44c4f37 | 08/2026/TT-BVHTTDL |  |  | 93 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 5f3b1630-58ec-11f1-baf0-b7b2f44c4f37 | 08/2026/TT-BVHTTDL |  |  | 70 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 5f3b1630-58ec-11f1-baf0-b7b2f44c4f37 | 08/2026/TT-BVHTTDL |  |  | 72 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 5f3b1630-58ec-11f1-baf0-b7b2f44c4f37 | 08/2026/TT-BVHTTDL |  |  | 74 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 5f3b1630-58ec-11f1-baf0-b7b2f44c4f37 | 08/2026/TT-BVHTTDL |  |  | 72 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 5f3b1630-58ec-11f1-baf0-b7b2f44c4f37 | 08/2026/TT-BVHTTDL |  |  | 74 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 5f3b1630-58ec-11f1-baf0-b7b2f44c4f37 | 08/2026/TT-BVHTTDL |  |  | 52 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 5f3b1630-58ec-11f1-baf0-b7b2f44c4f37 | 08/2026/TT-BVHTTDL |  |  | 54 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 5f3b1630-58ec-11f1-baf0-b7b2f44c4f37 | 08/2026/TT-BVHTTDL |  |  | 86 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 5f3b1630-58ec-11f1-baf0-b7b2f44c4f37 | 08/2026/TT-BVHTTDL |  |  | 88 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 2e11a490-607e-11f1-8ef2-132418de204d | 134/2026/NĐ-CP |  |  | 89 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 2e11a490-607e-11f1-8ef2-132418de204d | 134/2026/NĐ-CP |  |  | 64 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 1a902710-b179-11f1-ba0a-b9e37e0b9d54 | 09/2026/TT-BKHCN | 2 |  | 34 | Điều độc lập ngắn; không có khoản/điểm cùng điều để gộp. |
| 1a902710-b179-11f1-ba0a-b9e37e0b9d54 | 09/2026/TT-BKHCN |  |  | 8 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 1a902710-b179-11f1-ba0a-b9e37e0b9d54 | 09/2026/TT-BKHCN |  |  | 68 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 1a902710-b179-11f1-ba0a-b9e37e0b9d54 | 09/2026/TT-BKHCN |  |  | 77 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 1a902710-b179-11f1-ba0a-b9e37e0b9d54 | 09/2026/TT-BKHCN |  |  | 83 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 1a902710-b179-11f1-ba0a-b9e37e0b9d54 | 09/2026/TT-BKHCN |  |  | 60 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 1a902710-b179-11f1-ba0a-b9e37e0b9d54 | 09/2026/TT-BKHCN |  |  | 98 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 1a902710-b179-11f1-ba0a-b9e37e0b9d54 | 09/2026/TT-BKHCN |  |  | 68 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 1a902710-b179-11f1-ba0a-b9e37e0b9d54 | 09/2026/TT-BKHCN |  |  | 77 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 1a902710-b179-11f1-ba0a-b9e37e0b9d54 | 09/2026/TT-BKHCN |  |  | 83 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 1a902710-b179-11f1-ba0a-b9e37e0b9d54 | 09/2026/TT-BKHCN |  |  | 60 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 1a902710-b179-11f1-ba0a-b9e37e0b9d54 | 09/2026/TT-BKHCN |  |  | 55 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 1a902710-b179-11f1-ba0a-b9e37e0b9d54 | 09/2026/TT-BKHCN |  |  | 67 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 1a902710-b179-11f1-ba0a-b9e37e0b9d54 | 09/2026/TT-BKHCN |  |  | 80 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 1a902710-b179-11f1-ba0a-b9e37e0b9d54 | 09/2026/TT-BKHCN |  |  | 99 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 1a902710-b179-11f1-ba0a-b9e37e0b9d54 | 09/2026/TT-BKHCN |  |  | 60 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 1a902710-b179-11f1-ba0a-b9e37e0b9d54 | 09/2026/TT-BKHCN |  |  | 80 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 1a902710-b179-11f1-ba0a-b9e37e0b9d54 | 09/2026/TT-BKHCN |  |  | 55 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 1a902710-b179-11f1-ba0a-b9e37e0b9d54 | 09/2026/TT-BKHCN |  |  | 80 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 1a902710-b179-11f1-ba0a-b9e37e0b9d54 | 09/2026/TT-BKHCN |  |  | 72 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 1a902710-b179-11f1-ba0a-b9e37e0b9d54 | 09/2026/TT-BKHCN |  |  | 83 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 1a902710-b179-11f1-ba0a-b9e37e0b9d54 | 09/2026/TT-BKHCN |  |  | 83 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 1a902710-b179-11f1-ba0a-b9e37e0b9d54 | 09/2026/TT-BKHCN |  |  | 93 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 1a902710-b179-11f1-ba0a-b9e37e0b9d54 | 09/2026/TT-BKHCN |  |  | 94 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 1a902710-b179-11f1-ba0a-b9e37e0b9d54 | 09/2026/TT-BKHCN |  |  | 79 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 186984 | 06/2026/TT-BTC |  |  | 11 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 187492 | 131/2025/QH15 | 2 |  | 85 | Điều độc lập ngắn; không có khoản/điểm cùng điều để gộp. |
| 95942 | 91/2015/QH13 | 118 |  | 40 | Điều độc lập ngắn; không có khoản/điểm cùng điều để gộp. |
| 95942 | 91/2015/QH13 | 682 |  | 95 | Điều độc lập ngắn; không có khoản/điểm cùng điều để gộp. |
| 136337 | 45/2015/TT-BTNMT | 2 |  | 66 | Điều độc lập ngắn; không có khoản/điểm cùng điều để gộp. |
| 37215 | 93/2014/NĐ-CP | 2 |  | 94 | Điều độc lập ngắn; không có khoản/điểm cùng điều để gộp. |
| 25484 | 04/2010/TT-BKHCN |  | 1 | 57 | Đơn vị nguồn độc lập ngắn; gộp sẽ vượt ranh giới cấu trúc hoặc trộn mẫu/phụ lục. |
| 12377 | 78/2008/QĐ-BGDĐT | 2 |  | 74 | Điều độc lập ngắn; không có khoản/điểm cùng điều để gộp. |
| 11691 | 02/2008/TTLT-TANDTC-VKSNDTC-BVHTT-BKH-BTP |  | 2 | 64 | Đơn vị nguồn độc lập ngắn; gộp sẽ vượt ranh giới cấu trúc hoặc trộn mẫu/phụ lục. |
| 11691 | 02/2008/TTLT-TANDTC-VKSNDTC-BVHTT-BKH-BTP |  | 1 | 49 | Đơn vị nguồn độc lập ngắn; gộp sẽ vượt ranh giới cấu trúc hoặc trộn mẫu/phụ lục. |
| 11691 | 02/2008/TTLT-TANDTC-VKSNDTC-BVHTT-BKH-BTP |  | 2 | 77 | Đơn vị nguồn độc lập ngắn; gộp sẽ vượt ranh giới cấu trúc hoặc trộn mẫu/phụ lục. |
| 11691 | 02/2008/TTLT-TANDTC-VKSNDTC-BVHTT-BKH-BTP |  | 1 | 92 | Đơn vị nguồn độc lập ngắn; gộp sẽ vượt ranh giới cấu trúc hoặc trộn mẫu/phụ lục. |
| 11691 | 02/2008/TTLT-TANDTC-VKSNDTC-BVHTT-BKH-BTP |  | 2 | 74 | Đơn vị nguồn độc lập ngắn; gộp sẽ vượt ranh giới cấu trúc hoặc trộn mẫu/phụ lục. |
| 11691 | 02/2008/TTLT-TANDTC-VKSNDTC-BVHTT-BKH-BTP |  | 3 | 59 | Đơn vị nguồn độc lập ngắn; gộp sẽ vượt ranh giới cấu trúc hoặc trộn mẫu/phụ lục. |
| 11691 | 02/2008/TTLT-TANDTC-VKSNDTC-BVHTT-BKH-BTP |  | 1 | 34 | Đơn vị nguồn độc lập ngắn; gộp sẽ vượt ranh giới cấu trúc hoặc trộn mẫu/phụ lục. |
| 11691 | 02/2008/TTLT-TANDTC-VKSNDTC-BVHTT-BKH-BTP |  | 2 | 37 | Đơn vị nguồn độc lập ngắn; gộp sẽ vượt ranh giới cấu trúc hoặc trộn mẫu/phụ lục. |
| 11691 | 02/2008/TTLT-TANDTC-VKSNDTC-BVHTT-BKH-BTP |  | 4 | 29 | Đơn vị nguồn độc lập ngắn; gộp sẽ vượt ranh giới cấu trúc hoặc trộn mẫu/phụ lục. |
| 46197 | 293/QĐ-BKHCN | 2 |  | 50 | Điều độc lập ngắn; không có khoản/điểm cùng điều để gộp. |
| 15526 | 14/2006/TT-BKHCN |  | 5 | 64 | Đơn vị nguồn độc lập ngắn; gộp sẽ vượt ranh giới cấu trúc hoặc trộn mẫu/phụ lục. |
| 15526 | 14/2006/TT-BKHCN |  | 2 | 37 | Đơn vị nguồn độc lập ngắn; gộp sẽ vượt ranh giới cấu trúc hoặc trộn mẫu/phụ lục. |
| 15526 | 14/2006/TT-BKHCN |  | 3 | 51 | Đơn vị nguồn độc lập ngắn; gộp sẽ vượt ranh giới cấu trúc hoặc trộn mẫu/phụ lục. |
| 15526 | 14/2006/TT-BKHCN |  | 4 | 34 | Đơn vị nguồn độc lập ngắn; gộp sẽ vượt ranh giới cấu trúc hoặc trộn mẫu/phụ lục. |
| 15526 | 14/2006/TT-BKHCN |  | 5 | 52 | Đơn vị nguồn độc lập ngắn; gộp sẽ vượt ranh giới cấu trúc hoặc trộn mẫu/phụ lục. |
| 15526 | 14/2006/TT-BKHCN |  | 6 | 52 | Đơn vị nguồn độc lập ngắn; gộp sẽ vượt ranh giới cấu trúc hoặc trộn mẫu/phụ lục. |
| 15526 | 14/2006/TT-BKHCN |  | 7 | 63 | Đơn vị nguồn độc lập ngắn; gộp sẽ vượt ranh giới cấu trúc hoặc trộn mẫu/phụ lục. |
| 15526 | 14/2006/TT-BKHCN |  | 8 | 38 | Đơn vị nguồn độc lập ngắn; gộp sẽ vượt ranh giới cấu trúc hoặc trộn mẫu/phụ lục. |
| 15526 | 14/2006/TT-BKHCN |  | 9 | 56 | Đơn vị nguồn độc lập ngắn; gộp sẽ vượt ranh giới cấu trúc hoặc trộn mẫu/phụ lục. |
| 16388 | 08/2006/TT-BKHCN |  | 2 | 67 | Đơn vị nguồn độc lập ngắn; gộp sẽ vượt ranh giới cấu trúc hoặc trộn mẫu/phụ lục. |
| 16732 | 30/2005/TT-BKHCN |  | 2 | 81 | Đơn vị nguồn độc lập ngắn; gộp sẽ vượt ranh giới cấu trúc hoặc trộn mẫu/phụ lục. |
| 16748 | 50/2005/QH11 | 221 |  | 88 | Điều độc lập ngắn; không có khoản/điểm cùng điều để gộp. |
| 26117 | 36/2005/QH11 | 158 |  | 95 | Điều độc lập ngắn; không có khoản/điểm cùng điều để gộp. |
| 26117 | 36/2005/QH11 | 221 |  | 83 | Điều độc lập ngắn; không có khoản/điểm cùng điều để gộp. |
| 39543 | 30/2003/TT-BKHCN |  | 1 | 48 | Đơn vị nguồn độc lập ngắn; gộp sẽ vượt ranh giới cấu trúc hoặc trộn mẫu/phụ lục. |
| 39543 | 30/2003/TT-BKHCN |  | 2 | 21 | Đơn vị nguồn độc lập ngắn; gộp sẽ vượt ranh giới cấu trúc hoặc trộn mẫu/phụ lục. |
| 10549 | 99/TC-KHCNMT |  | 2 | 57 | Đơn vị nguồn độc lập ngắn; gộp sẽ vượt ranh giới cấu trúc hoặc trộn mẫu/phụ lục. |
| 10549 | 99/TC-KHCNMT |  | 1 | 92 | Đơn vị nguồn độc lập ngắn; gộp sẽ vượt ranh giới cấu trúc hoặc trộn mẫu/phụ lục. |
| 89fa0ef0-b245-11f1-887d-83005783852f | 04/VBHN-BKHCN | 16 |  | 29 | Điều độc lập ngắn có nội dung bãi bỏ; không có khoản cùng điều để gộp. |
| 89fa0ef0-b245-11f1-887d-83005783852f | 04/VBHN-BKHCN | 17 |  | 29 | Điều độc lập ngắn có nội dung bãi bỏ; không có khoản cùng điều để gộp. |
| 89fa0ef0-b245-11f1-887d-83005783852f | 04/VBHN-BKHCN | 18 |  | 29 | Điều độc lập ngắn có nội dung bãi bỏ; không có khoản cùng điều để gộp. |
| 89fa0ef0-b245-11f1-887d-83005783852f | 04/VBHN-BKHCN | 19 |  | 57 | Điều độc lập ngắn có nội dung bãi bỏ; không có khoản cùng điều để gộp. |
| 89fa0ef0-b245-11f1-887d-83005783852f | 04/VBHN-BKHCN | 20 |  | 29 | Điều độc lập ngắn có nội dung bãi bỏ; không có khoản cùng điều để gộp. |
| 89fa0ef0-b245-11f1-887d-83005783852f | 04/VBHN-BKHCN | 21 |  | 29 | Điều độc lập ngắn có nội dung bãi bỏ; không có khoản cùng điều để gộp. |
| 89fa0ef0-b245-11f1-887d-83005783852f | 04/VBHN-BKHCN | 22 |  | 60 | Điều độc lập ngắn có nội dung bãi bỏ; không có khoản cùng điều để gộp. |
| 89fa0ef0-b245-11f1-887d-83005783852f | 04/VBHN-BKHCN | 23 |  | 29 | Điều độc lập ngắn có nội dung bãi bỏ; không có khoản cùng điều để gộp. |
| 89fa0ef0-b245-11f1-887d-83005783852f | 04/VBHN-BKHCN | 24 |  | 29 | Điều độc lập ngắn có nội dung bãi bỏ; không có khoản cùng điều để gộp. |
| 89fa0ef0-b245-11f1-887d-83005783852f | 04/VBHN-BKHCN | 25 |  | 60 | Điều độc lập ngắn có nội dung bãi bỏ; không có khoản cùng điều để gộp. |
| 89fa0ef0-b245-11f1-887d-83005783852f | 04/VBHN-BKHCN | 26 |  | 29 | Điều độc lập ngắn có nội dung bãi bỏ; không có khoản cùng điều để gộp. |
| 89fa0ef0-b245-11f1-887d-83005783852f | 04/VBHN-BKHCN | 27 |  | 29 | Điều độc lập ngắn có nội dung bãi bỏ; không có khoản cùng điều để gộp. |
| 89fa0ef0-b245-11f1-887d-83005783852f | 04/VBHN-BKHCN | 28 |  | 29 | Điều độc lập ngắn có nội dung bãi bỏ; không có khoản cùng điều để gộp. |
| 89fa0ef0-b245-11f1-887d-83005783852f | 04/VBHN-BKHCN | 30 |  | 29 | Điều độc lập ngắn có nội dung bãi bỏ; không có khoản cùng điều để gộp. |
| 89fa0ef0-b245-11f1-887d-83005783852f | 04/VBHN-BKHCN | 31 |  | 29 | Điều độc lập ngắn có nội dung bãi bỏ; không có khoản cùng điều để gộp. |
| 89fa0ef0-b245-11f1-887d-83005783852f | 04/VBHN-BKHCN | 32 |  | 29 | Điều độc lập ngắn có nội dung bãi bỏ; không có khoản cùng điều để gộp. |
| 89fa0ef0-b245-11f1-887d-83005783852f | 04/VBHN-BKHCN | 44 |  | 28 | Điều độc lập ngắn có nội dung bãi bỏ; không có khoản cùng điều để gộp. |
| 89fa0ef0-b245-11f1-887d-83005783852f | 04/VBHN-BKHCN | 45 |  | 28 | Điều độc lập ngắn có nội dung bãi bỏ; không có khoản cùng điều để gộp. |
| 89fa0ef0-b245-11f1-887d-83005783852f | 04/VBHN-BKHCN | 46 |  | 28 | Điều độc lập ngắn có nội dung bãi bỏ; không có khoản cùng điều để gộp. |
| 89fa0ef0-b245-11f1-887d-83005783852f | 04/VBHN-BKHCN | 47 |  | 28 | Điều độc lập ngắn có nội dung bãi bỏ; không có khoản cùng điều để gộp. |
| 89fa0ef0-b245-11f1-887d-83005783852f | 04/VBHN-BKHCN | 108 |  | 95 | Điều độc lập ngắn có nội dung bãi bỏ; không có khoản cùng điều để gộp. |
| 119091 | 22/2017/NĐ-CP | 43 |  | 94 | Điều độc lập ngắn; không có khoản/điểm cùng điều để gộp. |
| 187276 | 356/2025/NĐ-CP |  |  | 87 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 187276 | 356/2025/NĐ-CP |  |  | 87 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 187276 | 356/2025/NĐ-CP |  |  | 70 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 187276 | 356/2025/NĐ-CP |  |  | 70 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 187276 | 356/2025/NĐ-CP |  |  | 96 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 187276 | 356/2025/NĐ-CP |  |  | 95 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 187276 | 356/2025/NĐ-CP |  |  | 99 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 187276 | 356/2025/NĐ-CP |  |  | 63 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 187276 | 356/2025/NĐ-CP |  |  | 75 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 187276 | 356/2025/NĐ-CP |  |  | 58 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 30426 | 09/2013/TT-BTTTT | 4 |  | 92 | Điều độc lập ngắn; không có khoản/điểm cùng điều để gộp. |
| 128068 | 02/2018/TT-BTP |  |  | 74 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 128068 | 02/2018/TT-BTP |  |  | 96 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 128068 | 02/2018/TT-BTP |  |  | 78 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 128068 | 02/2018/TT-BTP |  |  | 88 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 128068 | 02/2018/TT-BTP |  |  | 96 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 128068 | 02/2018/TT-BTP |  |  | 80 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 128068 | 02/2018/TT-BTP |  |  | 64 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 128068 | 02/2018/TT-BTP |  |  | 59 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 128068 | 02/2018/TT-BTP |  |  | 62 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 27892 | 12/2012/TT-BTP |  |  | 63 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 27892 | 12/2012/TT-BTP |  |  | 63 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 27892 | 12/2012/TT-BTP |  |  | 64 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 27892 | 12/2012/TT-BTP |  |  | 78 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 27892 | 12/2012/TT-BTP |  |  | 70 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 27892 | 12/2012/TT-BTP |  |  | 52 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 27892 | 12/2012/TT-BTP |  |  | 56 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 27892 | 12/2012/TT-BTP |  |  | 49 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 27892 | 12/2012/TT-BTP |  |  | 66 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 27892 | 12/2012/TT-BTP |  |  | 59 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 27260 | 120/2011/NĐ-CP | 5 |  | 94 | Điều độc lập ngắn; không có khoản/điểm cùng điều để gộp. |
| 03658420-541f-11f1-86b5-0754077bcc19 | 47/2026/TT-BCA | 2 |  | 92 | Điều độc lập ngắn; không có khoản/điểm cùng điều để gộp. |
| a1949f80-688f-11f1-86d3-03b574f4bb73 | 42/VBHN-BCT | 10 |  | 58 | Điều độc lập ngắn có nội dung bãi bỏ; không có khoản cùng điều để gộp. |
| a1949f80-688f-11f1-86d3-03b574f4bb73 | 42/VBHN-BCT | 13 |  | 83 | Điều độc lập ngắn có nội dung bãi bỏ; không có khoản cùng điều để gộp. |
| a1949f80-688f-11f1-86d3-03b574f4bb73 | 42/VBHN-BCT | 16 |  | 23 | Điều độc lập ngắn có nội dung bãi bỏ; không có khoản cùng điều để gộp. |
| 5aff0330-688f-11f1-8729-87811117236f | 41/VBHN-BCT | 3 |  | 22 | Điều độc lập ngắn có nội dung bãi bỏ; không có khoản cùng điều để gộp. |
| 5aff0330-688f-11f1-8729-87811117236f | 41/VBHN-BCT | 4 |  | 22 | Điều độc lập ngắn có nội dung bãi bỏ; không có khoản cùng điều để gộp. |
| 5aff0330-688f-11f1-8729-87811117236f | 41/VBHN-BCT | 6 |  | 22 | Điều độc lập ngắn có nội dung bãi bỏ; không có khoản cùng điều để gộp. |
| 5aff0330-688f-11f1-8729-87811117236f | 41/VBHN-BCT | 8 |  | 74 | Điều độc lập ngắn có nội dung bãi bỏ; không có khoản cùng điều để gộp. |
| 5aff0330-688f-11f1-8729-87811117236f | 41/VBHN-BCT | 13 |  | 81 | Điều độc lập ngắn có nội dung bãi bỏ; không có khoản cùng điều để gộp. |
| 5aff0330-688f-11f1-8729-87811117236f | 41/VBHN-BCT | 17 |  | 23 | Điều độc lập ngắn có nội dung bãi bỏ; không có khoản cùng điều để gộp. |
| 179123 | 179/2025/NĐ-CP | 7 |  | 90 | Điều độc lập ngắn; không có khoản/điểm cùng điều để gộp. |
| 174931 | 18/2024/TT-BTTTT |  |  | 57 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 174931 | 18/2024/TT-BTTTT |  |  | 51 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 174931 | 18/2024/TT-BTTTT |  |  | 43 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 174931 | 18/2024/TT-BTTTT |  |  | 70 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 174931 | 18/2024/TT-BTTTT |  |  | 43 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 174931 | 18/2024/TT-BTTTT |  |  | 59 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 174931 | 18/2024/TT-BTTTT |  |  | 56 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 174931 | 18/2024/TT-BTTTT |  |  | 54 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 174931 | 18/2024/TT-BTTTT |  |  | 79 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 174931 | 18/2024/TT-BTTTT |  |  | 96 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 168208 | 68/2024/NĐ-CP | 41 |  | 91 | Điều độc lập ngắn; không có khoản/điểm cùng điều để gộp. |
| 165770 | 39/VBHN-VPQH | 58 |  | 24 | Điều độc lập ngắn có nội dung bãi bỏ; không có khoản cùng điều để gộp. |
| 165770 | 39/VBHN-VPQH | 59 |  | 24 | Điều độc lập ngắn có nội dung bãi bỏ; không có khoản cùng điều để gộp. |
| 165770 | 39/VBHN-VPQH | 76 |  | 24 | Điều độc lập ngắn có nội dung bãi bỏ; không có khoản cùng điều để gộp. |
| 165770 | 39/VBHN-VPQH | 77 | 1 | 63 | Điều độc lập ngắn; không có khoản/điểm cùng điều để gộp. |
| 165770 | 39/VBHN-VPQH | 78 |  | 87 | Điều độc lập ngắn; không có khoản/điểm cùng điều để gộp. |
| 180306 | 53/2022/NĐ-CP | 29 |  | 83 | Điều độc lập ngắn; không có khoản/điểm cùng điều để gộp. |
| 152615 | 01/2022/TT-BCT |  |  | 8 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 146204 | 10/2020/TT-BTTTT |  |  | 38 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 146204 | 10/2020/TT-BTTTT |  |  | 57 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 147148 | 03/2020/TT-BTTTT |  |  | 31 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 147148 | 03/2020/TT-BTTTT |  |  | 59 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 147148 | 03/2020/TT-BTTTT |  |  | 57 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 147148 | 03/2020/TT-BTTTT |  |  | 76 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 147148 | 03/2020/TT-BTTTT |  |  | 64 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 147148 | 03/2020/TT-BTTTT |  |  | 59 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 142362 | 20/VBHN-BCT | 8 |  | 76 | Điều độc lập ngắn có nội dung bãi bỏ; không có khoản cùng điều để gộp. |
| 133255 | 15/2018/TT-BTTTT |  |  | 45 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 133255 | 15/2018/TT-BTTTT |  |  | 30 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 133255 | 15/2018/TT-BTTTT |  |  | 50 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 134267 | 130/2018/NĐ-CP |  |  | 86 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 134267 | 130/2018/NĐ-CP |  |  | 84 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 134267 | 130/2018/NĐ-CP |  |  | 98 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 134267 | 130/2018/NĐ-CP |  |  | 88 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 134267 | 130/2018/NĐ-CP |  |  | 39 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 134267 | 130/2018/NĐ-CP |  |  | 68 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 134267 | 130/2018/NĐ-CP |  |  | 97 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 134267 | 130/2018/NĐ-CP |  |  | 81 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 134267 | 130/2018/NĐ-CP |  |  | 81 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 134267 | 130/2018/NĐ-CP |  |  | 65 | Mẫu/phần phụ lục độc lập; giữ ranh giới riêng, không gộp giữa các mẫu. |
| 128228 | 02/2018/TT-BNV | 2 |  | 93 | Điều độc lập ngắn; không có khoản/điểm cùng điều để gộp. |
| 128249 | 54/2017/TT-BYT | 6 |  | 84 | Điều độc lập ngắn; không có khoản/điểm cùng điều để gộp. |
| 59813 | 26/NQ-CP | 2 |  | 68 | Điều độc lập ngắn; không có khoản/điểm cùng điều để gộp. |
| 8588 | 19/TC-HCSN |  | 3 | 54 | Đơn vị nguồn độc lập ngắn; gộp sẽ vượt ranh giới cấu trúc hoặc trộn mẫu/phụ lục. |
| 8588 | 19/TC-HCSN |  | 3 | 54 | Đơn vị nguồn độc lập ngắn; gộp sẽ vượt ranh giới cấu trúc hoặc trộn mẫu/phụ lục. |
| 8588 | 19/TC-HCSN |  | 3 | 54 | Đơn vị nguồn độc lập ngắn; gộp sẽ vượt ranh giới cấu trúc hoặc trộn mẫu/phụ lục. |
| 107727 | 19-TC/HCSN |  | 3 | 54 | Đơn vị nguồn độc lập ngắn; gộp sẽ vượt ranh giới cấu trúc hoặc trộn mẫu/phụ lục. |
| 107727 | 19-TC/HCSN |  | 3 | 54 | Đơn vị nguồn độc lập ngắn; gộp sẽ vượt ranh giới cấu trúc hoặc trộn mẫu/phụ lục. |
| 107727 | 19-TC/HCSN |  | 3 | 54 | Đơn vị nguồn độc lập ngắn; gộp sẽ vượt ranh giới cấu trúc hoặc trộn mẫu/phụ lục. |

## Duyệt ngoại lệ cấu trúc

| ID | Người duyệt | Thời điểm | Lý do đã ghi trong phiên bản |
|---|---|---|---|
| 157722 | Team Review / Client Approved | 2026-12-10T13:38:24+07:00 | vbpl.vn HTML body omits the document number header line (07/2022/QH15), triggering doc_number_mismatch. Alternative identity evidence (exact title, Quốc hội khóa XV kỳ họp thứ 3... |
| 123514 | Team Review / Client Approved | 2026-12-10T13:38:24+07:00 | vbpl.vn HTML body contains a source typo in line 2 (Luật số: 07/2017/QH16 instead of 07/2017/QH14), triggering doc_number_mismatch. Alternative identity evidence (exact title, Q... |
| 113462 | Team Review / Client Approved | 2026-12-10T13:38:24+07:00 | vbpl.vn HTML body abbreviates the document number in line 5 as Số: 14/2016/TTLT-BKHCN (omitting -BTTTT), triggering doc_number_mismatch. Alternative identity evidence (exact tit... |
| 11691 | Team/Client Review | 2026-12-10T13:52:18+07:00 | Đủ 5 cơ quan ban hành, ngày 03/4/2008, đúng tên thông tư liên tịch về tranh chấp SHTT; không sửa text ép khớp |
| 109502 | Team/Client Review | 2026-12-10T14:28:06+07:00 | Định danh rõ, cấu trúc cũ theo mục đánh số, không theo Điều; không sửa text. |
| 9707 | Team/Client Review | 2026-12-10T14:28:06+07:00 | Định danh rõ, cấu trúc cũ theo mục đánh số, không theo Điều; không sửa text. |
| 128988 | Team/Client Review | 2026-12-10T14:28:06+07:00 | Toàn văn là nội dung hợp nhất của Thông tư 01/2007/TT-BKHCN, thiếu dòng số VBHN trong text; số VBHN lấy từ bản ghi nguồn; không sửa text. |
| 13194 | Team/Client Review | 2026-12-10T14:44:49+07:00 | Tên văn bản khớp, chỉ thiếu dòng số ký hiệu; không sửa text |
| 15694 | Team/Client Review | 2026-12-10T16:29:01+07:00 | Nghị quyết ngắn, định danh rõ, chỉ thiếu cấu trúc Điều; không sửa text |

## Kiểm chứng Supabase

| Bảng | Trước lượt đầu | Sau lượt nạp | Sau lượt chạy lại |
|---|---:|---:|---:|
| vbpl_documents | 0 | 211 | 211 |
| vbpl_document_versions | 0 | 211 | 211 |
| vbpl_document_chunks | 0 | 10118 | 10118 |

- Số lượt nạp thành công: 2; lượt sau dùng upsert theo khóa duy nhất, số dòng không tăng.
- Ngoại lệ cấu trúc: 9/9 đủ điều kiện index.
- Truy vấn mẫu (Điều 1; URL và SHA-256 xác thực):
  - 16748 Điều 1, khoản —; URL trích dẫn hợp lệ; SHA-256 nội dung 0b3afec3c2e41f01c5b79c5712214ef6fea4b9b96193b6a03e715cf14c143c71.
  - 95942 Điều 1, khoản —; URL trích dẫn hợp lệ; SHA-256 nội dung ff56816f860172631ff4fac77af4bebb98a69363c6ab08dfc109f23dd2759f38.
  - 123514 Điều 1, khoản —; URL trích dẫn hợp lệ; SHA-256 nội dung 174f173515cd8ea40684043db32bad8a97b21d83aadcad1533fffdecf841f2da.

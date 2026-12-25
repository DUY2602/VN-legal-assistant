# Stage 4 — GraphRAG trên 211 văn bản chính thức

- Thời điểm: 2026-12-13T08:54:59.507953+00:00
- Phạm vi: 211 văn bản; nhãn 58/55/98; tồn đọng lọt vào: 0
- Điểm dữ liệu: 38623 node cấu trúc, 10118 phần nhỏ, 5880 điều khoản/phần, 9646 quan hệ, 6350 thực thể (49533 lượt nhắc), 1727 bộ ba.
- Kệ/chủ đề: 709; kích thước TB/trung vị/min/max 8.29/3/1/240; đơn chiếc 44 (6.2%); giới hạn 250. Giai đoạn này dùng một mức kệ; ngăn con chỉ phát sinh khi kệ vượt giới hạn.
- Lọc nhiễu: thực thể phi cơ quan từ 148/211 văn bản trở lên (70%); cơ quan từ 127/211 trở lên (60%). Bảng: `reports/stage4_entity_pruning.csv`.
- Ánh xạ ExternalTarget: 1 chắc chắn; 2520 ngoại lệ. Bảng ngoại lệ: `reports/stage4_external_target_exceptions.csv`.
- Khớp nguyên văn: relations 9646/9646, entity mentions 49533/49533, triples 1727/1727, tóm tắt 1827/1827; normalized hash 211/211; chunks hash/offset 10,118/10,118.
- Nạp Neo4j local hai lần: True; mô phỏng thêm/sửa/xóa và hết hiệu lực chạy trong giao dịch rollback. Không truy cập Supabase.
- Kiểm tra tay: 15 quan hệ, 15 thực thể, 12 cụm; trạng thái `pending_group_review`, chưa có phê duyệt pháp lý.
- Thời gian chạy: 89.92 giây. Lượt chạy lại không đổi (nếu đã đo): 3.49 giây.
- Viewer: `reports/official211_graph_viewer/index.html`. Từ repo root chạy `python -m http.server 8000; open http://localhost:8000/reports/official211_graph_viewer/`.

## Ngoại lệ cần nhóm rà soát

- Có 1841 điều khoản/phần không nối được thực thể (31.3%); được gom theo chương/văn bản, không tạo cạnh giả. Chi tiết trong báo cáo JSON.
- Mẫu kiểm tra tay và các bảng ngoại lệ được giữ riêng để nhóm duyệt.
- Chưa gộp `main`; bản chiếu chỉ chạy Neo4j local.

## Kệ chủ đề và ngăn con

- 410 kệ thường; 299 ngăn con thuộc riêng 2 kệ vượt ngưỡng. Kệ cha chỉ là tiêu đề tổ chức; mọi kệ/ngăn có thể chọn đều không quá 250 điều khoản. Lớn nhất hiện có 240.
- Kệ vượt ngưỡng: quyền tác giả, nhãn hiệu và sáng chế: 2603 điều khoản, 210 ngăn con.
- Kệ vượt ngưỡng: dữ liệu, phần mềm và giao dịch điện tử: 733 điều khoản, 89 ngăn con.
- Tên trùng sau chuẩn hóa: 0; tên một khái niệm chung còn lại: 0. Tên rút gọn: 0 tên đổi; tên kệ giữ nguyên.
- Mẫu cụm trong file rà soát là 12 kệ/ngăn có nhiều điều khoản thành viên nhất; trạng thái vẫn chờ nhóm kiểm tra.

## Snapshot và cách mở viewer

- Snapshot nén: `reports/official211_graph_viewer/graph_snapshot.json.gz`. Dung lượng trước/sau nén: 73286338 / 9389687 byte, giảm 87.2%. SHA-256 gzip: `ea817c467419fd756e338a60aa5a248696ff0ac71be5b6a6bb7c6db9d6be1e68`; SHA-256 nội dung sau giải nén: `b95d885c4ae116a5a02e4b816e524910930ab2378f74a2ff6d66536e3d28b551`.
- Viewer đọc `index.json`, tải chi tiết từ `clusters/` khi bấm và tải `search_index.json` khi tìm kiếm; không cần nạp snapshot gộp. Từ thư mục gốc repo chạy `python -m http.server 8000`, rồi mở `http://localhost:8000/reports/official211_graph_viewer/`.
- Muốn kiểm chứng snapshot: chạy `.venv\Scripts\python.exe scripts/verify_official211_snapshot.py`.


## Chu?n h?a t?n hi?n th? (2026-12-13)

- ?? chu?n h?a 711/711 t?n; tr?ng trong khu v?c 0, t?n m?t t? 0; k? l? l?n nh?t 240.
- T?m ki?m t?n t? nhi?n ??t 34/34 bi?n th?; t?n c? ???c gi? l?m b? danh.
- D?u v?n tay c?u tr?c tr??c/sau `e6f79eaa92365b865d8cb52a971d94a882df213116bdbe43e56b14255d018876`; membership, quan h?, ch?ng c? v? v?n b?n kh?ng ??i.
- Danh s?ch ??y ?? t?n c?/m?i/c?n c?: `reports/stage4_cluster_name_changes.csv`; 12 t?n l?n nh?t trong m?u r? so?t v?n ch? nh?m duy?t.

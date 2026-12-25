# Báo cáo sửa tên kệ Giai đoạn 4

- Mốc đầu: `43c0033`; đã hoàn thiện 113 tên hiển thị trong bảng 711 kệ/ngăn.
- Tên bị cắt cụt: 113 → 0; hậu tố máy móc: 26 → 0; tên trùng thành phần đang hiển thị: 0 → 0.
- Cột `old_name` giữ nguyên để truy vết; 22 nhãn nguồn cũ có thành phần lặp. Cột `new_name` đã chuẩn hóa, không còn tên một từ hoặc tên trùng.
- Cấu trúc không đổi: 211 văn bản; 410 kệ, 299 ngăn con, 2 kệ cha; lớn nhất 240 điều khoản.
- Dấu vân tay cấu trúc giữ nguyên; 1.829 đoạn chứng cứ khớp nguyên văn; 0 văn bản tồn đọng lọt vào.
- Tìm kiếm: 12/12 biến thể đạt trên 2 kệ biểu mẫu cũ và 2 kệ cha; thử tên tự nhiên, không dấu và đổi dấu phân cách.
- Danh sách rà soát 12 kệ lớn nhất vẫn `pending_group_review`.
- Bảng tên cũ/mới đủ 711 mục: `reports/stage4_cluster_name_changes.csv`.
- Viewer: chạy `python -m http.server 8000` từ thư mục gốc repo, mở `http://localhost:8000/reports/official211_graph_viewer/`.

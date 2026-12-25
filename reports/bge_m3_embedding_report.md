# BGE-M3 embedding and retrieval report

- Pilot: 100 phần nhỏ, 1024 chiều, 8.19 giây (12.21 phần/giây); peak allocated/reserved 1109/1136 MiB; OOM: không.
- M?i tr??ng: FlagEmbedding 1.4.2; m? h?nh `BAAI/bge-m3` l?u ngo?i repo.
- Full: 10118 vectors ghi mới, 0 vector đã có được giữ nguyên; thời gian xấp xỉ 7.5 phút; CUDA OOM: không.
- DB: 10118/10.118 có vector; còn trống 0; truy vấn lại không ghi thêm 10118 mục.
- Kiểm tra kiểu cột `vector(1024)`: 10118 giá trị được DB chấp nhận; mẫu trả về có 1024 chiều; embedding không được đưa vào Git.
- Tìm kiếm mẫu được xếp hạng cosine cục bộ trên các vector đọc lại từ Supabase; kết quả kèm URL nguồn.

## Truy vấn mẫu

### Thời hạn khiếu nại khi một bên vi phạm nghĩa vụ hợp đồng mua bán hàng hóa là bao lâu?
- 36/2005/QH11 — ID 26117, Điều 318, khoản 1–3, cosine 0.7423; [https://vbpl.vn/van-ban/noi-dung/26117](https://vbpl.vn/van-ban/noi-dung/26117).
  - Điều 318. Thời hạn khiếu nại Trừ trường hợp quy định tại điểm đ khoản 1 Điều 237 của Luật này, thời hạn khiếu nại do các bên thỏa thuận, nếu các bên không có thoả thuận thì thời hạn khiếu nại được quy định như sau: 1. Ba
- 746/2005/NQ-UBTVQH11 — ID 15694, Điều —, khoản —, cosine 0.7069; [https://vbpl.vn/van-ban/noi-dung/15694](https://vbpl.vn/van-ban/noi-dung/15694).
  - UỶ BAN THƯỜNG VỤ QUỐC HỘI CỘNG HOÀ XÃ HỘI CHỦ NGHĨA VIỆT NAM Độc lập - Tự do - Hạnh phúc Số: 746/2005/NQ-UBTVQH11 Hà Nội, ngày 28 tháng 1 năm 2005 NGHỊ QUYẾT Về việc giải thích điểm c khoản 2 Điều 241 của Luật Thương mại
- 23/2018/QH14 — ID 133401, Điều 77, khoản 1–4, cosine 0.6717; [https://vbpl.vn/van-ban/noi-dung/133401](https://vbpl.vn/van-ban/noi-dung/133401).
  - Điều 77. Khiếu nại vụ việc cạnh tranh 1. Tổ chức, cá nhân cho rằng quyền và lợi ích hợp pháp của mình bị xâm hại do hành vi vi phạm quy định của pháp luật về cạnh tranh có quyền thực hiện khiếu nại vụ việc cạnh tranh đến

### Thủ tục và biểu mẫu đăng ký quyền tác giả đối với chương trình máy tính.
- 08/2026/TT-BVHTTDL — ID 5f3b1630-58ec-11f1-baf0-b7b2f44c4f37, Điều —, khoản —, cosine 0.7692; [https://vbpl.vn/van-ban/chi-tiet/5f3b1630-58ec-11f1-baf0-b7b2f44c4f37](https://vbpl.vn/van-ban/chi-tiet/5f3b1630-58ec-11f1-baf0-b7b2f44c4f37).
  - Mẫu số 03 Tờ khai đề nghị cấp Giấy chứng nhận đăng ký quyền tác giả đối với chương trình máy tính
- 08/2026/TT-BVHTTDL — ID 5f3b1630-58ec-11f1-baf0-b7b2f44c4f37, Điều —, khoản —, cosine 0.7593; [https://vbpl.vn/van-ban/chi-tiet/5f3b1630-58ec-11f1-baf0-b7b2f44c4f37](https://vbpl.vn/van-ban/chi-tiet/5f3b1630-58ec-11f1-baf0-b7b2f44c4f37).
  - Mẫu số 03. Tờ khai đề nghị cấp Giấy chứng nhận đăng ký quyền tác giả đối với chương trình máy tính CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM Độc lập - Tự do - Hạnh phúc --------------- TỜ KHAI ĐỀ NGHỊ CẤP GIẤY CHỨNG NHẬN ĐĂNG K
- 17/2023/NĐ-CP — ID 160235, Điều 12, khoản 1–4, cosine 0.7135; [https://vbpl.vn/van-ban/noi-dung/160235](https://vbpl.vn/van-ban/noi-dung/160235).
  - Điều 12. Quyền tác giả đối với chương trình máy tính 1. Tác giả đồng thời là chủ sở hữu quyền tác giả được hưởng các quyền nhân thân quy định tại Điều 19 của Luật Sở hữu trí tuệ và các quyền tài sản quy định tại Điều 20

## Ki?m tra ch?y l?i

- L??t `--full` th? hai t?m th?y 10.118/10.118 vector ?? c?, kh?ng g?i l?nh ghi n?o; t?ng s? d?ng v? embedding kh?ng ??i.

## Kiểm tra chạy lại

- Lượt `--full` thứ hai tìm thấy 10.118/10.118 vector đã có, không gửi lệnh ghi nào; tổng số dòng và embedding không đổi.

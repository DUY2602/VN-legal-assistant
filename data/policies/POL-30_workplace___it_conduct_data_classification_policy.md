# CHÍNH SÁCH PHÂN LOẠI VÀ XỬ LÝ DỮ LIỆU
Mã hiệu: POL-30 | Phiên bản: 3.1 | Ngày ban hành: 01/01/2026 | Ngày rà soát gần nhất: 17/01/2026
Đơn vị ban hành: Ban Bảo mật Dữ liệu & Pháp chế | Chuẩn mực: ISO/IEC 27001 & SOC 2 Type II

---

## Điều 1. Mục đích và Khuôn khổ Phân loại
1. Thiết lập ma trận phân loại dữ liệu rõ ràng nhằm bảo vệ toàn vẹn các tài sản số, mã nguồn và thông tin khách hàng phù hợp với mức độ rủi ro tương ứng.
2. Đảm bảo mọi nhân viên hiểu rõ trách nhiệm bảo vệ thông tin khi xử lý, lưu trữ, truyền tải hoặc tiêu hủy dữ liệu doanh nghiệp.

## Điều 2. Bốn Cấp độ Phân loại Dữ liệu Chuẩn hóa
1. Cấp độ 1 - Dữ liệu Công khai (Public - Green):
   - Định nghĩa: Thông tin được chủ động công bố cho cộng đồng mà không gây ra bất kỳ tổn hại nào cho công ty.
   - Ví dụ: Tài liệu hướng dẫn sử dụng sản phẩm trên website, các bài viết blog kỹ thuật đã qua kiểm duyệt, thông cáo báo chí, bảng giá dịch vụ công khai.
2. Cấp độ 2 - Dữ liệu Nội bộ (Internal - Yellow):
   - Định nghĩa: Thông tin lưu hành trong nội bộ công ty; nếu rò rỉ ra ngoài có thể gây bất lợi nhỏ cho hoạt động kinh doanh.
   - Ví dụ: Sơ đồ tổ chức công ty, cẩm nang nhân viên, quy trình làm việc nội bộ, tài liệu họp Sprint, biên bản họp giao ban nội bộ.
3. Cấp độ 3 - Dữ liệu Bí mật (Confidential - Orange):
   - Định nghĩa: Tài sản sở hữu trí tuệ và thông tin kinh doanh độc quyền; nếu bị lộ sẽ gây thiệt hại nghiêm trọng về tài chính hoặc danh tiếng.
   - Ví dụ: Mã nguồn ứng dụng (Source Code), kiến trúc thiết kế hệ sinh thái Katalon, báo cáo tài chính chưa công bố, hợp đồng thương mại với khách hàng, thông tin lương thưởng cá nhân.
4. Cấp độ 4 - Dữ liệu Tuyệt mật (Strictly Confidential / Restricted - Red):
   - Định nghĩa: Thông tin cốt lõi sống còn của doanh nghiệp hoặc dữ liệu được pháp luật bảo vệ nghiêm ngặt nhất.
   - Ví dụ: Khóa mã hóa bí mật (Private Encryption Keys), mật khẩu Root, dữ liệu định danh khách hàng nhạy cảm (PII, số thẻ tín dụng, tokens xác thực), thỏa thuận sáp nhập doanh nghiệp (M&A).

## Điều 3. Nguyên tắc Lưu trữ và Truyền tải Dữ liệu theo Cấp độ
1. Dữ liệu Bí mật và Tuyệt mật bắt buộc phải được mã hóa ở mức cao nhất:
   - Khi lưu trữ (At-Rest): Áp dụng chuẩn mã hóa tối thiểu AES-256.
   - Khi truyền tải qua mạng (In-Transit): Bắt buộc sử dụng giao thức bảo mật TLS 1.3.
2. Quyền truy cập: Chỉ những nhân sự có vai trò nghiệp vụ trực tiếp (Need-to-Know basis) mới được cấp quyền tiếp cận dữ liệu Cấp độ 3 và Cấp độ 4.
3. Cấm tuyệt đối:
   - Nghiêm cấm tải dữ liệu Cấp độ 3 và 4 lên các dịch vụ đám mây cá nhân (Google Drive cá nhân, Dropbox, Zalo, Telegram).
   - Nghiêm cấm gửi dữ liệu Tuyệt mật qua các kênh liên lạc không được mã hóa đầu cuối.

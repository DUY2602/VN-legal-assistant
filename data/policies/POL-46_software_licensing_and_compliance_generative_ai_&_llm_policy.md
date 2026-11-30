# CHÍNH SÁCH QUẢN TRỊ VÀ SỬ DỤNG TRÍ TUỆ NHÂN TẠO TẠO SINH (GENAI)
Mã hiệu: POL-46 | Phiên bản: 2.1 | Ngày ban hành: 01/01/2026 | Ngày rà soát gần nhất: 21/01/2026
Đơn vị ban hành: Ban Pháp chế & Ban Kiến trúc AI | Phạm vi: Toàn bộ nhân viên công ty

---

## Điều 1. Mục đích và Tầm nhìn Chiến lược
1. Khai thác sức mạnh đột phá của các mô hình ngôn ngữ lớn (LLMs) và công cụ Trí tuệ Nhân tạo Tạo sinh (Generative AI) để tối ưu hóa năng suất lập trình, tự động hóa viết kịch bản kiểm thử (Test Automation) và sáng tạo nội dung kỹ thuật.
2. Thiết lập ranh giới bảo mật vững chắc nhằm ngăn ngừa nguy cơ rò rỉ bí mật kinh doanh, bảo vệ quyền sở hữu trí tuệ đối với mã nguồn sản phẩm và đảm bảo tuân thủ các quy định quốc tế về đạo đức AI.

## Điều 2. Phân loại và Danh mục Công cụ AI Được phép Sử dụng
1. Nhóm Công cụ Doanh nghiệp Được Cấp phép Chính thức (Approved Enterprise AI Tools):
   - GitHub Copilot Business / Enterprise (đã bật tùy chọn chặn gợi ý mã nguồn trùng khớp với mã nguồn mở công cộng - Block suggestions matching public code).
   - OpenAI ChatGPT Enterprise / Team (tài khoản doanh nghiệp có cam kết không sử dụng dữ liệu hội thoại để huấn luyện mô hình - Zero Data Retention & No Training).
   - Google Gemini Enterprise / Anthropic Claude for Work (có ký thỏa thuận bảo mật dữ liệu DPA).
2. Nhóm Công cụ Bị Cấm Tuyệt đối trong Công việc (Prohibited AI Tools):
   - Các phiên bản miễn phí dành cho người dùng cá nhân (Public Free Tiers của ChatGPT, Claude, Midjourney, v.v.).
   - Các công cụ AI không có điều khoản bảo vệ dữ liệu thương mại rõ ràng, tự ý thu thập dữ liệu người dùng để tái huấn luyện mô hình cơ sở.

## Điều 3. Quy tắc Bảo mật Dữ liệu Đầu vào (Prompt Data Protection)
Tuyệt đối nghiêm cấm việc nhập (Prompt / Input / Paste) các loại thông tin sau vào bất kỳ công cụ AI nào bên ngoài máy chủ nội bộ của công ty:
1. Dữ liệu Định danh Cá nhân (PII) của khách hàng và nhân viên: Họ tên, email cá nhân, số điện thoại, số thẻ tín dụng, số CCCD/Passport.
2. Dữ liệu Bảo mật Hệ thống: Mật khẩu, khóa riêng tư (Private Keys), API Tokens, Access Keys, chuỗi kết nối cơ sở dữ liệu (Connection Strings).
3. Bí mật Kinh doanh Cốt lõi: Toàn văn mã nguồn của các thuật toán độc quyền, kiến trúc chi tiết của các tính năng sắp ra mắt chưa công bố, số liệu tài chính chi tiết, và nội dung các hợp đồng bảo mật với đối tác.

## Điều 4. Trách nhiệm Thẩm định Đầu ra của AI (Human-in-the-Loop)
1. Mã nguồn do AI gợi ý chỉ mang tính chất tham khảo: Kỹ sư chịu trách nhiệm cá nhân hoàn toàn về tính chính xác, tính ổn định, độ an toàn bảo mật và bản quyền của bất kỳ đoạn mã nào do AI sinh ra khi đưa vào sản phẩm.
2. Kiểm tra vi phạm bản quyền: Phải rà soát để đảm bảo mã nguồn do AI sinh ra không sao chép nguyên xi các đoạn mã lớn thuộc các dự án mã nguồn mở có giấy phép lây nhiễm (GPL/AGPL).
3. Đạo đức và Trung thực: Tuyệt đối không sử dụng AI để tạo ra các bằng chứng kiểm thử giả mạo (Fake Test Results) hoặc nội dung xuyên tạc.

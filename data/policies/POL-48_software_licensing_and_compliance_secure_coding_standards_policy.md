# TIÊU CHUẨN PHÁT TRIỂN PHẦN MỀM AN TOÀN VÀ XỬ LÝ LỖ HỔNG
Mã hiệu: POL-48 | Phiên bản: 2.3 | Ngày ban hành: 01/01/2026 | Ngày rà soát gần nhất: 19/01/2026
Đơn vị ban hành: Khối Kỹ thuật & Đội Bảo mật Ứng dụng (AppSec) | Chuẩn mực: OWASP Top 10 & CWE Top 25

---

## Điều 1. Mục đích và Nguyên tắc Bảo mật từ Thiết kế (Security by Design)
1. Tích hợp các biện pháp bảo mật vào từng giai đoạn của vòng đời phát triển phần mềm (Secure Software Development Life Cycle - S-SDLC), từ giai đoạn thiết kế kiến trúc, lập trình, kiểm thử tự động đến triển khai vận hành.
2. Đảm bảo các sản phẩm phần mềm của Katalon đáp ứng các tiêu chuẩn an ninh khắt khe nhất của các khách hàng doanh nghiệp thuộc nhóm Fortune 500.

## Điều 2. Các Tiêu chuẩn Lập trình Bắt buộc (Mandatory Coding Standards)
1. Phòng chống các lỗ hổng bảo mật phổ biến theo OWASP Top 10:
   a. Chống Tấn công Tiêm lệnh (Injection Flaws): Bắt buộc sử dụng Tham số hóa Truy vấn (Parameterized Queries / Prepared Statements) hoặc ORM chuẩn mực để triệt tiêu SQL Injection; tuyệt đối cấm nối chuỗi câu lệnh SQL thô.
   b. Kiểm soát Quyền truy cập Hỏng (Broken Access Control): Mọi API Endpoint bắt buộc phải thực hiện kiểm tra xác thực (Authentication) và phân quyền chi tiết (Authorization) ở cấp độ đối tượng dữ liệu tại tầng Backend; không dựa vào kiểm tra ở tầng Frontend.
   c. Chống XSS (Cross-Site Scripting): Mọi dữ liệu do người dùng nhập vào phải được làm sạch (Sanitize) và mã hóa ký tự HTML trước khi hiển thị trên giao diện người dùng.
2. Quản lý Bí mật Mã hóa (Secrets Management):
   - Nghiêm cấm ghi cứng (Hardcode) mật khẩu, API keys, AWS credentials vào mã nguồn Git.
   - Bắt buộc tải secrets từ các dịch vụ quản lý tập trung (AWS Secrets Manager, HashiCorp Vault) qua biến môi trường (Environment Variables).
   - Tích hợp công cụ tự động quét mã nguồn (GitGuardian / Trufflehog) để chặn các commit có chứa thông tin nhạy cảm.

## Điều 3. Quy trình Kiểm thử Bảo mật Tự động trong CI/CD
1. Kiểm tra An ninh Mã tĩnh (SAST): SonarQube tự động quét mọi Pull Request. Mã nguồn chỉ được merge khi đạt:
   - Tỷ lệ kiểm thử tự động (Unit Test Coverage) tối thiểu 80%.
   - Không có bất kỳ lỗi "Security Vulnerability" hoặc "Security Hotspot" cấp độ Blockers/Critical.
2. Kiểm tra An ninh Động (DAST): Tự động quét kiểm tra bảo mật hộp đen trên môi trường Staging định kỳ hàng tuần trước khi phát hành phiên bản Production.

## Điều 4. Thỏa thuận Cam kết Thời gian Khắc phục Lỗ hổng (Remediation SLA)
Khi phát hiện lỗ hổng bảo mật, đội ngũ phát triển phải tuân thủ thời hạn xử lý nghiêm ngặt tính theo điểm số rủi ro CVSS:
1. Lỗ hổng Cấp độ Khẩn cấp (Critical - CVSS 9.0 - 10.0):
   - Thời gian kích hoạt phản ứng: Trong vòng 02 giờ kể từ khi nhận cảnh báo.
   - Thời hạn triển khai bản vá lỗi khẩn cấp (Hotfix): Tối đa trong vòng 24 giờ.
2. Lỗ hổng Cấp độ Cao (High - CVSS 7.0 - 8.9): Khắc phục và phát hành bản vá trong vòng 07 ngày làm việc.
3. Lỗ hổng Cấp độ Trung bình (Medium - CVSS 4.0 - 6.9): Khắc phục trong chu kỳ phát hành (Sprint) kế tiếp hoặc trong vòng 30 ngày.
4. Lỗ hổng Cấp độ Thấp (Low - CVSS dưới 4.0): Khắc phục trong vòng 90 ngày.

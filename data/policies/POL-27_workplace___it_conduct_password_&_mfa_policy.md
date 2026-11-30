# CHÍNH SÁCH MẬT KHẨU VÀ XÁC THỰC ĐA YẾU TỐ (MFA)
Mã hiệu: POL-27 | Phiên bản: 2.5 | Ngày ban hành: 01/01/2026 | Ngày rà soát gần nhất: 19/01/2026
Đơn vị ban hành: Ban An ninh Thông tin | Chuẩn mực: NIST SP 800-63B & ISO/IEC 27001

---

## Điều 1. Mục đích Ban hành
1. Thiết lập các tiêu chuẩn kỹ thuật nghiêm ngặt về độ phức tạp mật khẩu, quy trình khởi tạo khóa mã hóa và yêu cầu bắt buộc áp dụng Xác thực Đa yếu tố (MFA).
2. Triệt tiêu các nguy cơ tấn công dò quét mật khẩu (Brute-force, Credential Stuffing, Password Spraying) và tấn công lừa đảo chiếm đoạt tài khoản quản trị.

## Điều 2. Tiêu chuẩn Độ phức tạp của Mật khẩu
1. Độ dài tối thiểu: Mật khẩu truy cập hệ thống phải có độ dài từ 14 ký tự trở lên đối với tài khoản người dùng thông thường, và tối thiểu 16 ký tự đối với tài khoản có quyền Quản trị (Admin/Privileged Accounts).
2. Quy tắc cấu thành mật khẩu:
   - Bắt buộc kết hợp tối thiểu 03 trong 04 nhóm ký tự: Chữ cái in hoa (A-Z), chữ cái in thường (a-z), chữ số (0-9), và ký tự đặc biệt (!@#$%^&*()_+-=[]{}|;:,.<>?).
   - Tuyệt đối không chứa họ tên nhân viên, ngày tháng năm sinh, số điện thoại hoặc từ ngữ phổ biến dễ đoán (ví dụ: `Password123`, `Katalon2026@`).
3. Sử dụng Công cụ Quản lý Mật khẩu Doanh nghiệp (Password Manager):
   - 100% nhân viên được cấp tài khoản 1Password Enterprise bản quyền do công ty chi trả.
   - Nhân viên bắt buộc sử dụng 1Password để sinh mật khẩu ngẫu nhiên có độ entropy cao và lưu trữ toàn bộ mật khẩu công việc. Nghiêm cấm ghi mật khẩu ra giấy nhớ (Sticky Notes) hoặc lưu trữ dạng văn bản thuần (plaintext) trên máy tính.

## Điều 3. Quy định Bắt buộc về Xác thực Đa yếu tố (Multi-Factor Authentication - MFA)
1. Phạm vi áp dụng MFA bắt buộc: 100% các ứng dụng và dịch vụ đám mây công ty:
   - Google Workspace (Email, Drive), Slack Enterprise Grid, GitHub Enterprise, Jira, Confluence, AWS Management Console, VPN nội bộ, và cổng Supabase Database.
2. Các phương thức MFA được chấp nhận (Approved MFA Factors):
   a. Khóa bảo mật vật lý FIDO2/WebAuthn (YubiKey 5 Series): Phương thức ưu tiên cao nhất, bắt buộc đối với tất cả kỹ sư có quyền can thiệp vào mã nguồn và hệ thống hạ tầng Production.
   b. Ứng dụng Sinh mã OTP dựa trên thời gian (TOTP): 1Password Authenticator, Google Authenticator hoặc Microsoft Authenticator.
3. Phương thức MFA bị cấm: Tuyệt đối không sử dụng phương thức xác thực qua tin nhắn SMS OTP hoặc cuộc gọi thoại truyền thống do có rủi ro bị tấn công hoán đổi SIM (SIM Swapping).

## Điều 4. Xử lý Khi Lộ Mật khẩu hoặc Mất Thiết bị Xác thực
1. Khi phát hiện mật khẩu có nguy cơ bị lộ lọt, nhân viên phải lập tức đổi mật khẩu trong vòng 15 phút và thông báo cho IT Security để kiểm tra log truy cập bất thường.
2. Trường hợp mất điện thoại chứa app Authenticator hoặc mất khóa YubiKey, nhân viên phải thông báo ngay cho IT Helpdesk để thu hồi chứng chỉ xác thực cũ và thực hiện quy trình xác minh danh tính cấp lại quyền truy cập.

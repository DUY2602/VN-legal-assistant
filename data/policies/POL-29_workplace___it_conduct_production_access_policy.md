# CHÍNH SÁCH QUẢN LÝ QUYỀN TRUY CẬP PRODUCTION
Mã hiệu: POL-29 | Phiên bản: 2.2 | Hiệu lực: 01/01/2026

## Mục 1. Nguyên tắc Quyền Tối thiểu (Principle of Least Privilege)
1. Mọi quyền truy cập vào cụm cơ sở dữ liệu và máy chủ Production (AWS / Kubernetes) đều phải tuân theo nguyên tắc quyền tối thiểu cần thiết để thực hiện công việc.
2. Tuyệt đối không sử dụng tài khoản dùng chung (Shared Accounts) hoặc quyền quản trị viên cao nhất (Root Account).

## Mục 2. Truy cập Tạm thời theo Phiên (Just-In-Time - JIT Access)
1. Kỹ sư chỉ được cấp quyền truy cập tạm thời vào môi trường Production thông qua hệ thống phê duyệt JIT (Teleport / AWS IAM Identity Center) với thời hạn tối đa 04 giờ cho mỗi phiên cứu hộ sự cố.
2. Toàn bộ thao tác lệnh (Command Session) và kết nối SSH vào máy chủ đều được ghi log video và lưu trữ phục vụ audit trong tối thiểu 12 tháng.

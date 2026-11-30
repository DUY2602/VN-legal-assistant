# CHÍNH SÁCH CÁCH LY DỮ LIỆU KHÁCH HÀNG
Mã hiệu: POL-49 | Phiên bản: 1.5 | Hiệu lực: 01/01/2026

## Mục 1. Nguyên tắc Cách ly Đa người thuê (Multi-Tenancy Isolation)
1. Hệ thống Katalon Cloud phải đảm bảo dữ liệu kiểm thử, kết quả test và thông tin dự án của khách hàng này tuyệt đối không thể bị truy cập bởi khách hàng khác.
2. Áp dụng kỹ thuật phân vùng cơ sở dữ liệu (Database Schemas riêng biệt hoặc Row-Level Security) kèm mã hóa dữ liệu với khóa riêng (Tenant Encryption Keys).

## Mục 2. Nghiêm cấm Sử dụng Dữ liệu Production để Kiểm thử
1. Cấm sao chép dữ liệu thực tế từ môi trường Production về môi trường Staging/Dev để chạy thử nghiệm.
2. Kiểm thử phải sử dụng dữ liệu giả lập (Synthetic/Mock Data) hoặc dữ liệu đã được ẩn danh hóa (Anonymized) 100%.

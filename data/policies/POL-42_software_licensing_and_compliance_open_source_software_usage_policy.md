# CHÍNH SÁCH QUẢN LÝ VÀ THẨM ĐỊNH THƯ VIỆN MÃ NGUỒN MỞ (OSS)
Mã hiệu: POL-42 | Phiên bản: 2.2 | Ngày ban hành: 01/01/2026 | Ngày rà soát gần nhất: 22/01/2026
Đơn vị ban hành: Ban Pháp chế Doanh nghiệp & Ban Kiến trúc Kỹ thuật (Architecture Board)

---

## Điều 1. Mục đích và Tuyên ngôn Tuân thủ
1. Phần mềm mã nguồn mở (Open Source Software - OSS) đóng vai trò then chốt trong việc đẩy nhanh tốc độ nghiên cứu và phát triển sản phẩm công nghệ tại Katalon.
2. Tuy nhiên, việc sử dụng không kiểm soát có thể dẫn đến rủi ro pháp lý nghiêm trọng:
   a. Lây nhiễm bản quyền (Copyleft Contamination) khiến toàn bộ mã nguồn sở hữu độc quyền của Katalon bị buộc phải công khai miễn phí.
   b. Tranh chấp quyền tác giả và vi phạm các điều khoản thương mại dẫn đến kiện tụng và yêu cầu bồi thường thiệt hại từ cộng đồng tác giả hoặc đối thủ.
   c. Đưa vào sản phẩm các lỗ hổng an ninh mạng chưa được vá (Vulnerable Dependencies / Supply Chain Attacks).
3. Chính sách này thiết lập quy trình bắt buộc về kiểm tra, phê duyệt, theo dõi và công bố thông tin bản quyền của mọi thành phần phần mềm bên thứ ba đưa vào sản phẩm của Katalon.

## Điều 2. Phạm vi Điều chỉnh và Đối tượng Bắt buộc
1. Áp dụng cho 100% các dòng sản phẩm phần mềm thương mại do Katalon phát hành:
   a. Các ứng dụng phần mềm Desktop phân phối tới khách hàng (Client-side Apps như Katalon Studio, Katalon Recorder).
   b. Các dịch vụ điện toán đám mây đa người thuê (Cloud Multi-tenant SaaS như TestOps, Katalon Cloud).
   c. Các công cụ dòng lệnh (CLI tools), SDK, Plugins, Docker Images và Extensions do công ty cung cấp.
2. Áp dụng cho toàn thể kỹ sư phát triển phần mềm, kiến trúc sư hệ thống, kỹ sư DevOps, chuyên viên QA và các nhà thầu phần mềm bên ngoài.

## Điều 3. Quy trình Tự động Quét Thành phần Phần mềm (SCA Scanning)
1. Bắt buộc tích hợp công cụ Phân tích Thành phần Phần mềm (Software Composition Analysis - SCA, cụ thể là Snyk / Black Duck / GitHub Dependabot) vào tất cả các đường ống phân phối liên tục (CI/CD Pipelines).
2. Tệp kê khai thư viện phụ thuộc (Dependency Manifests): Mọi dự án phải có tệp kê khai chuẩn mực (`package.json`, `pom.xml`, `requirements.txt`, `go.mod`, `build.gradle`).
3. Điều kiện vượt qua kiểm tra tự động (CI Gate Criteria):
   - Không chứa bất kỳ thư viện nào thuộc Danh mục Cấm Tuyệt đối (Blacklist Licenses).
   - Không chứa bất kỳ lỗ hổng bảo mật nào có điểm CVSS >= 7.0 (High/Critical) chưa có giải pháp khắc phục hoặc phê duyệt ngoại lệ.

## Điều 4. Quy trình Phê duyệt Thư viện Ngoại lệ (Exception Workflow)
1. Khi kỹ sư có nhu cầu sử dụng một thư viện mới mang giấy phép thuộc nhóm "Cần xem xét" (Review Required):
   - Bước 1: Kỹ sư tạo một ticket trên Jira thuộc dự án `LEGAL-OSS` mô tả: Tên thư viện, phiên bản, URL kho mã nguồn, loại giấy phép, mục đích sử dụng, và phương thức tích hợp (liên kết động hay sao chép mã nguồn).
   - Bước 2: Kiến trúc sư Trưởng (Chief Architect) đánh giá rủi ro kỹ thuật trong vòng 03 ngày làm việc.
   - Bước 3: Chuyên viên Pháp chế Sở hữu Trí tuệ (IP Legal Specialist) thẩm định rủi ro pháp lý và phê duyệt hoặc từ chối trên Jira.
2. Mọi thư viện chỉ được phép merge vào nhánh chính (`main/release`) sau khi ticket Jira đã chuyển sang trạng thái `Approved by Legal`.

## Điều 5. Nghĩa vụ Lưu trữ và Công bố Bảng kê Vật liệu Phần mềm (SBOM)
1. Bắt buộc duy trì tệp Bảng kê Vật liệu Phần mềm (Software Bill of Materials - SBOM) chuẩn định dạng SPDX hoặc CycloneDX cho từng phiên bản sản phẩm phát hành chính thức.
2. Tệp Thông báo Bản quyền (Third-Party Notices / LICENSE.txt) phải được đính kèm đầy đủ trong gói cài đặt phần mềm hoặc công khai trên mục "About" của sản phẩm để tuân thủ quyền ghi nhận tác giả của các giấy phép mở (Attribution clauses).

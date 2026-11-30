# QUY CHẾ QUẢN LÝ KHO MÃ NGUỒN VÀ BẢO VỆ NHÁNH CHÍNH
Mã hiệu: POL-50 | Phiên bản: 2.2 | Ngày ban hành: 01/01/2026 | Ngày rà soát gần nhất: 20/01/2026
Đơn vị ban hành: Khối Kỹ thuật Phần mềm & Ban DevOps | Áp dụng: Toàn cầu

---

## Điều 1. Mục đích và Phạm vi Bảo vệ
1. Mã nguồn là tài sản trí tuệ và bí mật kinh doanh có giá trị sống còn đối với công ty.
2. Quy định các nguyên tắc quản lý kho mã nguồn (Repositories) trên GitHub Enterprise / GitLab, thiết lập cơ chế kiểm soát chất lượng qua quy trình bình duyệt mã (Code Review) và bảo vệ an toàn cho các nhánh mã nguồn chính thức.

## Điều 2. Quy tắc Bảo vệ Nhánh Chính (Branch Protection Rules)
1. Các nhánh chính (`main`, `master`, `production`, `release/*`) bắt buộc phải bật cấu hình bảo vệ nghiêm ngặt:
   a. Nghiêm cấm hoàn toàn hành vi commit trực tiếp (Direct Commit) vào nhánh chính.
   b. Nghiêm cấm thao tác ghi đè lịch sử Git (`git push --force` hoặc `git push -f`) đối với các nhánh được bảo vệ.
   c. Nghiêm cấm xóa nhánh được bảo vệ.
2. Mọi thay đổi mã nguồn bắt buộc phải được thực hiện trên các nhánh tính năng (Feature Branches) hoặc nhánh sửa lỗi (Bugfix Branches) và đưa vào nhánh chính thông qua Pull Request (PR).

## Điều 3. Tiêu chuẩn Bình duyệt Mã nguồn (Code Review Requirements)
Một Pull Request chỉ đủ điều kiện kỹ thuật để merge vào nhánh chính khi đáp ứng đầy đủ các tiêu chí:
1. Đạt tối thiểu 02 phê duyệt đồng thuận (Approvals) từ các kỹ sư ngang hàng (Peer Reviewers) hoặc Kỹ sư Trưởng (Tech Lead) của module liên quan.
2. Tất cả các nhận xét, trao đổi phản biện (Comments/Discussions) trên PR phải được giải quyết dứt điểm (Resolved).
3. 100% các bước kiểm tra tự động trong CI/CD Pipeline hiển thị trạng thái Thành công (Green / Passed):
   - Biên dịch và đóng gói mã nguồn thành công (Build Success).
   - Toàn bộ các bài kiểm thử đơn vị và kiểm thử tích hợp vượt qua (All Tests Passed).
   - Kiểm tra linter chuẩn định dạng code không có cảnh báo lỗi.
   - Quét kiểm tra bản quyền mã nguồn mở (SCA) và quét an ninh mã tĩnh (SAST) không phát hiện vi phạm.

## Điều 4. Quy trình Xử lý Sự cố Commit Nhầm Dữ liệu Nhạy cảm (Secret Leaks)
1. Nếu một kỹ sư phát hiện đã vô tình commit API key, mật khẩu hoặc private key lên kho mã nguồn Git:
   a. Báo cáo khẩn cấp ngay lập tức cho Đội Security qua kênh Slack `#security-incidents`.
   b. Ngay lập tức thu hồi (Revoke/Rotate) khóa bí mật đó trên hệ thống quản lý dịch vụ tương ứng (AWS, Google, GitHub); không phụ thuộc vào việc khóa đó đã bị lộ hay chưa.
   c. Sử dụng công cụ `git-filter-repo` hoặc BFG Repo-Cleaner để xóa triệt để commit chứa secret ra khỏi toàn bộ lịch sử Git của remote repository, thay vì chỉ commit một commit mới đè lên.

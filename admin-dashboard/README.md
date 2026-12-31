# VN Legal Assistant — Admin Dashboard

Giao diện quản trị kho tri thức pháp luật Việt Nam (**VBPL**) và **Chính sách Nội bộ (CSNB)** cho hệ thống trợ lý pháp lý **VN Legal Assistant**. Ứng dụng kết nối trực tiếp với Admin API (FastAPI + Supabase + Neo4j) để theo dõi tình trạng kho dữ liệu, tra cứu, chỉnh sửa, quản lý lịch sử phiên bản và phân quyền nhân sự.

![VN Legal Assistant Admin Dashboard](./docs/dashboard-demo.jpg)

---

## 1. Tính năng chính

- **Tổng quan (`Overview`)**:
  - 4 thẻ KPI theo thời gian thực: tổng số Văn bản Pháp luật, số văn bản Còn hiệu lực, số văn bản Cần rà soát / lỗi, và Nhân sự hoạt động.
  - Biểu đồ phân loại VBPL (Donut Chart / Chi tiết), thanh tiến độ tình trạng kho dữ liệu, biểu đồ theo dõi thời gian hết hiệu lực và nhật ký **Thông báo thay đổi gần đây** (bấm trực tiếp từng dòng để nhảy tới đúng văn bản và bản so sánh thay đổi).
- **Văn bản Pháp luật (`Laws`)**:
  - Tìm kiếm có/không dấu theo số hiệu hoặc từ khóa, lọc theo hiệu lực, loại văn bản, toggle lọc *Hiện văn bản đã ẩn* / *Chỉ hiện văn bản có quan hệ*.
  - Xem toàn văn, xem **Đồ thị quan hệ văn bản (Neo4j)** (*Tham chiếu, Hướng dẫn, Sửa đổi, Thay thế*), thêm mới, chỉnh sửa nội dung, ẩn mềm và khôi phục.
- **Chính sách Nội bộ (`Policies`)**:
  - Tra cứu, lọc theo danh mục & trạng thái; xem chi tiết định dạng an toàn (HTML/Markdown đã lọc mã độc).
  - Chỉnh sửa với khung **Xem trước trực tiếp** song song, tự động lưu **Lịch sử phiên bản** kèm so sánh khác biệt (diff) và khôi phục bản cũ thành phiên bản mới không mất lịch sử.
  - Tự động làm mới bộ nhớ đệm (`kb_version`) để SlackBot nhận bản cập nhật mới nhất.
- **Tài liệu Lỗi (`Error Docs` — chỉ Admin)**:
  - Thống kê và chẩn đoán tài liệu lỗi tải, thiếu tệp đính kèm, lỗi metadata hoặc chính sách chưa duyệt.
- **Nhân sự (`Employees` — chỉ Admin)**:
  - Quản lý danh sách nhân sự, phân quyền **Admin / User (chỉ đọc)** và xem nhật ký thay đổi quyền.

---

## 2. Yêu cầu môi trường

- **Node.js** `>= 18` và **npm**
- **Python** `>= 3.10` đã cài đầy đủ gói trong `requirements.txt` ở thư mục gốc dự án
- Tệp `.env` ở thư mục gốc dự án đã cấu hình kết nối Supabase / Neo4j (không commit `.env`)

---

## 3. Hướng dẫn mở và chạy website

Mở **2 cửa sổ terminal** tại thư mục gốc dự án (`VN-legal-assistant`):

### Bước 1 — Khởi chạy Admin API (Backend)

```bash
python -m uvicorn src.admin_api.app:app --host 127.0.0.1 --port 8000
```

API sẵn sàng tại `http://127.0.0.1:8000`.

### Bước 2 — Cài đặt & khởi chạy Admin Dashboard (Frontend)

```bash
npm --prefix admin-dashboard install
npm --prefix admin-dashboard run dev
```

Mở trình duyệt tại **`http://localhost:5173/`**.

---

## 4. Hướng dẫn sử dụng nhanh

1. **Đăng nhập**: Dùng tài khoản nhân sự đã được cấp (email + mật khẩu). Hệ thống tự phân quyền giao diện theo vai trò:
   - **Admin**: Toàn quyền xem, thêm, sửa, ẩn mềm, khôi phục, xem lịch sử phiên bản, quản lý Tài liệu Lỗi và Nhân sự.
   - **User**: Chế độ chỉ đọc — xem Tổng quan, Văn bản Pháp luật (kèm đồ thị quan hệ) và Chính sách Nội bộ.
2. **Điều hướng**:
   - Dùng thanh sidebar bên trái để chuyển nhanh giữa các mục; trạng thái tab hiện tại được lưu trên URL (`?tab=...`) nên khi nhấn `F5` vẫn giữ đúng trang đang xem.
   - Nhấn nút **Làm mới** ở cuối sidebar để đồng bộ lại số liệu mới nhất từ máy chủ.
   - Bấm vào thẻ tài khoản ở góc dưới trái để xem **Thông tin tài khoản** (*Hồ sơ, Quyền hạn, Phiên làm việc*) hoặc **Đăng xuất**.
3. **Chỉnh sửa & theo dõi thay đổi**:
   - Trong modal chi tiết **Chính sách Nội bộ**, mở tab **Chỉnh sửa** để soạn nội dung kèm xem trước trực tiếp (bấm *Điều chỉnh thông tin văn bản* nếu cần đổi tên, danh mục, phạm vi, trạng thái).
   - Mọi chỉnh sửa đều tạo phiên bản mới trong tab **Lịch sử phiên bản** và xuất hiện trên mục **Thông báo thay đổi gần đây** ở trang Tổng quan.

---

## 5. Kiểm thử & build production

```bash
# Chạy unit test giao diện
node --test admin-dashboard/src/utils/safePolicyHtml.test.js admin-dashboard/src/utils/policyDiff.test.js admin-dashboard/src/components/navConfig.test.js

# Build bản production (xuất ra admin-dashboard/dist/)
npm --prefix admin-dashboard run build
```

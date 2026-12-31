<div align="center">

# VN Legal Assistant — Admin Dashboard

**Giao diện quản trị kho tri thức Văn bản Pháp luật Việt Nam (VBPL) và Chính sách Nội bộ (CSNB)**

<p>
  <img src="https://img.shields.io/badge/React-19-0f172a?style=flat-square&logo=react&logoColor=38bdf8" alt="React 19" />
  <img src="https://img.shields.io/badge/Vite-6-1e293b?style=flat-square&logo=vite&logoColor=a78bfa" alt="Vite 6" />
  <img src="https://img.shields.io/badge/Tailwind_CSS-4-0f172a?style=flat-square&logo=tailwindcss&logoColor=2dd4bf" alt="Tailwind CSS 4" />
  <img src="https://img.shields.io/badge/FastAPI-Backend-0d9488?style=flat-square&logo=fastapi&logoColor=ffffff" alt="FastAPI" />
  <img src="https://img.shields.io/badge/Supabase-Postgres-1e3a8a?style=flat-square&logo=supabase&logoColor=34d399" alt="Supabase" />
  <img src="https://img.shields.io/badge/Neo4j-Graph-334155?style=flat-square&logo=neo4j&logoColor=38bdf8" alt="Neo4j" />
</p>

<p>
  <a href="#tính-năng">Tính năng</a> ·
  <a href="#cài-đặt">Cài đặt</a> ·
  <a href="#sử-dụng">Sử dụng</a> ·
  <a href="#cấu-trúc">Cấu trúc</a> ·
  <a href="#kiểm-thử">Kiểm thử</a>
</p>

<br />

<img src="./docs/dashboard-demo.jpg" alt="VN Legal Assistant Admin Dashboard" width="100%" />

</div>

## Tính năng

| Trang | Tính năng nổi bật | Quyền truy cập |
| :--- | :--- | :---: |
| **Tổng quan** | 4 thẻ KPI trực tiếp, **Tình trạng kho dữ liệu**, biểu đồ **Phân loại Văn bản Pháp luật** (Donut / Chi tiết), biểu đồ **Theo Dõi Thời Gian Hết Hiệu Lực** và nhật ký **Thông báo thay đổi gần đây** (bấm trực tiếp từng dòng để nhảy tới bản so sánh thay đổi). | Admin & User |
| **Văn bản Pháp luật** | Tìm kiếm có/không dấu, lọc hiệu lực & loại văn bản, toggle *Hiện văn bản đã ẩn* / *Chỉ hiện văn bản có quan hệ*, xem toàn văn, **Đồ thị quan hệ văn bản (Neo4j)** (*Tham chiếu, Hướng dẫn, Sửa đổi, Thay thế*), thêm/sửa/ẩn mềm/khôi phục. | Xem: Cả hai<br>Sửa: Admin |
| **Chính sách Nội bộ** | Tra cứu & lọc theo danh mục/trạng thái, hiển thị nội dung an toàn (`sanitizePolicyHtml`), soạn thảo kèm **Xem trước trực tiếp**, **Lịch sử phiên bản** (diff & khôi phục không xóa lịch sử) và tự làm mới `kb_version` cho SlackBot. | Xem: Cả hai<br>Sửa: Admin |
| **Tài liệu Lỗi** | Thống kê và chẩn đoán tài liệu lỗi tải, thiếu tệp đính kèm, lỗi metadata hoặc chính sách chưa duyệt. | Chỉ Admin |
| **Nhân sự** | Quản lý danh sách nhân sự, phân quyền **Admin / User (chỉ đọc)** và xem nhật ký thay đổi quyền. | Chỉ Admin |

<details>
<summary><strong>Xem thêm ảnh giao diện</strong></summary>

<br />

*Khu vực sẵn sàng bổ sung ảnh chụp màn hình cho các phân hệ phụ (Đồ thị quan hệ Neo4j, Soạn thảo & Xem trước CSNB, Modal Thông tin tài khoản) khi lưu thêm tệp ảnh vào `admin-dashboard/docs/`.*

</details>

## Cài đặt

**Yêu cầu môi trường:** Node.js `>= 18`, npm, Python `>= 3.10` (đã cài `requirements.txt` ở thư mục gốc) và tệp `.env` cấu hình kết nối Supabase / Neo4j.

> [!IMPORTANT]
> **Bảo mật cấu hình:** Tệp `.env` chỉ nằm ở phía máy chủ (`server-side`). Tuyệt đối không commit `.env` và không đưa `SUPABASE_*`, `NEO4J_*` hay `ADMIN_API_TOKEN` sang biến `VITE_*` ở frontend.

> [!TIP]
> Mở **2 cửa sổ terminal** song song tại thư mục gốc dự án (`VN-legal-assistant`) để chạy đồng thời **Backend (`:8000`)** và **Frontend (`:5173`)**.

**1. Khởi chạy Admin API (Backend)**

```bash
python -m uvicorn src.admin_api.app:app --host 127.0.0.1 --port 8000
```

**2. Cài đặt & khởi chạy Admin Dashboard (Frontend)**

```bash
npm --prefix admin-dashboard install
npm --prefix admin-dashboard run dev
```

Truy cập giao diện tại **`http://localhost:5173/`**.

## Sử dụng

> [!NOTE]
> **Phân quyền RBAC:** Tài khoản **Admin** có toàn quyền xem, thêm, sửa, ẩn mềm, khôi phục, xem lịch sử phiên bản và quản lý Tài liệu Lỗi / Nhân sự. Tài khoản **User** hoạt động ở chế độ chỉ đọc (xem Tổng quan, Văn bản Pháp luật kèm đồ thị quan hệ và Chính sách Nội bộ).

1. **Đăng nhập:** Dùng email và mật khẩu tài khoản nhân sự đã cấp.
2. **Điều hướng & F5 an toàn:** Trạng thái tab được đồng bộ lên URL (`?tab=overview | laws | policies | errors | employees`), giúp nhấn `F5` vẫn giữ nguyên trang đang xem. Dùng nút **Làm mới** ở cuối sidebar để tải lại số liệu mới nhất, hoặc bấm thẻ tài khoản để xem **Thông tin tài khoản** / **Đăng xuất**.
3. **Chỉnh sửa & theo dõi thay đổi:** Trong modal chi tiết **Chính sách Nội bộ**, chuyển sang tab **Chỉnh sửa** để soạn nội dung kèm xem trước trực tiếp (mở *Điều chỉnh thông tin văn bản* khi cần đổi metadata). Mọi lần lưu đều tạo phiên bản mới trong **Lịch sử phiên bản** và cập nhật lên **Thông báo thay đổi gần đây**.

## Cấu trúc

```text
admin-dashboard/
├── docs/                  # Ảnh demo giao diện (dashboard-demo.jpg)
├── src/
│   ├── App.jsx            # Khung điều hướng, đồng bộ ?tab= & phân quyền RBAC
│   ├── index.css          # Token màu, nền aurora canvas & hiệu ứng CSS nhẹ
│   ├── components/        # OverviewPage, LawsPageLive, PoliciesPage, ErrorDocsPage, EmployeesPage, Modals...
│   ├── services/          # adminApi.js kết nối tới FastAPI Admin API
│   └── utils/             # safePolicyHtml.js, policyDiff.js và unit tests
└── package.json

src/admin_api/
├── app.py                 # FastAPI endpoints (overview, documents, policies, recent-changes...)
├── auth.py / auth_routes.py # Xác thực phiên & phân quyền Admin / User
├── store.py               # Truy vấn Supabase / Neo4j & lịch sử phiên bản
└── reindex_worker.py      # Làm mới chỉ mục & kb_version
```

## Kiểm thử

```bash
# Chạy unit test giao diện
node --test admin-dashboard/src/utils/safePolicyHtml.test.js admin-dashboard/src/utils/policyDiff.test.js admin-dashboard/src/components/navConfig.test.js

# Build bản production (xuất ra admin-dashboard/dist/)
npm --prefix admin-dashboard run build
```

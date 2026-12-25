# Báo Cáo Xây Dựng & Hoàn Thiện UI Admin Dashboard (`web-report.MD`)

**Dự án:** VN Legal Assistant  
**Nhánh làm việc:** `UI-Admin-Dashboard-Testing`  
**Thư mục ứng dụng:** `admin-dashboard/`  
**Ngày lập báo cáo:** 2026-12-06  

---

## 1. Thông Tin Repository & Commit

Lịch sử commit gần nhất trên nhánh hiện tại (kiểm tra bằng `git log -n 3 --format="%h | %ad | %s" --date=short` ngày `2026-12-06`):

| Commit Hash | Ngày commit | Nội dung |
| :--- | :--- | :--- |
| `1a8efed` | 2026-11-30 | `feat: implement hybrid RAG pipeline, Sprint 2 evidence, and clean up legacy files` |
| `fe34089` | 2026-11-13 | `Translate all source code and documentation to English` |
| `6875624` | 2026-11-01 | `Initial commit` |

> **Lưu ý:** Toàn bộ mã nguồn `admin-dashboard/` và file `reports/web-report.MD` hiện đang nằm trên working tree của nhánh `UI-Admin-Dashboard-Testing` (chưa tạo commit mới). Sau khi rà soát, bạn có thể commit và publish lên nhánh `UI-Admin-Dashboard-Testing` mà không ảnh hưởng đến `main`.

---

## 2. Nguồn Dữ Liệu Đầu Vào (Input Sources)

Các tệp dữ liệu thực tế trong repository được dùng để nạp và đối chiếu cho Admin Dashboard (đo kích thước bằng `Get-Item` ngày `2026-12-06`):

| Tệp nguồn | Kích thước (bytes) | Số lượng bản ghi / phạm vi | Mục đích sử dụng trên Web |
| :--- | ---: | :--- | :--- |
| `data/metadata/target_195_documents.csv` | 93,121 | **195** văn bản pháp luật mục tiêu | Nạp toàn bộ vào `lawsData.json` cho bảng quản lý Văn bản Pháp luật & thống kê theo loại |
| `data/policies/policies_metadata.json` | 29,307 | **50** chính sách nội bộ (`POL-01` → `POL-50`) | Nạp toàn bộ vào `policiesData.json` cho bảng quản lý Chính sách Nội bộ & thống kê danh mục |
| `data/metadata/document_acquisition_manifest.csv` | 14,454 | **29** dòng (trong đó **16** dòng lỗi `extraction_status !== 'success'`) | Trích xuất 16 bản ghi lỗi thực tế + raw excerpt vào `errorFilesData.json` |
| `reports/PROJECT_CURRENT_STATUS_FOR_PLAN.md` | 22,446 | Báo cáo hiện trạng Sprint 2 | Đối chiếu số liệu file cục bộ (`216 .txt`, `50 .md`) |
| `reports/document_acquisition_report.md` | 10,843 | Báo cáo thu thập 27 văn bản thiếu | Đối chiếu phân loại nguyên nhân lỗi (13 rate-limit/nguồn, 3 thiếu tệp đính kèm) |
| Mock Data Nhân sự (`dashboardData.js`) | — | **8** nhân viên mẫu (`NV-001` → `NV-008`) | Phục vụ bảng quản lý Nhân sự & CRUD in-memory |

---

## 3. Quá Trình Phát Triển & Cải Tiến Qua Từng Đợt

### Đợt 1: Khởi tạo khung Admin Dashboard (MVP)
- **Kế hoạch:** Tạo ứng dụng React.js + Vite + Tailwind CSS v4 trong `admin-dashboard/` với thanh điều hướng bên trái (`Sidebar.jsx`), tông màu Slate & Indigo đồng bộ, chữ số `tabular-nums` rõ nét.
- **Kết quả:** Tạo 4 màn hình: `Tổng quan`, `Văn bản Pháp luật` (12 mẫu), `Chính sách Nội bộ` (10 mẫu), `Nhân sự` (8 mock data) kèm CRUD đầy đủ (Xem, Thêm, Sửa, Xóa) qua `Modal.jsx` và `Toast.jsx`.

### Đợt 2: Nạp 100% dữ liệu thật & phân trang
- **Góp ý:** Không chỉ lấy 12/10 mẫu mà phải nạp toàn bộ dữ liệu thật từ CSV/JSON gốc.
- **Thay đổi:**
  - Parse toàn bộ `target_195_documents.csv` (**195** văn bản) và `policies_metadata.json` (**50** chính sách).
  - Thêm phân trang **15 dòng/trang** cho `LawsPage.jsx` và `PoliciesPage.jsx`, lọc động theo loại văn bản.
- **Lợi ích:** Số liệu trên badge và bảng khớp 100% với kho dữ liệu thật, không bị dài trang nhờ phân trang.

### Đợt 3: Chỉnh sửa giao diện Header
- **Góp ý:** Bỏ badge `Branch: UI-Admin-Dashboard-Testing` ở góc phải thanh header.
- **Thay đổi:** Xóa badge khỏi `App.jsx` để giao diện header tối giản hơn.

### Đợt 4: Chuyển trọng tâm sang Quản trị Vận hành & Theo dõi Tài liệu
- **Góp ý:** Đây là Admin Dashboard để theo dõi tình trạng hệ thống, không cần các chỉ số phân tích/ML (RAGAS, Recall, Precision, MRR, Benchmark), mà cần tổng số document, phân loại từng nhóm, và theo dõi file lỗi.
- **Thay đổi:**
  - Gỡ bỏ tab phân tích/đánh giá, giữ lại 4 tab vận hành gọn gàng.
  - Xây dựng lại `OverviewPage.jsx` với 4 KPI vận hành cập nhật trực tiếp theo CRUD (`Tổng số tài liệu`, `Đang hiệu lực / Đã duyệt`, `File lỗi / Cần kiểm tra`, `Nhân sự hoạt động`), biểu đồ phân loại theo **Loại văn bản** & **Danh mục chính sách**, kèm nút `Quản lý →` điều hướng nhanh.
- **Lợi ích:** Admin nhìn vào là nắm ngay tình trạng kho tài liệu thay vì bị rối bởi các chỉ số nghiên cứu AI.

### Đợt 5: Phân tích chi tiết từng Tài liệu Lỗi & Trích xuất dữ liệu gốc
- **Góp ý:** Ở mục tài liệu lỗi, cần phân tích rõ **tại sao bị tính là lỗi**, **vi phạm quy định gì**, **cần sửa gì để hợp quy định chung**, và **trích xuất đúng dòng dữ liệu gốc** hiển thị lên khung chi tiết để Admin không phải mở database kiểm tra thủ công.
- **Thay đổi:**
  - Tạo tab **Tài liệu Lỗi** (`ErrorDocsPage.jsx`) tổng hợp 16 file lỗi thu thập + các văn bản chưa xác định hiệu lực + các chính sách chưa duyệt.
  - Trích xuất trực tiếp các dòng lỗi từ `document_acquisition_manifest.csv` vào `errorFilesData.json`.
  - Trong modal **Chi tiết**, hiển thị 4 phần: (1) Lý do bị tính lỗi, (2) Quy định vi phạm, (3) Cách sửa để hợp quy định, (4) Khung code nền tối trích xuất thực tế từ file nguồn + link mở trang VBPL.
- **Lợi ích:** Admin có đủ ngữ cảnh kỹ thuật và pháp lý ngay trên một màn hình để xử lý sự cố nhanh chóng.

---

## 4. Các Lỗi Gặp Phải & Cách Khắc Phục

| # | Thời điểm | Nguyên văn Error Message | Nguyên nhân | Cách sửa & Kết quả |
| :--- | :--- | :--- | :--- | :--- |
| 1 | Đợt 2 (Parse CSV bằng `node -e` trên PowerShell) | `SyntaxError: Invalid or unexpected token` tại `if (ch === '" )` | PowerShell tự động nuốt dấu `\"` trong chuỗi lệnh `node -e`. | Thay `\"` bằng `String.fromCharCode(34)` trong script parse. **Kết quả:** Parse thành công `Laws: 195 Policies: 50` (`exit code 0`). |
| 2 | Đợt 2 (Mở `localhost:5173` bị trắng trang) | Màn hình trắng (`OverviewPage.jsx` crash lúc render) | Khi cập nhật `dashboardData.js`, object `PROJECT_METRICS.evaluation.retrieval` bị xóa trong khi `OverviewPage.jsx` vẫn đọc `evaluation.retrieval.top1Hit`. | Bổ sung lại `retrieval` vào `dashboardData.js` (và sau đó chuyển hẳn `OverviewPage.jsx` sang KPI vận hành). **Kết quả:** `npm run build` thành công (`exit code 0`), web hiển thị bình thường. |

---

## 5. Công Dụng Website & Các Thao Tác Admin Thực Hiện Được

**Công dụng chính:** Website là cổng quản trị tập trung (Admin Portal) giúp quản trị viên theo dõi sức khỏe kho dữ liệu pháp lý, phát hiện nhanh các tài liệu lỗi/thiếu toàn văn, và quản lý danh mục văn bản – chính sách – nhân sự mà không cần truy cập trực tiếp vào database hay file CSV/JSON thô.

Khi đăng nhập vào Admin Dashboard, **Admin làm được các việc sau**:

1. **Giám sát tổng quan tình trạng hệ thống (`OverviewPage.jsx`):**
   - Xem nhanh tổng số tài liệu hiện có (`245`), số tài liệu đang hiệu lực/đã duyệt, số file lỗi/cần kiểm tra, và số nhân sự đang hoạt động (các số liệu tự động cập nhật ngay khi Admin thêm/sửa/xóa).
   - Xem phân bổ số lượng và tỷ lệ theo từng **Loại văn bản pháp luật** (Nghị định, Thông tư, Luật...) và **Danh mục chính sách nội bộ**, bấm `Quản lý →` để nhảy thẳng sang mục cần xử lý.
   - Theo dõi nhanh số lượng file cục bộ (`216 .txt`, `50 .md`) và danh sách các văn bản/chính sách đang cần kiểm tra.
2. **Quản lý danh mục Văn bản Pháp luật (`LawsPage.jsx`):**
   - Tìm kiếm theo số ký hiệu, tên văn bản, cơ quan ban hành; lọc theo loại văn bản và tình trạng hiệu lực; duyệt danh sách **195** văn bản qua phân trang (15 dòng/trang).
   - Thực hiện **CRUD đầy đủ**: xem chi tiết, thêm văn bản mới, chỉnh sửa thông tin/cập nhật hiệu lực, hoặc xóa văn bản.
3. **Quản lý danh mục Chính sách Nội bộ (`PoliciesPage.jsx`):**
   - Tìm kiếm theo mã `POL`, tên chính sách; lọc theo danh mục và trạng thái (`Approved`, `Pending Review`, `Draft`); duyệt danh sách **50** chính sách qua phân trang.
   - Thực hiện **CRUD đầy đủ**: xem chi tiết, thêm chính sách mới, chỉnh sửa phiên bản/trạng thái duyệt, hoặc xóa chính sách.
4. **Kiểm tra, chẩn đoán & theo dõi xử lý Tài liệu Lỗi (`ErrorDocsPage.jsx`):**
   - Lọc và xem toàn bộ **16 file lỗi thu thập** cùng các văn bản chưa xác định hiệu lực và chính sách chưa duyệt.
   - Bấm **Chi tiết** trên từng dòng để xem ngay: (1) lý do bị tính lỗi, (2) quy định bị vi phạm, (3) hướng dẫn khắc phục, (4) **dữ liệu gốc trích xuất trực tiếp từ file nguồn** và link mở trang VBPL.
   - Bấm **Đánh dấu đã xử lý** sau khi khắc phục xong để cập nhật tiến độ xử lý lỗi.
5. **Quản lý Nhân sự & Phân quyền (`EmployeesPage.jsx`):**
   - Theo dõi tổng nhân sự, số người đang hoạt động và số Admin.
   - Tìm kiếm, lọc theo phòng ban/trạng thái và thực hiện **CRUD đầy đủ** (thêm nhân viên mới, sửa vai trò/quyền truy cập `Admin`/`Editor`/`Viewer`, khóa hoặc xóa nhân viên).

---

## 6. Lệnh Chạy, Run Log & Kết Quả Đo Đạc (Measured Results)

### Lệnh chạy & kiểm tra
- **Chạy dev server:**
  ```powershell
  cd admin-dashboard
  npm run dev
  ```
- **Build production (đã chạy sau lần sửa cuối ngày `2026-12-06`):**
  ```text
  > vn-legal-assistant-admin@0.1.0 build
  > vite build

  vite v6.4.6 building for production...
  transforming...
  ✓ 1602 modules transformed.
  rendering chunks...
  computing gzip size...
  dist/index.html                   0.75 kB │ gzip:   0.43 kB
  dist/assets/index-DSEfFfAj.css   26.00 kB │ gzip:   5.72 kB
  dist/assets/index-DfoPtI-B.js   426.34 kB │ gzip: 100.54 kB
  ✓ built in 4.85s
  ```

### Ảnh chụp màn hình Dashboard
- `[Chưa chụp — cần chụp màn hình thực tế trên trình duyệt tại http://localhost:5173 sau khi chạy npm run dev, ghi rõ ngày chụp]`

### Bảng Measured Results (Chỉ ghi số liệu đo trực tiếp ngày `2026-12-06`)

| Hạng mục đo | Giá trị đo được | Cách đo / Nguồn số liệu | Ngày đo |
| :--- | :--- | :--- | :--- |
| Tổng số văn bản pháp luật nạp lên web | **195** bản ghi | Output của script parse `target_195_documents.csv` (`Laws: 195`) | 2026-12-06 |
| Tổng số chính sách nội bộ nạp lên web | **50** bản ghi | Output của script parse `policies_metadata.json` (`Policies: 50`) | 2026-12-06 |
| Tổng số file lỗi thu thập trích xuất | **16** bản ghi | Output của script parse `document_acquisition_manifest.csv` (`Failed rows extracted: 16`) | 2026-12-06 |
| Tổng số nhân sự mock data | **8** bản ghi | Đếm trực tiếp mảng `INITIAL_EMPLOYEES` trong `dashboardData.js` | 2026-12-06 |
| Số module Vite transform khi build | **1,602** modules | Log `npm run build` (`vite v6.4.6`) | 2026-12-06 |
| Thời gian build production | **4.85s** | Log `npm run build` (`✓ built in 4.85s`, `exit code 0`) | 2026-12-06 |
| Kích thước bundle JS (production) | **426.34 kB** (gzip: `100.54 kB`) | Log `npm run build` (`dist/assets/index-DfoPtI-B.js`) | 2026-12-06 |
| Kích thước bundle CSS (production) | **26.00 kB** (gzip: `5.72 kB`) | Log `npm run build` (`dist/assets/index-DSEfFfAj.css`) | 2026-12-06 |

---

## 7. Kiểm Thử Chức Năng (Expected vs Actual)

Kiểm thử tự động được viết tại `admin-dashboard/tests/dashboard.test.mjs` và chạy bằng lệnh:

```powershell
node --test admin-dashboard/tests/dashboard.test.mjs
```

### Bảng kết quả Expected vs Actual (đo ngày `2026-12-06`)

| Test Case | Mục tiêu kiểm tra | Expected (Mong đợi) | Actual (Thực tế đo được) | Kết quả |
| :--- | :--- | :--- | :--- | :--- |
| **TC-01** | Tổng số tài liệu & Số tài liệu đang hiệu lực / đã duyệt | `totalDocs = 245` (`195 + 50`), `approvedPolicies = 50`, `activeLaws > 0` | `totalDocs = 245`, `activeLaws = 131`, `approvedPolicies = 50`, `sum = 181` | **PASS** |
| **TC-02** | Số tài liệu lỗi & tài liệu cần kiểm tra | `missingFiles = 16`, `issueLaws = 195 - activeLaws`, `issuePolicies = 0` | `missingFiles = 16`, `issueLaws = 64`, `issuePolicies = 0`, `total = 80` | **PASS** |
| **TC-03** | Phân loại văn bản & danh mục chính sách bảo toàn tổng số | `sum(lawTypes) = 195`, `sum(policyCategories) = 50` | `lawTypes = 8 (sum = 195)`, `policyCategories = 10 (sum = 50)` | **PASS** |
| **TC-04** | Đầy đủ chẩn đoán & trích xuất gốc cho 16 file lỗi | `16/16` bản ghi có đủ `docNo`, `errorType`, `reason`, `violation`, `remediation`, `sourceFile`, `rawExcerpt` | `16/16` bản ghi đạt đầy đủ các trường bắt buộc | **PASS** |
| **TC-05** | Phân trang bảng dữ liệu (`PAGE_SIZE = 15`) | `lawPages = 13`, `policyPages = 4` | `lawPages = 13`, `policyPages = 4` | **PASS** |

### Test Output thực tế

```text
  [TC-01] totalDocs=245, activeLaws=131, approvedPolicies=50, sum=181
  [TC-02] missingFiles=16, issueLaws=64, issuePolicies=0, total=80
  [TC-03] lawTypes=8 (sum=195), policyCategories=10 (sum=50)
  [TC-04] verified=16/16 error files with full diagnostics & rawExcerpt
  [TC-05] lawPages=13, policyPages=4
✔ TC-01: Tổng số tài liệu và số tài liệu đang hiệu lực / đã duyệt (1.8833ms)
✔ TC-02: Số tài liệu lỗi và tài liệu cần kiểm tra (0.2575ms)
✔ TC-03: Phân loại văn bản pháp luật và danh mục chính sách bảo toàn tổng số (0.4197ms)
✔ TC-04: Tất cả 16 file lỗi có đủ chẩn đoán và trích xuất gốc (0.2756ms)
✔ TC-05: Phân trang bảng dữ liệu (PAGE_SIZE = 15) (0.1851ms)
ℹ tests 5
ℹ suites 0
ℹ pass 5
ℹ fail 0
ℹ duration_ms 150.2532
```

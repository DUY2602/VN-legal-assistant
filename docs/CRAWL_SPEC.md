# Đặc tả Quy trình Re-Crawl & Toàn vẹn Dữ liệu (`CRAWL_SPEC`)

Tài liệu này chốt **5 quyết định kiến trúc**, **bộ trạng thái khép kín**, **quy trình loại trùng/phân quyền** và **thiết kế đầu ra** cho crawler mới trước khi triển khai mã nguồn.

---

## 1. Năm quyết định đã duyệt

1. **Phạm vi văn bản chuẩn & Định danh:**
   - Phạm vi chuẩn là danh sách **mã định danh `vbpl.vn` (`ID`)** đóng băng theo phiên bản, kèm quyết định `in_scope` / `out_of_scope` / `duplicate` / `quarantined` cho từng bản ghi.
   - **Khóa chính là `ID` trên `vbpl.vn`**, không dùng cặp `(Số ký hiệu, Ngày ban hành)`.
   - Bản ghi trùng: chọn 1 bản chính theo độ đầy đủ và nhất quán, ghi vào `data/metadata/dedup_log.csv` và giữ bản còn lại trỏ về `canonical_id` của bản chính.

2. **Nơi lưu bản gốc, Cơ chế Append-only & Phân quyền:**
   - Bản gốc (HTML/JSON/PDF/DOC) lưu ở **kho lưu trữ ngoài repo Git** tại đường dẫn mặc định `../VN-legal-raw-archive` (có thể cấu hình qua biến môi trường `RAW_ARCHIVE_ROOT`) theo cấu trúc `<id>/<crawl_timestamp>/`, **chỉ thêm phiên bản (append-only), không sửa, không xóa**.
   - **Cơ chế thực thi append-only:** Thư mục `<id>/<crawl_timestamp>/` chỉ được tạo mới theo timestamp `+07:00` / ISO-8601; hàm `write_append_only` kiểm tra tồn tại và mở file ở chế độ exclusive (`"xb"`), ném `FileExistsError` từ chối ghi đè nếu file/phiên bản đã tồn tại, đồng thời lưu kèm `http_status`, `content_type`, `size_bytes`, `page_count` (nếu PDF) và `sha256` vào `raw_files` trong manifest. Trên kho lưu trữ đám mây/Drive bật quyền không ghi đè (object versioning / restrict delete).
   - **Phân quyền cụ thể (theo phân công nhóm):**
     - **Quyền thêm phiên bản (Write/Append):** **TV1 (Đoàn)** và **TV4 (Khang)**.
     - **Quyền đọc (Read-only):** Toàn bộ 5 thành viên (Đoàn, Trung, Duy, Khang, Thiên Anh).
     - **Quyền kiểm tra độc lập (Independent Review/QA):** **TV5 (Thiên Anh)** hoặc thành viên **khác với người chạy OCR/crawl**.
   - Kho mã nguồn (Git) chỉ giữ **manifest**, **text trích xuất** và **text chuẩn hóa**.

3. **Bộ giá trị khép kín của 3 trường trạng thái & Điều kiện chuyển trạng thái:**
   Tách riêng 3 trường trong `vbpl_master.csv` và từng manifest:
   - **`scope_status` (Phạm vi):**
     - `in_scope`: Thuộc 3 mảng của dự án và có giá trị trích dẫn nội dung.
     - `out_of_scope`: Ngoài 3 mảng hoặc văn bản tổ chức/tài chính nội bộ không chứa quy định nội dung (vẫn giữ dòng trong bảng chính kèm `scope_reason`, không crawl/không vào chỉ mục).
     - `duplicate`: Bản ghi trùng, trỏ `canonical_id` về bản chính, không crawl/không vào chỉ mục.
     *(Lưu ý: Trạng thái `quarantined` chỉ nằm ở `review_status`, không dùng trong `scope_status`.)*
   - **`crawl_status` (Tiến độ crawl):**
     - `not_started`: Chưa chạy crawler mới.
     - `crawled`: Đã tải xong bản gốc + sinh manifest/text thành công.
     - `ocr_pending`: Văn bản có PDF scan/file đính kèm chờ OCR, chưa có text layer.
     - `empty_source`: Chỉ dùng khi trang nguồn `vbpl.vn` không có toàn văn và không có file đính kèm dùng được.
     - `failed`: Lỗi mạng/HTTP/trích xuất (ghi rõ `failure_reason` trong manifest).
   - **`review_status` (Kiểm tra & Điều kiện vào chỉ mục):**
     - `pending_review`: Mới crawl/trích xuất xong, chưa qua kiểm tra cấu trúc & hash.
     - `ocr_unverified`: Văn bản dùng OCR nhưng chưa được người khác người chạy OCR duyệt.
     - `verified`: Đã kiểm tra cấu trúc đạt (`structure_ok == true`) + khớp mã băm (`hash_match == true`) + (nếu OCR) đã được duyệt độc lập.
     - `quarantined`: Cách ly vì lỗi cấu trúc, dính văn bản khác sau phần ký, hoặc lệch bản ghi nguồn.

   **Điều kiện chuyển trạng thái & Vào chỉ mục:**
   - `not_started` → `crawled` (tải đủ 4 thành phần) | `ocr_pending` (có PDF scan/file đính kèm chờ OCR, chưa có text layer) | `empty_source` (nguồn không có toàn văn và không có file đính kèm dùng được) | `failed` (lỗi tải).
   - `ocr_pending` → `crawled` (sau khi chạy OCR thành công và sinh đủ 4 thành phần, đặt `review_status = ocr_unverified`) | `failed` (lỗi OCR/trích xuất).
   - `crawled` → `verified` (đạt hash + cấu trúc, không phải OCR) | `ocr_unverified` (nguồn OCR) | `quarantined` (lỗi cấu trúc/dính văn bản).
   - `ocr_unverified` → `verified` (khi `reviewed_by != ocr_runner` xác nhận từ không chắc chắn & con số) | `quarantined` (nếu sai lệch nặng).
   - **Điều kiện vào chỉ mục (Vector/Graph) & Cổng kiểm chứng (`verification gate`):**
     - `scope_status == "in_scope"` AND `crawl_status == "crawled"` AND `review_status == "verified"` AND `hash_match == true` AND `structure_ok == true` (ngoại lệ khai báo rõ cho **Văn bản hợp nhất (VBHN)** không hiển thị tình trạng hiệu lực).
     - **Chặn trang chờ/rỗng:** Từ chối mọi trang loading/placeholder (ví dụ chứa `"Đang tải dữ liệu"`, `"Vui lòng chờ trong giây lát"`, hoặc boilerplate cổng thông tin không có thân văn bản), PDF bản quét chưa có lớp text/OCR (`ocr_pending` / `ocr_unverified`), và nguồn trống không có toàn văn cũng như không có file đính kèm dùng được (`empty_source`).
     - **Kiểm tra định danh & cấu trúc tối thiểu:** Bắt buộc `Số ký hiệu` (chuẩn hóa chữ cái tương đồng Kirin/khoảng trắng/gạch nối) xuất hiện trong văn bản trích xuất; yêu cầu cấu trúc tối thiểu theo `Loại văn bản` (Luật/Bộ luật/Pháp lệnh/Nghị định/VBHN: `>= 2 Điều` hoặc `>= 1 Điều` & `>= 2 Khoản`; Thông tư/Quyết định/Nghị quyết: `>= 1 Điều` hoặc `>= 2 Khoản`) trước khi đánh dấu `verified`.
     - **Phân biệt phụ lục/biểu mẫu hợp lệ với dính văn bản:** Các mẫu `Phụ lục`, `Mẫu số`, `ĐƠN ĐỀ NGHỊ`, `BÁO CÁO`, `KẾ HOẠCH` sau phần ký thuộc cùng văn bản không bị gắn cờ `trailing_text_after_signature`.

4. **Quy tắc chuẩn hóa Text:**
   - Phép biến đổi được phép (ghi rõ `norm_version`, ví dụ `v1.0`): giải mã chuỗi thoát JS/RSC và thực thể HTML (`html.unescape`, không để sót `&nbsp;`, `&amp;`, `\u0026nbsp;`), chuẩn hóa Unicode NFC, loại bỏ ký tự điều khiển (`\x00`–`\x08`, `\x0b`, `\x0c`, `\x0e`–`\x1f`), chuẩn hóa khoảng trắng thừa/dòng trống liên tiếp, gộp dòng ngắt giữa câu (không áp dụng tại đầu Chương/Mục/Điều/Khoản/Điểm), xóa header/footer lặp lại của trang PDF.
   - **Bắt buộc giữ nguyên:** phụ lục, biểu mẫu, bảng biểu, chú thích, phần ký và dấu từ không chắc chắn (OCR).
   - **Cấm** gắn phần đầu tự tạo (metadata header nhân tạo) vào thân text chuẩn hóa.

5. **Xử lý văn bản nguồn trống, chờ OCR & OCR chưa duyệt:**
   - Mặc định **loại khỏi chỉ mục** (`empty_source`, `ocr_pending`, `ocr_unverified` bị chặn ở cổng chỉ mục).
   - Thứ tự ưu tiên nguồn thay thế khi `vbpl.vn` nguồn trống: (1) File PDF/DOC đính kèm chính thức trên `vbpl.vn` → (2) Cổng thông tin điện tử Chính phủ / Quốc hội / Bộ ban hành chính thức → (3) Bản OCR tự tạo từ bản scan chính thức. Mọi nguồn thay thế phải khai báo đầy đủ `source_type`, `fallback_url`.
   - Văn bản OCR phải được duyệt theo các từ không chắc chắn và con số bởi **người khác với người chạy OCR** (`reviewed_by != ocr_runner`).
   - Văn bản `ocr_pending` (có PDF scan/file đính kèm chờ OCR, chưa có text layer) được đưa vào hàng đợi OCR; văn bản `empty_source` (không có toàn văn và không có file đính kèm dùng được) được quét kiểm tra lại theo đợt định kỳ.

---

## 2. Nhật ký loại trùng (`dedup_log`) & Nhật ký thay đổi dữ liệu (`data_changelog`)

- **`data/metadata/dedup_log.csv`:** Lưu các bản ghi bị loại trùng với các cột:
  `duplicate_id, canonical_id, so_ky_hieu, reason, decided_by, decided_at`
  *(Và trên `vbpl_master.csv`, bản ghi trùng mang `scope_status = "duplicate"` và cột `canonical_id` trỏ về `ID` bản chính).*
- **`data/metadata/data_changelog.csv`:** Lưu mọi chỉnh sửa dữ liệu chuẩn (ví dụ sửa ký tự Kirin `С` → `C`, sửa `Loại văn bản`) với các cột:
  `id, field, old_value, new_value, reason, changed_at`

---

## 3. Thiết kế đầu ra của Crawler mới

Mỗi lần crawl một văn bản (khóa theo `vbpl.vn ID`, tạo thư mục phiên bản `<id>/<crawl_timestamp>/`, không ghi đè) phải sinh **4 thành phần**:

1. **Bản gốc tải về:** lưu nguyên trạng tại kho lưu trữ ngoài repo (`$RAW_ARCHIVE_ROOT/<id>/<crawl_timestamp>/<filename>`, mặc định `../VN-legal-raw-archive/<id>/<crawl_timestamp>/<filename>`), kèm bản JSON từ gateway API và file PDF/DOC đính kèm khi trang HTML rỗng/loading.
2. **Text trích xuất (`<id>/<crawl_timestamp>/extracted.txt`):** raw text ngay sau bước extract.
3. **Text chuẩn hóa (`<id>/<crawl_timestamp>/normalized.txt`):**
   - Chứa toàn văn của **đúng một** văn bản, không gắn phần đầu tự tạo, không chứa ký tự điều khiển.
   - Giữ nguyên Chương, Điều, Khoản, Điểm, Phụ lục và Phần ký; chỉ áp dụng các quy tắc đã khai báo kèm `norm_version`.
4. **Manifest (`<id>/<crawl_timestamp>/manifest.json`):**
   - Định danh & thuộc tính văn bản kèm **tên trường gốc trên nguồn**.
   - Đường dẫn trang chi tiết và file gốc; thời điểm crawl, trích xuất và kiểm tra kèm **múi giờ** (ISO-8601 `+07:00`).
   - Danh sách file gốc: `format`, `size_bytes`, `page_count`, `sha256`.
   - `extracted_sha256`, `normalized_sha256`, phương pháp và phiên bản công cụ trích xuất, `norm_version`.
   - Thống kê & kiểm tra cấu trúc (tách riêng số ký tự): `extracted_char_count`, `normalized_char_count`, `num_chapters`, `num_articles_main`, `first_article`, `last_article`, `missing_or_duplicate_articles`, `num_clauses`, `num_points`, `num_appendices`, `has_signature_block`, `trailing_text_after_signature`.
   - **So sánh với phiên bản crawl trước:** `previous_crawl_timestamp`, `previous_raw_sha256`, `diff_status` (`first_crawl` | `unchanged` | `source_changed`), `diff_summary`.
   - Trạng thái tách biệt (`scope_status`, `crawl_status`, `review_status`); mọi ca thất bại/nguồn trống/cách ly đều phải có manifest ghi rõ `failure_reason` và danh sách `issues`.

> **Tổng hợp tự động:** Chỉ mục tổng hợp và báo cáo đợt crawl phải được sinh **tự động** từ manifest từng văn bản, không sửa tay.

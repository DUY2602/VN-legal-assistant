# Kho lưu trữ lớp cũ — `archive/legacy-demo-pre-recrawl`

Thư mục này lưu toàn bộ dữ liệu, báo cáo, bằng chứng và mã cũ từ **trước đợt thu thập lại** và **trình diễn đợt đầu** (di chuyển ngày `2026-12-14`, **không xóa file**, giữ nguyên nội dung và dấu vân tay SHA-256).

## 1. Bảng mục lục các nhóm đã di chuyển

| Nhóm | Đường dẫn cũ | Đường dẫn mới | Vai trò bằng chứng | Cách dùng khi cần |
| :--- | :--- | :--- | :--- | :--- |
| **Nhóm A** (`b2326b3`) | `data/unlabelled_files/` | `archive/legacy-demo-pre-recrawl/data/unlabelled_files/` | 64 file tạm trước khi gán nhãn 88 văn bản | Chỉ đọc để đối chiếu lịch sử gán nhãn |
| **Nhóm B** (`cfbeca7`) | `data/raw_text/` | `archive/legacy-demo-pre-recrawl/data/raw_text/` | 217 file chữ cũ trước đợt thu thập lại | Đã cập nhật tham chiếu trong `src/llamaindex_rag/pipeline.py` |
| **Nhóm C** (`892f240`) | `reports/sprint2_evidence/` | `archive/legacy-demo-pre-recrawl/evidence/sprint2_evidence/` | 28 file bằng chứng Sprint 2 đã nộp | Giữ nguyên phục vụ đối chiếu/chấm điểm |
| **Nhóm D** (`90152e0`) | `reports/*sample10*,*pilot*,*batch*` | `archive/legacy-demo-pre-recrawl/reports/` | Báo cáo các đợt crawl nhỏ & pilot ban đầu | Chỉ đọc để đối chiếu tiến trình |

## 2. Nhóm giữ nguyên vị trí

- `admin-dashboard/src/data/dashboardData.js`: giữ nguyên vì đang được import trực tiếp bởi `admin-dashboard/src/App.jsx`, `OverviewPage.jsx` và `ProgressPage.jsx`.

## 3. Lớp mới chính thức đang chạy (không nằm trong thư mục này)

- Website theo dõi động: `knowledgebase-monitoring/`
- Bản chụp đồ thị & tìm kiếm 211 văn bản: `reports/official211_graph_viewer/`
- Báo cáo giai đoạn 4 & khu chờ 24 văn bản: `reports/stage4_official211_report.json`, `reports/official_index_backlog.csv`
- Hồ sơ văn bản chính thức & bảng chính: `data/crawl_manifests/`, `data/metadata/`
- Bộ câu hỏi & chính sách nội bộ: `data/evaluation/`, `data/policies/`

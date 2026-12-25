# Kho lưu trữ bằng chứng bản chụp 211 văn bản — `archive/official211-snapshot-evidence`

Thư mục này lưu các file bản chụp tĩnh dung lượng lớn đã được nạp đầy đủ lên **Supabase** (di chuyển ngày `2026-12-14`, mốc khôi phục `backup-before-snapshot-archive-20261214`, **không xóa file**).

## 1. Các file đã chuyển vào lưu trữ

- `graph_snapshot.json.gz` (8,99 MB) — đã nạp `9.646` quan hệ vào `vbpl_graph_relations`
- `search_index.json` (8,61 MB) — đã nạp `5.880` điều khoản vào `vbpl_search_provisions`
- `clusters/` (711 file, 3,55 MB) — đã nạp `711` kệ/ngăn vào `vbpl_knowledge_clusters`
- `index.html`, `source.html` — trang xem tĩnh cũ

## 2. Nguồn dữ liệu chính & dự phòng tối thiểu

- **Nguồn chính đang chạy:** Kho chung **Supabase** (đọc trực tiếp qua máy chủ trung gian `knowledgebase-monitoring/vite.config.js`).
- **3 file dự phòng tối thiểu giữ lại tại chỗ:** `reports/official211_graph_viewer/index.json`, `reports/stage4_official211_report.json`, `reports/official_index_backlog.csv`.
- **Hồ sơ kiểm chứng gốc giữ nguyên:** `data/crawl_manifests/`, `data/metadata/`.

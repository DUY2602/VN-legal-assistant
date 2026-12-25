# Báo cáo tổng hợp chỉ số Bộ 40 câu chuẩn (v1.2 — Chờ duyệt độc lập)

- **Nhánh & Mốc:** `Test-and-changing-data-crawling` (đồng bộ sau ánh xạ `668` cạnh quan hệ, không gộp `main`).
- **Phạm vi:** `40` câu (`32` trả lời được, `8` từ chối, `110` đoạn căn cứ từ `19` văn bản). **Bản ứng viên chờ duyệt độc lập; chưa gắn mô hình trả lời (LLM).**
- **Lưu ý `Evidence Comp.` (`69.8%` trước nạp cạnh / `68.8%` sau nạp cạnh):** đây là kết quả khi đọc kèm ghi chú `time_scope` (mốc áp dụng) của bộ câu hỏi ứng viên — tức là **đo có thêm gợi ý** nếu người dùng thật không nhập mốc thời gian.

## 1. Kết quả truy xuất 3 cách đo (32 câu trả lời được)

- **Ghi chú phương pháp:** Cách **Kệ & đồ thị (`Graph`)** hiện mở rộng `1` bước liên kết (`1-hop`) trên `vbpl_graph_relations`. **Citation Match = 100.0%** kiểm tra hợp lệ **vị trí ký tự `[start, end)`** trong `vbpl_document_fulltexts.normalized_text`, **chưa** đối chiếu nguyên văn từng đoạn trong lượt đo này.

| Cách đo | Phạm vi | Hit@5 | Recall@5 | MRR | Evidence Comp. | Citation Match |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Tìm kiếm hiện tại (Hybrid)** | Toàn bộ (32) | 65.6% | 39.1% | 0.416 | 51.3% | 100.0% |
| | Vùng 1 / 2 / 3 | 44.4% / 62.5% / 80.0% | 31.5% / 50.0% / 37.8% | 0.241 / 0.333 / 0.565 | 48.1% / 56.2% / 50.6% | 100% / 100% / 100% |
| **Kệ & đồ thị (Graph 1-hop)** | Toàn bộ (32) | 53.1% | 34.1% | 0.448 | 39.6% | 100.0% |
| | Vùng 1 / 2 / 3 | 44.4% / 37.5% / 66.7% | 36.1% / 37.5% / 31.1% | 0.444 / 0.306 / 0.527 | 36.1% / 43.8% / 39.4% | 100% / 100% / 100% |
| **Kết hợp (Combined 80/20)** | Toàn bộ (32) | **71.9%** | **45.3%** | **0.510** | **52.3%** | **100.0%** |
| | Vùng 1 / 2 / 3 | 55.6% / 62.5% / 86.7% | 42.6% / 50.0% / 44.4% | 0.385 / 0.331 / 0.681 | 48.1% / 56.2% / 52.8% | 100% / 100% / 100% |

- **Khoảng cách tới mục tiêu 90%:** `Hit@5` tổng thể (`71.9%`) còn cách **`18.1` điểm %**; `Recall@5` (`45.3%`) cách **`44.7` điểm %** (chủ yếu do câu nhiều nguồn thiếu điều khoản hiệu lực/chuyển tiếp đi kèm).
- **9 câu trượt hẳn Top-5 (`Hit@5 = 0` ở Combined):** `Q03`, `Q05`, `Q07`, `Q09`, `Q15`, `Q16`, `Q18` (tiếng Anh), `Q28`, `Q36`.
  - **Chạy lại riêng `Q07`:** tiếp tục lỗi kỹ thuật `canceling statement due to statement timeout` (`57014`) trên RPC `search_vbpl_chunks`.

## 2. Cổng báo thiếu căn cứ (40 câu)

- **Lưu ý hiệu chuẩn:** Điểm cổng là **tín hiệu kiểm tra mức bao phủ căn cứ** (`MIN_ANCHOR_COVERAGE`), **chưa phải xác suất đúng đã hiệu chuẩn**; ngưỡng chọn cần đo lại khi bộ chuẩn được duyệt độc lập.

| Ngưỡng (`MIN_ANCHOR_COVERAGE`) | Từ chối đúng (8 câu) | Từ chối nhầm (32 câu) | Độ chính xác cổng (40 câu) |
| :--- | :--- | :--- | :--- |
| `0.35` | 3/8 (37.5%) | 4/32 (12.5%) | 77.5% |
| **`0.40` (Mặc định hiện tại)** | **5/8 (62.5%)** | **4/32 (12.5%)** | **82.5%** |
| **`0.45` (Đề xuất)** | **6/8 (75.0%)** | **6/32 (18.8%)** | **80.0%** |
| `0.55` | 6/8 (75.0%) | 8/32 (25.0%) | 75.0% |
| `0.65` | 7/8 (87.5%) | 14/32 (43.8%) | 62.5% |
| `0.75` | 7/8 (87.5%) | 18/32 (56.2%) | 52.5% |

- **2 câu từ chối bị bỏ sót ở `0.45`:** `Q37` (chuyển dữ liệu Orion — trùng từ khóa Luật 91/2025), `Q39` (GDPR — trùng từ khóa dữ liệu cá nhân/vi phạm).
- **6 câu trả lời được bị từ chối nhầm ở `0.45`:** `Q01` (SHTT 2005), `Q03` (NĐ 17/2023), `Q16` (NĐ 21/2021 + BLDS), `Q18` (truy vấn tiếng Anh), `Q26` & `Q27` (đối chiếu Luật 91/2025 + VBHN 39).

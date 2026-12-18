# Bàn giao & Kiểm chứng — `knowledgebase-monitoring`

Website chạy tại **máy cục bộ** (`http://localhost:5174`), **chưa đưa lên mạng công khai**. Dữ liệu thật **211 văn bản** đọc trực tiếp từ kho chung **Supabase** qua đường phía máy chủ; các file tĩnh tối thiểu chỉ làm **dự phòng có gắn nhãn** khi kho chung không tới được.

## 1. Bảng kiểm chứng

| Hạng mục kiểm chứng | Kết quả đo thực tế | Trạng thái |
| :--- | :--- | :--- |
| Lệnh chạy tại máy (`npm run dev`) | HTTP `200` tại `http://127.0.0.1:5174/` | **Đạt** |
| Số đếm 3 khu vực & cấu trúc | `211` văn bản (`58 / 55 / 98`), `410` kệ thường, `299` ngăn con, `2` kệ cha | **Đạt** |
| Tìm kiếm có dấu & không dấu | `"quyền tác giả"` (20 gợi ý), `"quyen tac gia"` (20 gợi ý), 0 tồn đọng | **Đạt** |
| Trích dẫn nguyên văn nội bộ | Mở `#internal-source-modal`, tô sáng `<mark>` (1 đoạn), `0` link `vbpl.vn` | **Đạt** |
| Khu chờ 24 văn bản tồn đọng | Đủ `24` văn bản (`17` quét chưa kiểm chứng / `5` nguồn trống / `2` cách ly, `overlap: 0`), đối chiếu từ `reports/official_index_backlog.csv` | **Đạt** |
| Tạm dừng / Tiếp tục chuyển động | `#toggle-motion-btn`: `false → true → false` | **Đạt** |
| Thời gian tải & Tốc độ khung hình | `311 ms` (dev) / `148 ms` (preview), `60 FPS` | **Đạt** |
| Hiển thị máy tính & điện thoại | `1440×900` (`verify_desktop.png`) & `390×844` (`verify_mobile.png`) | **Đạt** |

## 2. Hướng dẫn chạy tại máy

```bash
cd knowledgebase-monitoring && npm install && npm run dev
```

Mở trình duyệt tại `http://localhost:5174`.

## 3. Giới hạn còn lại

1. **Nguồn dữ liệu trực tiếp (Supabase) & dự phòng:** trang đọc trực tiếp từ kho chung **Supabase** qua đường phía máy chủ (`vite.config.js`); 3 file tĩnh tối thiểu chỉ làm **dự phòng có gắn nhãn** khi kho chung không tới được. Toàn văn trong kho chung là **bản chuẩn hóa** (`normalized.txt`), còn **bản gốc thô** vẫn ở kho lưu trữ ngoài kho mã.
2. **Tìm kiếm & cổng báo thiếu căn cứ:** đang ở mức kiểm tra khói trên `5.882` điều khoản tìm kiếm đọc trực tiếp từ kho chung Supabase.
3. **12 kệ lớn nhất:** đang gắn nhãn chờ nhóm duyệt.
4. **Khu chờ riêng:** 24 văn bản tồn đọng tách biệt hoàn toàn khỏi đồ thị chứng cứ và tìm kiếm.

## 4. Ảnh chụp kiểm chứng

- Máy tính (`1440×900`): `screenshots/verify_desktop.png`
- Điện thoại (`390×844`): `screenshots/verify_mobile.png`

## 5. Kiểm chứng màn hình Cây toàn hệ thống (211 văn bản)

| Hạng mục | Kết quả đo thực tế | Trạng thái |
| :--- | :--- | :--- |
| Số đếm & tách tồn đọng | `211` (`58/55/98`), `410` kệ, `299` ngăn con, `2` kệ cha, `0` tồn đọng trong cây | **Đạt** |
| Mở dần & làm nổi bật đường đi | Mức xa `20` nút tán cây; chọn văn bản mở nhánh + lá điều/khoản, nổi bật `5` cấp | **Đạt** |
| Tìm kiếm, tạm dừng & trích dẫn | Tìm `"quyen tac gia"` (`20` gợi ý), tạm dừng mượt, mở văn bản gốc `<mark>` (`0` link ngoài) | **Đạt** |
| Thời gian dựng cây & đồ thị cũ | Dựng cây `171 ms`; đồ thị không gian cũ giữ nguyên `60 FPS`, không hỏng tính năng | **Đạt** |
| Hiển thị máy tính & điện thoại | `screenshots/tree_part3_desktop.png` & `screenshots/tree_part3_mobile.png` | **Đạt** |

## 6. Kiểm chứng cây thật uốn lượn & chống chồng chéo

| Hạng mục | Kết quả đo thực tế | Trạng thái |
| :--- | :--- | :--- |
| Số đếm & tách tồn đọng | `211` (`58/55/98`), `410` kệ, `299` ngăn con, `2` kệ cha, `0` tồn đọng trong cây (`overlap: 0`) | **Đạt** |
| Dáng cây thật & chống chồng chéo | Rễ, thân vân gỗ, 3 cành lớn uốn lượn, tán tròn, lá hình lá; `labelCollisions: 0` ở cả mức tổng quan & mở chi tiết | **Đạt** |
| Đồng bộ menu trái, tìm kiếm & tạm dừng | Bấm menu trái mở văn bản đầy đủ & nổi bật `5` cấp trên cây; tìm kiếm `"quyen tac gia"` (`20` gợi ý); tạm dừng đung đưa hoạt động | **Đạt** |
| Hiệu năng & đồ thị cũ | Dựng cây `171 ms`; đồ thị không gian cũ giữ nguyên `60 FPS`, không hỏng tính năng | **Đạt** |
| Hiển thị máy tính & điện thoại | `screenshots/tree_organic_overview_desktop.png`, `tree_organic_doc_desktop.png`, `tree_organic_mobile.png` | **Đạt** |

## 7. Tách lớp cũ/mới & kiểm chứng tổng thể

- **Lớp mới chính thức:** `knowledgebase-monitoring/`, `reports/official211_graph_viewer/`, `reports/stage4_official211_report.json`, `reports/official_index_backlog.csv`, `data/crawl_manifests/`, `data/metadata/`, `data/evaluation/`, `data/policies/`.
- **Lớp cũ đã tách riêng:** `archive/legacy-demo-pre-recrawl/` (mục lục chi tiết tại `archive/legacy-demo-pre-recrawl/README.md`). Dữ liệu giả 195 văn bản giữ nguyên tại `admin-dashboard/src/data/dashboardData.js` vì `admin-dashboard` đang sử dụng.

| Hạng mục kiểm chứng sau tách lớp | Kết quả đo thực tế | Trạng thái |
| :--- | :--- | :--- |
| Website theo dõi, đồ thị & cây thật | `211` (`58/55/98`), cây thật hiển thị đúng, tìm `"quyen tac gia"` (`20` gợi ý), trích dẫn `<mark>` | **Đạt** |
| Khu chờ & dấu vân tay 211 văn bản | Khu chờ đủ `24` văn bản (`17/5/2`); `211/211` file chuẩn hóa khớp SHA-256 | **Đạt** |
| Lớp cũ, tham chiếu & trang quản trị | Mở được file mẫu ở cả 5 nhóm lớp cũ; `0` tham chiếu gãy; `admin-dashboard` build sạch (`2.60s`) | **Đạt** |

## 8. Nguồn dữ liệu chính: Kho chung Supabase & kiểm chứng đường ống

- **Nguồn dữ liệu chính:** Kho chung **Supabase** (đọc trực tiếp qua máy chủ trung gian trong `vite.config.js` bằng `SUPABASE_SERVICE_ROLE_KEY` phía server; tuyệt đối không đưa key xuống trình duyệt). File tĩnh đóng gói chỉ dùng làm **dự phòng** khi mất kết nối (có nhãn hiển thị rõ trên giao diện).
- **Lưu ý toàn văn:** Toàn văn lưu trong `vbpl_document_fulltexts` trên Supabase là **bản đã chuẩn hóa** (`normalized.txt`); **bản gốc thô** vẫn giữ nguyên trạng trong kho lưu trữ ngoài Git.

| Hạng mục kiểm chứng đường ống | Kết quả đo thực tế | Trạng thái |
| :--- | :--- | :--- |
| Nạp & đối chiếu kho chung Supabase | `211` văn bản (`58/55/98`), `10.118` đoạn, `711` kệ/ngăn (`410/299/2`), `5.882` điều khoản tìm kiếm, `9.646` quan hệ đồ thị, `24` tồn đọng, `211` toàn văn chuẩn hóa | **Đạt** |
| Đọc trực tiếp qua máy chủ trung gian | Cả 5 endpoint `/data/index.json`, `search_index.json`, `backlog.json`, `relations.json`, `doc-text` trả `X-KB-Data-Source: supabase` | **Đạt** |
| Bảo mật & chống trùng | `0` rò rỉ key trong `dist/assets`; nạp lại dùng `merge-duplicates` không tạo trùng | **Đạt** |

## 9. Kiểm chứng sau rà soát file tĩnh & danh sách file tĩnh giữ lại

- **File tĩnh còn giữ tại chỗ & lý do:**
  1. `data/crawl_manifests/` & `data/metadata/`: hồ sơ kiểm chứng gốc 211 văn bản và bảng chính 253 dòng (bằng chứng SHA-256).
  2. `reports/official211_graph_viewer/index.json`, `reports/stage4_official211_report.json`, `reports/official_index_backlog.csv`: **3 file dự phòng tối thiểu** khi mất kết nối Supabase (hiển thị nhãn dự phòng rõ ràng).
- **File tĩnh nặng đã chuyển lưu trữ:** `archive/official211-snapshot-evidence/` (có `README.md` mục lục).

| Hạng mục kiểm chứng | Kết quả đo thực tế | Trạng thái |
| :--- | :--- | :--- |
| Đọc trực tiếp từ Supabase | `5/5` endpoint trả `X-KB-Data-Source: supabase` (`211` / `711` / `5.882` / `24` / `9.646` / `16748` `202.530` ký tự) | **Đạt** |
| Lưu trữ, tham chiếu & bảo mật | `archive/official211-snapshot-evidence/` mở được file mẫu; `0` tham chiếu gãy; `0` rò rỉ key trong `dist/assets` | **Đạt** |

## 10. Kiểm chứng cập nhật liên tục trực tiếp từ Supabase (`2026-12-15`)

- **Trường thử an toàn:** `vbpl_backlog_queue.reason` của bản ghi `174351` (`14/VBHN-BCT`) trong khu chờ (tách biệt hoàn toàn khỏi nội dung pháp lý, tìm kiếm, trích dẫn và số đếm).
- **Trước (`T1 = 2026-12-15 09:02:19.556+07:00`):** `reason = ""`; số đếm `211` (`58/55/98`), `10.118` đoạn, `711` kệ/ngăn, `5.882` điều khoản tìm kiếm, `9.646` quan hệ, `24` tồn đọng; `X-KB-Data-Source: supabase`.
- **Trong (`T2 = 09:02:19.556+07:00` → `T3 = 09:02:21.006+07:00`):** sửa tạm `reason = "[KIEM-TRA-LIVE 09:02:19]"`, tải lại `/data/backlog.json` không dựng lại/không sửa file tĩnh → thấy ngay giá trị thử sau **`1.451 ms`**.
- **Sau:** khôi phục `reason = ""` trên Supabase, tải lại xác nhận trở về nguyên trạng và số đếm `211 / 10.118 / 711 / 5.882 / 9.646 / 24` không đổi.
- **Giới hạn còn lại:** `HANDOVER.md` và kho mã vẫn giữ 3 file tĩnh tối thiểu làm dự phòng khi mất kết nối Supabase.

## 11. Quét 110 đoạn căn cứ bộ 40 câu & sửa giới hạn 10 lá điều (`2026-12-15`)

- **Quét trước khi sửa:** `110` đoạn căn cứ từ `19` văn bản (`32` câu trả lời, `8` câu từ chối): `33` đạt, **`74` thiếu lá trên cây** (do chặn `articles.slice(0, 10)` trong `SystemTreeCanvas.jsx`), `0` sai offset, `3` thiếu mục `Điều 4, 5` của `08/2026/TT-BVHTTDL` trong `vbpl_search_provisions` (nhưng `normalized_text` vẫn tô sáng đúng offset).
- **Sửa lỗi hiển thị cây (`SystemTreeCanvas.jsx`):** bỏ giới hạn 10 lá điều, hiển thị toàn bộ điều theo đợt (`12` lá/đợt) kèm nút `‹ Trước / Tiếp ›`, tự động nhảy tới đợt chứa Điều đang chọn ở menu trái và giữ nguyên dáng cây thật, chuyển động, tìm kiếm, trích dẫn nội bộ, khu chờ 24 văn bản.
- **Quét sau khi sửa:** `110/110` đoạn đạt trên cây (`0` thiếu lá, `0` sai offset, `0` thiếu dữ liệu) sau khi nạp bổ sung tăng dần `Điều 4` và `Điều 5` của `08/2026/TT-BVHTTDL` vào `vbpl_search_provisions` (`5.880 → 5.882` điều khoản tìm kiếm); số đếm giữ nguyên `211 / 711 / 24`.
- **Ảnh chụp kiểm chứng:** `screenshots/tree_long_doc_fixed.png`.

## 12. Tổng hợp chỉ số bộ 40 câu chuẩn v1.2 (`2026-12-15`)

- **Báo cáo chi tiết:** `reports/benchmark40_summary_report.md` & `reports/benchmark40_self_diagnosis.md` (bộ chuẩn `data/evaluation/ground_truth_40_v1_2.json`, **bản ứng viên chờ duyệt độc lập, chưa gắn mô hình trả lời LLM**).
- **Truy xuất 32 câu (đo truy xuất sơ bộ trên bộ ứng viên v1.2 chưa duyệt độc lập, chưa gắn LLM):**
  - Ba mốc tách biệt: `68,8%` (số nền sau khi ghi `668` cạnh quan hệ, có gợi ý `time_scope`), `69,8%` (số lịch sử trước khi ghi cạnh, có gợi ý `time_scope`, không dùng làm mốc đạt/không đạt), `56,8%` (không có gợi ý `time_scope`).
  - **Đo đối chứng gói 10 vs gói 12 (`7bd05fa`, `reports/benchmark40_pack10_vs_pack12.json`, có gợi ý `time_scope`):** gói 10 đối chứng `69,0%` (2 lượt sạch) vs gói 12 `70,6%` (2 lượt sạch; `Hit@5 = 75,0%`, `Recall@5 = 47,7%`, `MRR = 0,560`, cứu `Q17` `0,5 → 1,0`, `0` câu tụt, `+564,8` ký tự / `~141,2` token) → **giữ gói 12 vị trí**.
  - **Tích hợp ưu tiên số `Điều` + hạ điểm `Điều 1` kèm ngoại lệ phạm vi vào tìm kiếm thật (`src/database/vbpl_hybrid_search.py`, `knowledgebase-monitoring/src/utils/graphData.js`, `reports/benchmark40_live_rerank_eval.json`):** 2 lượt sạch liên tiếp đạt `Hit@5 = 78,1%` (Khu 1 `55,6% → 66,7%`, Khu 2 `75,0%`, Khu 3 `86,7%`), `Recall@5 = 53,4%`, `MRR = 0,643`, `Ev.Comp@12 = 75,5%` (`0` timeout, `0` retry; cứu `Q04, Q07` ở `Hit@5` và `Q03, Q04` ở `Ev.Comp@12`, tụt `Q06` ở `Hit@5`, `0` câu tụt `Ev.Comp@12`).
  - **Thử nghiệm Bước A & Bước B (`reports/benchmark40_step_ab_eval.json`):** Bước A (bỏ hạ điểm `Điều 1` sửa đổi/bổ sung) làm giảm `Ev.Comp@12` (`75,5% → 72,4%`, tụt `Q03`) nên **đã khôi phục**; Bước B (chấm điểm khớp từ khóa nội dung nhẹ `+0,004 * hit_ratio`) đạt 2 lượt sạch `Hit@5 = 81,2%` (Khu 1 `77,8%`), `Recall@5 = 55,5%`, `MRR = 0,635`, `Ev.Comp@12 = 75,5%` (cứu `Q03` ở `Hit@5`, `0` câu tụt) → **giữ Bước B**.
  - **Mô hình xếp hạng lại tại máy (`BAAI/bge-reranker-v2-m3`, `2,14 GB` ngoài kho mã, `reports/benchmark40_reranker_live_eval.json`):** đã tích hợp vào `src/database/vbpl_hybrid_search.py` (fallback an toàn nếu thiếu mô hình); 12 câu ngoài bộ đạt `4/4` nhóm Mở đầu ở Top-5 (`O04, O10` tốt lên, `0` tụt); 2 lượt sạch bộ 40 câu đạt `Hit@5 = 84,4%`, `Recall@5 = 62,2%`, `MRR = 0,781`, `Ev.Comp@12 = 76,8%`, độ trễ TB `8,7–9,1s`/câu (`0` timeout) → **giữ mặc định `USE_RERANKER=1`**.
  - **Đếm lại từ nguồn `vbpl_graph_relations` (`668` cạnh đủ mã nguồn & đích):** `guides` (hướng dẫn) = `79`, `supplements` (bổ sung) = `5`, `amends` = `230`, `supersedes` = `2`, `refers_to` = `352`. Bộ 40 câu vẫn là ứng viên v1.2 chưa duyệt độc lập; mọi con số chỉ là đo truy xuất sơ bộ, chưa phải độ chính xác cuối cùng.
- **Đồng bộ hai phía tìm kiếm (`src/database/vbpl_hybrid_search.py` & `knowledgebase-monitoring`):**
  - Cả tìm kiếm thật (`search_vbpl_chunks_with_gate`) và giao diện (`/api/search` -> `scripts/live_search_api.py` + `searchKnowledgeBaseLive` trong `graphData.js`) dùng chung `vbpl_hybrid_search.py` (`PACK_SIZE=12`, BGE-M3 ONNX + `BAAI/bge-reranker-v2-m3`, `Điều 1` dampener `×0.70` với ngoại lệ `has_intro_scope_cue`, `+0.020` explicit-article boost, `+0.004 * hit_ratio` khớp từ khóa nội dung nhẹ, kiểm tra `review_status != 'quarantined'` / `access_level != 'restricted'` / `effective_status`). Nếu thiếu mô hình reranker, cả hai phía đều trả `reranker_status` + `reranker_warning` rõ ràng thay vì im lặng chạy kiểu cũ.
  - Kiểm chứng chốt đồng bộ: đối chiếu hai phía đạt `10/10` câu mới ngoài bộ đo (`N01..N10`, riêng `N10` Apollo là lỗi cổng thiếu căn cứ ở ngưỡng `0.40` ghi nhận cho Ưu tiên 4); 2 lượt sạch 40 câu v1.2 giữ nguyên `Hit@5 84.4%`, `Recall@5 62.2%`, `MRR 0.781`, `Ev.Comp@12 76.8%`, `P95 10.82–10.91s`, `0` câu `>30s`, cổng `0.40` đạt `2/8` từ chối đúng, `2/32` từ chối nhầm (`80.0%`).
  - **Ưu tiên 3 (tích hợp Bước A vào tìm kiếm thật dùng chung `vbpl_hybrid_search.py`):** `_expand_indoc_pack12` giữ `ranked[:10]` và bổ sung tối đa 2 ứng viên `in-doc lexical` từ `top_docs[:3]` dùng chung cho cả Python & `/api/search`. Đối chiếu hai phía đạt `10/10`, `9/10` câu mới ngoài bộ đo (`N10` Apollo lỗi cổng `0.40`). Đo 2 lượt sạch 40 câu v1.2: Lượt 1 `Hit@5 84.4%`, `Recall@5 63.3%`, `MRR 0.781`, `Ev.Comp@12 78.6%` (`avg 12.12s`, `P95 28.32s`, `max 46.95s`); Lượt 2 `Hit@5 84.4%`, `Recall@5 62.2%`, `MRR 0.781`, `Ev.Comp@12 77.6%` (`avg 17.11s`, `P95 28.63s`, `max 46.99s`), `0` câu tụt lùi.
- **Đối soát số đếm & điểm yếu còn lại:** `26` câu có `Recall@5 < 1.0` ở `Combined`; `10` câu duy nhất lỗi cổng ở `0.40/0.45` (`0.40` mặc định: `5/8` đúng, `4/32` nhầm, `82.5%`; `0.45` đề xuất: `6/8`, `6/32`, `80.0%`). Điểm yếu còn lại: (1) tối ưu chỉ mục/timeout RPC `search_vbpl_chunks`; (2) mở rộng điều khoản hiệu lực/sửa đổi cho câu thiếu từ khóa trực tiếp; (3) hiệu chuẩn cổng khi gắn LLM.
- **Cập nhật Ưu tiên 3 (`1ef56f9`) & Ưu tiên 4 — Hiệu chuẩn cổng từ chối:** Đã tích hợp `_expand_indoc_pack12` vào tìm kiếm thật (`Hit@5 84,4%`, `Recall@5 62,2%`, `MRR 0,781`, `Ev.Comp@12 77,6%`, `Cit.Match 100,0%`, đồng bộ hai phía `10/10`) và bổ sung kiểm tra thực thể/hồ sơ riêng kèm loại trừ viết tắt pháp lý chuẩn (`data/metadata/legal_abbreviation_map.json`) trong `src/database/vbpl_abstention.py`: bộ 40 câu v1.2 (lượt sạch `p4_abbr_r2`) đạt từ chối đúng `7/8`, từ chối nhầm `2/32`, độ chính xác cổng `92,5%`, `avg 10.028ms`, `P95 12.916ms`, `max 15.979ms`, `0` lỗi kỹ thuật; 20 câu ngoài bộ đạt `5/10` từ chối đúng, `0/10` từ chối nhầm.
- **Cập nhật Ưu tiên 5 — Nạp 4 văn bản nguồn chính thống (`137984, 106969, 176657, 106949`):** Đã đồng bộ đầy đủ vào `vbpl_documents` (`211 -> 215`), `vbpl_document_versions` (`211 -> 215`), `vbpl_document_fulltexts` (`211 -> 215`), `vbpl_document_chunks` (`10.118 -> 10.594`, `+476` đoạn & vector `1024` chiều), `vbpl_search_provisions` (`5.882 -> 6.358`, `+476`), `vbpl_graph_relations` (`9.646 -> 9.652`, `+6` cạnh có căn cứ); chạy lại không tạo trùng. Tiếp tục cách ly `186164` (`50/2025/TT-BKHCN`, PDF scan ảnh chưa OCR) và giữ `110261, 147587` (nguồn tư nhân) ngoài kho. Bộ 40 câu v1.2 (2 lượt `p5_full_r1`/`r2`): `Hit@5 87,5%`, `Recall@5 63,3%`, `MRR 0,783`, `Ev.Comp@12 78,6%`, `Cit.Match 100,0%`, cổng `7/8` từ chối đúng, `2/32` từ chối nhầm (`92,5%`), `avg 9.220–10.017ms`, `P95 11.006–11.130ms`, đồng bộ hai phía `10/10`.
- **Tích hợp SlackBot Assistant (`src/bot/slack_bot.py`):** Nối `slack_bolt` (Socket Mode, đọc token từ `.env` phía máy chủ, không lưu kho mã) với `scripts/live_search_api.py` (`Pack-12`, reranker, cổng từ chối), hỗ trợ `app_mention` và `message` (DM). Đã bổ sung `warm_up()` nạp sẵn mô hình khi khởi động (`24–30s`), phản hồi ngay `"Đang tìm trong kho tri thức..."` rồi cập nhật bằng `chat_update`, xác định câu hỏi cụ thể/chung/văn bản mới nhất (`_LATEST_RE` đối chiếu `ngay_ban_hanh` & `tinh_trang_hieu_luc` từ `vbpl_documents`), trả đầy đủ điều khoản cụ thể (tách nhiều tin trong luồng nếu vượt `3.500` ký tự qua `_split_slack_messages`, không cắt giữa câu), câu chung cắt trọn câu (`_truncate_sentences`), khử trùng `(vbpl_id, Điều)`, sửa nhãn `Điều` và cấu hình `VIEWER_BASE_URL=http://localhost:5174` (`reports/slack_bot_full_article_verify.json`). Chạy bot: `python src/bot/slack_bot.py`.
- **Chuẩn hóa Ground Truth v1.3 (`data/evaluation/ground_truth_40_v1_3_proposal.json`, `reports/GROUND_TRUTH_V1_3_SPEC.md`):** Đã hoàn thiện `Q09, Q19, Q23, Q24, Q26, Q27, Q30, Q31, Q32`, giữ nguyên `v1.2` và kết quả phát triển. Kiểm tra cấu trúc: `40` câu (`32` trả lời được + `8` từ chối), `110/110` căn cứ (`99` `direct_targets` + `11` `context_targets`), `SHA-256 = ec46423816bb39bfd30fb1ea7aa892e65e905845402d31ec805800323a96f940`. Baseline v1.3 (`benchmark40_v1_3_r2.json` sạch, `PACK_SIZE=12`, `USE_RERANKER=1`): `Hit@5 87,5%` (`28/32`), `Recall@5 66,7%`, `MRR 0,783`, `Ev.Comp@12 78,6%`, `Cit.Match 100,0%` (`99/99` `direct_targets`; con số `93,5%` trước đó trong `benchmark40_v1_3_r1/r2.json` là lỗi mẫu số `len(q["targets"])` đã sửa trong `evaluate_benchmark40_live.py`), cổng `7/8` từ chối đúng, `2/32` từ chối nhầm (`92,5%`, Balanced Acc `90,6%`), `avg 10.151ms`, `P95 12.860ms`, `max 19.337ms`, `0` lỗi kỹ thuật. Lưu ý: `Recall@5` tăng so với v1.2 (`63,3% -> 66,7%`) là do chuẩn hóa `direct_targets`/`context_targets`, không phải đổi thuật toán.
- **Lớp đồ thị Neo4j đám mây (`scripts/sync_neo4j_from_supabase.py`, `src/database/vbpl_hybrid_search.py`):** Đã đồng bộ idempotent từ Supabase sang Neo4j (`215` `:Document`, `6.358` `:Provision`, `35` `:Agency`, `675` `:RELATES_TO` gồm `amends: 230`, `refers_to: 352`, `guides: 79`, `tham_chieu: 6`, `supplements: 5`, `supersedes: 3` — đã bổ sung cạnh `08/2026/TT-BVHTTDL -[supersedes]-> 08/2023/TT-BVHTTDL` vào `vbpl_graph_relations` `9.652 -> 9.653`), chạy lại 2 lượt không tạo trùng. Đã tắt mặc định mở rộng đồ thị Neo4j (`ENABLE_NEO4J_GRAPH=0`, opt-in qua `ENABLE_NEO4J_GRAPH=1`); đã bỏ gọi trùng trong `search_vbpl_chunks` để `_expand_neo4j_supersedes_pack12` chỉ chạy 1 lần sau `assess_hybrid_evidence` trong `search_vbpl_chunks_with_gate`, bổ sung `so_ky_hieu` và suy luận `article_number` khi `None` bằng dấu hiệu hiệu lực/chuyển tiếp chung. Kiểm tra câu hiệu lực Thông tư 08/2023 (`160708`): `OFF` giữ nguyên `[('160708', '4'), ('160708', None)]`; `ON` kéo thêm `('5f3b1630-58ec-11f1-baf0-b7b2f44c4f37', '08/2026/TT-BVHTTDL', '4', chunk 4)` và `('5f3b1630-58ec-11f1-baf0-b7b2f44c4f37', '08/2026/TT-BVHTTDL', '6', chunk 5)` vào `Pack12`. Về `Recall@5`: `evaluate_benchmark40_live.py` đã tính trên `direct_targets` (`66,7%` = `21,33/32` ở `v1.3`; `63,3%` = `20,25/32` là do lượt trước chạy nhầm mặc định `v1.2`). Đo lại 1 lượt sạch v1.3 xác nhận khôi phục `Hit@5 87,5%`, `MRR 0,783`, `Ev.Comp@12 78,6%`, `Cit.Match 100,0%`, cổng `7/8` đúng, `2/32` nhầm (`92,5%`).

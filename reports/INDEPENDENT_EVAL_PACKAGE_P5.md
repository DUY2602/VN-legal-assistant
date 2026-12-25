# GÓI ĐÓNG BĂNG & KIỂM ĐỊNH ĐỘC LẬP (ƯU TIÊN 5 — PHẦN 3)

- **Nhánh:** `Test-and-changing-data-crawling` (KHÔNG gộp `main`)
- **Mốc lưu đóng băng:** `13a61f6`
- **Kho dữ liệu Supabase (đã kiểm chứng):** `vbpl_documents=215` (211 gốc + 4 mới: `137984, 106969, 176657, 106949`), `vbpl_document_versions=215`, `vbpl_document_fulltexts=215`, `vbpl_document_chunks=10.594` (vector `1024d`), `vbpl_search_provisions=6.358`, `vbpl_graph_relations=9.652`. Tiếp tục cách ly `186164` (PDF scan ảnh) và giữ `110261, 147587` (nguồn tư nhân) ngoài kho.
- **Cấu hình tìm kiếm & cổng đóng băng:** Hybrid + Graph RRF (`PACK_SIZE=12`), `USE_RERANKER=1` (`BAAI/bge-reranker-v2-m3`), `_expand_indoc_pack12`, cổng từ chối `vbpl_abstention.py` (`MIN_ANCHOR_COVERAGE=0.40` + kiểm tra thực thể/hồ sơ riêng loại trừ `264` viết tắt pháp lý chuẩn). Khóa bí mật chỉ phía máy chủ (`.env`).
- **Lệnh tái lập phép đo:**
  ```powershell
  $env:PACK_SIZE='12'; $env:USE_RERANKER='1'; $env:EVAL_OUT_PATH='reports/eval_repro.json'
  python scripts/evaluate_benchmark40_live.py
  python scripts/verify_search_sync.py
  ```
- **Số nền đã ghi nhận tại `13a61f6` (`p5_full_r1` / `r2`, bộ 40 câu v1.2 phát triển — CHƯA PHẢI kiểm định độc lập):** `Hit@5 87,5%`, `Recall@5 63,3%`, `MRR 0,783`, `Ev.Comp@12 78,6%`, `Cit.Match 100,0%`, cổng `7/8` từ chối đúng, `2/32` từ chối nhầm (`92,5%`), `avg 9.220–10.017ms`, `P95 11.006–11.130ms`, đồng bộ hai phía `10/10`.

## 1. Phân biệt bộ phát triển (v1.2) vs Bộ kiểm định độc lập
- **Bộ 40 câu v1.2 (`data/evaluation/ground_truth_40_v1_2.json`):** Đã dùng trong quá trình phát triển (Ưu tiên 1–5) để chẩn đoán lỗi, đo tiến bộ và hiệu chuẩn cổng; **bản thân vẫn là bản ứng viên chờ duyệt độc lập**.
- **Bộ kiểm định độc lập:** Do người kiểm định trong nhóm xây dựng/duyệt độc lập (không dùng để tinh chỉnh thuật toán trước khi chạy) nhằm đo độ chính xác khách quan cuối cùng.

## 2. Mục riêng cho 5 câu còn cảnh báo hiệu lực / phiên bản
| Câu | Cảnh báo cần kiểm định | Điều kiện xác nhận |
|---|---|---|
| **Q09** | Metadata `08/2023/TT-BVHTTDL` ghi hết hiệu lực một phần, nhưng khoản 2 Điều 4 `08/2026/TT-BVHTTDL` nêu hết hiệu lực toàn bộ | Kiểm tra hiệu lực cấp điều khoản trên viewer trước khi chốt |
| **Q26** | `39/VBHN-VPQH` có trạng thái `Chưa xác định` | Chỉ đối chiếu nội dung bản hợp nhất trong snapshot, không khẳng định hiệu lực hiện hành |
| **Q27** | `39/VBHN-VPQH` có trạng thái `Chưa xác định` | Chỉ đối chiếu nội dung bản hợp nhất trong snapshot, không khẳng định hiệu lực hiện hành |
| **Q31** | Mốc lịch sử `31/12/2023` (`24/2018/QH14` + `53/2022/NĐ-CP`) | Không dùng nhãn `Còn hiệu lực` của `24/2018` để suy ra hiệu lực sau `01/07/2026` |
| **Q32** | Metadata `24/2018/QH14` ghi `Còn hiệu lực`, trái với khoản 2 Điều 44 Luật `116/2025/QH15` | Kiểm tra hiệu lực cấp Điều 44, 45 Luật `116/2025/QH15` trước khi chốt |

## 3. Quy trình kiểm định độc lập (dành cho người kiểm định)
1. **Xác nhận nguồn & toàn vẹn:** Kiểm tra `vbpl_id`, `so_ky_hieu`, SHA-256 `normalized.txt`, mở trích dẫn nội bộ `[start, end)` trên viewer.
2. **Xác nhận quyền truy cập & hiệu lực:** Kiểm tra vai trò User/Admin, không lộ nội dung hạn chế; xác minh hiệu lực theo điều khoản tại mốc áp dụng.
3. **Duyệt câu hỏi & kỳ vọng từ chối:** Xác nhận câu trả lời được (`32` câu) đủ căn cứ bắt buộc; xác nhận câu từ chối (`8` câu) thực sự thiếu căn cứ trong kho/quyền.
4. **Chạy đo & ký duyệt:** Chạy lại lệnh tái lập ở trên ở trạng thái đóng băng; chỉ công bố kết quả kiểm định độc lập sau khi đủ chữ ký duyệt.

## 4. Bảng ký duyệt từng câu trong bộ 40 câu v1.2
| ID | Khu vực | Loại | Kỳ vọng | Số căn cứ | Mở viewer & SHA-256 | Hiệu lực & Quyền | Người duyệt ký |
|---|---|---|---|---|---|---|---|
| Q01 | Vùng 1 | A1 | TRẢ LỜI ĐƯỢC | 1 | [ ] Đạt | [ ] Đạt | __________ |
| Q02 | Vùng 1 | A1 | TRẢ LỜI ĐƯỢC | 3 | [ ] Đạt | [ ] Đạt | __________ |
| Q03 | Vùng 1 | A1 | TRẢ LỜI ĐƯỢC | 1 | [ ] Đạt | [ ] Đạt | __________ |
| Q04 | Vùng 1 | A2 | TRẢ LỜI ĐƯỢC | 2 | [ ] Đạt | [ ] Đạt | __________ |
| Q05 | Vùng 1 | A2 | TRẢ LỜI ĐƯỢC | 2 | [ ] Đạt | [ ] Đạt | __________ |
| Q06 | Vùng 1 | A3 | TRẢ LỜI ĐƯỢC | 4 | [ ] Đạt | [ ] Đạt | __________ |
| Q07 | Vùng 1 | A3 | TRẢ LỜI ĐƯỢC | 3 | [ ] Đạt | [ ] Đạt | __________ |
| Q08 | Vùng 1 | A4 | TRẢ LỜI ĐƯỢC | 1 | [ ] Đạt | [ ] Đạt | __________ |
| Q09 | Vùng 1 | A5 | TRẢ LỜI ĐƯỢC | 5 | [ ] Đạt | [ ] Đạt | __________ |
| Q10 | Vùng 1 | R1 | TỪ CHỐI | 0 | [ ] Đạt | [ ] Đạt | __________ |
| Q11 | Vùng 1 | R4 | TỪ CHỐI | 0 | [ ] Đạt | [ ] Đạt | __________ |
| Q12 | Vùng 2 | A1 | TRẢ LỜI ĐƯỢC | 7 | [ ] Đạt | [ ] Đạt | __________ |
| Q13 | Vùng 2 | A1 | TRẢ LỜI ĐƯỢC | 1 | [ ] Đạt | [ ] Đạt | __________ |
| Q14 | Vùng 2 | A1 | TRẢ LỜI ĐƯỢC | 4 | [ ] Đạt | [ ] Đạt | __________ |
| Q15 | Vùng 2 | A2 | TRẢ LỜI ĐƯỢC | 4 | [ ] Đạt | [ ] Đạt | __________ |
| Q16 | Vùng 2 | A2 | TRẢ LỜI ĐƯỢC | 3 | [ ] Đạt | [ ] Đạt | __________ |
| Q17 | Vùng 2 | A3 | TRẢ LỜI ĐƯỢC | 5 | [ ] Đạt | [ ] Đạt | __________ |
| Q18 | Vùng 2 | A4 | TRẢ LỜI ĐƯỢC | 4 | [ ] Đạt | [ ] Đạt | __________ |
| Q19 | Vùng 2 | A5 | TRẢ LỜI ĐƯỢC | 2 | [ ] Đạt | [ ] Đạt | __________ |
| Q20 | Vùng 2 | R1 | TỪ CHỐI | 0 | [ ] Đạt | [ ] Đạt | __________ |
| Q21 | Vùng 2 | R2 | TỪ CHỐI | 0 | [ ] Đạt | [ ] Đạt | __________ |
| Q22 | Vùng 3 | A1 | TRẢ LỜI ĐƯỢC | 2 | [ ] Đạt | [ ] Đạt | __________ |
| Q23 | Vùng 3 | A1 | TRẢ LỜI ĐƯỢC | 2 | [ ] Đạt | [ ] Đạt | __________ |
| Q24 | Vùng 3 | A1 | TRẢ LỜI ĐƯỢC | 3 | [ ] Đạt | [ ] Đạt | __________ |
| Q25 | Vùng 3 | A1 | TRẢ LỜI ĐƯỢC | 2 | [ ] Đạt | [ ] Đạt | __________ |
| Q26 | Vùng 3 | A2 | TRẢ LỜI ĐƯỢC | 7 | [ ] Đạt | [ ] Đạt | __________ |
| Q27 | Vùng 3 | A2 | TRẢ LỜI ĐƯỢC | 4 | [ ] Đạt | [ ] Đạt | __________ |
| Q28 | Vùng 3 | A2 | TRẢ LỜI ĐƯỢC | 4 | [ ] Đạt | [ ] Đạt | __________ |
| Q29 | Vùng 3 | A2 | TRẢ LỜI ĐƯỢC | 5 | [ ] Đạt | [ ] Đạt | __________ |
| Q30 | Vùng 3 | A3 | TRẢ LỜI ĐƯỢC | 10 | [ ] Đạt | [ ] Đạt | __________ |
| Q31 | Vùng 3 | A3 | TRẢ LỜI ĐƯỢC | 3 | [ ] Đạt | [ ] Đạt | __________ |
| Q32 | Vùng 3 | A3 | TRẢ LỜI ĐƯỢC | 4 | [ ] Đạt | [ ] Đạt | __________ |
| Q33 | Vùng 3 | A4 | TRẢ LỜI ĐƯỢC | 2 | [ ] Đạt | [ ] Đạt | __________ |
| Q34 | Vùng 3 | A4 | TRẢ LỜI ĐƯỢC | 5 | [ ] Đạt | [ ] Đạt | __________ |
| Q35 | Vùng 3 | A5 | TRẢ LỜI ĐƯỢC | 3 | [ ] Đạt | [ ] Đạt | __________ |
| Q36 | Vùng 3 | A5 | TRẢ LỜI ĐƯỢC | 2 | [ ] Đạt | [ ] Đạt | __________ |
| Q37 | Vùng 3 | R1 | TỪ CHỐI | 0 | [ ] Đạt | [ ] Đạt | __________ |
| Q38 | Vùng 3 | R2 | TỪ CHỐI | 0 | [ ] Đạt | [ ] Đạt | __________ |
| Q39 | Vùng 3 | R3 | TỪ CHỐI | 0 | [ ] Đạt | [ ] Đạt | __________ |
| Q40 | Vùng 3 | R4 | TỪ CHỐI | 0 | [ ] Đạt | [ ] Đạt | __________ |

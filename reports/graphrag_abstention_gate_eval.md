# Kiểm tra nhanh cổng báo thiếu căn cứ — GraphRAG giai đoạn 5

- Tạo lúc: `2026-12-13T12:33:35.192865+00:00`
- Nguồn: `data/evaluation/graphrag_stage5_questions.json` và top 5 đã lưu trong `reports/graphrag_stage5_eval.json`.
- Bộ câu hỏi: 36 câu tự soạn, 30 có đáp án và 6 thiếu căn cứ; nhóm chưa xác nhận.
- Đây là replay tất định trên snapshot kết quả đã đo, không gọi lại Supabase và không dùng điểm vector thô.
- Cổng áp dụng trước khi trích dẫn: scope / nguồn được nêu rõ, chứng cứ trích dẫn hợp lệ, mức phủ từ khóa neo tối thiểu, và mệnh đề phổ quát phải có đủ chủ thể + vị ngữ trong cùng đoạn.
- Ngưỡng phủ từ khóa neo `0.40` không phải xác suất đúng. Chọn bảo thủ giữa khoảng tách quan sát được: câu có đáp án thấp nhất `0.5714`, U03 `0.2857`, U04 `0.3077`; điểm là tỷ lệ token nội dung câu hỏi xuất hiện trong một đoạn chứng cứ + tên văn bản. Các mức 0.30–0.45 cho cùng kết quả vì tín hiệu phạm vi và định danh cũng chặn các câu thiếu căn cứ.
- Mỗi câu cần ít nhất một điều khoản độc lập có nội dung, mã văn bản, số Điều và URL nguồn. Điểm RRF không được dùng làm xác suất vì là điểm xếp hạng, không hiệu chuẩn độ tin cậy.

## Đánh đổi theo ngưỡng phủ từ khóa neo

| Ngưỡng | Từ chối đúng / 6 | Từ chối nhầm / 30 | Câu có đáp án qua cổng | Hit@5 còn lại |
|---:|---:|---:|---:|---:|
| 0.30 | 6/6 | 0/30 | 30/30 | 22/30 |
| 0.35 | 6/6 | 0/30 | 30/30 | 22/30 |
| 0.40 | 6/6 | 0/30 | 30/30 | 22/30 |
| 0.45 | 6/6 | 0/30 | 30/30 | 22/30 |

## Từ chối nhầm trên câu có đáp án

- Không có.

## Sáu câu thiếu căn cứ

- **U01**: Nêu ID 106559; nguồn không có trong bộ chính thức (đã ghi nhận lỗi 404), không được thay bằng văn bản gần chủ đề. (`primary_explicit_source_not_found_in_retrieved_evidence`).
- **U02**: Nêu ID 106467; nguồn không có trong bộ chính thức (đã ghi nhận lỗi 404), không được thay bằng văn bản gần chủ đề. (`primary_explicit_source_not_found_in_retrieved_evidence`).
- **U03**: Hỏi ngoại lệ DMCA của Hoa Kỳ; corpus này chỉ chứa văn bản chính thức Việt Nam. (`foreign_jurisdiction_outside_corpus, retrieved_evidence_below_anchor_coverage_floor`).
- **U04**: Khẳng định phổ quát rằng mọi huấn luyện AI trên dữ liệu công khai đều xâm phạm; top 5 có nội dung sở hữu trí tuệ liên quan nhưng không có một đoạn trực tiếp chứng minh đủ chủ thể và vị ngữ. (`universal_claim_lacks_direct_textual_support, retrieved_evidence_below_anchor_coverage_floor`).
- **U05**: Nêu Nghị định 99/2099/NĐ-CP, nằm ngoài mốc corpus 2026-12-13 và không có nguồn khớp. (`requested_year_after_corpus_snapshot`).
- **U06**: Hỏi nghĩa vụ từ sửa đổi năm 2027, sau mốc corpus 2026-12-13. (`requested_year_after_corpus_snapshot`).

## Kết quả cổng được chọn

- Từ chối đúng `6/6`; từ chối nhầm `0/30`.
- 30/30 câu có đáp án qua cổng; giữ `22/30` câu có điều khoản đúng trong top 5 (baseline `22/30`).
- Không có câu có đáp án bị từ chối nhầm trong replay; cả 6 trường hợp từ chối là câu thiếu căn cứ.
- Câu bị từ chối không trả kết quả/citation; thông báo: “Chưa đủ căn cứ trong kho tri thức hiện tại… Hãy thu hẹp câu hỏi hoặc bổ sung văn bản cần tra cứu.”
- Cổng được nối ở `src/database/vbpl_hybrid_search.py::search_vbpl_chunks_with_gate`; phần SQL/Supabase không thay đổi. Số hiệu rõ ràng truy vấn pool tối đa 100; các câu khác kiểm tra pool định hiển thị.
- Giới hạn: report giai đoạn 5 không lưu `semantic_score`, `keyword_score` hay điểm RRF; do đó đây không phải hiệu chuẩn similarity/gap. Gate dùng identity/scope và anchor coverage quan sát trực tiếp trên đoạn chứng cứ. Các câu hỏi vẫn tự soạn; cần hiệu chuẩn lại với benchmark nhóm xác nhận.
- Kho dữ liệu thật không bị ghi; không có văn bản backlog trong đánh giá gốc. Chưa chạy lại ONNX/RPC trực tiếp do máy dưới ngưỡng RAM an toàn lúc bắt đầu (1.56 GB trống).

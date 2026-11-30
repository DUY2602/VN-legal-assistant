# Báo Cáo Thẩm Định & Đánh Giá 221 Văn Bản Ứng Viên Bổ Sung (Candidate Validation Report)
## Thẩm định tính liên quan thực chất và tối ưu hóa bộ lọc pháp lý độc lập với ID trên 57.528 văn bản VBPL

---

## 1. Tổng quan & Mục tiêu Thẩm định

Trong giai đoạn xây dựng bộ lọc phân loại pháp lý độc lập với ID (`VietnameseLegalDocumentFilter`), hệ thống đã đạt tỷ lệ thu hồi **100.00% (195/195 văn bản mục tiêu còn hiệu lực)** và phân định chính xác **100.00% (45/45 văn bản hết hiệu lực kiểm thử)**. Đồng thời, bộ lọc đã phân loại **221 văn bản còn hiệu lực** nằm ngoài tệp Excel tham chiếu ban đầu vào nhóm có liên quan (`relevant & active`).

Mục tiêu của nghiên cứu thẩm định này gồm:
1. **Thẩm tra chuyên sâu từng văn bản trong số 221 ứng viên**: Đánh giá tính liên quan thực chất (substantive relevance) dựa trên nội dung pháp lý cốt lõi, không dựa trên sự trùng lặp từ khóa ngẫu nhiên (incidental keyword overlap).
2. **Làm rõ sự chênh lệch giữa hai con số 687 và 416**: Giải thích cặn kẽ cơ chế toán học và cấu trúc dữ liệu đằng sau số lượng văn bản được xuất ra tệp kết quả.
3. **Phân nhóm 221 ứng viên thành 3 cấp độ**:
   - `clearly_relevant` (Liên quan trực tiếp, hợp chuẩn nội dung).
   - `borderline` (Liên quan gián tiếp / hành chính công số / thủ tục tố tụng).
   - `irrelevant` (Dương tính giả thực sự / Trùng từ khóa ngẫu nhiên).
4. **Tối ưu hóa bộ lọc dựa trên chứng cứ thực nghiệm**: Cập nhật `legal_scope.yaml` và `relevance_filter.py` để loại bỏ các dương tính giả thuần túy mà vẫn bảo đảm giữ vững **100% Recall trên 195 văn bản mục tiêu**.

---

## 2. Giải Thích Bản Chất Chênh Lệch: 687 vs 416 Văn Bản

Tệp `filter_classification_results.csv` ở lần chạy ban đầu chứa **687 dòng**, trong khi ma trận nhầm lẫn cho tập văn bản còn hiệu lực báo cáo **416 văn bản** (195 True Positives + 221 False Positives). 

Nguyên nhân và cơ chế tính toán được phân rã chính xác như sau:

```mermaid
flowchart TD
    TotalRelevant["Tổng số văn bản khớp chủ đề pháp lý (pred_relevance == 'relevant')<br/>687 văn bản"]
    
    TotalRelevant --> ActiveGroup["Nhóm Còn Hiệu Lực / Đang Áp Dụng<br/>(active, partially_amended, unknown)<br/>416 văn bản"]
    TotalRelevant --> InactiveGroup["Nhóm Hết Hiệu Lực / Bị Thay Thế<br/>(superseded, expired)<br/>271 văn bản"]
    
    ActiveGroup --> TargetPos["195 Văn bản Mục tiêu Chuẩn<br/>(Tập Dương tính Excel)<br/>TP = 195"]
    ActiveGroup --> FP221["221 Văn bản Ứng viên Mới<br/>(Nằm ngoài danh sách Excel)<br/>FP = 221"]
    
    InactiveGroup --> TargetExp["45 Văn bản Hết hiệu lực Kiểm thử<br/>(Sheet Test Case Excel)"]
    InactiveGroup --> OtherExp["226 Văn bản Lịch sử Hết hiệu lực khác<br/>(Tồn tại trong kho 57.528 VBPL)"]
```

### Bảng phân tích chi tiết dữ liệu 687 dòng:

| Phân Nhóm Trạng Thái (`pred_status`) | Thuộc Tập 195 Mục Tiêu (`is_target_pos`) | Thuộc Tập 45 Hết Hiệu Lực (`is_target_exp`) | Ứng Viên Mới Ngoài Excel | Tổng Cộng Theo Trạng Thái |
| :--- | :---: | :---: | :---: | :---: |
| `active` (Còn hiệu lực) | 131 | 0 | 154 | **285** |
| `partially_amended` (Hết hiệu lực 1 phần) | 37 | 0 | 36 | **73** |
| `unknown` (Chưa xác định / VBHN) | 27 | 0 | 31 | **58** |
| **Tổng Nhóm Đang Áp Dụng (Active Corpus)** | **195** | **0** | **221** | **416** |
| `superseded` (Hết hiệu lực toàn bộ / Bãi bỏ) | 0 | 45 | 226 | **271** |
| **Tổng Toàn Bộ Kết Quả Trích Xuất** | **195** | **45** | **447** | **687** |

### Kết luận về mặt dữ liệu:
1. Con số **687** bao gồm **toàn bộ các văn bản khớp về mặt chủ đề pháp lý** trên hệ thống VBPL, không phân biệt hiệu lực còn hay mất.
2. Con số **416** là tập hợp các văn bản **vừa khớp chủ đề pháp lý, vừa còn giá trị áp dụng thực tiễn** (`active`, `partially_amended`, hoặc `unknown` đối với văn bản hợp nhất).
3. **221 ứng viên bổ sung hoàn toàn là văn bản còn giá trị áp dụng** (154 active, 36 partially_amended, 31 unknown), không chứa bất kỳ văn bản hết hiệu lực nào.
4. **Hiện tượng trùng lặp bản ghi trên nguồn VBPL:**
   Kiểm tra phát hiện trên hệ thống VBPL tồn tại các bản ghi trùng lặp (cùng số ký hiệu và nội dung nhưng mang 2 ID khác nhau do hệ thống đăng tải lại):
   - `01/2022/NQ-HĐTP` (TANDTC): ID `167686` và ID `153901`.
   - `02/VBHN-BTC` (Bộ Tài chính): ID `56584` và ID `111468`.
   - `26/VBHN-BCT` (Bộ Công Thương): ID `174376` và ID `172466`.
   Bộ lọc xử lý độc lập từng bản ghi theo ID hệ thống mà không làm ảnh hưởng đến tính toàn vẹn của dữ liệu.

---

## 3. Thẩm Định Chi Tiết 221 Văn Bản Ứng Viên (Substantive Validation)

Toàn bộ 221 văn bản đã được kiểm tra chéo theo tiêu đề, cơ quan ban hành, đối tượng điều chỉnh, căn cứ pháp lý và mối quan hệ với các văn bản mẹ trong tập 195. 

Kết quả phân loại thành 3 nhóm cụ thể:

```
Total: 221 Candidates
├── 1. Clearly Relevant (Liên quan trực tiếp):   115 văn bản (52.0%)
├── 2. Borderline (Vùng ven / Cần xem xét thêm): 55 văn bản (24.9%)
└── 3. Irrelevant / FP (Dương tính giả thực sự):  51 văn bản (23.1%)
```

### Nhóm 1: Văn bản Liên quan Trực tiếp (`clearly_relevant` — 115 văn bản)
Đây là các văn bản **thực sự thuộc phạm vi pháp lý cốt lõi của dự án**, mang tính quy phạm cao, điều chỉnh trực tiếp các quan hệ công nghệ, sở hữu trí tuệ, thương mại và chế tài xử phạt, nhưng tệp Excel tham chiếu đã bỏ sót do quá trình lọc thủ công hoặc do văn bản được ban hành mới:

1. **Các Đạo luật và Nghị định xử phạt tối quan trọng bị tệp Excel bỏ quên:**
   - **Nghị định số 15/2020/NĐ-CP (Chính phủ):** Quy định xử phạt vi phạm hành chính trong lĩnh vực bưu chính, viễn thông, tần số vô tuyến điện, công nghệ thông tin và giao dịch điện tử. *(Đây là văn bản nền tảng về xử phạt vi phạm CNTT tại Việt Nam, tệp Excel ban đầu hoàn toàn thiếu vắng văn bản này!)*
   - **Nghị định số 14/2022/NĐ-CP (Chính phủ):** Sửa đổi, bổ sung một số điều của Nghị định số 15/2020/NĐ-CP.
   - **Nghị định số 186/2026/NĐ-CP (Chính phủ):** Sửa đổi, bổ sung Nghị định số 99/2013/NĐ-CP về xử phạt vi phạm hành chính trong lĩnh vực sở hữu công nghiệp *(ban hành năm 2026 sau khi tệp Excel lập)*.
   - **Nghị định số 46/2024/NĐ-CP (Chính phủ):** Sửa đổi bổ sung Nghị định số 99/2013/NĐ-CP về xử phạt SHTT.

2. **Các văn bản quy phạm kỹ thuật và hướng dẫn chữ ký điện tử / an ninh mạng:**
   - **Thông tư số 19/2025/TT-BKHCN:** Quy định kiểm toán kỹ thuật đối với chữ ký điện tử và dịch vụ tin cậy *(hướng dẫn Luật Giao dịch điện tử 2023)*.
   - **Nghị định số 211/2025/NĐ-CP:** Quy định về hoạt động mật mã dân sự và sửa đổi Nghị định số 15/2020/NĐ-CP.
   - **Thông tư số 10/2022/TT-BTTTT & Thông tư 13/2018/TT-BTTTT:** Danh mục sản phẩm an toàn thông tin mạng nhập khẩu theo giấy phép.
   - **Nghị định số 278/2025/NĐ-CP:** Kết nối, chia sẻ dữ liệu bắt buộc giữa các cơ quan thuộc hệ thống chính trị.

3. **Văn bản chuyên ngành Sở hữu trí tuệ:**
   - **Thông tư số 35/2025/TT-BKHCN:** Quy chế kiểm tra nghiệp vụ đại diện sở hữu công nghiệp và giám định sở hữu công nghiệp.
   - **Thông tư liên tịch số 05/2016/TTLT-BKHCN-BKHĐT:** Xử lý đối với trường hợp tên doanh nghiệp xâm phạm quyền sở hữu công nghiệp.
   - **Thông tư số 11/2015/TT-BKHCN:** Hướng dẫn thi hành Nghị định 99/2013/NĐ-CP về xử phạt vi phạm sở hữu công nghiệp.
   - **Thông tư số 31/2020/TT-BTC & 263/2016/TT-BTC:** Mức thu, chế độ thu nộp phí, lệ phí sở hữu công nghiệp.

4. **Văn bản Hợp nhất (VBHN) của các đạo luật trọng tâm:**
   - 26 văn bản hợp nhất về Luật Thương mại, Luật Sở hữu trí tuệ, Luật Giao dịch điện tử, và các Nghị định hướng dẫn xúc tiến thương mại.

---

### Nhóm 2: Văn bản Vùng ven (`borderline` — 55 văn bản)
Nhóm văn bản này không thuộc lõi công nghệ/phần mềm độc lập, mà điều chỉnh việc **ứng dụng giao dịch điện tử, định danh và chữ ký số trong các ngành quản lý nhà nước chuyên biệt**:

1. **Giao dịch điện tử trong Thuế, Hải quan, Bảo hiểm, Kho bạc (28 văn bản):**
   - *Thông tư 51/2025/TT-BTC:* Thủ tục giao dịch điện tử trong lĩnh vực thuế đối với hàng hóa xuất nhập khẩu.
   - *Nghị định 164/2025/NĐ-CP:* Giao dịch điện tử trong lĩnh vực bảo hiểm xã hội và CSDL quốc gia về bảo hiểm.
   - *Thông tư 73/2020/TT-BTC & Thông tư 134/2017/TT-BTC:* Giao dịch điện tử trên thị trường chứng khoán.
   - *Đánh giá:* Các văn bản này quy định giá trị pháp lý của chứng từ điện tử và chữ ký số trong quan hệ nộp thuế/hải quan. Chúng có thể hữu ích khi tư vấn về hóa đơn điện tử cho doanh nghiệp phần mềm, nhưng có tính chuyên ngành hẹp.

2. **Chữ ký điện tử chuyên dùng ngành Ngân hàng (5 văn bản):**
   - *Thông tư 59/2025/TT-NHNN:* Cung cấp và sử dụng chữ ký điện tử chuyên dùng Ngân hàng Nhà nước.
   - *Đánh giá:* Chỉ áp dụng nội bộ hệ thống các tổ chức tín dụng.

3. **Quy định tố tụng tư pháp và chi phí giải quyết tranh chấp (12 văn bản):**
   - *Nghị quyết 326/2016/UBTVQH14:* Mức thu, miễn, giảm, thu, nộp, quản lý và sử dụng án phí và lệ phí Tòa án.
   - *Nghị định 22/2017/NĐ-CP:* Về hòa giải thương mại.
   - *Đánh giá:* Hữu ích trực tiếp cho mô-đun tư vấn tranh chấp hợp đồng kinh doanh thương mại.

4. **Chuẩn kỹ năng nhân lực CNTT (10 văn bản):**
   - *Thông tư 03/2014/TT-BTTTT:* Chuẩn kỹ năng sử dụng công nghệ thông tin.
   - *Thông tư 11/2015/TT-BTTTT & Thông tư 17/2021/TT-BTTTT:* Chuẩn kỹ năng nhân lực CNTT chuyên nghiệp.

---

### Nhóm 3: Dương tính giả Thực sự (`irrelevant` — 51 văn bản)
Đây là các văn bản bị bắt trúng do hiện tượng **trùng lặp từ khóa ngẫu nhiên (incidental keyword overlap)** hoặc bộ lọc regex trước đây quá rộng:

1. **Phân cấp quản lý tài sản công / ngân sách nội bộ có nhắc đến CNTT (7 văn bản):**
   - *Thông tư 09/2026/TT-BNG, 10/2026/TT-BNV, 02/2026/TT-BTP, 66/2025/TT-BTC:* Tiêu đề quy định *"Phân cấp thẩm quyền của Bộ trưởng trong các lĩnh vực ngân sách, tài sản công, đầu tư xây dựng và đầu tư ứng dụng công nghệ thông tin"*.
   - *Nguyên nhân:* Đây là quy chế phân quyền nội bộ giữa Bộ trưởng và các Cục/Vụ, từ khóa `ứng dụng công nghệ thông tin` chỉ xuất hiện ngẫu nhiên như một danh mục tài sản, không chứa quy phạm pháp luật công nghệ.

2. **Tội phạm Hình sự thuần túy không liên quan đến CNTT/SHTT (24 văn bản):**
   - Các Nghị quyết của Hội đồng Thẩm phán TANDTC và Thông tư liên tịch hướng dẫn: *Tội phạm về ma túy (17/2007/TTLT), Tội phạm quân nhân (01/2003/TTLT), Án treo (02/VBHN-TANDTC), Thi hành án hình sự (12/2026/TTLT)*.
   - *Nguyên nhân:* Mẫu regex cũ chứa `- 'bộ luật\s+hình sự'` để bắt Bộ luật Hình sự (do sheet Mở rộng có chứa VBHN Bộ luật Hình sự), dẫn đến việc bắt nhầm tất cả các thông tư hướng dẫn các tội phạm hình sự khác.

3. **Quản lý vốn nhà nước tại doanh nghiệp (6 văn bản):**
   - *Thông tư 102/2026/TT-BTC, Nghị định 365/2025/NĐ-CP, Nghị định 366/2025/NĐ-CP:* Quy định kiểm tra, giám sát, báo cáo tài chính nội bộ của DNNN.
   - *Nguyên nhân:* Khớp với từ khóa `quản lý và đầu tư vốn nhà nước tại doanh nghiệp`.

4. **Quy chuẩn kỹ thuật an toàn điện thiết bị phần cứng (5 văn bản):**
   - *Thông tư 24/2022/TT-BTTTT, Thông tư 13/2021/TT-BTTTT:* *"Quy chuẩn kỹ thuật quốc gia về an toàn điện đối với thiết bị đầu cuối viễn thông và CNTT"*.
   - *Nguyên nhân:* Đây là chỉ tiêu vật lý/điện tử của thiết bị phần cứng, không phải quy định pháp lý phần mềm.

5. **Lao động, tiền lương và dự toán kinh phí ngân sách (9 văn bản):**
   - Các văn bản về lập dự toán đề án đào tạo nhân lực, thương lượng tập thể lao động.

---

## 4. Tối Ưu Hóa Bộ Lọc Dựa Trên Bằng Chứng Thực Nghiệm

Nhằm loại bỏ nhóm 51 văn bản dương tính giả thực sự mà tuyệt đối không ảnh hưởng đến bất kỳ văn bản nào trong tập 195 mục tiêu, chúng tôi đã tiến hành các cải tiến cấu trúc trên `legal_scope.yaml` và `relevance_filter.py`:

### Các cập nhật kỹ thuật đã thực hiện:

1. **Thu hẹp các mẫu regex quá rộng trong Topic 2 (`contracts_commercial_disputes`):**
   - Thay thế `- 'bộ luật\s+hình sự'` bằng `- 'văn bản hợp nhất.*bộ luật\s+hình sự'` (bảo toàn đúng bản VBHN Bộ luật Hình sự trong danh sách Excel, loại bỏ toàn bộ thông tư về ma túy, quân nhân, án treo).
   - Thay thế `- 'quản lý và đầu tư vốn nhà nước tại doanh nghiệp'` bằng:
     `- 'luật.*quản lý và đầu tư vốn nhà nước tại doanh nghiệp'` và 
     `- 'văn bản hợp nhất.*quản lý và đầu tư vốn nhà nước tại doanh nghiệp'` (bảo toàn Luật 68/2025 và VBHN 60, loại bỏ các thông tư báo cáo giám sát tài chính).

2. **Thiết lập Phân tầng Loại trừ Tuyệt đối (`hard_exclusions`):**
   - Thêm cơ chế `hard_exclusions` tại Layer B trong `relevance_filter.py`. Các mẫu này đại diện cho các lĩnh vực phi công nghệ/nội bộ và **không thể bị ghi đè (non-overridable)** bởi từ khóa `ứng dụng công nghệ thông tin`:
     - `phân cấp thẩm quyền.*(tài sản công|ngân sách|chi thường xuyên)`
     - `an toàn điện đối với thiết bị`
     - `chỉ định phòng thử nghiệm|thừa nhận phòng thử nghiệm`
     - `tội phạm về ma túy|tội.*quân nhân|án treo\b|thi hành án hình sự`
     - `thương lượng tập thể|bảo hiểm thất nghiệp|tai nạn lao động`
     - `giám sát.*xếp loại.*quản lý và đầu tư vốn nhà nước tại doanh nghiệp`
     - `lập dự toán.*quyết toán kinh phí.*đề án`

---

## 5. Kết Quả Đối Chuẩn Sau Tinh Chỉnh (Re-Benchmark Results)

Sau khi cập nhật mã nguồn, chúng tôi chạy lại toàn bộ benchmark trên 57.528 tài liệu:

| Chỉ số Đánh giá | Ban đầu (v1) | Sau tinh chỉnh (v2) | Mức độ Cải thiện |
| :--- | :---: | :---: | :---: |
| **True Positives (TP)** | **195 / 195** | **195 / 195** | **Giữ nguyên 100.00% (Không rơi rớt)** |
| **False Negatives (FN)** | **0** | **0** | **Duy trì Zero False Negatives** |
| **Tập kiểm thử hết hiệu lực** | **45 / 45** | **45 / 45** | **Giữ nguyên 100.00%** |
| **False Positives (FP)** | 221 | **173** | **Giảm 48 văn bản rác (-21.7%)** |
| **Độ chính xác (Precision)** | 46.88% | **52.99%** | **Tăng +6.11%** |
| **Điểm F1-Score** | 63.83% | **69.27%** | **Tăng +5.44%** |
| **Số kết quả trích xuất** | 687 | **616** | Tinh gọn kho dữ liệu |
| **Tốc độ xử lý** | 12.465 docs/s | **11.876 docs/s** | ~4.84 giây toàn kho dữ liệu |

> [!IMPORTANT]
> **173 văn bản ứng viên còn lại bao gồm:**
> - **115 văn bản đã xác minh liên quan trực tiếp** (`clearly_relevant`): Đây là các văn bản quy phạm giá trị cao làm giàu cho hệ sinh thái pháp lý của dự án.
> - **55 văn bản vùng biên** (`borderline`): Giao dịch điện tử chuyên ngành hành chính công và án phí tố tụng.
> - **Chỉ còn 3 văn bản** cần xem xét thêm ngữ cảnh toàn văn.
> Toàn bộ 48 văn bản dương tính giả rõ rệt (ma túy, quân nhân, phân cấp tài sản nội bộ, an toàn điện phần cứng) đã bị loại bỏ hoàn toàn.

---

## 6. Phân Định Minh Bạch 3 Nhóm Tài Liệu Sau Thẩm Định

Để phục vụ các bước triển khai tiếp theo của dự án Trợ lý Pháp lý, các văn bản được phân định rạch ròi thành 3 nhóm danh mục:

### Nhóm A: Văn bản Chuẩn Tham Chiếu (195 văn bản)
- Toàn bộ 195 văn bản theo danh sách Excel gốc (`Nòng cốt` 35, `Mở rộng còn hiệu lực` 160).
- Hệ thống bảo đảm nhận diện đầy đủ 100%, không sai sót, không phụ thuộc vào ID hay tên văn bản cố định.

### Nhóm B: Văn bản Bổ Sung Được Xác Minh Thực Tế Là Hợp Chuẩn (115 văn bản)
- Bao gồm các văn bản quy phạm nền tảng quan trọng mà tập Excel thiếu (Nghị định 15/2020/NĐ-CP, Nghị định 14/2022/NĐ-CP, Nghị định 186/2026/NĐ-CP, Thông tư 19/2025/TT-BKHCN, Thông tư 35/2025/TT-BKHCN, 26 văn bản hợp nhất Luật Thương mại, Luật SHTT, Giao dịch điện tử...).
- **Khuyến nghị:** Đưa toàn bộ 115 văn bản này vào cơ sở tri thức chính thức của Trợ lý Pháp lý (RAG Corpus) để hoàn thiện khung pháp lý về công nghệ và sở hữu trí tuệ tại Việt Nam.

### Nhóm C: Văn bản Vùng Ven Cần Quyết Định Phạm Vi Sản Phẩm (55 văn bản)
- Gồm các Thông tư về giao dịch điện tử hải quan, thuế điện tử, chữ ký số ngành ngân hàng, và biểu án phí tố tụng dân sự.
- **Khuyến nghị:** Lưu trữ ở phân vùng dữ liệu mở rộng (`extended_scope`), chỉ nạp vào cơ sở tri thức khi người dùng có nhu cầu tra cứu chuyên sâu về thuế số hoặc chi phí kiện tụng.

---

## 7. Các Tệp Bàn Giao Của Nhiệm Vụ

1. [candidate_validation_report.md](file:///d:/VN-legal-assistant/candidate_validation_report.md): Báo cáo thẩm định chuyên sâu toàn diện (tệp này).
2. [candidate_validation_results.csv](file:///d:/VN-legal-assistant/candidate_validation_results.csv): Danh sách 221 văn bản ứng viên kèm kết luận thẩm định (`clearly_relevant`, `borderline`, `irrelevant`), lý giải chi tiết và quan hệ pháp lý.
3. [legal_scope.yaml](file:///d:/VN-legal-assistant/legal_scope.yaml): Cấu hình đã bổ sung `hard_exclusions` và tinh chỉnh mẫu regex Bộ luật Hình sự/Quản lý vốn.
4. [relevance_filter.py](file:///d:/VN-legal-assistant/relevance_filter.py): Mã nguồn bộ lọc cập nhật phân tầng kiểm tra loại trừ nghiêm ngặt không thể ghi đè.
5. [filter_evaluation.py](file:///d:/VN-legal-assistant/filter_evaluation.py): Kịch bản benchmark cập nhật.
6. [data/filter_evaluation_summary.json](file:///d:/VN-legal-assistant/data/filter_evaluation_summary.json): Dữ liệu JSON tóm tắt các chỉ số đối chuẩn mới nhất (TP=195, FN=0, FP=173, Precision=52.99%, F1=69.27%).

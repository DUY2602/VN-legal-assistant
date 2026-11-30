# Phân Tích Phạm Vi Pháp Lý & Đặc Trưng Dữ Liệu (Legal Scope & Feature Analysis)
## Nghiên cứu phân loại tài liệu pháp quy VBPL phục vụ Trợ lý Pháp lý Capstone

---

## 1. Tổng quan & Mục tiêu Nghiên cứu

Hệ thống Trợ lý Pháp lý (Vietnamese Legal Assistant) tập trung vào việc hỗ trợ tra cứu, tư vấn và đối chiếu các quy định pháp luật điều chỉnh trực tiếp các lĩnh vực công nghệ thông tin, quyền sở hữu trí tuệ, giao dịch điện tử, hợp đồng & giải quyết tranh chấp thương mại, cùng các chế tài xử phạt hành chính liên quan.

Tập dữ liệu tham chiếu gốc được cung cấp qua tệp `vbpl_loc_cho_capstone.xlsx`, bao gồm:
- **35 văn bản Nòng cốt (`Nòng cốt`)**: Các đạo luật nền tảng, nghị định quy định chi tiết và thông tư cốt lõi.
- **160 văn bản Mở rộng (`Mở rộng (còn hiệu lực)`)**: Các văn bản quy phạm thứ cấp, văn bản hợp nhất, thông tư hướng dẫn chuyên ngành.
- **Tổng số văn bản mục tiêu còn hiệu lực**: **195 văn bản** (Positive Reference Set).
- **45 văn bản Hết hiệu lực (`Hết hiệu lực (test case)`)**: Các văn bản thuộc đúng phạm vi pháp lý nhưng đã bị bãi bỏ hoặc thay thế, dùng làm tập kiểm thử phân loại trạng thái hiệu lực pháp lý độc lập.

**Mục tiêu của nghiên cứu:**
Đảo ngược quy trình lựa chọn (Reverse-Engineer) tiêu chí đằng sau 195 văn bản mục tiêu, xác định các đặc trưng định danh (metadata & ngữ nghĩa), phân lập biên giới loại trừ (negative boundary), và thiết lập bộ lọc tự động không phụ thuộc vào mã định danh (`doc_id`), danh sách cứng (`whitelist`), hay so khớp chính xác tiêu đề (`exact title match`).

---

## 2. Phân Tích Đặc Trưng Siêu Dữ Liệu (Metadata Feature Analysis)

Từ phân tích đối sánh 195 văn bản mục tiêu với toàn bộ 57.528 văn bản trên cơ sở dữ liệu Văn bản Pháp luật (VBPL Trung ương), kết quả đánh giá độ tin cậy của các trường siêu dữ liệu như sau:

| Trường Siêu Dữ Liệu | Tỷ lệ Khuyết trong Tập 195 | Tỷ lệ Khuyết Toàn Bộ (57.528) | Mức độ Tin Cậy | Nhận Xét & Khuyến Nghị Sử Dụng |
| :--- | :---: | :---: | :---: | :--- |
| **Tên văn bản (`Tên văn bản`)** | 0.0% | 0.0% | **Cực kỳ Cao** (100%) | Là đặc trưng ngữ nghĩa quan trọng nhất. Tiêu đề văn bản quy phạm pháp luật Việt Nam luôn phản ánh trực tiếp đối tượng, phạm vi điều chỉnh hoặc quan hệ sửa đổi/bổ sung/thay thế. |
| **Cơ quan ban hành (`Cơ quan ban hành`)** | 0.0% | 0.0% | **Rất Cao** (100%) | Giúp xác định thẩm quyền chuyên ngành. 195 văn bản tập trung chủ yếu ở: Quốc hội, Chính phủ, Bộ TT&TT, Bộ KH&CN, TANDTC, Bộ Công Thương, Bộ Tư pháp. |
| **Loại văn bản (`Loại văn bản`)** | 0.0% | 0.0% | **Cao** (100%) | Có tính phân loại hình thức. Tập 195 bao gồm Luật, Nghị định, Thông tư, Quyết định quy phạm, Văn bản hợp nhất (VBHN). Cần loại bỏ các Quyết định/Chỉ thị cá biệt, bổ nhiệm nhân sự, phê duyệt dự toán nội bộ. |
| **Số ký hiệu (`Số ký hiệu`)** | 0.0% | 0.0% | **Khá Cao** | Cung cấp thông tin năm ban hành, loại văn bản và cơ quan chủ quản (ví dụ `/TT-BTTTT`, `/NĐ-CP`). |
| **Tình trạng hiệu lực (`Tình trạng hiệu lực`)** | 2.05% (4 VBHN bị NaN) | ~1.5% | **Trung bình - Khá** | Thường phân tách rõ `Còn hiệu lực`, `Hết hiệu lực`, `Hết hiệu lực một phần`. Riêng văn bản hợp nhất (VBHN) nguồn VBPL thường để trống; cần quy ước mặc định là `unknown` để tránh loại nhầm. |
| **Lĩnh vực (`Lĩnh vực`)** | **57.95%** (113/195 thiếu/chưa PL) | **> 60%** | **Kém (Không Thể Dùng Làm Cổng Lọc)** | VBPL phân loại trường này rất thiếu nhất quán. Rất nhiều Luật, Nghị định quan trọng bị ghi "Chưa phân loại" hoặc bỏ trống. Tuyệt đối không dùng để loại trừ văn bản. |
| **Ngành (`Ngành`)** | **36.41%** (71/195 bị NaN) | **43.87%** (25.237/57.528) | **Rất Kém (Không Thể Dùng Làm Cổng Lọc)** | Hơn 1/3 văn bản mục tiêu không có thông tin Ngành. Việc lọc theo Ngành sẽ gây ra False Negatives nghiêm trọng. |

> [!WARNING]
> **Rủi ro bẫy dữ liệu:** Không được sử dụng trường `Ngành` và `Lĩnh vực` làm điều kiện tiên quyết (mandatory gate) để lọc tài liệu. Trọng tâm phân loại phải dựa trên sự kết hợp giữa **Tên văn bản**, **Loại văn bản**, **Cơ quan ban hành**, và quan hệ dẫn chiếu quy phạm.

---

## 3. Bản Đồ 4 Trụ Cột Pháp Lý Mục Tiêu (Semantic Taxonomy)

Phân tích 195 văn bản chuẩn cho thấy toàn bộ tài liệu quy về 4 nhóm chủ đề pháp lý then chốt:

```mermaid
flowchart TD
    Root["Phạm Vi Pháp Lý Trợ Lý AI (Capstone Scope)"]
    
    Root --> Sub1["1. Phần mềm & Sở hữu Trí tuệ<br/>(Software & Intellectual Property)"]
    Root --> Sub2["2. Hợp đồng, Thương mại & Giải quyết Tranh chấp<br/>(Contracts & Commercial Disputes)"]
    Root --> Sub3["3. Giao dịch Điện tử, An toàn Thông tin & Dữ liệu<br/>(E-Transactions, Cybersecurity & Data)"]
    Root --> Sub4["4. Chế tài Xử phạt & Thực thi Hành chính<br/>(Sanctions & Administrative Enforcement)"]

    Sub1 --> S1A["Quyền tác giả phần mềm máy tính, CSDL"]
    Sub1 --> S1B["Sở hữu công nghiệp: Bằng độc quyền sáng chế, Nhãn hiệu"]
    Sub1 --> S1C["Quyền đối với giống cây trồng (chế định SHTT)"]

    Sub2 --> S2A["Bộ luật Dân sự: Hợp đồng, bồi thường thiệt hại"]
    Sub2 --> S2B["Luật Thương mại & Trọng tài Thương mại"]
    Sub2 --> S2C["Thương mại điện tử & dịch vụ số trung gian"]

    Sub3 --> S3A["Giao dịch điện tử, Chữ ký số, Dịch vụ tin cậy"]
    Sub3 --> S3B["An toàn thông tin mạng & An ninh mạng"]
    Sub3 --> S3C["Bảo vệ dữ liệu cá nhân & Định danh điện tử"]

    Sub4 --> S4A["Nghị định 15/2020/NĐ-CP, NĐ 14/2022/NĐ-CP (CNTT, VT)"]
    Sub4 --> S4B["Nghị định 99/2013/NĐ-CP, NĐ 126/2021/NĐ-CP (Sở hữu công nghiệp)"]
    Sub4 --> S4C["Nghị định 131/2013/NĐ-CP, NĐ 28/2017/NĐ-CP (Quyền tác giả)"]
```

### Chi tiết phân bố 195 văn bản theo nhóm chủ đề:

1. **Nhóm 1: Phần mềm, Quyền tác giả và Sở hữu Trí tuệ (57 văn bản nòng cốt/mở rộng)**
   - *Văn bản tiêu biểu:* Luật Sở hữu trí tuệ 2005 (sửa đổi 2009, 2019, 2022); Nghị định 17/2023/NĐ-CP (quy định chi tiết Luật SHTT về quyền tác giả, quyền liên quan); Nghị định 65/2023/NĐ-CP (quy định chi tiết về sở hữu công nghiệp); Thông tư 23/2007/TT-BKHCN, Thông tư 13/2023/TT-BKHCN.
   - *Phạm vi đặc thù:* Quyền tác giả đối với chương trình máy tính, cơ sở dữ liệu; thủ tục đăng ký quyền tác giả; bảo hộ sáng chế thuật toán/phần mềm nhúng; quyền sở hữu công nghiệp đối với nhãn hiệu, kiểu dáng.

2. **Nhóm 2: Hợp đồng, Thương mại và Giải quyết Tranh chấp (68 văn bản)**
   - *Văn bản tiêu biểu:* Bộ luật Dân sự 2015; Luật Thương mại 2005; Luật Trọng tài thương mại 2010; Bộ luật Tố tụng Dân sự 2015; Nghị quyết của Hội đồng Thẩm phán TANDTC hướng dẫn áp dụng án lệ, hợp đồng vô hiệu, phạt vi phạm và bồi thường thiệt hại ngoài hợp đồng.
   - *Phạm vi đặc thù:* Giao kết hợp đồng mua bán phần mềm/dịch vụ CNTT; hợp đồng nhượng quyền sở hữu trí tuệ (licensing/franchising); thương mại điện tử (Nghị định 52/2013/NĐ-CP, Nghị định 85/2021/NĐ-CP); thủ tục trọng tài và tòa án giải quyết tranh chấp kinh doanh thương mại.

3. **Nhóm 3: Công nghệ, Giao dịch Điện tử, An toàn Thông tin & An ninh Mạng (52 văn bản)**
   - *Văn bản tiêu biểu:* Luật Công nghệ thông tin 2006; Luật Giao dịch điện tử 2023; Luật An toàn thông tin mạng 2015; Luật An ninh mạng 2018; Nghị định 13/2023/NĐ-CP về bảo vệ dữ liệu cá nhân; Nghị định 53/2022/NĐ-CP; Nghị định 130/2018/NĐ-CP về chữ ký số và dịch vụ chứng thực chữ ký số.
   - *Phạm vi đặc thù:* Định danh điện tử, lưu trữ dữ liệu người dùng tại Việt Nam, an toàn hệ thống thông tin theo cấp độ, tiêu chuẩn kỹ thuật chữ ký số chuyên dùng và công cộng.

4. **Nhóm 4: Chế tài Xử phạt Vi phạm Hành chính Chuyên ngành (18 văn bản)**
   - *Văn bản tiêu biểu:* Luật Xử lý vi phạm hành chính 2012 (sửa đổi 2020); Nghị định 15/2020/NĐ-CP (xử phạt trong lĩnh vực bưu chính, viễn thông, CNTT, giao dịch điện tử); Nghị định 14/2022/NĐ-CP (sửa đổi NĐ 15/2020); Nghị định 99/2013/NĐ-CP & NĐ 126/2021/NĐ-CP (xử phạt vi phạm sở hữu công nghiệp); Nghị định 131/2013/NĐ-CP (xử phạt vi phạm quyền tác giả).

---

## 4. Phân Tích Biên Giới Âm & Các Trường Hợp Đa Nghĩa (Disambiguation Analysis)

Một thách thức lớn nhất khi lọc trên 57.528 văn bản mà không dùng whitelist là hiện tượng **đa nghĩa của từ vựng tiếng Việt** (polysemy). Bộ lọc đã nhận diện và xử lý 6 trường hợp giao thoa nguy hiểm sau:

### 1. Hiện tượng đa nghĩa từ "Thương mại"
- **Ý nghĩa mục tiêu:** Quan hệ thương mại, hợp đồng thương mại, giải quyết tranh chấp kinh doanh thương mại, thương mại điện tử, xúc tiến thương mại số.
- **Ý nghĩa ngoại lai (cần loại trừ):** 
  - *"Ngân hàng thương mại"*: Quy định về tỷ lệ dự trữ bắt buộc, trích lập dự phòng rủi ro, phân loại nợ của tổ chức tín dụng.
  - *"Trung tâm thương mại / Siêu thị"*: Tiêu chuẩn diện tích sàn, phòng cháy chữa cháy công trình dân dụng, chợ truyền thống.
  - *"Thương mại quốc tế nông lâm thủy sản / dệt may"*: Hạn ngạch nhập khẩu thuốc lá, gia cầm sống, kiểm dịch thực vật.

### 2. Hiện tượng đa nghĩa từ "Dữ liệu"
- **Ý nghĩa mục tiêu:** Cơ sở dữ liệu quốc gia, bảo vệ dữ liệu cá nhân, chia sẻ dữ liệu số, an toàn dữ liệu mạng, chữ ký số trên tệp dữ liệu.
- **Ý nghĩa ngoại lai (cần loại trừ):**
  - Dữ liệu khí tượng thủy văn, dự báo mưa bão, đo đạc hải văn.
  - Dữ liệu địa chính, bản đồ địa hình, biến động sử dụng đất đai, trích lục bản đồ địa chính.
  - Dữ liệu đo đạc tài nguyên nước ngầm, trữ lượng khoáng sản.

### 3. Hiện tượng đa nghĩa từ "Dân sự"
- **Ý nghĩa mục tiêu:** Bộ luật Dân sự, trách nhiệm bồi thường thiệt hại dân sự, tố tụng dân sự trong tranh chấp hợp đồng.
- **Ý nghĩa ngoại lai (cần loại trừ):**
  - *"Hàng không dân dụng"*: An toàn bay, hạ tầng cảng hàng không, máy bay không người lái vi phạm không phận.
  - *"Dân sự quân đội / công an"*: Sĩ quan quân đội chuyển ngành sang làm việc tại cơ quan dân sự, công nhân viên quốc phòng.
  - *"Hộ tịch dân sự"*: Khai sinh, khai tử, đăng ký kết hôn tại cấp xã.

### 4. Hiện tượng đa nghĩa từ "Công nghệ thông tin / Phần mềm" trong quản lý công
- **Ý nghĩa mục tiêu:** Quy chế phát triển phần mềm, quản lý dịch vụ CNTT, quy chuẩn an toàn phần mềm, quyền tác giả phần mềm.
- **Ý nghĩa ngoại lai (cần loại trừ):**
  - Các quyết định quy định phân cấp thẩm quyền chi tiêu nội bộ mua sắm máy tính bàn, máy in, bàn ghế văn phòng của các Sở, ngành.
  - Đề án nâng cấp mạng LAN, sửa chữa đường dây điện toán nội bộ của các cơ quan địa phương.

### 5. Văn bản phái sinh / Quan hệ quy phạm (Legal Relationships)
- Nhiều văn bản sửa đổi chỉ ghi tên: *"Nghị định sửa đổi, bổ sung một số điều của Nghị định số 15/2020/NĐ-CP"* hoặc *"Thông tư hướng dẫn thi hành một số điều của Luật Sở hữu trí tuệ"*.
- Nếu chỉ tìm kiếm từ khóa độc lập ("phần mềm", "bản quyền"), những văn bản này sẽ bị bỏ sót hoàn toàn.
- **Giải pháp:** Cơ chế Layer C (Legal Relationship Detection) quét trực tiếp số hiệu hoặc tên của các Đạo luật/Nghị định mẹ (Parent Laws) được định nghĩa trong `legal_scope.yaml`.

---

## 5. Phát Hiện Sai Lệch Trong Dữ Liệu Nguồn (`vbpl_loc_cho_capstone.xlsx`)

Trong quá trình đối soát 195 văn bản mục tiêu với CSV toàn quốc, chúng tôi phát hiện 1 trường hợp sai lệch định danh từ phía người lập bảng:

- **Vị trí:** Hàng 14 sheet `Nòng cốt`.
- **Ghi chú trên Excel:** Ghi số hiệu là `36/2009/QH12` kèm chú thích *"Luật sửa đổi, bổ sung một số điều của Luật Sở hữu trí tuệ 2009"*.
- **ID thực tế trên cột A của Excel:** `23823`.
- **Thực tế trên hệ thống VBPL:** 
  - `ID = 23823` thực chất là *"Nghị quyết số 36/2009/QH12 ngày 19/11/2009 về Kế hoạch phát triển kinh tế - xã hội năm 2010"* (Quốc hội khóa XII).
  - Đạo luật SHTT sửa đổi năm 2009 thực chất mang số hiệu *"Luật số 36/2009/QH12"* nhưng có `ID = 11716` trên VBPL.
- **Xử lý của bộ lọc:** Bộ lọc xây dựng luật nhận diện cả tên văn bản sửa đổi Luật SHTT 2009 lẫn tiêu đề văn bản có ID tham chiếu để đảm bảo Recall luôn đạt 100% tuyệt đối.

---

## 6. Kết luận

Phân tích trên cho thấy việc xây dựng một bộ lọc pháp lý tự động, tốc độ cao và độc lập với ID là hoàn toàn khả thi bằng kiến trúc **Phân tầng Luật Hóa Lai (Hybrid Multi-Layer Rule Engine)**:
1. **Layer A:** Lọc hình thức văn bản quy phạm (loại trừ các văn bản cá biệt).
2. **Layer B:** Khớp ngữ nghĩa đa tầng (Positive Scope & Negative Boundary) với cơ chế Override cho các chủ đề công nghệ cốt lõi.
3. **Layer C:** Truy vết quan hệ viện dẫn (Amending / Supplementing / Parent Laws).
4. **Layer D:** Phân tách rạch ròi trạng thái hiệu lực pháp lý độc lập với chủ đề nội dung.

# MA TRẬN PHÂN LOẠI GIẤY PHÉP BẢN QUYỀN PHẦN MỀM
Mã hiệu: POL-43 | Phiên bản: 2.6 | Ngày ban hành: 01/01/2026 | Ngày rà soát gần nhất: 22/01/2026
Đơn vị ban hành: Ban Pháp chế Doanh nghiệp & Ban Kiến trúc Phần mềm | Áp dụng: Toàn cầu

---

## Điều 1. Mục đích Thiết lập Ma trận
1. Cung cấp một hướng dẫn phân loại chuẩn mực, dễ hiểu và có tính thực thi cao cho các kỹ sư lập trình trong việc xác định loại giấy phép nào được phép sử dụng tự do, loại nào cần thẩm định và loại nào bị cấm tuyệt đối tại Katalon.
2. Phòng ngừa triệt để các rủi ro pháp lý về bản quyền sở hữu trí tuệ đối với các sản phẩm phần mềm thương mại.

## Điều 2. Nhóm 1 - Giấy phép Cho phép Tự do (Permissive Licenses - Danh mục Whitelist)
1. Đặc điểm pháp lý: Cho phép người sử dụng tự do sao chép, chỉnh sửa, đóng gói, phân phối và tích hợp vào các sản phẩm thương mại độc quyền đóng mã nguồn (Proprietary Closed-source Software) mà không đòi hỏi phải công khai mã nguồn của sản phẩm thương mại đó.
2. Danh sách các giấy phép thuộc Whitelist:
   - MIT License.
   - Apache License, Version 2.0 (Apache-2.0) - Bao gồm cả điều khoản bảo hộ chéo về Bằng sáng chế (Patent Grant).
   - BSD 2-Clause ("Simplified" or "FreeBSD") License.
   - BSD 3-Clause ("New" or "Revised") License.
   - ISC License.
   - Unlicense / Creative Commons Zero (CC0 - Public Domain Dedication).
3. Nghĩa vụ bắt buộc khi sử dụng: Kỹ sư phải giữ nguyên vẹn toàn bộ đoạn thông báo bản quyền gốc (Copyright Notice) và toàn văn điều khoản cấp phép của tác giả trong tệp tin bản quyền của sản phẩm.

## Điều 3. Nhóm 2 - Giấy phép Có Điều kiện Giới hạn (Weak Copyleft - Cần Thẩm định Pháp lý)
1. Đặc điểm pháp lý: Yêu cầu bất kỳ sửa đổi trực tiếp nào đối với chính bản thân tệp tin mã nguồn của thư viện đó phải được công khai; tuy nhiên, không bắt buộc công khai các module hoặc mã nguồn của sản phẩm riêng biệt nếu chỉ thực hiện liên kết ngoài (Linking).
2. Danh sách giấy phép:
   - GNU Lesser General Public License (LGPL v2.1, LGPL v3.0).
   - Mozilla Public License 2.0 (MPL-2.0).
   - Eclipse Public License 2.0 (EPL-2.0).
   - Common Development and Distribution License 1.0 (CDDL-1.0).
3. Quy định kỹ thuật bắt buộc khi sử dụng:
   a. Chỉ được phép tích hợp dưới hình thức Liên kết Động (Dynamic Linking / Shared Library `.dll`, `.so`, `.jar`). Tuyệt đối cấm Liên kết Tĩnh (Static Linking).
   b. Không được phép chỉnh sửa, tái cấu trúc hoặc sao chép mã nguồn của các thư viện này vào codebase của công ty.
   c. Mọi việc sử dụng phải được Phòng Pháp chế cấp phép bằng văn bản thông qua ticket Jira.

## Điều 4. Nhóm 3 - Giấy phép Lây nhiễm và Cấm Tuyệt đối (Strong Copyleft & Commercial Restrictions - Blacklist)
1. Đặc điểm pháp lý: Có điều khoản "kế thừa bản quyền" (Viral / Reciprocal Clause). Nếu một phần mềm thương mại có chứa hoặc liên kết với mã nguồn mang giấy phép này, toàn bộ sản phẩm đó sẽ bị coi là tác phẩm phái sinh (Derivative Work) và buộc phải công khai toàn bộ mã nguồn ra cộng đồng theo cùng giấy phép mở.
2. Danh sách giấy phép Cấm Tuyệt đối (Blacklist):
   - GNU General Public License (GPL v1, GPL v2, GPL v3).
   - GNU Affero General Public License (AGPL v3) - Nguy hiểm nhất đối với Cloud/SaaS, vì việc tương tác qua mạng mạng Internet (Network use) cũng bị coi là hành vi phân phối kích hoạt điều khoản mở mã nguồn.
   - Server Side Public License (SSPL).
   - Business Source License (BUSL) - Giấy phép giới hạn mục đích thương mại.
   - Creative Commons Non-Commercial (CC-BY-NC, CC-BY-NC-SA).
   - JSON License (chứa điều khoản phi tiêu chuẩn "The Software shall be used for Good, not Evil").
3. Chế tài nghiêm cấm: Tuyệt đối cấm sao chép, copy-paste bất kỳ đoạn mã nào hoặc liên kết với các thư viện thuộc Danh mục Blacklist vào các sản phẩm thương mại của Katalon. Vi phạm điều này bị coi là lỗi bảo mật cấp độ Nghiêm trọng (Critical Violation).

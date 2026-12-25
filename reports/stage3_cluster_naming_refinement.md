# Stage 3 — Hoàn thiện tên kệ và ngăn cụm (mẫu 10 văn bản)

Cập nhật: 2026-12-13T07:56:41.655398+00:00

## Phạm vi và kết quả

Chỉ sửa nhãn cụm và quan hệ cha-con trong snapshot 10 văn bản cùng viewer tĩnh. Không mở rộng 211 văn bản, không gọi mô hình trả lời và không ghi vào kho dữ liệu thật. Phân cụm thô/mịn gốc được giữ; một cụm mịn cắt qua ranh giới hai kệ được chia thành các phần con để mỗi ngăn nằm trọn trong đúng một kệ.

| Mức | Số cụm sau | Trung bình | Nhỏ nhất | Lớn nhất | Tên trùng sau |
|---|---:|---:|---:|---:|---:|
| Kệ thô | 57 | 18.39 | 1 | 205 | 0 |
| Ngăn mịn | 61 | 17.18 | 1 | 189 | 0 |

Tất cả điều khoản được giữ đúng một lần ở mỗi mức; ngưỡng tối đa vẫn là 262 điều khoản/cụm. Tên được đặt từ chủ đề, tiêu đề điều khoản mẫu và thực thể; mỗi bản ghi có `naming_reason` và `naming_basis` truy lại thành viên.

## Tên trùng/quá chung trước và sau

Tên trùng trong cùng khu vực: 27 trường hợp trước, 0 sau. Tên chung trong danh sách khái niệm đã xác định: 54 trước, 0 sau.

| Mức | ID | Tên cũ | Tên mới | Căn cứ thành viên |
|---|---|---|---|---|
| coarse | cluster_coarse_004 | nghĩa vụ | Căn cứ phát sinh và thực hiện nghĩa vụ dân sự | Nghĩa vụ; Căn cứ phát sinh nghĩa vụ |
| coarse | cluster_coarse_006 | tài sản | Tài sản trong hợp đồng mua bán | trừ trường hợp gửi giữ không phải trả tiền công; Đối tượng của hợp đồng mua bán; Giá và phương thức thanh toán |
| coarse | cluster_coarse_007 | sở hữu | Quyền sở hữu và chiếm hữu tài sản | doanh nghiệp; Quyền chiếm hữu của người được chủ sở hữu uỷ quyền quản lý tài sản; Tài sản thuộc sở hữu toàn dân |
| coarse | cluster_coarse_010 | bảo hộ | Đăng ký và bảo hộ giống cây trồng | Cách thức nộp đơn đăng ký quyền đối với giống cây trồng; Nguyên tắc nộp đơn đầu tiên đối với giống cây trồng |
| coarse | cluster_coarse_011 | nơi cư trú | Năng lực cá nhân và nơi cư trú | trừ trường hợp cha đẻ, mẹ đẻ có yêu cầu; Năng lực pháp luật dân sự của cá nhân; Năng lực hành vi dân sự của cá nhân |
| coarse | cluster_coarse_012 | thừa kế | Di sản và quyền thừa kế | trừ trường hợp thừa kế thế vị theo quy định tại Điều 652 của Bộ luật này; Quyền bình đẳng về thừa kế của cá nhân; Thời điểm, địa điểm mở thừa kế |
| coarse | cluster_coarse_013 | thời hạn | Thời hạn và cách tính thời hạn | trừ trường hợp việc từ chối đó nhằm mục đích trốn tránh thực hiện nghĩa vụ; Thời hạn; Áp dụng cách tính thời hạn |
| coarse | cluster_coarse_014 | tài sản | Quyền khác đối với tài sản | trừ trường hợp quy định tại khoản 2 Điều 133 của Bộ luật này; Quyền khác đối với tài sản; Chịu rủi ro về tài sản |
| coarse | cluster_coarse_015 | tài sản | Phân loại và đăng ký tài sản | trừ trường hợp pháp luật về đăng ký tài sản có quy định khác; Đăng ký tài sản; Bất động sản và động sản |
| coarse | cluster_coarse_017 | tài sản | Tài sản và thừa kế trong quan hệ dân sự quốc tế | Phân loại tài sản; Quyền sở hữu trí tuệ |
| coarse | cluster_coarse_018 | thừa kế | Thừa kế theo pháp luật | Thừa kế theo pháp luật; Những trường hợp thừa kế theo pháp luật |
| coarse | cluster_coarse_019 | giống cây trồng | Điều kiện bảo hộ giống cây trồng | Tổ chức, cá nhân được bảo hộ quyền đối với giống cây trồng; Điều kiện chung đối với giống cây trồng được bảo hộ |
| coarse | cluster_coarse_020 | đầu tư | Thẩm định công nghệ trong dự án đầu tư | Thẩm định hoặc có ý kiến về công nghệ dự án đầu tư; Thẩm quyền thẩm định hoặc có ý kiến về công nghệ trong giai đoạn quyết định đầu tư |
| coarse | cluster_coarse_023 | bãi bỏ | Bãi bỏ và điều khoản thi hành | (được bãi bỏ); Thông tin thông báo và quy trình thông báo ứng dụng bán hàng |
| coarse | cluster_coarse_025 | sở hữu trí | Phạm vi và cách áp dụng pháp luật sở hữu trí tuệ | Đối tượng áp dụng; Áp dụng pháp luật |
| coarse | cluster_coarse_026 | tài sản | Xử lý tài sản bảo đảm và cầm giữ tài sản | Các trường hợp xử lý tài sản bảo đảm; Cầm giữ tài sản |
| coarse | cluster_coarse_027 | công nghệ | Hình thức và phương thức chuyển giao công nghệ | Hình thức chuyển giao công nghệ; Phương thức chuyển giao công nghệ |
| coarse | cluster_coarse_028 | công nghệ | Dịch vụ chuyển giao và công nghệ khuyến khích | Các loại hình dịch vụ chuyển giao công nghệ; Quyền của tổ chức, cá nhân kinh doanh dịch vụ chuyển giao công nghệ |
| coarse | cluster_coarse_029 | áp dụng | Chọn luật áp dụng trong quan hệ dân sự quốc tế | Đối tượng áp dụng; Áp dụng pháp luật dân sự Cộng hoà xã hội chủ nghĩa Việt Nam, điều ước quốc tế, pháp luật nước ngoài và tập quán quốc tế |
| coarse | cluster_coarse_030 | sử dụng | Khai thác và chuyển quyền sử dụng sở hữu trí tuệ | Quyền ngăn cấm người khác sử dụng đối tượng sở hữu công nghiệp; Hành vi xâm phạm quyền đối với bí mật kinh doanh |
| coarse | cluster_coarse_031 | sở hữu trí | Xử lý hành vi xâm phạm quyền sở hữu trí tuệ | Hành vi xâm phạm quyền sở hữu trí tuệ bị xử lý hình sự; Hành vi xâm phạm quyền sở hữu trí tuệ bị xử lý hình sự; Kiểm tra, giám sát để phát hiện hàng hóa có dấu hiệu xâm phạm quyền sở hữu trí tuệ |
| coarse | cluster_coarse_032 | dân sự | Nguyên tắc cơ bản của pháp luật dân sự | Công nhận, tôn trọng, bảo vệ và bảo đảm quyền dân sự; Áp dụng tương tự pháp luật |
| coarse | cluster_coarse_034 | chiếm hữu | Chiếm hữu liên tục và công khai | Chiếm hữu liên tục; Chiếm hữu công khai |
| coarse | cluster_coarse_039 | quy định | Sửa đổi và hiệu lực văn bản về xử phạt sở hữu công nghiệp | Thay thế, bãi bỏ cụm từ, điểm, khoản, điều quy định tại Thông tư số 11/2015/TT-BKHCN ngày 26 tháng 6 năm 2015 của Bộ trưởng Bộ Khoa học và Công nghệ quy định chi tiết và hướng dẫn thi hành một số điều của Nghị định số 99/2013/NĐ-CP ngày 29 tháng 8 năm 2013 của Chính phủ quy định xử phạt vi phạm hành chính trong lĩnh vực sở hữu công nghiệp; Điều khoản thi hành |
| coarse | cluster_coarse_040 | yêu cầu | Yêu cầu hiệu năng và an toàn thông tin | Yêu cầu hiệu năng; Yêu cầu bảo đảm an toàn thông tin |
| coarse | cluster_coarse_042 | nơi cư trú | Nơi cư trú của quân nhân và người làm nghề lưu động | Nơi cư trú của quân nhân; Nơi cư trú của người làm nghề lưu động |
| coarse | cluster_coarse_043 | chiếm hữu | Khái niệm chiếm hữu và suy đoán quyền chiếm hữu | Khái niệm chiếm hữu; Suy đoán về tình trạng và quyền của người chiếm hữu |
| coarse | cluster_coarse_044 | chiếm hữu | Chiếm hữu ngay tình và không ngay tình | Chiếm hữu ngay tình; Chiếm hữu không ngay tình |
| coarse | cluster_coarse_049 | Luật Sở hữu trí tuệ số 50/2005/QH11 — PHẦN THỨ BA | Yêu cầu đối với đơn đăng ký thiết kế bố trí | Yêu cầu đối với đơn đăng ký thiết kế bố trí |
| coarse | cluster_coarse_050 | Luật Sở hữu trí tuệ số 50/2005/QH11 — PHẦN THỨ BA | Trách nhiệm của đại diện sở hữu công nghiệp | Trách nhiệm của đại diện sở hữu công nghiệp |
| coarse | cluster_coarse_053 | nhà nước | Nhà nước Cộng hòa xã hội chủ nghĩa Việt Nam, cơ quan nhà nước ở trung ương, ở địa phương trong quan hệ dân sự | Nhà nước Cộng hòa xã hội chủ nghĩa Việt Nam, cơ quan nhà nước ở trung ương, ở địa phương trong quan hệ dân sự |
| coarse | cluster_coarse_054 | Bộ luật Dân sự số 91/2015/QH13 — Phần thứ ba | Tài sản hoàn trả | Tài sản hoàn trả |
| coarse | cluster_coarse_055 | Bộ luật Dân sự số 91/2015/QH13 — Phần thứ ba | Thực hiện công việc không có ủy quyền | Thực hiện công việc không có ủy quyền |
| coarse | cluster_coarse_056 | Bộ luật Dân sự số 91/2015/QH13 — Phần thứ ba | Thiệt hại do tài sản bị xâm phạm | Thiệt hại do tài sản bị xâm phạm |
| fine | cluster_fine_004 | nghĩa vụ | Căn cứ phát sinh và thực hiện nghĩa vụ dân sự — toàn bộ phạm vi trong mẫu | Nghĩa vụ; Căn cứ phát sinh nghĩa vụ |
| fine | cluster_fine_007 | tài sản | Tài sản trong hợp đồng mua bán — toàn bộ phạm vi trong mẫu | trừ trường hợp gửi giữ không phải trả tiền công; Đối tượng của hợp đồng mua bán; Giá và phương thức thanh toán |
| fine | cluster_fine_008 | sở hữu | Quyền sở hữu và chiếm hữu tài sản — Quyền chiếm hữu của người được chủ sở hữu uỷ quyền quản lý tài sản | trừ trường hợp luật có quy định khác hoặc có thỏa thuận khác; Quyền chiếm hữu của người được chủ sở hữu uỷ quyền quản lý tài sản; Tài sản thuộc sở hữu toàn dân |
| fine | cluster_fine_012 | bảo hộ | Đăng ký và bảo hộ giống cây trồng — toàn bộ phạm vi trong mẫu | Cách thức nộp đơn đăng ký quyền đối với giống cây trồng; Nguyên tắc nộp đơn đầu tiên đối với giống cây trồng |
| fine | cluster_fine_013 | nơi cư trú | Năng lực cá nhân và nơi cư trú — toàn bộ phạm vi trong mẫu | trừ trường hợp cha đẻ, mẹ đẻ có yêu cầu; Năng lực pháp luật dân sự của cá nhân; Năng lực hành vi dân sự của cá nhân |
| fine | cluster_fine_014 | thừa kế | Di sản và quyền thừa kế — toàn bộ phạm vi trong mẫu | trừ trường hợp thừa kế thế vị theo quy định tại Điều 652 của Bộ luật này; Quyền bình đẳng về thừa kế của cá nhân; Thời điểm, địa điểm mở thừa kế |
| fine | cluster_fine_015 | thời hạn | Thời hạn và cách tính thời hạn — toàn bộ phạm vi trong mẫu | trừ trường hợp việc từ chối đó nhằm mục đích trốn tránh thực hiện nghĩa vụ; Thời hạn; Áp dụng cách tính thời hạn |
| fine | cluster_fine_016 | tài sản | Quyền khác đối với tài sản — toàn bộ phạm vi trong mẫu | trừ trường hợp quy định tại khoản 2 Điều 133 của Bộ luật này; Quyền khác đối với tài sản; Chịu rủi ro về tài sản |
| fine | cluster_fine_017 | tài sản | Phân loại và đăng ký tài sản — toàn bộ phạm vi trong mẫu | trừ trường hợp pháp luật về đăng ký tài sản có quy định khác; Đăng ký tài sản; Bất động sản và động sản |
| fine | cluster_fine_019 | tài sản | Tài sản và thừa kế trong quan hệ dân sự quốc tế — toàn bộ phạm vi trong mẫu | Phân loại tài sản; Quyền sở hữu trí tuệ |
| fine | cluster_fine_020 | thừa kế | Thừa kế theo pháp luật — toàn bộ phạm vi trong mẫu | Thừa kế theo pháp luật; Những trường hợp thừa kế theo pháp luật |
| fine | cluster_fine_021 | giống cây trồng | Điều kiện bảo hộ giống cây trồng — toàn bộ phạm vi trong mẫu | Tổ chức, cá nhân được bảo hộ quyền đối với giống cây trồng; Điều kiện chung đối với giống cây trồng được bảo hộ |
| fine | cluster_fine_022 | đầu tư | Thẩm định công nghệ trong dự án đầu tư — toàn bộ phạm vi trong mẫu | Thẩm định hoặc có ý kiến về công nghệ dự án đầu tư; Thẩm quyền thẩm định hoặc có ý kiến về công nghệ trong giai đoạn quyết định đầu tư |
| fine | cluster_fine_025 | bãi bỏ | Bãi bỏ và điều khoản thi hành — toàn bộ phạm vi trong mẫu | (được bãi bỏ); Thông tin thông báo và quy trình thông báo ứng dụng bán hàng |
| fine | cluster_fine_027 | sở hữu trí | Phạm vi và cách áp dụng pháp luật sở hữu trí tuệ — toàn bộ phạm vi trong mẫu | Đối tượng áp dụng; Áp dụng pháp luật |
| fine | cluster_fine_028 | tài sản | Xử lý tài sản bảo đảm và cầm giữ tài sản — toàn bộ phạm vi trong mẫu | Các trường hợp xử lý tài sản bảo đảm; Cầm giữ tài sản |
| fine | cluster_fine_029 | công nghệ | Hình thức và phương thức chuyển giao công nghệ — toàn bộ phạm vi trong mẫu | Hình thức chuyển giao công nghệ; Phương thức chuyển giao công nghệ |
| fine | cluster_fine_030 | công nghệ | Dịch vụ chuyển giao và công nghệ khuyến khích — toàn bộ phạm vi trong mẫu | Các loại hình dịch vụ chuyển giao công nghệ; Quyền của tổ chức, cá nhân kinh doanh dịch vụ chuyển giao công nghệ |
| fine | cluster_fine_031 | áp dụng | Chọn luật áp dụng trong quan hệ dân sự quốc tế — toàn bộ phạm vi trong mẫu | Đối tượng áp dụng; Áp dụng pháp luật dân sự Cộng hoà xã hội chủ nghĩa Việt Nam, điều ước quốc tế, pháp luật nước ngoài và tập quán quốc tế |
| fine | cluster_fine_032 | sử dụng | Khai thác và chuyển quyền sử dụng sở hữu trí tuệ — toàn bộ phạm vi trong mẫu | Quyền ngăn cấm người khác sử dụng đối tượng sở hữu công nghiệp; Hành vi xâm phạm quyền đối với bí mật kinh doanh |
| fine | cluster_fine_033 | sở hữu trí | Xử lý hành vi xâm phạm quyền sở hữu trí tuệ — toàn bộ phạm vi trong mẫu | Hành vi xâm phạm quyền sở hữu trí tuệ bị xử lý hình sự; Hành vi xâm phạm quyền sở hữu trí tuệ bị xử lý hình sự; Kiểm tra, giám sát để phát hiện hàng hóa có dấu hiệu xâm phạm quyền sở hữu trí tuệ |
| fine | cluster_fine_034 | dân sự | Nguyên tắc cơ bản của pháp luật dân sự — toàn bộ phạm vi trong mẫu | Công nhận, tôn trọng, bảo vệ và bảo đảm quyền dân sự; Áp dụng tương tự pháp luật |
| fine | cluster_fine_006__cluster_coarse_007 | công nghệ · dữ liệu | Thực hiện quyền sở hữu toàn dân đối với tài sản được đầu tư vào doanh nghiệp | doanh nghiệp; Thực hiện quyền sở hữu toàn dân đối với tài sản được đầu tư vào doanh nghiệp; Thực hiện quyền của chủ sở hữu đối với tài sản thuộc sở hữu toàn dân |
| fine | cluster_fine_036 | nơi cư trú | Nơi cư trú của quân nhân và người làm nghề lưu động — toàn bộ phạm vi trong mẫu | Nơi cư trú của quân nhân; Nơi cư trú của người làm nghề lưu động |
| fine | cluster_fine_037 | chiếm hữu | Chiếm hữu ngay tình và không ngay tình — toàn bộ phạm vi trong mẫu | Chiếm hữu ngay tình; Chiếm hữu không ngay tình |
| fine | cluster_fine_038 | chiếm hữu | Chiếm hữu liên tục và công khai — toàn bộ phạm vi trong mẫu | Chiếm hữu liên tục; Chiếm hữu công khai |
| fine | cluster_fine_044 | quy định | Sửa đổi và hiệu lực văn bản về xử phạt sở hữu công nghiệp — toàn bộ phạm vi trong mẫu | Thay thế, bãi bỏ cụm từ, điểm, khoản, điều quy định tại Thông tư số 11/2015/TT-BKHCN ngày 26 tháng 6 năm 2015 của Bộ trưởng Bộ Khoa học và Công nghệ quy định chi tiết và hướng dẫn thi hành một số điều của Nghị định số 99/2013/NĐ-CP ngày 29 tháng 8 năm 2013 của Chính phủ quy định xử phạt vi phạm hành chính trong lĩnh vực sở hữu công nghiệp; Điều khoản thi hành |
| fine | cluster_fine_045 | yêu cầu | Yêu cầu hiệu năng và an toàn thông tin — toàn bộ phạm vi trong mẫu | Yêu cầu hiệu năng; Yêu cầu bảo đảm an toàn thông tin |
| fine | cluster_fine_047 | chiếm hữu | Khái niệm chiếm hữu và suy đoán quyền chiếm hữu — toàn bộ phạm vi trong mẫu | Khái niệm chiếm hữu; Suy đoán về tình trạng và quyền của người chiếm hữu |
| fine | cluster_fine_006__cluster_coarse_002 | công nghệ · dữ liệu | Giải thích điểm c khoản 2 Điều 241 Luật Thương mại | QUỐC HỘI; Nội dung chính |
| fine | cluster_fine_051 | Luật Sở hữu trí tuệ số 50/2005/QH11 — PHẦN THỨ BA | Yêu cầu đối với đơn đăng ký thiết kế bố trí — toàn bộ phạm vi trong mẫu | Yêu cầu đối với đơn đăng ký thiết kế bố trí |
| fine | cluster_fine_052 | Luật Sở hữu trí tuệ số 50/2005/QH11 — PHẦN THỨ BA | Trách nhiệm của đại diện sở hữu công nghiệp — toàn bộ phạm vi trong mẫu | Trách nhiệm của đại diện sở hữu công nghiệp |
| fine | cluster_fine_055 | nhà nước | Nhà nước Cộng hòa xã hội chủ nghĩa Việt Nam, cơ quan nhà nước ở trung ương, ở địa phương trong quan hệ dân sự — toàn bộ phạm vi trong mẫu | Nhà nước Cộng hòa xã hội chủ nghĩa Việt Nam, cơ quan nhà nước ở trung ương, ở địa phương trong quan hệ dân sự |
| fine | cluster_fine_056 | Bộ luật Dân sự số 91/2015/QH13 — Phần thứ ba | Tài sản hoàn trả — toàn bộ phạm vi trong mẫu | Tài sản hoàn trả |
| fine | cluster_fine_057 | Bộ luật Dân sự số 91/2015/QH13 — Phần thứ ba | Thực hiện công việc không có ủy quyền — toàn bộ phạm vi trong mẫu | Thực hiện công việc không có ủy quyền |
| fine | cluster_fine_058 | Bộ luật Dân sự số 91/2015/QH13 — Phần thứ ba | Thiệt hại do tài sản bị xâm phạm — toàn bộ phạm vi trong mẫu | Thiệt hại do tài sản bị xâm phạm |

## Khác biệt hai mức và giới hạn mẫu

Leiden gốc ở gamma 0,3/0,7 tạo 57/59 nhóm, và 54 ngăn mịn có membership trùng hoàn toàn với một kệ thô trước khi siết quan hệ cha-con. Điều này cho thấy mẫu 10 văn bản chưa đủ cấu trúc liên kết để hai gamma tạo hai độ chi tiết rõ rệt; nguyên nhân chính là đồ thị mẫu thưa và nhiều điều khoản được đưa vào bằng structural fallback theo chương/văn bản. Không đổi membership để làm đẹp số liệu. Khi mở rộng, chỉ giữ hai mức nếu Fine có nhiều nhóm con thực sự tách membership trong cùng kệ (đề xuất ngưỡng rà soát: ít nhất 20% ngăn mịn khác membership hoàn toàn với kệ cha và có tối thiểu 3 ngăn con cho phần lớn kệ); nếu không đạt thì chỉnh gamma/đồ thị đầu vào trước khi duyệt mở rộng.

Một nhóm Fine ban đầu đi qua nhiều kệ. Đã tách theo ranh giới kệ, đồng thời đưa các điều khoản chuyển giao công nghệ và quyền sở hữu tài sản về đúng kệ theo tiêu đề; kết quả cuối là 61 ngăn dưới 57 kệ. Mọi điều khoản vẫn có đúng một kệ và một ngăn; không ngăn nào vượt ngưỡng 262.

## Mẫu rà soát tên (12 cụm)

Mẫu có chủ đích: sáu kệ trước đây có tên trùng/quá chung, ghép với ngăn mịn lớn nhất bên dưới mỗi kệ. Cả 12 hàng đang chờ nhóm xác nhận nghĩa pháp lý.

| Mức | Tên mới | Thành viên | Kệ cha |
|---|---|---:|---|
| coarse | Tài sản trong hợp đồng mua bán | 57 | — |
| fine | Tài sản trong hợp đồng mua bán — toàn bộ phạm vi trong mẫu | 57 | Tài sản trong hợp đồng mua bán |
| coarse | Quyền khác đối với tài sản | 10 | — |
| fine | Quyền khác đối với tài sản — toàn bộ phạm vi trong mẫu | 10 | Quyền khác đối với tài sản |
| coarse | Phân loại và đăng ký tài sản | 9 | — |
| fine | Phân loại và đăng ký tài sản — toàn bộ phạm vi trong mẫu | 9 | Phân loại và đăng ký tài sản |
| coarse | Tài sản và thừa kế trong quan hệ dân sự quốc tế | 8 | — |
| fine | Tài sản và thừa kế trong quan hệ dân sự quốc tế — toàn bộ phạm vi trong mẫu | 8 | Tài sản và thừa kế trong quan hệ dân sự quốc tế |
| coarse | Xử lý tài sản bảo đảm và cầm giữ tài sản | 3 | — |
| fine | Xử lý tài sản bảo đảm và cầm giữ tài sản — toàn bộ phạm vi trong mẫu | 3 | Xử lý tài sản bảo đảm và cầm giữ tài sản |
| coarse | Chiếm hữu liên tục và công khai | 2 | — |
| fine | Chiếm hữu liên tục và công khai — toàn bộ phạm vi trong mẫu | 2 | Chiếm hữu liên tục và công khai |

Bằng chứng và trạng thái từng hàng: `reports/sample10_cluster_manual_review.csv`.

Sau chỉnh sửa, 53/61 ngăn có cùng membership với kệ cha; chỉ 8/61 (13.1%) khác membership. Mức này thấp hơn ngưỡng rà soát 20%, nên Fine vẫn là mức thử nghiệm; chưa nên mở rộng GraphRAG lên 211 văn bản cho tới khi mức chi tiết được cải thiện hoặc nhóm chấp nhận một mức duy nhất.

Nạp tầng Cluster cục bộ hai lần cho kết quả bằng nhau: {"neo4j_nodes": 2864, "neo4j_edges": 9551, "cluster_nodes": 118}; idempotency: True. Fine có 1.048 quan hệ thành viên trên 1.048 điều khoản; 0 văn bản tồn đọng giao với đồ thị.

## Viewer

`reports/sample10_graph_viewer/index.html`; từ repo root chạy `python -m http.server 8000 --directory reports/sample10_graph_viewer`, rồi mở `http://localhost:8000`. Chọn Coarse/Fine; ở Fine mỗi thẻ và chi tiết hiển thị kệ cha. Bấm cụm xem thành viên/chứng cứ, bấm điều khoản mở chữ gốc nội bộ và tô sáng đoạn trích.

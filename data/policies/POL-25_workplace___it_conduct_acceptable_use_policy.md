# QUY CHẾ TIÊU CHUẨN SỬ DỤNG TÀI NGUYÊN CNTT VÀ THIẾT BỊ
Mã hiệu: POL-25 | Phiên bản: 3.2 | Ngày ban hành: 01/01/2026 | Ngày rà soát gần nhất: 20/01/2026
Đơn vị ban hành: Khối An ninh Thông tin (IT Security) | Áp dụng: Toàn công ty

---

## Điều 1. Mục đích và Tôn chỉ Bảo mật
1. Quy định các chuẩn mực bắt buộc về bảo mật thông tin khi nhân viên tiếp cận, vận hành và quản lý các thiết bị phần cứng, phần mềm, cơ sở dữ liệu và mạng lưới viễn thông của công ty.
2. Bảo vệ tài sản số của công ty khỏi các nguy cơ lây nhiễm mã độc, tấn công mã hóa tống tiền (Ransomware), đánh cắp bí mật kinh doanh hoặc vi phạm hợp đồng bảo mật với khách hàng toàn cầu.

## Điều 2. Tiêu chuẩn Trang bị Phần cứng và Quản lý Tập trung (MDM)
1. 100% máy tính xách tay công ty cấp (MacBook Pro / Dell XPS) bắt buộc phải được đăng ký vào hệ thống quản lý thiết bị tập trung MDM (Mobile Device Management - Jamf Pro hoặc Microsoft Intune) trước khi bàn giao cho nhân viên.
2. Bắt buộc kích hoạt tính năng mã hóa toàn bộ ổ đĩa lưu trữ:
   - FileVault 2 trên hệ điều hành macOS.
   - BitLocker Drive Encryption (TPM 2.0, AES-256) trên hệ điều hành Windows.
   - Khóa khôi phục mã hóa (Recovery Key) được hệ thống MDM tự động lưu trữ bảo mật trên máy chủ IT Security. Nghiêm cấm nhân viên tìm cách tắt tính năng mã hóa ổ đĩa.
3. Phần mềm giám sát và bảo vệ điểm cuối (EDR - Endpoint Detection & Response): Bắt buộc duy trì hoạt động liên tục của SentinelOne/CrowdStrike trên mọi máy tính. Tuyệt đối không can thiệp tắt tiến trình quét bảo mật.

## Điều 3. Các Hành vi Bị Cấm Tuyệt đối Khi Sử dụng Thiết bị Công ty
1. Cài đặt các phần mềm bẻ khóa (cracked/pirated software), phần mềm vi phạm bản quyền hoặc các công cụ can thiệp sâu vào nhân hệ điều hành không có bản quyền thương mại hợp lệ.
2. Tải về và cài đặt các phần mềm chia sẻ tệp ngang hàng (Torrent, BitTorrent, P2P network client) hoặc các phần mềm đào tiền mã hóa (Cryptocurrency Miners).
3. Cho mượn máy tính: Nghiêm cấm cho bạn bè, người thân hoặc bất kỳ bên thứ ba nào sử dụng thiết bị làm việc của công ty.
4. Tự ý thay thế linh kiện phần cứng (RAM, SSD) hoặc đem máy ra các cửa hàng sửa chữa bên ngoài khi chưa có văn bản chấp thuận của IT Support.

## Điều 4. Quyền Hạn Kiểm toán và Giám sát của Bộ phận IT Security
1. Công ty có quyền hợp pháp thực hiện kiểm tra định kỳ từ xa trạng thái an toàn thông tin của các thiết bị kết nối vào mạng nội bộ để phát hiện các lỗ hổng phần mềm chưa vá.
2. Trường hợp phát hiện thiết bị có dấu hiệu bị xâm nhập hoặc hoạt động bất thường, IT Security có quyền tạm thời ngắt kết nối mạng của thiết bị đó và tiến hành cô lập để phục vụ công tác điều tra sự cố.

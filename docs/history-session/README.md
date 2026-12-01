# Lịch sử session

Thư mục lưu bản tóm tắt các phiên làm việc với dự án để có thể đọc lại yêu cầu, thay đổi, kết quả kiểm tra và việc còn dở.

[AGENTS.md ở gốc dự án](../../AGENTS.md) hướng dẫn Codex đọc bản ghi mới nhất khi bắt đầu phiên và cập nhật lịch sử trước khi trả lời kết thúc lượt làm việc. Mỗi cuộc trò chuyện dùng một bản ghi; các lượt tiếp theo bổ sung vào bản ghi đó.

## Cách lưu

- Mỗi session dùng một file `.md`, đặt tên theo mẫu `YYYY-MM-DD-NN-chu-de.md`.
- Ngày tính theo múi giờ Việt Nam (`Asia/Saigon`); `NN` là số thứ tự trong ngày, bắt đầu từ `01`.
- Sao chép [mẫu session](template.md) khi tạo bản ghi mới.
- Ghi **Phạm vi** ở đầu mỗi bản ghi và trong bảng danh sách: `Frontend`, `Backend`, `Frontend + Backend`, hoặc `Tài liệu`. Phiên có nhiều phạm vi phải ghi đủ, không đánh dấu là Backend nếu cũng đã sửa Frontend; có thể thêm `Tài liệu` khi đó là một phần công việc của phiên.
- Ghi những gì thực sự đã làm và kiểm tra; phần chưa làm ghi rõ trong bước tiếp theo.
- Không ghi mật khẩu, API key hoặc nội dung `.env` vào lịch sử.

## Các session

| Ngày | Phạm vi | Nội dung |
| --- | --- | --- |
| 01/12/2026 | **Frontend + Backend + Tài liệu** | [Đọc Backend, đo hiệu năng, cache và độ phủ section](2026-12-01-04-doc-session-backend-cho-lenh.md): triển khai Backend; cuối phiên lưu cả thay đổi Frontend có sẵn về develop, xóa các nhánh tạm, giữ main/develop. |
| 01/12/2026 | **Tài liệu** | [Đọc lại tài liệu và lịch sử Backend](2026-12-01-03-doc-lai-session-backend.md): nắm kiến trúc, giới hạn lượt, các thay đổi và việc còn dở; chờ lệnh tiếp theo, không sửa code. |
| 01/12/2026 | **Frontend + Tài liệu** | [Tinh chỉnh giao diện chat Ashen Wan](2026-12-01-02-do-trong-suot-khung-ashen-one.md): khung tin nhắn, ô nhập, loading, mép mờ và hiệu ứng nguồn. Không sửa Backend. |
| 01/12/2026 | **Backend + Frontend + Tài liệu** | [Thiết lập lịch sử, cải tiến agent và luồng chat](2026-12-01-01-tao-thu-muc-lich-su-session.md): tối ưu lượt Gemini, retry, trích dẫn/bản dịch, hiển thị nguồn và nhãn Ashen One. |

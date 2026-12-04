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
| 04/12/2026 | **Frontend + Backend + Tài liệu** | [Gộp login-bonfire vào develop](2026-12-04-02-gop-login-bonfire-vao-develop.md): commit phần đang làm, fast-forward đến c711167 không xung đột; 455 unit/4 integration mới/13 web/build và browser đạt. Lệch index Alembic có sẵn được đối chiếu; giữ video local, chưa push, giữ nhánh tính năng. |
| 04/12/2026 | **Tài liệu** | [Nơi mua OpenAI API](2026-12-04-01-noi-mua-openai-api.md): kiểm tra trang thanh toán chính thức, mức nạp tối thiểu 5 USD và auto-reload; chỉ hướng dẫn, không nạp tiền hoặc đổi cấu hình. |
| 03/12/2026 | **Tài liệu** | [Bỏ file hướng dẫn và data khỏi Git](2026-12-03-02-bo-file-huong-dan-khoi-git.md): ignore AGENTS.md/CLAUDE.md và /data/*/; đã lọc lịch sử chưa push theo chấp thuận, giữ 1.671 file local nguyên hash và ref dự phòng; push develop thành công, remote 515c993 đã xác minh, không force-push. |
| 03/12/2026 | **Frontend + Tài liệu** | [Vị trí gọi LLM và gộp nhánh](2026-12-03-01-vi-tri-goi-llm.md): chỉ ra Gemini transport/prompt/config; commit UI toàn bộ ảnh và lịch sử, fast-forward develop đến c9d5c6e, xóa nhánh tính năng; chỉ còn main/develop local. 13 web test/build đạt; chưa push, không gọi model. |
| 02/12/2026 | **Frontend + Backend + Tài liệu** | [Đọc lịch sử, câu hỏi Khám phá và ảnh có nguồn](2026-12-02-01-doc-lich-su-session.md): thêm 24 câu gợi ý; codex/answer-images xong bước 1–7 phần ảnh nhận diện/khảo sát, 1.204/1.211 đích tám nhóm có ảnh, bảy ngoại lệ; 415 unit/11 integration/13 web, build/browser hai môi trường đạt. Ảnh vị trí chưa có nguồn xác minh; bước 6–7 chưa commit theo yêu cầu. Thêm bước 1 log chẩn đoán 502 an toàn, 423 unit/bốn ca API Docker giả lập đạt; chờ sửa đầu ra theo log mới. Gallery đã ẩn dòng ghi công theo yêu cầu, web 13 test/build/browser hai môi trường đạt. Tiếp tục 03/12: bấm [n] mở hộp nguồn, bấm ngoài/Escape đóng; đã bỏ × và mục Nguồn tham khảo lặp, web/build/browser đạt. Tiếp tục 03/12: Fire Keeper tự xưng tôi/người; khảo sát 371 đích ngoài tám ô, thêm 391 ánh xạ cho 246 đích, 125 thiếu báo rõ; tổng 1.450/1.582 đích có ảnh, 455 unit/11 integration/24 ca runtime giả HTTP và browser Docker đạt, backend đã nạp lại. Đã commit/gộp develop ngày 03/12 bằng fast-forward đến 1f0d5c7, không xung đột; sửa test không phụ thuộc CSV local, 455 unit/11 integration/13 web/build đạt; chưa push. Đã xóa nhánh local codex/answer-images bằng -d theo yêu cầu, giữ nguyên develop e5317f5; bản ghi thao tác xóa chưa commit. Đã tư vấn lựa chọn API cho nhiều người dùng bằng giá/quota chính thức ngày 03/12 (Gemini trả phí, GPT-6 Luna, Haiku 5.5, DeepSeek Flash); chưa benchmark hoặc đổi cấu hình. Tiếp tục UI: bỏ Xem thêm/Thu gọn ảnh, hiện toàn bộ response; 13 web test/build và browser hai môi trường/năm bề rộng đạt, web Docker cập nhật; nhánh codex/show-all-answer-images chưa commit. Làm rõ ngưỡng 0,01 USD/câu so với /triệu token; kiểm giá Luna và DeepSeek cached input, chỉ tư vấn. Đã kiểm quyền lợi AI Pro: app/quota riêng, hiện có 10 USD Cloud credit/tháng cho API qua Developer Program sau kích hoạt; chưa đăng ký/bật billing. Đã làm rõ không có request/ngày cố định suy từ Pro; quota API cần xem đúng project/model trong AI Studio. |
| 01/12/2026 | **Frontend + Backend + Tài liệu** | [Đọc Backend, đo hiệu năng, cache và độ phủ section](2026-12-01-04-doc-session-backend-cho-lenh.md): triển khai Backend; cuối phiên lưu cả thay đổi Frontend có sẵn về develop, xóa các nhánh tạm, giữ main/develop. |
| 01/12/2026 | **Tài liệu** | [Đọc lại tài liệu và lịch sử Backend](2026-12-01-03-doc-lai-session-backend.md): nắm kiến trúc, giới hạn lượt, các thay đổi và việc còn dở; chờ lệnh tiếp theo, không sửa code. |
| 01/12/2026 | **Frontend + Tài liệu** | [Tinh chỉnh giao diện chat Ashen Wan](2026-12-01-02-do-trong-suot-khung-ashen-one.md): khung tin nhắn, ô nhập, loading, mép mờ và hiệu ứng nguồn. Không sửa Backend. |
| 01/12/2026 | **Backend + Frontend + Tài liệu** | [Thiết lập lịch sử, cải tiến agent và luồng chat](2026-12-01-01-tao-thu-muc-lich-su-session.md): tối ưu lượt Gemini, retry, trích dẫn/bản dịch, hiển thị nguồn và nhãn Ashen One. |

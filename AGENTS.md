# Hướng dẫn cho agent

## Ràng buộc số lượt agent

- Mỗi câu hỏi có tối đa **3 lượt điều phối Gemini**. Agent kết thúc ngay khi gọi `final_answer`; có thể dùng 1 hoặc 2 lượt.
- Nếu đến lượt 3, lượt này chỉ được gọi `final_answer`.
- Ưu tiên thu đủ bằng chứng ở lượt 1 và trả lời ở lượt 2. Lượt 3 dành cho thông tin thực sự còn thiếu; giữ chất lượng và trích dẫn khi giảm số lượt.
- Mọi đề xuất tối ưu hoặc thay đổi code phải giữ trần 3 lượt; không tăng ngân sách để xử lý câu hỏi khó hoặc sửa lỗi trích dẫn.
- Phân biệt số lượt agent với số HTTP request phát sinh do retry/model dự phòng khi đo quota; không dùng số lượt để khẳng định số HTTP request thực tế. Retry lỗi tạm thời chỉ diễn ra trong lượt đang lỗi, không tăng trần 3 lượt hoặc chạy lại cả câu hỏi.

## Bắt đầu phiên

1. Đọc [CLAUDE.md](CLAUDE.md) để áp dụng quy ước làm việc của dự án.
2. Đọc [danh sách session](docs/history-session/README.md) và bản ghi mới nhất trong `docs/history-session/`. Chọn bản ghi theo ngày và số thứ tự trong tên `YYYY-MM-DD-NN-chu-de.md`, bỏ qua `README.md` và `template.md`.
3. Đọc thêm các bản ghi liên quan đến yêu cầu hiện tại khi cần. Đối chiếu việc còn dở với trạng thái file thực tế trước khi tiếp tục.

## Lưu lịch sử phiên

- Trước mỗi phản hồi kết thúc một lượt làm việc, tạo hoặc cập nhật bản ghi của phiên hiện tại trong `docs/history-session/` theo [mẫu session](docs/history-session/template.md).
- Mỗi cuộc trò chuyện dùng một bản ghi; các yêu cầu tiếp theo trong cùng cuộc trò chuyện cập nhật bản ghi đó. Giữ nội dung trước và bổ sung diễn biến mới.
- Khi tạo bản ghi mới, dùng ngày Việt Nam (`Asia/Saigon`) và số thứ tự tiếp theo chưa được dùng trong ngày theo [quy ước đặt tên](docs/history-session/README.md).
- Ghi yêu cầu, công việc đã thực hiện, file thay đổi, kiểm tra và kết quả, việc còn dở cùng bước tiếp theo. Ghi rõ các kiểm tra chưa chạy; chỉ ghi kết quả có bằng chứng.
- Thêm liên kết tới bản ghi mới trong danh sách của `docs/history-session/README.md`.
- Giữ thông tin bí mật như mật khẩu, API key và nội dung `.env` ngoài bản ghi.

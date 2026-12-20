# Bắt đầu lại một lần khi thiếu thông tin hoặc nguồn

Service bắt đầu lại từ lượt 1 đúng một lần khi chưa có thông tin hoặc nguồn để trả lời: mỗi lần chạy vẫn tối đa ba lượt, mỗi câu hỏi tối đa hai lần chạy, tổng tối đa sáu lượt agent. Không thêm cấu hình để tăng số lần chạy.

## Hành vi

1. Service chạy agent với câu hỏi/history/bộ lọc gốc và một `ToolContext` mới.
2. Agent kết thúc ngay khi gọi `final_answer`; service kiểm kết quả như trước.
3. Nếu `status=insufficient`, không còn nguồn qua kiểm trích dẫn, mất nguồn đã đánh dấu, còn nhắc đối tượng bị loại nguồn hoặc thiếu nguồn riêng cho một bên so sánh đã khai báo, hoặc phần chữ trống sau chuẩn hóa, service bỏ nội dung đó và bắt đầu lại từ lượt 1 một lần. Lần mới không nhận bằng chứng, tool history hoặc đáp án thất bại của lần đầu. Chỉ chuyển loại lỗi. Nếu thiếu dữ liệu, prompt yêu cầu đổi cách tìm và bỏ bộ lọc chưa chắc chắn. Nếu trích dẫn không hợp lệ, prompt yêu cầu lấy đúng đoạn của từng đối tượng và chép nguyên văn. Agent vẫn tự chọn công cụ, có thể chọn lại cách tìm trước đó. Cảnh báo về số liệu, bản dịch hay nguồn chưa đánh dấu chỉ ngăn lưu cache. Chúng không kích hoạt lần chạy mới.
4. Lần thứ hai có đáp án/nguồn hợp lệ: chỉ trả kết quả lần hai; giữ nguồn, bản dịch, bảng chỉ số và ảnh theo nguồn. Cảnh báo của lần đầu không gắn vào đáp án đã kiểm của lần hai.
5. Lần thứ hai vẫn thiếu: trả thông báo cố định, `insufficient_evidence=true`, `needs_clarification=true`; `sources`, `stats`, `images` rỗng. Nếu không xác minh được trích dẫn thì giữ `unverified=true`. Không hiển thị nguyên văn đáp án model bị chặn. Giao diện có sẵn phần yêu cầu người dùng viết rõ tên đối tượng và điều kiện.

Chào hỏi/ngữ cảnh ứng dụng (`direct`) và câu hỏi model chủ động yêu cầu làm rõ (`clarify`) trả ngay; đây không phải tra cứu thất bại. Lỗi API/credit/auth/timeout/đầu ra sai schema/thiếu tool vẫn trả lỗi, không chạy lại cả câu. Lỗi database/media cũng giữ cách xử lý hiện có. Đây là kiểm điều kiện có nguồn/nội dung và kiểm quote hiện có, không phải bộ chứng minh ngữ nghĩa mọi câu chữ.

## Giới hạn và số đo

- Mỗi lần chạy: `AGENT_MAX_ROUNDS` từ một đến ba, lượt cuối chỉ `final_answer`, tối đa bốn công cụ/lượt theo cấu hình mặc định. Final sai vẫn dừng lần chạy ngay.
- Cả câu: tối đa sáu lượt agent; HTTP retry vẫn tối đa một lần trong lượt lỗi. Nếu cả hai lần đều dùng ba lượt và mỗi lượt có retry thì tối đa mười hai lần thử HTTP. Không suy số HTTP thực tế hoặc chi phí từ số lượt agent.
- `requests`/`steps` của response cộng cả hai lần chạy. `agent_rounds`, token/HTTP/thời gian trong measurement cũng cộng cả hai; `agent_attempts` tối đa hai. `agent_restart` chỉ log lý do và số lần chạy, không log đáp án bị chặn.
- Chỉ cache đáp án có nguồn/bản dịch hợp lệ theo hợp đồng cũ; cache hit trả 0 lượt/0 HTTP, không khởi động agent. Source revision đổi tự tách cache cũ, không flush Redis hoặc đổi dữ liệu game.
- Câu cần bắt đầu lại có thể tốn thời gian/token của hai lần chạy. Đây không phải vòng lặp tới khi có đáp án và không bảo đảm lần hai sẽ tìm được nguồn.

## Kiểm chứng

[Báo cáo thực thi](../chat-restart-evaluation.json) ghi kiểm đỏ trước sửa, unit/API/cache/metrics, runtime Docker với HTTP model giả và hash prompt. Không dùng các kiểm giả lập để khẳng định chất lượng hoặc độ trễ OpenAI thật; không chạy bộ trả phí hoặc tải 50 người trong thay đổi này.

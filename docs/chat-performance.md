# Đo hiệu năng và cache đáp án chat

Triển khai ngày 01/12/2026. Chat giữ một agent và trần 3 lượt Gemini; cache miss/bypass vẫn chạy vòng lặp và kiểm nguồn như trước. Không thêm lượt để dịch hoặc kiểm trích dẫn.

## Hợp đồng API

`POST /api/chat` nhận thêm `use_cache` (mặc định `true`). Đặt `false` để xử lý mới, không đọc hoặc ghi cache; `make evaluate-chat` luôn dùng chế độ này để tránh lấy đáp án cũ khi đánh giá.

Response bổ sung:

| Trường | Ý nghĩa trong lần gọi API hiện tại |
| --- | --- |
| `requests` | Số lượt điều phối agent; cache hit là 0, cache miss tối đa 3 |
| `http_requests` | Số lần gọi HTTP transport Gemini, gồm retry/fallback và lần kết nối thất bại |
| `cache_hit` | `true` khi đáp án được lấy từ Redis |
| `steps` | Công cụ agent đã gọi trong lần xử lý này; cache hit là danh sách rỗng |

Cache hit giữ nguyên `answer`, `sources` (gốc và `text_vi`), `stats` và thứ tự citation. Không trả lại bộ đếm của lần tạo đáp án. `http_requests` đếm các lần thử ở client, không chứng minh Google đã nhận hoặc tính quota cho từng lần, đặc biệt khi lỗi mạng/timeout. Trường này không đếm request Redis/Qdrant/PostgreSQL. `requests` tiếp tục có nghĩa là lượt agent.

## Log và thời gian

`make logs-api` có dòng truy cập kèm `requests=N http_requests=M cache=... trace_id=...`. Khi lỗi trước khi service trả kết quả, dòng truy cập vẫn có thể ghi `requests=?`; bản ghi JSON `chat_metrics` có số lượt đã bắt đầu và HTTP đã thử ngay cả khi thất bại.

Các event JSON dùng cùng `trace_id` cho một request:

- `gemini_http`: một lần thử HTTP, model, mã HTTP hoặc `error`, `elapsed_ms`.
- `gemini_turn`: một lượt model, `round`, `elapsed_ms`; bao gồm thời gian retry/fallback và chờ retry trong lượt đó.
- `tool`: một công cụ đã thực thi, tên công cụ và lượt; không ghi arguments hoặc nguồn.
- `cache_wait`, `cache_read`, `cache_write`: thời gian chờ câu hỏi giống nhau và I/O Redis.
- `chat_metrics`: tổng thời gian xử lý route/service, số lượt agent, số HTTP, số công cụ, trạng thái cache và tổng thời gian theo từng loại event.

Các thời gian được đo ở các tầng lồng nhau; không cộng `gemini_http` vào `gemini_turn` để tính tổng vì sẽ đếm trùng. `total_ms` ở route/service không bao gồm chờ dependency PostgreSQL trước khi vào route, hoặc thời gian serialize/gửi response. Thời gian trên dòng truy cập bao phủ phần xử lý HTTP trong middleware. Telemetry dùng ContextVar để không trộn bộ đếm giữa các request đồng thời. Log đo mới không chứa API key, câu hỏi, prompt, history hoặc toàn văn nguồn. Log truy cập cũ vẫn có câu hỏi rút gọn.

## Cache hợp lệ

**Ảnh (02/12/2026, bước 1–5):** cache JSON giữ cả images (metadata, không có byte/base64). Hit giữ ảnh với 0 lượt/0 HTTP, không truy lại DB/file ảnh. Payload cũ thiếu images đọc thành []; URL/ID ảnh hoặc source_ids hỏng làm cache miss và tạo mới theo cơ chế có sẵn. Đổi code tự đổi source_revision; khi thay dữ liệu/duyệt ảnh phải tăng CHAT_CACHE_VERSION và nạp lại backend. Endpoint media vẫn kiểm approved/hash/file; URL trong cache có thể trả 404 nếu ảnh đã bị thu hồi hoặc mất. UI hiện “Không tải được ảnh”, giữ chữ/nguồn và tắt nút mở ảnh lỗi; không tự gọi lại chat. Ảnh tải lazy, khung nhỏ có chiều cao cố định, chỉ hiện 4 ảnh đầu; xem thêm tối đa 10. [Kiểm chứng backend](chat-images-evaluation.json), [kiểm chứng UI](chat-gallery-evaluation.json).

Chỉ lưu đáp án có nguồn đã qua bước kiểm quote, không `insufficient_evidence`, `unverified`, `needs_clarification` hoặc `warnings`; mọi nguồn phải có `text` và `text_vi` không rỗng. Không lưu chào hỏi/direct, câu hỏi lại, lỗi, đáp án thiếu nguồn/bản dịch hoặc payload trên 1 MB. Điều kiện này không thay thế việc đánh giá độ đúng ngữ nghĩa hoặc chất lượng bản dịch.

Khóa SHA-256 có tiền tố `ashen:chat:v1:`; không chứa câu hỏi dạng rõ. Khóa xét chính xác câu hỏi, hai cặp hỏi–đáp thực sự được gửi model (đáp án lịch sử cắt 1.500 ký tự), bộ lọc, limit, cấu hình không chứa bí mật và mã băm mã nguồn/prompt của bản triển khai. Đổi model, prompt/code hoặc phiên bản dữ liệu tạo khóa khác. Câu hỏi giống nhau nhưng lịch sử khác không dùng chung đáp án; muốn thử hit dễ nhất, gửi cùng payload hoặc mở cuộc trò chuyện mới rồi hỏi cùng câu.

Redis lưu response đã kiểm, có thể chứa thông tin model nhắc lại từ câu hỏi/history; đây không phải bộ nhớ người dùng dài hạn. Ứng dụng hiện không có tài khoản hoặc dữ liệu theo quyền riêng. Nếu thêm tài khoản/tenant/quyền truy cập, phải bổ sung phạm vi người dùng/quyền vào khóa trước khi dùng cache cho dữ liệu đó.

Cache JSON hỏng được xem là miss và được tạo lại. Redis lỗi hoặc timeout không làm hỏng đáp án: xử lý bình thường, ghi `cache_unavailable`, không retry Redis. Timeout kết nối/đọc Redis là 0,2 giây mỗi thao tác I/O, không phải cam kết tổng độ trễ tuyệt đối. Chỉ các yêu cầu cùng khóa trong một tiến trình được gộp bằng khóa tạm để tránh gọi Gemini trùng; chưa có khóa phân tán giữa nhiều worker/replica. Request bypass không tham gia gộp.

## Cấu hình và làm mới

| Biến môi trường | Mặc định | Công dụng |
| --- | --- | --- |
| `CHAT_CACHE_ENABLED` | `true` | Bật cache; đặt `false` rồi tạo lại backend để tắt |
| `CHAT_CACHE_TTL_SECONDS` | `600` | Cache hết hạn sau 10 phút; cho phép 1–86.400 giây |
| `CHAT_CACHE_VERSION` | `1` | Phiên bản nguồn dữ liệu, tối đa 80 ký tự |

Sau khi ingest thay dữ liệu, sửa facts/relations hoặc index lại vector, tăng `CHAT_CACHE_VERSION` trong `.env` rồi chạy `make backend` (hoặc `make dev`). Không có tự động theo dõi thay đổi dữ liệu: nếu không đổi phiên bản, đáp án có thể cũ đến hết TTL. Đổi phiên bản chỉ chuyển namespace; các khóa cũ tự hết hạn, không dùng `FLUSHDB` hoặc xóa dữ liệu Redis khác. Mã nguồn/prompt được băm một lần mỗi tiến trình; sửa chúng cần build/nạp lại image như quy trình hiện tại.

Redis Compose không lưu RDB/AOF, giới hạn `maxmemory=64mb`, loại khóa theo `allkeys-lru` khi đầy. Cache có thể bị loại trước TTL hoặc mất khi restart Redis; đó là miss bình thường. `make backend` không tự xóa cache khi dữ liệu chưa đổi. PostgreSQL vẫn là dependency bắt buộc của route, kể cả cache hit; Qdrant client vẫn được khởi tạo theo dependency hiện có.

## Kiểm chứng

- Unit: `cd backend; .venv/Scripts/python -m pytest tests/unit -q`.
- Redis thật: đặt `TEST_REDIS=1`, chạy `.venv/Scripts/python -m pytest tests/integration/test_chat_cache.py -q`; dùng khóa test riêng và dọn sau kiểm tra.
- So sánh cache miss/hit/bypass bằng cùng câu hỏi và cùng history; phân biệt số đo HTTP giả với Gemini thật. Không dùng benchmark giả để kết luận độ trễ Google thực tế.
- Đo chất lượng chat mới bằng `make evaluate-chat ONLY="..."`; script luôn bỏ qua cache, vẫn tốn hạn mức Gemini. Không gọi toàn bộ chỉ để thử cache.

Nguồn API đã đối chiếu: [Redis SET với EX](https://redis.io/docs/latest/commands/set/), [redis-py connection/retry](https://redis.readthedocs.io/en/stable/connections.html), [Python ContextVar](https://docs.python.org/3.13/library/contextvars.html). Dự án dùng Python 3.13.5, redis-py 8.1.0 và Redis server 8.2.11; cấu hình retry cũng được kiểm theo thư viện cài tại máy.

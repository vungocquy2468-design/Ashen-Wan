# Đo hiệu năng và cache đáp án chat

Chat dùng một agent OpenAI Responses (gpt-6-luna/low), tối đa ba lượt/lần chạy và bắt đầu lại một lần khi thiếu thông tin/nguồn ([chat-restart.md](chat-restart.md), [openai-migration.md](openai-migration.md)). Cache miss/bypass vẫn chạy vòng lặp và kiểm nguồn đầy đủ; không thêm lượt để dịch hoặc kiểm trích dẫn. Sau kiểm quyền, `POST /api/chat` ghi một upsert `chat_usage` (transaction riêng, timeout 2s) để đếm câu hỏi, kể cả cache hit; lỗi đếm chỉ ghi warning ([admin-account-access.md](admin-account-access.md)). Số đo lịch sử: `git show 96a7556:docs/chat-performance.md`.

## Hợp đồng API

`POST /api/chat` nhận thêm `use_cache` (mặc định `true`). Đặt `false` để xử lý mới, không đọc hoặc ghi cache; `make evaluate-chat` luôn dùng chế độ này để tránh lấy đáp án cũ khi đánh giá.

Response bổ sung:

| Trường | Ý nghĩa trong lần gọi API hiện tại |
| --- | --- |
| `requests` | Số lượt điều phối agent; cache hit là 0, cache miss tối đa 3 |
| `http_requests` | Số lần gọi HTTP OpenAI, gồm retry và lần kết nối thất bại |
| `cache_hit` | `true` khi đáp án được lấy từ Redis |
| `steps` | Công cụ agent đã gọi trong lần xử lý này; cache hit là danh sách rỗng |

Cache hit giữ nguyên `answer`, `sources` (gốc và `text_vi`), `stats` và thứ tự citation. Không trả lại bộ đếm của lần tạo đáp án. `http_requests` đếm các lần thử ở client, không chứng minh OpenAI đã nhận hoặc tính phí cho từng lần, đặc biệt khi lỗi mạng/timeout. Trường này không đếm request Redis/Qdrant/PostgreSQL. `requests` tiếp tục có nghĩa là lượt agent.

## Log và thời gian

`make logs-api` có dòng truy cập kèm `requests=N http_requests=M cache=... trace_id=...`. Khi lỗi trước khi service trả kết quả, dòng truy cập vẫn có thể ghi `requests=?`; bản ghi JSON `chat_metrics` có số lượt đã bắt đầu và HTTP đã thử ngay cả khi thất bại.

Các event JSON dùng cùng `trace_id` cho một request:

- `llm_http`: một lần thử HTTP, provider, model, mã HTTP hoặc `error`, `elapsed_ms`.
- `llm_turn`: một lượt model, `round`, `elapsed_ms`; gồm thời gian retry và chờ retry trong lượt đó.
- `tool`: một công cụ đã thực thi, tên công cụ và lượt; không ghi arguments hoặc nguồn.
- `agent_output_error`: kết quả model không dùng được, `reason`, `round`, `model` thực tế, cùng `trace_id`. `no_tool_call` là không có lời gọi công cụ; `invalid_final_answer` là tham số final_answer không qua schema. Nhánh validation có `error_count` và tối đa 20 mục `errors` gồm `field`/`type`; không ghi input hoặc thông điệp validation.
- `cache_wait`, `cache_read`, `cache_write`: thời gian chờ câu hỏi giống nhau và I/O Redis.
- `chat_metrics`: tổng thời gian xử lý route/service, số lượt agent, số HTTP, số công cụ, trạng thái cache và tổng thời gian theo từng loại event.

Các thời gian được đo ở các tầng lồng nhau; không cộng `llm_http` vào `llm_turn` để tính tổng vì sẽ đếm trùng. `total_ms` ở route/service không bao gồm chờ dependency PostgreSQL trước khi vào route, hoặc thời gian serialize/gửi response. Thời gian trên dòng truy cập bao phủ phần xử lý HTTP trong middleware. Telemetry dùng ContextVar để không trộn bộ đếm giữa các request đồng thời. Log đo mới không chứa API key, câu hỏi, prompt, history hoặc toàn văn nguồn. Log truy cập cũ vẫn có câu hỏi rút gọn.

## Cache hợp lệ

**Ảnh:** cache JSON giữ metadata `images` (không có byte/base64); hit trả ảnh với 0 lượt/0 HTTP, không truy lại DB/file. Payload cũ thiếu images đọc thành `[]`; URL/ID ảnh hoặc `source_ids` hỏng làm cache miss. Đổi code tự đổi `source_revision`; thay dữ liệu/duyệt ảnh thì tăng `CHAT_CACHE_VERSION` và nạp lại backend. Endpoint media vẫn kiểm approved/hash/file, nên URL trong cache có thể trả 404 nếu ảnh đã bị thu hồi; UI hiện “Không tải được ảnh”, giữ chữ/nguồn, không tự gọi lại chat. Web render mọi ảnh trong response (tối đa 10) với `loading=lazy`/`decoding=async`. Không gửi byte ảnh vào Redis hay vào model.

Chỉ lưu đáp án có nguồn đã qua bước kiểm quote, không `insufficient_evidence`, `unverified`, `needs_clarification` hoặc `warnings`; mọi nguồn phải có `text` và `text_vi` không rỗng. Không lưu chào hỏi/direct, câu hỏi lại, lỗi, đáp án thiếu nguồn/bản dịch hoặc payload trên 1 MB. Điều kiện này không thay thế việc đánh giá độ đúng ngữ nghĩa hoặc chất lượng bản dịch.

Khóa SHA-256 có tiền tố `ashen:chat:v1:`; không chứa câu hỏi dạng rõ. Khóa xét chính xác câu hỏi, hai cặp hỏi–đáp thực sự được gửi model (đáp án lịch sử cắt 1.500 ký tự), bộ lọc, limit, cấu hình không chứa bí mật và mã băm mã nguồn/prompt của bản triển khai. Đổi model, prompt/code hoặc phiên bản dữ liệu tạo khóa khác. Câu hỏi giống nhau nhưng lịch sử khác không dùng chung đáp án; muốn thử hit dễ nhất, gửi cùng payload hoặc mở cuộc trò chuyện mới rồi hỏi cùng câu.

Redis lưu response đã kiểm, có thể chứa thông tin model nhắc lại từ câu hỏi/history; đây không phải bộ nhớ người dùng dài hạn. Tài khoản chỉ quyết định có được chat hay không; dữ liệu tra cứu giống nhau với mọi người nên khóa không chứa người dùng. Nếu sau này có dữ liệu theo quyền riêng, phải thêm phạm vi người dùng/quyền vào khóa.

Cache JSON hỏng được xem là miss và được tạo lại. Redis lỗi hoặc timeout không làm hỏng đáp án: xử lý bình thường, ghi `cache_unavailable`, không retry Redis. Timeout kết nối/đọc Redis là 0,2 giây mỗi thao tác I/O, không phải cam kết tổng độ trễ tuyệt đối. Chỉ các yêu cầu cùng khóa trong một tiến trình được gộp bằng khóa tạm để tránh gọi OpenAI trùng; chưa có khóa phân tán giữa nhiều worker/replica. Request bypass không tham gia gộp.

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
- So sánh cache miss/hit/bypass bằng cùng câu hỏi và cùng history; phân biệt số đo HTTP giả với OpenAI thật. Không dùng benchmark giả để kết luận độ trễ OpenAI thực tế.
- Đo chất lượng chat mới bằng `make evaluate-chat ONLY="..."`; script luôn bỏ qua cache, vẫn tốn phí OpenAI. Không gọi toàn bộ chỉ để thử cache.

Nguồn API đã đối chiếu: [Redis SET với EX](https://redis.io/docs/latest/commands/set/), [redis-py connection/retry](https://redis.readthedocs.io/en/stable/connections.html), [Python ContextVar](https://docs.python.org/3.13/library/contextvars.html). Dự án dùng Python 3.13.5, redis-py 8.1.0 và Redis server 8.2.11; cấu hình retry cũng được kiểm theo thư viện cài tại máy.

## Chẩn đoán lỗi đầu ra 502

Khi API trả 502 sau lượt model, dùng `make logs-api`, tìm `agent_output_error` rồi lọc cùng `trace_id` với `llm_http`/`chat_metrics`. `reason=no_tool_call`: kiểm khai báo/chế độ gọi công cụ; `reason=invalid_final_answer`: xem `field`/`type` (ví dụ `answer/missing` hoặc `citations.0.quote/string_too_short`) và đối chiếu schema `FinalAnswer`. `model` lấy từ lần thử HTTP gần nhất trong ContextVar; không có context thì là null. Tên trường ngoài schema bị che thành `<extra>`; `error_count` là tổng, `errors` tối đa 20 mục. Event không ghi arguments, answer, quote, bản dịch, prompt/history, input/msg/ctx của ValidationError hay khóa API; không bật log raw payload để tìm lỗi.

```json
{"event":"agent_output_error","trace_id":"16f7533c515945ec","status":"error","reason":"invalid_final_answer","round":2,"model":"gpt-6-luna","error_count":2,"errors":[{"field":"answer","type":"missing"},{"field":"<extra>","type":"extra_forbidden"}]}
```

Đã gọi `final_answer` thì dừng ngay cả khi sai schema: không thêm lượt sửa lỗi, không nạp câu lỗi vào cache.

## Ảnh và độ trễ

Gắn ảnh tốn một lần tra metadata và kiểm hash trước response (đo trong Docker: trung vị ~1–17ms với một nguồn, ~117ms với tám nhóm/9 ảnh), rồi browser tải/giải mã. Ảnh không thêm lượt model. Khi chat chậm, xem `llm_turn` trong `chat_metrics` trước: thường gần như toàn bộ thời gian nằm ở model.

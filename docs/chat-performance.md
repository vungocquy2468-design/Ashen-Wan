# Đo hiệu năng và cache đáp án chat

**Đếm câu hỏi — 05/12/2026:** sau kiểm quyền và body hợp lệ, `POST /api/chat` ghi thêm một upsert `chat_usage` (transaction riêng, timeout 2s) trước tra cứu. Đếm cả cache hit và lỗi model; lỗi đếm chỉ ghi warning, không chặn chat. Chưa đo độ trễ thêm; một upsert theo khóa chính, nhỏ so với lượt model. [Chi tiết](admin-account-access.md).

**Cập nhật provider 04/12/2026:** luồng chat hiện dùng OpenAI Responses (gpt-6-luna/low), prompt giữ nguyên và tối đa ba lượt/lần chạy; service bắt đầu lại một lần khi thiếu thông tin/nguồn, tổng tối đa sáu lượt/câu. Không bắt đầu lại vì lỗi API. [Hợp đồng](chat-restart.md). Xem [hợp đồng/cấu hình/log mới và kiểm chứng](openai-migration.md). Các mô tả, ảnh chụp và số đo nhà cung cấp cũ phía dưới thuộc triển khai trước lần chuyển này; không dùng làm benchmark OpenAI. Luồng dữ liệu/ảnh/kiểm nguồn không đổi.

Triển khai ngày 01/12/2026. Chat giữ một agent và trần 3 lượt nhà cung cấp cũ; cache miss/bypass vẫn chạy vòng lặp và kiểm nguồn như trước. Không thêm lượt để dịch hoặc kiểm trích dẫn.

## Hợp đồng API

`POST /api/chat` nhận thêm `use_cache` (mặc định `true`). Đặt `false` để xử lý mới, không đọc hoặc ghi cache; `make evaluate-chat` luôn dùng chế độ này để tránh lấy đáp án cũ khi đánh giá.

Response bổ sung:

| Trường | Ý nghĩa trong lần gọi API hiện tại |
| --- | --- |
| `requests` | Số lượt điều phối agent; cache hit là 0, cache miss tối đa 3 |
| `http_requests` | Số lần gọi HTTP transport nhà cung cấp cũ, gồm retry/fallback và lần kết nối thất bại |
| `cache_hit` | `true` khi đáp án được lấy từ Redis |
| `steps` | Công cụ agent đã gọi trong lần xử lý này; cache hit là danh sách rỗng |

Cache hit giữ nguyên `answer`, `sources` (gốc và `text_vi`), `stats` và thứ tự citation. Không trả lại bộ đếm của lần tạo đáp án. `http_requests` đếm các lần thử ở client, không chứng minh Google đã nhận hoặc tính quota cho từng lần, đặc biệt khi lỗi mạng/timeout. Trường này không đếm request Redis/Qdrant/PostgreSQL. `requests` tiếp tục có nghĩa là lượt agent.

## Log và thời gian

`make logs-api` có dòng truy cập kèm `requests=N http_requests=M cache=... trace_id=...`. Khi lỗi trước khi service trả kết quả, dòng truy cập vẫn có thể ghi `requests=?`; bản ghi JSON `chat_metrics` có số lượt đã bắt đầu và HTTP đã thử ngay cả khi thất bại.

Các event JSON dùng cùng `trace_id` cho một request:

- `legacy_llm_http`: một lần thử HTTP, model, mã HTTP hoặc `error`, `elapsed_ms`.
- `legacy_llm_turn`: một lượt model, `round`, `elapsed_ms`; bao gồm thời gian retry/fallback và chờ retry trong lượt đó.
- `tool`: một công cụ đã thực thi, tên công cụ và lượt; không ghi arguments hoặc nguồn.
- `agent_output_error`: kết quả model không dùng được, `reason`, `round`, `model` thực tế (kể cả fallback), cùng `trace_id`. `no_tool_call` là không có lời gọi công cụ; `invalid_final_answer` là tham số final_answer không qua schema. Nhánh validation có `error_count` và tối đa 20 mục `errors` gồm `field`/`type`; không ghi input hoặc thông điệp validation.
- `cache_wait`, `cache_read`, `cache_write`: thời gian chờ câu hỏi giống nhau và I/O Redis.
- `chat_metrics`: tổng thời gian xử lý route/service, số lượt agent, số HTTP, số công cụ, trạng thái cache và tổng thời gian theo từng loại event.

Các thời gian được đo ở các tầng lồng nhau; không cộng `legacy_llm_http` vào `legacy_llm_turn` để tính tổng vì sẽ đếm trùng. `total_ms` ở route/service không bao gồm chờ dependency PostgreSQL trước khi vào route, hoặc thời gian serialize/gửi response. Thời gian trên dòng truy cập bao phủ phần xử lý HTTP trong middleware. Telemetry dùng ContextVar để không trộn bộ đếm giữa các request đồng thời. Log đo mới không chứa API key, câu hỏi, prompt, history hoặc toàn văn nguồn. Log truy cập cũ vẫn có câu hỏi rút gọn.

## Cache hợp lệ

**Ảnh (02/12/2026, bước 1–7):** cache JSON giữ cả images (metadata, không có byte/base64). Hit giữ ảnh với 0 lượt/0 HTTP, không truy lại DB/file ảnh. Payload cũ thiếu images đọc thành []; URL/ID ảnh hoặc source_ids hỏng làm cache miss và tạo mới theo cơ chế có sẵn. Đổi code tự đổi source_revision; khi thay dữ liệu/duyệt ảnh phải tăng CHAT_CACHE_VERSION và nạp lại backend. Endpoint media vẫn kiểm approved/hash/file; URL trong cache có thể trả 404 nếu ảnh đã bị thu hồi hoặc mất. UI hiện “Không tải được ảnh”, giữ chữ/nguồn và tắt nút mở ảnh lỗi; không tự gọi lại chat. Ảnh tải lazy, khung nhỏ có chiều cao cố định, chỉ hiện 4 ảnh đầu; xem thêm tối đa 10. Kiểm chứng backend (báo cáo đã gỡ, còn trong Git `96a7556`), kiểm chứng UI (báo cáo đã gỡ, còn trong Git `96a7556`). Bước 6 thêm năm ảnh và tăng riêng cache version, tạo lại backend: payload cũ không chạm khóa mới, hit giữ sáu ảnh và 0 lượt/0 HTTP. Sáu JPEG tổng 166.336 byte; 5 GET/ảnh qua proxy local có median khoảng 24,8–43,2ms, ETag trả 304; đây là đo HTTP local khi server/filesystem đã nóng, không phải độ trễ Internet hay nhà cung cấp cũ. Không thêm byte ảnh vào Redis hoặc lượt model. Số đo bước 6 (báo cáo đã gỡ, còn trong Git `96a7556`).

Chỉ lưu đáp án có nguồn đã qua bước kiểm quote, không `insufficient_evidence`, `unverified`, `needs_clarification` hoặc `warnings`; mọi nguồn phải có `text` và `text_vi` không rỗng. Không lưu chào hỏi/direct, câu hỏi lại, lỗi, đáp án thiếu nguồn/bản dịch hoặc payload trên 1 MB. Điều kiện này không thay thế việc đánh giá độ đúng ngữ nghĩa hoặc chất lượng bản dịch.

Khóa SHA-256 có tiền tố `ashen:chat:v1:`; không chứa câu hỏi dạng rõ. Khóa xét chính xác câu hỏi, hai cặp hỏi–đáp thực sự được gửi model (đáp án lịch sử cắt 1.500 ký tự), bộ lọc, limit, cấu hình không chứa bí mật và mã băm mã nguồn/prompt của bản triển khai. Đổi model, prompt/code hoặc phiên bản dữ liệu tạo khóa khác. Câu hỏi giống nhau nhưng lịch sử khác không dùng chung đáp án; muốn thử hit dễ nhất, gửi cùng payload hoặc mở cuộc trò chuyện mới rồi hỏi cùng câu.

Redis lưu response đã kiểm, có thể chứa thông tin model nhắc lại từ câu hỏi/history; đây không phải bộ nhớ người dùng dài hạn. Ứng dụng hiện không có tài khoản hoặc dữ liệu theo quyền riêng. Nếu thêm tài khoản/tenant/quyền truy cập, phải bổ sung phạm vi người dùng/quyền vào khóa trước khi dùng cache cho dữ liệu đó.

Cache JSON hỏng được xem là miss và được tạo lại. Redis lỗi hoặc timeout không làm hỏng đáp án: xử lý bình thường, ghi `cache_unavailable`, không retry Redis. Timeout kết nối/đọc Redis là 0,2 giây mỗi thao tác I/O, không phải cam kết tổng độ trễ tuyệt đối. Chỉ các yêu cầu cùng khóa trong một tiến trình được gộp bằng khóa tạm để tránh gọi nhà cung cấp cũ trùng; chưa có khóa phân tán giữa nhiều worker/replica. Request bypass không tham gia gộp.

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
- So sánh cache miss/hit/bypass bằng cùng câu hỏi và cùng history; phân biệt số đo HTTP giả với nhà cung cấp cũ thật. Không dùng benchmark giả để kết luận độ trễ Google thực tế.
- Đo chất lượng chat mới bằng `make evaluate-chat ONLY="..."`; script luôn bỏ qua cache, vẫn tốn hạn mức nhà cung cấp cũ. Không gọi toàn bộ chỉ để thử cache.

Nguồn API đã đối chiếu: [Redis SET với EX](https://redis.io/docs/latest/commands/set/), [redis-py connection/retry](https://redis.readthedocs.io/en/stable/connections.html), [Python ContextVar](https://docs.python.org/3.13/library/contextvars.html). Dự án dùng Python 3.13.5, redis-py 8.1.0 và Redis server 8.2.11; cấu hình retry cũng được kiểm theo thư viện cài tại máy.

## Mở rộng danh mục ảnh — bước 7

Sau import 1.339 ánh xạ (1.338 approved, một rejected), CHAT_CACHE_VERSION đổi từ answer-images-six-v1-20261202 sang answer-images-catalog-v1-20261202 và backend đã build/nạp lại. Không đổi phần khác của .env hoặc xóa namespace Redis chung. Runtime giả lập transport model nhưng API/agent loop/tools/DB/Redis/file thật kiểm 16 ca/10 alias: câu tám nhóm có chín ảnh trong ba lượt, metadata images 4.651 byte; hit giữ chín ảnh với 0 lượt/0 HTTP/0 tool, bypass chạy mới. 0 Google HTTP, không dùng số đo này để kết luận độ trễ/chất lượng nhà cung cấp cũ thật.

Kho approved riêng theo hash 1.280 file/130.916.662 byte, file lớn nhất 2.594.139 byte. Lấy 12 ảnh mẫu gồm chín bảng và ba file lớn nhất, 3 GET/ảnh qua Docker proxy local: đúng hash/byte/MIME, median khoảng 30,3–127,8ms và ETag 304; Fist rejected và ID lạ trả 404. Đây là keepalive/filesystem đã nóng, không phải Internet benchmark hoặc kiểm HTTP mọi file. Importer đã kiểm toàn bộ manifest/file hai lần. Browser tắt cache kiểm chỉ bốn ảnh tải ban đầu, mở thêm đủ chín/collapse bốn. Báo cáo (báo cáo đã gỡ, còn trong Git `96a7556`), [phạm vi và ngoại lệ](image-catalog.md).

## Chẩn đoán lỗi đầu ra 502 — bước 1 (02/12/2026)

Hai lần hỏi Hollow Soldier đã tra find_entity thành công và nhận HTTP 200 ở lượt trả lời, sau đó API 502; log cũ chưa phân biệt thiếu function_call hay sai FinalAnswer. Từ bản này đọc event agent_output_error theo cùng trace_id với legacy_llm_http/chat_metrics để xác định nhánh. model lấy từ lần thử HTTP gần nhất trong ContextVar, không suy từ model chính khi đã fallback. Không có context thì model là null; không thêm trường public vào ChatResponse.

Ví dụ log giả lập đã kiểm trong Docker:

```json
{"event":"agent_output_error","trace_id":"16f7533c515945ec","status":"error","reason":"invalid_final_answer","round":2,"model":"legacy-3.5-lightweight-model","error_count":2,"errors":[{"field":"answer","type":"missing"},{"field":"<extra>","type":"extra_forbidden"}]}
```

Runbook: dùng make logs-api, tìm agent_output_error rồi lọc cùng trace_id. reason=no_tool_call: kiểm khai báo/chế độ gọi công cụ; reason=invalid_final_answer: xem field/type (ví dụ answer/missing hoặc citations.0.quote/string_too_short), đối chiếu schema FinalAnswer và mô tả gửi nhà cung cấp cũ. Đây là chỉ dẫn điều tra, chưa chứng minh nguyên nhân lỗi lịch sử. Tên trường ngoài schema bị che thành <extra>, kể cả khóa lạ trong citation; error_count là tổng, errors chỉ ghi tối đa 20. Không log arguments, answer, quote, bản dịch, prompt/history, thought signature, input/msg/ctx của ValidationError hoặc khóa API trong event mới. Không bật log raw payload để tìm lỗi.

Ngân sách/retry/HTTP status và thông báo UI giữ nguyên: tối đa ba lượt, lượt cuối chỉ final_answer, đã gọi final_answer thì dừng ngay cả khi sai schema. Không tự thêm lượt sửa lỗi, giảm kiểm nguồn hoặc nạp câu trả lời lỗi vào cache. Code mới đổi source_revision theo cơ chế cũ, không đổi CHAT_CACHE_VERSION/data/.env hoặc flush Redis.

Đã kiểm đỏ bảy ca trước sửa; sau sửa 56 test tập trung/423 unit đạt, không skip. Build/nạp lại backend; bốn ca API Docker với HTTP nhà cung cấp cũ giả lập kiểm thiếu tool, sai final, fallback sai final và câu hợp lệ; API lần lượt 502/502/502/200, đúng trace/model/lượt, không gọi lại để sửa final. Chín HTTP giả lập, 0 HTTP Google; API/loop/tools/PostgreSQL thật, cache bypass. Health PostgreSQL/Qdrant/Redis qua web proxy đạt, năm container healthy, ba file code local/runtime LF-normalized hash khớp. Chưa chấm model thật hoặc xác định trường sai của hai lỗi Hollow Soldier cũ. Báo cáo (báo cáo đã gỡ, còn trong Git `96a7556`). Chờ người dùng đồng ý bước 2; chưa commit.

## Kiểm tra cảm giác chậm sau khi thêm ảnh — 02/12/2026

Người dùng thấy phản hồi chậm sau khi thêm ảnh. Dùng performance-optimization để đối chiếu request thực tế mới nhất và đo riêng images_for_sources; chưa sửa tối ưu nào.

Câu Fire Keeper lúc 22:01:01–22:01:38 Việt Nam, trace 8b8bd180cbd34f63: tổng backend 37.052,647ms, legacy_llm_turn 36.951,312ms (**99,727%**), phần còn lại 101,335ms gồm công cụ/cache/kiểm và gắn ảnh. Model chính lượt 2 trả 503 (1.396,851ms), fallback trả 200 sau 33.888,487ms. Hai lượt agent/ba HTTP/một find_entity; cache miss. GET ảnh sau response trả 304, log khoảng 0,1s (đã làm tròn). 200 thành công ở request này không có lỗi đầu ra 502.

Đo riêng trong Docker với PostgreSQL/file thật, Source đã kiểm từ fixture, connection đã có, bảy mẫu tuần tự mỗi ca, không gọi nhà cung cấp cũ:

| Ca | Nguồn/ảnh | Trung vị gắn ảnh |
| --- | --- | ---: |
| Fire Keeper | 1/1 | 10,975ms |
| Iudex Gundyr | 1/1 | 16,947ms |
| Tám nhóm | 8/9 | 117,438ms |
| Khu vực chưa có ảnh | 1/0 | 0,965ms |

Ảnh có chi phí tra metadata/đọc và kiểm hash trước response, rồi tải/giải mã trên browser. Ảnh không thêm lượt model hoặc gửi byte ảnh vào nhà cung cấp cũ. Request thực tế trên chậm chủ yếu ở Google/fallback. Chưa có A/B cùng câu/history/model/cache trước và sau tính năng ảnh nên không khẳng định mức tăng chính xác hoặc khái quát mọi câu/mạng. Bản đo attachment có thể dùng cache filesystem nóng; chưa đo paint/browser/Internet trong lượt này. Sau sửa app code, source_revision tự đổi khóa cache, nên cache của bản code cũ không hit; miss không chứng minh do riêng việc thêm ảnh.

Số đo và giới hạn (báo cáo đã gỡ, còn trong Git `96a7556`). Không đổi code/config/data/retry/UI hoặc commit. Tiếp tục chờ người dùng đồng ý bước 2 của xử lý 502; phép đo này không tự mở rộng phạm vi sửa lỗi.

## 03/12/2026 — Mở rộng ảnh ngoài tám ô

Chỉ tăng CHAT_CACHE_VERSION từ answer-images-catalog-v1-20261202 thành answer-images-extra-v1-20261203 sau import metadata ảnh; phần còn lại cấu hình không đổi, không FLUSHDB. Prompt/mô tả công cụ Fire Keeper cũng đổi source_revision. Cache miss/bypass giữ trần ba lượt, hit 0 lượt/0 HTTP. Runtime thật với HTTP model giả kiểm đúng namespace cũ/mới, cache giữ images và chỉ xóa key thử nghiệm.

391 ánh xạ mới thêm 332 file riêng/166.495.450 byte; tổng approved 1.612 file/297.412.112 byte. Ảnh khu vực/quái có thể lớn hơn icon; giữ nguyên byte nguồn, tối đa 5 MiB/file. Ca tám nhóm mới trả 10 metadata ảnh/5.175 byte (UTF-8 JSON của riêng images theo script); không phải kích thước toàn response. Browser Docker 1440/390px chỉ yêu cầu bốn media đầu trước xem thêm, 4→10→4 và phóng to đạt. Không gửi ảnh vào nhà cung cấp cũ hoặc thêm lượt model. Chưa đo lại latency ảnh bằng bộ bảy mẫu/A-B; số đo ngày 02/12 ở trên không đại diện bộ ảnh lớn mới. Kiểm chứng và giới hạn (báo cáo đã gỡ, còn trong Git `96a7556`).

## 03/12/2026 — Bỏ Xem thêm/Thu gọn ảnh

Gallery render ngay toàn bộ ảnh trong response, tối đa 10 theo hợp đồng hiện có. Native loading=lazy/decoding=async vẫn giữ; browser có thể tải nhiều hơn bốn file ban đầu tùy viewport và cơ chế preload, không còn bảo đảm giới hạn bốn request ảnh trước thao tác mở rộng. Không đồng nhất render toàn bộ thẻ với ép tải mọi file lập tức. Những số đo chỉ tải bốn ảnh/4→N→4 phía trên là lịch sử trước thay đổi này.

Không đổi backend, dữ liệu, nhà cung cấp cũ, source_revision backend hoặc CHAT_CACHE_VERSION; không thêm request chat/model. 13 web test/build và browser production preview/Docker ở năm bề rộng đạt, media thật qua proxy, 0 Google HTTP. Chưa đo A/B latency/Internet sau thay đổi. Kiểm chứng (báo cáo đã gỡ, còn trong Git `96a7556`).

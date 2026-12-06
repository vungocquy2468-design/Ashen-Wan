# OpenAI Responses — cấu hình và chuyển đổi 04/12/2026

Backend hiện dùng SDK Python chính thức `openai==3.63.0` (chuyển ngày 05/12), Responses qua HTTPX2, model `gpt-6-luna`; không gọi nhà cung cấp cũ hoặc chuyển model dự phòng. Prompt `backend/app/rag/prompts/agent.md`, prompt judge và các mô tả công cụ giữ nguyên nội dung trong lần chuyển này. Các số đo nhà cung cấp cũ và báo cáo JSON trước ngày chuyển là lịch sử, không phải kết quả OpenAI mới.

## Cấu hình đang có hiệu lực

| Biến | Mặc định | Ý nghĩa |
| --- | --- | --- |
| `OPENAI_API_KEY` | rỗng | Secret chỉ đặt trong `.env` bị ignore, không gửi vào prompt/client/log |
| `OPENAI_MODEL` | `gpt-6-luna` | Model gọi qua `https://api.openai.com/v1/responses` |
| `OPENAI_REASONING_EFFORT` | `low` | Mức suy luận; không phải giới hạn từ hoặc lượt |
| `OPENAI_MAX_OUTPUT_TOKENS` | `16384` | Trần mỗi lượt, gồm reasoning, JSON/câu trả lời và toàn văn nguồn được dịch |
| `AGENT_MAX_ROUNDS` | `3` | Chặn quá ba lượt mỗi lần chạy; tối đa hai lần chạy khi thiếu bằng chứng, tổng sáu lượt/câu. Lượt cuối mỗi lần chỉ `final_answer` |
| `AGENT_MAX_TOOL_CALLS` | `4` | Mặc định bốn công cụ được thực thi mỗi lượt; giữ phạm vi cấu hình 1–8 đã có |
| `CHAT_CACHE_TTL_SECONDS` | `600` | Cache Redis đáp án đã kiểm nguồn/bản dịch |

Không có `LEGACY_LLM_*` trong Settings/Compose đang dùng; đổi key/model cũ không thay cấu hình OpenAI. Python trên host không tự đọc `.env`; Compose truyền các biến trên khi tạo container. Sau khi đổi Python hoặc biến môi trường: `make backend`. Không cần ingest/index hoặc đổi PostgreSQL/Qdrant/Qwen3.

Trần 16.384 không phải lượng output thực dùng. Chưa áp dụng các ngưỡng input 16k/32k hoặc output 4k/8k/16k động đã tư vấn; đó vẫn là thiết kế tối ưu cần benchmark. Chưa có auth/quota/hàng chờ hoặc sổ ngân sách theo người. Bảng 0,625/1,25/2,50 USD mỗi ngày giả định 50 người × 5/10/20 câu và mỗi câu tổng 10k input/3k output theo giá input thường, không phải mức tiền cố định.

## Luồng và hợp đồng

API → chat_service/cache → agent/loop → generator Responses → tools → check_answer → ảnh/response. `GET /api/search` vẫn không gọi LLM.

- Gửi nguyên prompt trong developer message; câu hỏi và tối đa hai lượt history trong user message, đáp án history cắt 1.500 ký tự như trước.
- Khai báo strict JSON Schema từ Pydantic qua `rag/schemas.py`; giữ `$defs`/nullable, bắt đủ thuộc tính và chặn thuộc tính thừa. Mô tả công cụ không bị viết lại.
- Vòng lặp replay output Responses nguyên vẹn, gồm reasoning mã hóa và function_call; kết quả công cụ dùng `function_call_output` ghép bằng `call_id`. Server chạy các công cụ tuần tự như trước.
- `final_answer` kết thúc ngay, kể cả còn tool khác trong response. Sai schema, thiếu tool hoặc incomplete trả lỗi; không gọi thêm lượt sửa. Lượt cuối không thực thi một tra cứu khác dù provider trả sai tool.
- Giữ kiểm quote/bản dịch/stat từ facts và ảnh theo nguồn; không thay API response public. Request JSON của judge dùng `text.format=json_schema`, giữ prompt judge và trần 2.048 output/timeout đầu 30 giây.
- Đáp án cache cũ tách khóa vì cấu hình/provider/mã nguồn thay đổi. Key không tham gia cache hash; đổi secret không làm phân vùng cache. Cache hit vẫn 0 lượt/0 HTTP/token mới; Redis lỗi thì chạy bình thường.

## Retry và lỗi

Một retry HTTP tối đa trong chính lượt lỗi cho mạng/timeout/HTTP 5xx, 429 rate limit tạm thời và JSON HTTP không giải mã được. Tôn trọng retry-after-ms/Retry-After (giây hoặc HTTP date) hợp lệ khi còn deadline, mặc định một giây; không chờ/retry nếu vượt thời gian còn lại. Không đổi provider/model, không retry khi sai key/quyền/cấu hình hoặc 429 insufficient_quota/billing_hard_limit_reached. Incomplete/failed và đầu ra sai schema không được tự chạy lại. Tối đa hai HTTP/lượt; số lượt agent không phải số HTTP hoặc số lần provider đã tính phí.

Timeout đầu 120 giây cho agent, cửa sổ chung 150 giây gồm retry; offline judge 30/60 giây. Lần thử sau chỉ dùng thời gian còn lại. Evaluator không tự chạy lại case lỗi; service được bắt đầu lại agent một lần khi thiếu thông tin/nguồn theo [yêu cầu tiếp theo](chat-restart.md). Lỗi API/schema vẫn báo riêng, không kích hoạt bắt đầu lại.

`ModelError` giữ mã public 429 (quota/rate), 503 (auth/kết nối/tạm thời), 504 (timeout), 502 (đầu ra/config request sai) như các nhóm lỗi cũ. Không trả body lỗi OpenAI/key/prompt ra client hoặc log. Token/usage trên HTTP lỗi mạng có thể không được trả về nên số đo không phải hóa đơn cuối cùng.

## Log usage

Theo yêu cầu tiếp theo: `agent_attempts` đếm số lần chạy (tối đa hai), `agent_rounds`/response `requests` cộng cả hai lần (tối đa sáu). `agent_restart` ghi lý do bắt đầu lại; tổng token/HTTP/thời gian cộng đủ hai lần, không ghi nội dung câu trả lời bị chặn.

- `llm_http`: provider/model/status/thời gian và trace_id, không có payload.
- `llm_turn`: thời gian một lượt, gồm retry nếu có.
- `openai_retry`: call_id/model/status, không có key hoặc body lỗi.
- `chat_metrics`: rounds/HTTP/tool/cache/thời gian cùng `input_tokens`, `output_tokens`, `cached_input_tokens`, `cache_write_input_tokens`, `reasoning_tokens` cộng qua các response có usage. Incomplete vẫn ghi usage trước khi báo lỗi.
- `agent_output_error`: lý do/round/model và đường dẫn field/type đã lọc; không log đầu ra hoặc tên khóa lạ.

Judge offline có measurement context riêng để không mất usage; không chạy judge trong API chat. Malformed error.code hoặc content của judge được chuyển thành lỗi an toàn, không lộ body provider hoặc lỗi kiểu dữ liệu nội bộ.

Input thường, input đọc cache và input ghi cache dùng các mức giá khác nhau; không tính một token hai lần như input thường rồi cộng thêm phí write. `output_tokens` đã gồm reasoning; không cộng reasoning lần nữa. Theo dõi chi tiết retention nếu cần đối soát cache-write 30 phút/12 giờ. Cache Redis đáp án và prompt cache OpenAI là hai cơ chế khác nhau.

## Kiểm chứng lần chuyển

Unit toàn bộ: 474 đạt; integration PostgreSQL/Redis/media/tools: 29 đạt. Compose CPU/GPU validate và build/recreate backend đạt. Prompt agent giữ SHA-256 `3bc58b39e5ca0191970d58c9d23c29d7fefe8220f557c9eac8d5db795753fbbf`; judge giữ `fd8013cbcb30c835838a9c0307eef4fa3903706a62e974a0f539fa091dcd2d44`. Đối chiếu AST xác nhận cả 27 Field descriptions và bảy mô tả Tool không đổi.

Chín ca Docker với PostgreSQL/Redis/media/loop/transport thật và MockTransport OpenAI: câu có nguồn, cache hit/media 200/ETag 304, ba lượt, 503 retry trong lượt, final kèm tool khác, quote sai bị bỏ, thiếu tool, final sai và incomplete. Tổng 15 HTTP giả, không có HTTP OpenAI thật; key không xuất hiện trong log capture. Cache fixture được xóa riêng sau thử, không flush dữ liệu. Đọc độc lập chỉ ra các điểm Retry-After/usage judge/malformed response và đã được sửa với test đỏ trước. Mutation vô hiệu hóa guard lượt cuối khiến test đỏ; khôi phục file và test lại đạt.

Câu thật “Estus Shard dùng để làm gì?”: HTTP 200, hai lượt/hai HTTP, bypass cache, một nguồn có bản dịch/một ảnh, không warning/unverified. Host đo 8,77 giây; metrics server 6.495,986 ms, 8.589 input/234 output, 0 cached input/8.287 cache-write input/0 reasoning token. Đây là một mẫu, không phải benchmark chất lượng/latency/chi phí cho mọi câu hoặc 50 người.

Không chạy cả bộ 44 câu trả phí hoặc judge thật. Các số đo cũ vẫn giữ nguyên; chưa khẳng định OpenAI tốt/rẻ hơn nhà cung cấp cũ bằng so sánh A/B.

## Nguồn triển khai

- [Responses/function calling](https://developers.openai.com/api/docs/guides/function-calling)
- [GPT-6 Luna](https://developers.openai.com/api/docs/models/gpt-6-luna)
- [Reasoning stateless/replay](https://developers.openai.com/api/docs/guides/reasoning#preserve-reasoning-without-stored-responses)
- [Structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs)
- [Prompt caching và usage](https://developers.openai.com/api/docs/guides/prompt-caching)

## Dọn workspace theo yêu cầu tiếp theo — 04/12/2026

Code/test/comment/hướng dẫn và tên file hiện tại đã dọn định danh provider trước đây. Tài liệu/báo cáo lịch sử dùng nhãn trung tính, giữ số đo; không coi số đo trước migration là kết quả OpenAI. Hai prompt giữ nguyên byte so với hash trước migration. 474 unit backend/13 web test/build đạt; backend/web đã build và nạp lại, hash source runtime khớp host, health 200. Không gọi API model trong đợt dọn; lịch sử commit được giữ. Báo cáo dọn workspace (báo cáo đã gỡ, còn trong Git `96a7556`).

## SDK Python chính thức — 05/12/2026

Theo yêu cầu người dùng, transport chuyển sang `from openai import OpenAI`, pin `openai==3.63.0` và `httpx2==2.16.0` (Python 3.13.5; SDK yêu cầu Python >=3.10). `httpx==0.28.1` vẫn phục vụ các phần khác của dự án. Không đổi model/key/config, prompt, tool/schema, giới hạn ba lượt mỗi run hay hợp đồng bắt đầu lại tối đa một lần.

`generator._post` dùng `OpenAI(..., max_retries=0)` và `client.responses.with_raw_response.create(...)`. Đọc raw HTTP JSON của SDK để giữ nguyên các trường output, kể cả reasoning mã hóa và trường bổ sung, trước khi kiểm hợp đồng hiện tại. Giữ `store=false`, fixed base URL OpenAI, `trust_env=false`, không theo redirect. Các lỗi SDK được chuyển về ModelError và chính sách retry/deadline cũ; SDK không tự retry 408/409 hoặc thêm lần thử ngoài phép đo của app. Client được đóng sau mỗi lần HTTP.

Logger `openai` giữ WARNING vì debug của SDK có thể chứa request body; telemetry riêng của dự án vẫn ghi status/model/usage/thời gian, không chứa key hoặc prompt. Usage incomplete vẫn được ghi trước khi chặn đầu ra. Không dùng typed response để thêm field mặc định hoặc làm mất trường cần replay.

Kiểm đỏ: bốn ca mới thất bại trước sửa. Sau chuyển và cập nhật các fixture HTTP giả sang HTTPX2: 497 unit đạt, pip check không có xung đột. Mutation bật retry SDK thành 1 bị ba ca HTTP 408/409/500 bắt; đã khôi phục nguyên byte. Các assertion payload/retry/deadline/schema/metrics có sẵn được giữ; prompt/tool/.env được đối chiếu hash không đổi. Kết quả runtime Docker ghi riêng trong [báo cáo SDK](openai-sdk-evaluation.json); không suy chất lượng/chi phí model thật từ HTTP giả.

Nguồn đúng phiên bản: [SDK chính thức và raw response/retry](https://github.com/openai/openai-python#accessing-raw-response-data-eg-headers), [PyPI openai 3.63.0](https://pypi.org/project/openai/3.63.0/), cùng source SDK đã cài để kiểm `http_response` và HTTPX2. Toàn bộ kiểm SDK trong đợt này dùng key giả/HTTP model giả, không chạy OpenAI thật/judge/evaluate-chat.

### Dependency khi build sạch

Build Docker đầu tiên chọn dependency gián tiếp `opentelemetry-api==1.46.0`, khác môi trường local `1.45.2`. HTTP request bị lỗi trong middleware telemetry của FastAPI 0.162.2: `get_logger` mới chỉ nhận một positional argument trong khi FastAPI truyền ba. Pin `opentelemetry-api==1.45.2` trong requirements để build tái lập trên API logging tương thích; không tắt middleware hoặc bỏ kiểm runtime để né lỗi. Cả hai phiên bản FastAPI/Starlette của local và container giống nhau, đã đối chiếu signature logger để xác định nguyên nhân. [Release OpenTelemetry 1.46.0](https://github.com/open-telemetry/opentelemetry-python/releases/tag/v1.46.0), [bản 1.45.2](https://pypi.org/project/opentelemetry-api/1.45.2/).

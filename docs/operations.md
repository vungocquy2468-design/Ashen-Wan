# Vận hành Docker

Quy trình cài đặt, nạp PostgreSQL và tạo vector nằm trong [README](../README.md). Tra lệnh trong [makefile.md](makefile.md). Các lệnh vận hành chạy tại **gốc dự án**.

## Phạm vi hiện tại

**Ảnh (02/12/2026, bước 3):** collector/importer chạy trên venv extra media/dev (Pillow 13.0.0); endpoint runtime không cần decoder. Migration c6f2b9a4d831 và một ảnh đã nhập; backend mount ./data/media:/media:ro, MEDIA_DIR=/media. Sau đổi ảnh/duyệt trong DB phải tăng CHAT_CACHE_VERSION và tạo lại backend. Đã build/nạp lại riêng backend, giữ web và các dịch vụ dữ liệu. [Lệnh thu/duyệt/import và API thử](../data/media/README.md), [kết quả](media-storage-evaluation.json). Không tự nhập ảnh khi make dev; dữ liệu ảnh cần được kiểm/import bằng CLI, chat/gallery chưa gắn ảnh.

Backend có FastAPI, kiểm tra kết nối, tra cứu SQL chính xác, kết hợp tên PostgreSQL với vector Qdrant và hỏi đáp bằng agent Gemini (agent tự chọn công cụ tra cứu, tối đa 3 request mỗi câu). Web đã có màn chat React dùng chung backend; chưa có đăng nhập, lịch sử chat trên server hoặc bot. Trang preview asset trong suu-tap vẫn chỉ là tư liệu tham khảo.

Mở chat: `make dev` → **http://localhost:25173**. Web container nghe cổng 15173, proxy `/api` đến backend:18000 qua network app. `make stop-web` chỉ dừng web; `make stop` dừng cả dự án, giữ dữ liệu. Healthcheck web đọc trang HTML, không gọi LLM. Ảnh, font và code web được COPY vào image; sau khi sửa dùng lại `make dev`. Đọc [frontend.md](frontend.md) để chạy bằng npm trên host và xem sơ đồ import.

Mọi Dockerfile dùng build context là gốc dự án. `.dockerignore` loại dữ liệu, model, tài liệu, secret và dependency trên máy khỏi context. Image chứa bản sao code tại thời điểm build, không bind mount source hoặc tự cập nhật code từ host.

## Bật API và kiểm tra

Đã nạp dữ liệu theo README, bật backend CPU:

```powershell
make backend
```

### Kiểm tra kết nối

Mở **http://localhost:28000/docs**, Execute `GET /api/health/connections` để kiểm tra PostgreSQL, Qdrant và Redis.

Ba phép kiểm tra là PostgreSQL `SELECT 1`, Qdrant HTTP `/readyz`, Redis `PING`; chúng không nhập dữ liệu. Tất cả thành công trả HTTP 200, có dịch vụ lỗi trả 503. Response không trả thông tin đăng nhập.

Healthcheck backend chỉ kiểm tra cổng TCP 18000, không gọi kiểm tra database và không tạo HTTP access log liên tục. Thử API trên Swagger vẫn tạo log request bình thường.

Theo dõi log API:

```powershell
make logs-backend
```

Ctrl+C thoát xem log, không dừng API. Sau khi sửa code hoặc prompt backend/app/rag/prompts/, chạy lại `make backend` để build/cập nhật backend. Chỉ sửa README/docs thì không cần build.

## Cổng và cấu hình kết nối

| Dịch vụ | Cổng host | Cổng container |
| --- | --- | --- |
| PostgreSQL | 25432 | 15433 |
| Qdrant HTTP | 26333 | 16333 |
| Qdrant gRPC | 26334 | 16334 |
| Redis | 26379 | 16379 |
| Backend | 28000 | 18000 |

Cổng host chỉ publish trên localhost, trừ web khi đặt `WEB_BIND=0.0.0.0` trong `.env` để máy khác trong LAN/Radmin VPN vào (`make dev` in sẵn địa chỉ). Khi mở như vậy, chưa có đăng nhập: ai vào được đều chat được và dùng chung hạn mức Gemini. Windows Firewall cần cho phép cổng 25173 (Docker Desktop thường đã có luật cho `com.docker.backend.exe` ở profile Public). Đặt lại `127.0.0.1` khi không cần chia sẻ. Trong container, backend kết nối tới `postgres:15433`, `http://qdrant:16333` và `redis://redis:16379/0`.

PostgreSQL mặc định dùng database/user `ashen_wan`, mật khẩu local `123456`. `.env.example` là file tham khảo, không tự được nạp; không cần tạo `.env` để chạy cấu hình mặc định. `config.py` đọc cấu hình từ môi trường khi ứng dụng khởi động.

Riêng hỏi đáp Gemini cần `GEMINI_API_KEY` trong `.env` tại gốc dự án; `GEMINI_MODEL` mặc định là `gemini-3.5-flash-lite`. Compose đọc file và truyền rõ hai biến vào backend; key dùng kiểu SecretStr trong settings. Chạy `make backend` sau khi đổi key; không cần tạo lại bảng/vector. Không đưa `.env` vào Git hoặc image, không in `docker compose config` đầy đủ vì có thể hiện giá trị key; `make config` chỉ kiểm tra với `--quiet`.

`POST /api/chat` chạy agent Gemini: agent tự gọi công cụ tra cứu (chỉ các công cụ của dự án, không bật web search), lượt cuối chỉ được `final_answer`. Ngân sách đặt trong `.env`: `AGENT_MAX_ROUNDS=3` (1–3 lượt điều phối/câu), `AGENT_MAX_TOOL_CALLS=4` (công cụ mỗi lượt). HTTP 429/5xx ưu tiên chuyển model; mạng/timeout/5xx hoặc vỏ response hỏng được retry tối đa một lần, chờ 1 giây, dùng chung allowance giữa hai model. Tối đa 3 HTTP/lượt (2 khi tắt dự phòng), không tự gửi lại toàn câu. Không retry cùng model khi 429 hoặc key/quyền/cấu hình sai. Timeout đầu 120 giây; retry/fallback chỉ dùng thời gian còn lại trong cửa sổ 150 giây, không bắt đầu lần mới khi hết thời gian. Gemini dịch toàn bộ nguồn trong final_answer, trần đầu ra 65.536 token; web chờ tối đa 500 giây. Bộ chấm offline giữ 2.048 token/timeout đầu 30 giây, cửa sổ 60 giây. Với free tier, cần tính cả HTTP retry/fallback khi đo quota, không dùng số lượt agent làm số HTTP thực tế. Script evaluate-chat còn có retry toàn ca riêng nên có thể tăng thêm quota. Hỏi đáp không ghi lịch sử vào database; web gửi kèm tối đa 2 lượt trước. Các lỗi nằm trong [API](api.md#hỏi-đáp-có-nguồn-agent). Chưa có xác thực/hạn mức theo người dùng; không mở web ra Internet.

Log `event=gemini_retry call_id=... model=... status=503 retry=1/1 delay_s=1` cho biết một lượt đang được thử lại; `event=gemini_fallback` ghi model được chuyển sang. call_id dùng chung cho các lần thử trong một lượt transport, không phải ID toàn cuộc trò chuyện. Không ghi key, prompt hoặc lỗi thô của Google. Câu thành công lần đầu không có log retry. Timeout có thể đã tiêu thụ quota trước khi client nhận lỗi; retry không phải yêu cầu miễn phí.

Log truy cập: mỗi lần gọi API là một dòng, xem bằng `make logs-api` hoặc ở cuối `make dev`. `requests` là số lượt agent (0 khi cache hit, 1–3 khi xử lý mới); `http_requests` đếm riêng các lần thử HTTP Gemini kể cả retry/fallback. Có thêm `cache` và `trace_id` để nối với các event JSON đo thời gian. Lỗi trước khi có kết quả đếm vẫn có thể hiện `requests=?`. Log truy cập có câu hỏi rút gọn; các event đo mới không ghi câu hỏi/prompt/nguồn. Docker Desktop trên Windows không giữ IP thật của khách nên log không có IP.

Agent tự quyết hỏi lại (needs_clarification=true) khi câu không nêu gì và lịch sử không rõ. GET /api/search vẫn dùng pipeline quy tắc/vector, không gọi Gemini. Luồng agent cần index full-text `ix_chunks_text_fts`: `make dev` tự chạy migration sau khi build; nếu chỉ chạy `make backend` thì chạy `make migrate` một lần. Không cần ingest hoặc index lại vector.

Đổi mật khẩu trong cấu hình không tự đổi tài khoản PostgreSQL đã khởi tạo. Không xóa volume để áp dụng mật khẩu. Cấu hình hiện tại dành cho máy cục bộ, chưa triển khai public.

## Đo hiệu năng và cache Redis

Cache đáp án đã kiểm nguồn mặc định bật, TTL 600 giây; Redis lỗi thì xử lý chat bình thường. Cấu hình `CHAT_CACHE_ENABLED`, `CHAT_CACHE_TTL_SECONDS`, `CHAT_CACHE_VERSION` qua môi trường; tạo lại backend sau khi đổi. Tăng `CHAT_CACHE_VERSION` sau ingest/index hoặc sửa dữ liệu để tránh đáp án cũ; nếu quên, đáp án có thể cũ đến hết TTL. Cache không lưu bền qua restart Redis; giới hạn 64 MB, loại theo LRU. Không dùng `FLUSHDB` để làm mới cache.

Terminal có log JSON theo trace_id với thời gian từng lượt model/công cụ/cache, số lượt agent và số HTTP transport Gemini. Dòng truy cập thêm `http_requests` và trạng thái cache; hit có `requests=0 http_requests=0 cache=hit`. Dùng `use_cache=false` để đo mới, không đọc/ghi cache; evaluate-chat luôn bỏ qua cache. [Hướng dẫn đầy đủ](chat-performance.md).

## Cấu hình thiết bị

Dockerfile giữ Python 3.13.5, mặc định cài PyTorch CPU. Compose gốc đặt device cpu và không yêu cầu GPU. Người clone dự án dùng [README — CPU](../README.md#docker-cpu). [Cấu hình GPU](makefile.md#gpu) dành riêng cho máy của author: RTX 3050 Laptop GPU 6 GB, driver Windows 621.40; cùng service backend, model cache và dữ liệu. Máy khác cần kiểm tra tương thích trước khi tự chọn GPU.

### Dữ liệu dùng chung

Model/revision, cấu hình embedding và collection Qdrant được giữ nguyên. CPU tiếp tục dùng được vector hiện có.

Model được tải vào `models/huggingface/` khi index. Compose bind mount `./models:/models` và đặt cache ở `/models/huggingface`. Nhánh có vector dùng cache đã có, không tự tải model hoặc tạo collection; thiếu cache/collection hoặc sai cấu hình thì trả 503. Lần đầu cần embedding nạp model vào RAM nên chậm hơn. Truy vấn biến thể chính xác như `Lothric Knight Sword Heavy +10` lấy chunk/facts PostgreSQL trực tiếp, không chạy embedding hoặc query vector.

### Kiểm tra tra cứu sau khi cập nhật code

Chạy `make backend`, mở Swagger và thử `/api/search` với `Lothric Knight Sword Heavy +10`: snapshot hiện tại trả mode=structured, level=+10, infusion=Heavy, facts.physical_damage=190, score=null. Thử +99 phải trả items rỗng kèm warnings. Câu mô tả dùng mode hybrid/semantic. Xem [API](api.md) để hiểu điểm số và giới hạn nhận diện.

Chạy `make evaluate` để đánh giá bộ 40 câu, `make evaluate RETRIEVAL_CASES=retrieval_queries_extended.json` cho bộ mở rộng, thêm `SEARCH_TOOL=1` để chấm riêng công cụ `search` của agent; chỉ đọc PostgreSQL/Qdrant. Kết quả đã đo và giới hạn nằm trong [decisions.md](decisions.md), bảng theo từng bước trong [roadmap.md](roadmap.md).

**Từ 30/11/2026 (A3) cần chạy `make migrate` một lần trên database đã có**, để bật extension `pg_trgm` cho khớp tên gõ sai. Migration chỉ bật extension, không đổi bảng hay dữ liệu; không cần ingest hoặc index lại. Thiếu bước này thì câu hỏi biến thể gõ sai tên sẽ lỗi vì PostgreSQL chưa có hàm `strict_word_similarity`. Bước A4 (tìm vector bỏ bảng nâng cấp) chỉ đổi code: chạy `make backend`, không cần migrate hoặc index lại.

## Nơi lưu dữ liệu

```text
PostgreSQL container
└── /var/lib/postgresql
    └── Named volume postgres_data          ← Văn bản và dữ liệu nghiệp vụ

Qdrant container
├── /qdrant/storage
│   └── Named volume qdrant_data            ← Vector và payload
└── /qdrant/snapshots
    └── Named volume qdrant_snapshots       ← Snapshot khi được tạo

Backend container
└── /models
    └── Bind mount ./models trên máy        ← Cache model
```

Named volume được Docker quản lý trên máy, tách khỏi container; tên thường có tiền tố `ashen-wan_`. Redis dùng bộ nhớ và tmpfs, không lưu bền.

Dataset ở `data/categories_vs1/`, không nằm trong image. Tác vụ nhập CSV mount thư mục data chỉ đọc vào `/data`; backend API không cần mount CSV.

## Dừng và giữ dữ liệu

```powershell
make stop
```

Lệnh này dừng các container và giữ dữ liệu. `make down` gỡ container/network nhưng vẫn giữ named volume và cache model. Xóa volume sẽ mất dữ liệu trong volume đó; không dùng thao tác xóa volume để cập nhật code.

`make clean` gỡ container/network và image của các service trong Compose, giữ named volume, CSV và cache model. Sau đó dùng `make build` và `make backend` để build và bật lại; xem [hướng dẫn Makefile](makefile.md#xóa-container-và-image-để-build-lại).

**`make reset` xóa cả dữ liệu PostgreSQL, vector/snapshot Qdrant**, container/network và image của các service. CSV và cache model trên máy được giữ lại. Muốn dùng lại đầy đủ phải tạo bảng, nhập CSV và tạo vector theo [hướng dẫn reset](makefile.md#xóa-dữ-liệu-và-nạp-lại-từ-đầu).

## Lỗi WSL đã xử lý — 26/11/2026

Docker không khởi động vì `ERROR_SHARING_VIOLATION`: file `docker_data.vhdx` vẫn bị gắn ở Windows sau khi Docker/WSL đã dừng, khiến WSL không gắn lại được ổ dữ liệu. Đây là lỗi khởi động Docker, không phải lỗi code backend hoặc cấu hình CPU.

Đã dừng Docker và WSL, dùng quyền Administrator tạm dừng dịch vụ WSL để giải phóng khóa, tháo gắn đúng file VHDX rồi khởi động lại dịch vụ WSL và Docker. Không reset Docker, xóa volume hoặc tạo lại ổ dữ liệu. Không tự mở/gắn file VHDX qua Windows để xem dữ liệu; dùng Docker Desktop hoặc công cụ database khi Engine đã hoạt động.

Kiểm tra sau sửa: Docker Engine Linux 29.8.2; backend, PostgreSQL, Qdrant và Redis đều healthy; `/api/health/connections` trả tất cả `ok`. PostgreSQL còn entities/facts 27.253 hàng mỗi bảng, chunks 34.676, relations 26.197; Qdrant còn 34.676 vector. Backend chạy với `embedding_device=cpu`, PyTorch `2.15.0+cpu`. Đã dùng lại image hiện có để kiểm tra, không build lại hoặc nạp lại dữ liệu trong lần xử lý này.

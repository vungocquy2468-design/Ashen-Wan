# Vận hành Docker

**Bắt đầu lại khi thiếu bằng chứng (04/12/2026):** service cho chạy lại từ lượt 1 đúng một lần khi không có thông tin hoặc nguồn hợp lệ. Mỗi lần tối đa ba lượt; tổng tối đa sáu lượt/câu hỏi. Hai lần vẫn thiếu thì trả thông báo cố định và đề nghị làm rõ, không hiển thị đáp án model chưa kiểm. Direct/clarify và lỗi API không kích hoạt bắt đầu lại. Prompt giữ nguyên. [Hợp đồng và kiểm thử](chat-restart.md).

**Chuyển OpenAI ngày 04/12/2026:** backend hiện gọi Responses API với gpt-6-luna/low, trần output 16.384 token/lượt, tối đa ba lượt mỗi lần chạy và một retry HTTP trong lượt; không model dự phòng. Prompt giữ nguyên. Xem [cấu hình, retry, usage và kiểm chứng](openai-migration.md). Các báo cáo/số đo trước ngày chuyển là lịch sử nhà cung cấp cũ, không phải kết quả OpenAI mới.

Quy trình cài đặt, nạp PostgreSQL và tạo vector nằm trong [README](../README.md). Tra lệnh trong [makefile.md](makefile.md). Các lệnh vận hành chạy tại **gốc dự án**.

## Phạm vi hiện tại

**Ảnh (02/12/2026, bước 4):** collector/importer dùng venv extra media/dev (Pillow); endpoint và ghép images không cần decoder. MEDIA_DIR=/media với mount ./data/media:/media:ro. Sau đổi dữ liệu/duyệt ảnh trong DB phải tăng CHAT_CACHE_VERSION và tạo lại backend; đổi code tự tách khóa cache bằng source_revision. Đã build/nạp lại riêng backend có images trong chat, giữ web/storage và chưa làm gallery. [Lệnh](../data/media/README.md), kiểm bước 4 (báo cáo đã gỡ, còn trong Git `96a7556`).

Backend có FastAPI, kiểm tra kết nối, tra cứu SQL chính xác, kết hợp tên PostgreSQL với vector Qdrant và hỏi đáp bằng agent OpenAI (agent tự chọn công cụ tra cứu, tối đa 3 request mỗi câu). Web đã có màn chat React dùng chung backend, đăng nhập Google/Discord, trang quản trị tài khoản và chế độ khách tùy chọn; chưa có lịch sử chat trên server hoặc bot. Trang preview asset trong suu-tap vẫn chỉ là tư liệu tham khảo.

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

Cổng host chỉ publish trên localhost, trừ web khi đặt `WEB_BIND=0.0.0.0` trong `.env` để máy khác trong LAN/Radmin VPN vào (`make dev` in sẵn địa chỉ). Khi mở như vậy, máy khác không đăng nhập Google/Discord được (chỉ nhận redirect localhost/HTTPS); chat qua IP cần `GUEST_CHAT_ENABLED=true` (chế độ khách): ai vào được đều chat được, không khóa riêng từng khách được ([chế độ khách](admin-account-access.md#chế-độ-khách)); token được giới hạn bằng [hạn mức khách](guest-quota.md) (mặc định 3/phút, 10/ngày mỗi khách, 100/ngày tổng). Docker Desktop trên Windows che IP khách nên local đặt `GUEST_CLIENT_KEY=visitor`. Windows Firewall cần cho phép cổng 25173 (Docker Desktop thường đã có luật cho `com.docker.backend.exe` ở profile Public). Đặt lại `127.0.0.1` khi không cần chia sẻ. Trong container, backend kết nối tới `postgres:15433`, `http://qdrant:16333` và `redis://redis:16379/0`.

PostgreSQL mặc định dùng database/user `ashen_wan`, mật khẩu local `123456`. `.env.example` là file tham khảo, không tự được nạp; không cần tạo `.env` để chạy cấu hình mặc định. `config.py` đọc cấu hình từ môi trường khi ứng dụng khởi động.

Hỏi đáp cần OPENAI_API_KEY trong .env; model mặc định gpt-6-luna, OPENAI_REASONING_EFFORT=low và OPENAI_MAX_OUTPUT_TOKENS=16384. Compose truyền rõ biến vào backend. .env không vào Git/image; chỉ dùng docker compose config --quiet để kiểm tra, không in cấu hình đầy đủ. Sau đổi cấu hình/code chạy make backend; không cần tạo lại bảng/vector.

POST /api/chat dùng OpenAI Responses với các công cụ dự án, không bật web search. Giữ tối đa ba lượt điều phối và bốn công cụ/lượt mặc định; cuối chỉ final_answer. Một retry HTTP cho lỗi tạm thời trong lượt, không fallback; tối đa hai HTTP/lượt. Hết credit, sai key/quyền/config, incomplete hoặc final sai không tự retry. Timeout đầu 120 giây/cửa sổ 150 giây (judge 30/60). Dịch đầy đủ nguồn ngay trong final_answer, trần output 16.384; web chờ 500 giây. evaluate-chat không chạy lại toàn câu. Chưa có quota theo tài khoản; không mở Internet trước khi có các biện pháp phù hợp.

Log event=openai_retry cho biết một lần thử HTTP lại trong cùng lượt. call_id không phải ID cuộc trò chuyện. llm_http/llm_turn và chat_metrics ghi thời gian, số lượt/HTTP và token usage; agent_output_error giữ field/type đã lọc. Không log key/prompt/body lỗi provider. Timeout có thể đã tiêu thụ token; retry không được coi là miễn phí.

Log truy cập: mỗi lần gọi API là một dòng, xem bằng `make logs-api` hoặc ở cuối `make dev`. `requests` là số lượt agent (0 khi cache hit, 1–3 khi xử lý mới); `http_requests` đếm riêng các lần thử HTTP OpenAI kể cả retry. Có thêm `cache` và `trace_id` để nối với các event JSON đo thời gian. Lỗi trước khi có kết quả đếm vẫn có thể hiện `requests=?`. Log truy cập có câu hỏi rút gọn; các event đo mới không ghi câu hỏi/prompt/nguồn. Cột `ip` là IP khách theo `TRUSTED_PROXY_HOPS`/`CLIENT_IP_HEADER` ([hạn mức khách](guest-quota.md)): Docker Desktop trên Windows chỉ cho thấy gateway `172.20.0.1`, Docker trên Linux/VPS thấy IP thật; `AUTH_MODE=production` che hai phần cuối (`113.161.x.x`).

Agent tự quyết hỏi lại (needs_clarification=true) khi câu không nêu gì và lịch sử không rõ. GET /api/search vẫn dùng pipeline quy tắc/vector, không gọi OpenAI. Luồng agent cần index full-text `ix_chunks_text_fts`: `make dev` tự chạy migration sau khi build; nếu chỉ chạy `make backend` thì chạy `make migrate` một lần. Không cần ingest hoặc index lại vector.

Đổi mật khẩu trong cấu hình không tự đổi tài khoản PostgreSQL đã khởi tạo. Không xóa volume để áp dụng mật khẩu. Cấu hình hiện tại dành cho máy cục bộ, chưa triển khai public.

## Đo hiệu năng và cache Redis

Cache đáp án đã kiểm nguồn mặc định bật, TTL 600 giây; Redis lỗi thì xử lý chat bình thường. Cấu hình `CHAT_CACHE_ENABLED`, `CHAT_CACHE_TTL_SECONDS`, `CHAT_CACHE_VERSION` qua môi trường; tạo lại backend sau khi đổi. Tăng `CHAT_CACHE_VERSION` sau ingest/index hoặc sửa dữ liệu để tránh đáp án cũ; nếu quên, đáp án có thể cũ đến hết TTL. Cache không lưu bền qua restart Redis; giới hạn 64 MB, loại theo LRU. Không dùng `FLUSHDB` để làm mới cache.

Terminal có log JSON theo trace_id với thời gian từng lượt model/công cụ/cache, số lượt agent và số HTTP transport OpenAI. Dòng truy cập thêm `http_requests` và trạng thái cache; hit có `requests=0 http_requests=0 cache=hit`. Dùng `use_cache=false` để đo mới, không đọc/ghi cache; evaluate-chat luôn bỏ qua cache. [Hướng dẫn đầy đủ](chat-performance.md).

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

Sao lưu/khôi phục PostgreSQL và Qdrant: `make backup`, `make restore` ([deploy.md](deploy.md#5-vận-hành)); Redis là cache tạm, không sao lưu.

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

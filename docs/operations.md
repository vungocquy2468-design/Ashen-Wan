# Vận hành hạ tầng cục bộ

## Phạm vi hiện tại

Đây là cấu hình phát triển trên máy cục bộ. Dockerfile của web và bot cung cấp môi trường development; web dùng Vite dev server, bot dùng tsx watch. Chưa cấu hình phục vụ web production, HTTPS, triển khai public hoặc tự động đăng ký lệnh Discord.

Mọi Dockerfile dùng build context là gốc dự án. `.dockerignore` ở gốc loại dữ liệu, model, tài liệu, secret, dependency và cache của máy khỏi context. Chỉ COPY những đường dẫn cần thiết cho từng ứng dụng.

Backend hiện có `/`, `/api/health`, `/api/health/connections`, `/api/entities`, `/api/entities/{table_name}/{entity_id}`, `/api/search` và `/docs`. `config.py` đọc biến môi trường; endpoint connections kiểm tra PostgreSQL, Qdrant và Redis khi được gọi. PostgreSQL đã có migration/dữ liệu snapshot; script Qwen index riêng vào Qdrant, xem [README — Nhập dữ liệu](../README.md#ingest). Chưa có LLM viết câu trả lời; web, bot và prompt chưa triển khai.

Chạy riêng API tại gốc dự án:

```powershell
docker compose up -d --build --wait backend
```

Chỉ định service `backend` sẽ kích hoạt service đó dù có profile, không bật web/bot. Backend không phụ thuộc các service lưu trữ và chưa mount dataset. Mở http://localhost:28000/docs để thử API. Xem log bằng `docker compose logs --tail=100 backend`, dừng API bằng `docker compose stop backend`.

Log khởi động in URL Swagger để Ctrl + click. Compose truyền `API_PUBLIC_URL` theo cổng host `BACKEND_PORT`; ứng dụng đọc biến này để hiển thị URL, mặc định `http://localhost:28000` khi không có biến.

## Lựa chọn phiên bản

Đối chiếu ngày 10/11/2026:

- Python 3.13.5: ghim đúng phiên bản theo yêu cầu dự án. Cả hai stage Docker dùng image `python:3.13.5-slim-bookworm`; manifest yêu cầu Python `==3.13.5`. Khi phát triển ngoài Docker, dùng đúng Python 3.13.5.
- Node 24.22.2 LTS: dùng chung cho web và bot, đã bao gồm các bản vá tháng 10/2026 và đáp ứng yêu cầu runtime của bộ công cụ đã chọn. Đây là nhánh Maintenance LTS, không phải nhánh Active LTS mới nhất.
- PostgreSQL 18.6: chọn phiên bản có thời gian hỗ trợ dài cho dự án mới. Volume gắn vào `/var/lib/postgresql` theo layout image PostgreSQL 18.
- Qdrant 1.20.0 và qdrant-client 1.20.0: cùng major/minor để hạn chế lệch API. Dùng named volume cho storage và snapshot, tránh bind mount thư mục Windows cho dữ liệu database.
- Redis 8.2.11: bản vá trong nhánh Extended 8.2. Redis chỉ giữ cache và dữ liệu tạm, tắt RDB/AOF; ứng dụng vẫn phải đặt TTL trên từng khóa cần hết hạn.
- React 19.3.1, Vite 8.3.7 và plugin React 6.3.0 có peer dependency phù hợp. TypeScript 6.0.3 được chọn để bắt đầu với compiler đã trưởng thành trước khi cân nhắc chuyển sang nhánh 7.
- Các dependency Python và Node trực tiếp được ghim phiên bản chính xác. Redis server và thư viện Python Redis có chu kỳ phiên bản riêng, không yêu cầu số phiên bản trùng nhau.

Nguồn đối chiếu:

- [Python 3.13.5](https://www.python.org/downloads/release/python-3135/), [Python image](https://hub.docker.com/_/python).
- [Node release schedule](https://github.com/nodejs/Release), [Node image](https://hub.docker.com/_/node).
- [PostgreSQL versioning](https://www.postgresql.org/support/versioning/), [PostgreSQL image và layout volume](https://hub.docker.com/_/postgres).
- [Qdrant 1.20.0](https://github.com/qdrant/qdrant/releases/tag/v1.20.0), [Qdrant installation](https://qdrant.tech/documentation/installation/).
- [Redis version management](https://redis.io/docs/latest/operate/oss_and_stack/install/version-mgmt/), [Redis image](https://hub.docker.com/_/redis).
- Dependency Python đối chiếu metadata tại [PyPI](https://pypi.org/); dependency Node đối chiếu tại [npm registry](https://registry.npmjs.org/).

Chưa tạo lockfile theo phạm vi hiện tại. `npm install --package-lock=false` chỉ chạy khi build image; không tạo `node_modules` trên host. Ghim dependency trực tiếp chưa khóa toàn bộ cây dependency; cần bổ sung lockfile và quy trình cập nhật khi chuyển sang triển khai có yêu cầu tái lập chặt chẽ.

## Khởi động và kiểm tra

Có thể dùng Makefile tại gốc dự án để gọi các lệnh Docker CPU/GPU, migration, nhập CSV, index và đánh giá. Xem toàn bộ lệnh và thứ tự chạy trong [hướng dẫn Makefile](makefile.md). `make build` chỉ build backend CPU; `make down` giữ named volume. Các tác vụ dùng container, không cần Python local. Không chạy các bước nạp/index song song bằng `make -j`.

Mở Docker Desktop ở chế độ Linux containers. Compose đã có mật khẩu PostgreSQL cục bộ `123456`; tại thư mục gốc, chạy:

```powershell
docker compose config --quiet
docker compose up -d --wait
docker compose ps
docker compose logs --tail=100 postgres qdrant redis
```

Database và user mặc định đều là `ashen_wan`. Mật khẩu `123456` được dùng khi `POSTGRES_PASSWORD` chưa được đặt hoặc đang rỗng; shell có thể ghi đè giá trị này. `.env.example` ghi lại mặc định hiện tại, không được Compose tự nạp và không chứa token Discord. Không cần tạo `.env` để dùng cấu hình mặc định.

Các ánh xạ cổng đã chọn:

| Dịch vụ | Host | Container |
| --- | --- | --- |
| PostgreSQL | 25432 | 15433 |
| Qdrant HTTP | 26333 | 16333 |
| Qdrant gRPC | 26334 | 16334 |
| Redis | 26379 | 16379 |
| Backend | 28000 | 18000 |
| Web | 25173 | 15173 |

PostgreSQL được chạy với `-p 15433` và `PGPORT=15433` cho client trong container; Qdrant nhận cổng qua `QDRANT__SERVICE__HTTP_PORT`/`QDRANT__SERVICE__GRPC_PORT`; Redis chạy với `--port 16379`. Đây là thay đổi cổng server thực sự, đồng bộ với ánh xạ host và healthcheck.

Nếu một cổng host về sau đã được chương trình khác sử dụng, có thể đổi ánh xạ qua shell, ví dụ:

```powershell
$env:POSTGRES_PORT = '25434'
$env:QDRANT_HTTP_PORT = '26335'
```

Các biến cổng ở `.env.example` là cổng host. Đổi chúng không đổi địa chỉ nội bộ: `postgres:15433`, `qdrant:16333` (HTTP), `qdrant:16334` (gRPC), `redis:16379`, `backend:18000` và `web:15173`.

Kiểm tra readiness thủ công sau khi dịch vụ đã chạy:

```powershell
docker compose exec postgres sh -c 'pg_isready -h 127.0.0.1 -p "$PGPORT" -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
docker compose exec redis redis-cli -p 16379 ping
Invoke-RestMethod http://127.0.0.1:26333/readyz
```

Nếu đã đổi `QDRANT_HTTP_PORT`, thay cổng `26333` trong lệnh kiểm tra Qdrant bằng cổng host đã chọn.

Healthcheck Qdrant dùng Bash TCP trên cổng container `16333` để đọc HTTP status từ `/readyz`, không giả định image có curl/wget. Healthcheck backend chỉ kiểm tra cổng TCP `18000` đang mở, chưa kiểm tra phản hồi HTTP hoặc kết nối database. Vì không gửi HTTP request nên healthcheck không tạo access log; khi bạn thử API trong Swagger hoặc trình duyệt, terminal vẫn hiện log của request đó.

## Profile ứng dụng dành cho bước phát triển sau

| Profile | Các ứng dụng bật thêm |
| --- | --- |
| Không có profile | Không bật ứng dụng; chỉ PostgreSQL, Qdrant và Redis |
| `app` | Backend và web |
| `discord` | Backend và bot |
| `app` + `discord` | Backend, web và bot |

Kiểm tra cấu hình của tất cả profile, không build/chạy:

```powershell
docker compose --profile app --profile discord config --quiet
```

Sau khi code ứng dụng đã được triển khai, các lệnh dự kiến là:

```powershell
docker compose --profile app up -d --build
docker compose --profile app --profile discord up -d --build
```

Chỉ bật `discord` sau khi có logic bot và đã xuất `DISCORD_TOKEN`, `DISCORD_CLIENT_ID`; `DISCORD_GUILD_ID` tùy cách đăng ký lệnh được triển khai sau. Dockerfile và Compose không đăng ký lệnh Discord. Không cung cấp biến Discord cho web hoặc backend.

Web dùng URL tương đối `/api`, Vite proxy chuyển tiếp tới `http://backend:18000` trong container. Khi viết API, thống nhất prefix `/api` hoặc điều chỉnh proxy cùng contract. Khi chạy Vite ngoài Docker, proxy mặc định dùng `http://localhost:28000` để gọi cổng host của backend; có thể đổi bằng `BACKEND_INTERNAL_URL`. Chưa có CORS hoặc route nghiệp vụ được triển khai. Vite dev server lắng nghe cổng `15173`; Compose chuyển tiếp từ host `25173`.

Bot nhận `BACKEND_URL=http://backend:18000`. Chỉ backend tham gia cả network `app` và `storage`; web/bot không nằm trong network database và không được cấp thông tin đăng nhập PostgreSQL.

`config.py` dùng Pydantic Settings để đọc `API_PUBLIC_URL`, `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `QDRANT_URL`, `REDIS_URL` từ môi trường khi ứng dụng khởi động. Không tự đọc file `.env`. Mặc định ngoài Docker dùng địa chỉ localhost và cổng host; Compose ghi đè bằng tên service và cổng container. Mật khẩu PostgreSQL dùng `SecretStr` và được truyền riêng cho driver, không ghép vào URL.

Mở `/api/health/connections` hoặc Execute endpoint này trong `/docs` để kiểm tra. Ba phép kiểm tra chạy song song, giới hạn 3 giây mỗi dịch vụ: PostgreSQL `SELECT 1`, Qdrant HTTP `/readyz`, Redis `PING`. Mỗi lần kiểm tra tự đóng kết nối/client sau khi dùng. Không tạo bảng, collection hoặc khóa Redis.

Kết quả có `status` tổng và `services` với các khóa `postgresql`, `qdrant`, `redis`, giá trị `ok` hoặc `error`. Tất cả thành công trả HTTP 200; có lỗi trả HTTP 503. Response không trả exception hoặc thông tin đăng nhập. Log HTTP vẫn ghi request và mã trạng thái. API vẫn khởi động khi database chưa chạy, `/api/health` vẫn dùng được. Docker healthcheck TCP không tự gọi endpoint connections.

Image chứa bản sao code tại thời điểm build, chưa có bind mount source hoặc hot reload từ host. Khi thay code, rebuild image tương ứng. Dataset vẫn ở thư mục dự án, chưa mount vào backend, không copy vào image và không tự ingestion.

## Embedding local và backend Docker

Python giữ ở 3.13.5. Các phiên bản embedding bổ sung ngày 15/11/2026: sentence-transformers 6.3.0, transformers 5.23.0, torch 2.15.0. Local GPU dùng wheel `2.15.0+cu132` từ kho PyTorch. Dockerfile mặc định dùng build arg `TORCH_VARIANT=cpu`; file `docker-compose.gpu.yml` chọn `cu132`, image `ashen-wan-backend:gpu`, device cuda và một GPU NVIDIA. Hướng dẫn đầy đủ nằm trong [README — Docker GPU](../README.md#docker-gpu); không cần cài Python/PyTorch trên host khi dùng cách này.

Compose mount `./models:/models` và đặt `EMBEDDING_CACHE_DIR=/models/huggingface`, device cpu hoặc cuda theo cấu hình đã chọn. Cache tải khi index local hoặc container được API dùng lại. Trọng số không nằm trong image, không commit Git và không mất khi xóa container; vector vẫn lưu trong named volume Qdrant như trước. Lần query đầu nạp model vào RAM/VRAM nên chậm hơn các lần sau.

Model/revision, số chiều, max token, batch và collection có thể truyền qua biến `EMBEDDING_MODEL`, `EMBEDDING_REVISION`, `EMBEDDING_DIMENSIONS`, `EMBEDDING_MAX_TOKENS`, `EMBEDDING_BATCH_SIZE`, `QDRANT_COLLECTION`. Compose chuyển tiếp các biến này; local Settings đọc cùng tên. Đồng bộ cấu hình giữa script index và API, khởi động lại API sau khi đổi. Không tự đọc `.env.example`.

`POSTGRES_HOST`/`QDRANT_URL` local vẫn dùng cổng host; container dùng tên service/cổng container. Chạy script index tại backend theo [README — Tạo vector](../README.md#vectors), rồi `docker compose up -d --build --wait backend`. API tìm kiếm chỉ dùng model cache có sẵn và không tự tạo collection. Cấu hình khác với collection sẽ trả 503 thay vì dùng nhầm vector.

## Lưu dữ liệu và dừng dịch vụ

PostgreSQL, Qdrant storage và Qdrant snapshots dùng named volume. Redis dùng bộ nhớ và tmpfs, không phải nguồn dữ liệu bền vững. Dừng dịch vụ bằng:

```powershell
docker compose --profile app --profile discord down
```

Lệnh này giữ named volume. Không thêm `--volumes` nếu cần giữ dữ liệu. Biến mật khẩu chỉ dùng khi PostgreSQL khởi tạo volume mới; đổi cấu hình sang `123456` không tự đổi mật khẩu trong database đã tồn tại. Không xóa volume để áp dụng mật khẩu; nếu volume đã có dữ liệu, cần đổi mật khẩu tài khoản trong database bằng thao tác riêng. Cửa sổ shell mới chỉ cần xuất lại các biến nếu dùng cấu hình khác mặc định.

Các cổng chỉ publish trên `127.0.0.1`. Cấu hình này dành cho máy cục bộ; cần thiết kế xác thực, TLS và vận hành phù hợp trước khi triển khai public.

Tài liệu `data/categories_vs1/RAG_IMPLEMENTATION_PLAN.md` giữ nguyên như tài liệu của snapshot cũ. Những phần SQLite, CLI và đường dẫn workspace cũ trong đó chưa phải cấu hình triển khai hiện tại; Ashen Wan sẽ dùng PostgreSQL và backend chung theo định hướng dự án.

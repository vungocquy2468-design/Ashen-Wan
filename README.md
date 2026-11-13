# Ashen Wan

Hướng dẫn học code: [vai trò từng file Python, sơ đồ gọi hàm và tham số truyền vào](docs/code-guide.md).

Backend dùng chung cho web và Discord bot, với bộ dữ liệu Dark Souls III trong `data/categories_vs1/`.

Backend đã có API kiểm tra kết nối, tìm thực thể theo tên và xem chi tiết từ PostgreSQL. Snapshot `categories_vs1` đã được nạp bằng migration/script CSV; chưa tạo vector hoặc triển khai RAG. Web và bot chưa triển khai.

Compose mặc định chỉ bật PostgreSQL, Qdrant và Redis. Có thể chỉ định service `backend` để chạy API riêng, chưa bật web hoặc bot.

## Cài thư viện backend trên máy

Dùng Python 3.13.5 và môi trường `backend/.venv`. Chạy tại thư mục gốc:

```powershell
.\backend\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
```

Nếu cần cả công cụ kiểm thử và cài project ở chế độ phát triển:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

`requirements.txt` là danh sách dependency runtime chung cho local, `pyproject.toml` và Docker. Thư viện kiểm thử nằm trong nhóm `dev` của `pyproject.toml`.

## Nạp dữ liệu vào PostgreSQL

Khởi động PostgreSQL tại gốc dự án:

```powershell
docker compose up -d --wait postgres
cd backend
.\.venv\Scripts\python.exe -B -m alembic upgrade head
.\.venv\Scripts\python.exe -B -m scripts.ingest --validate-only
.\.venv\Scripts\python.exe -B -m scripts.ingest
```

Mặc định đọc `data/categories_vs1` tại gốc dự án. Có thể dùng `--data-dir` để chỉ định snapshot khác. Script kiểm tra ID, liên kết, hash và số lượng trước/sau nhập; nhập lại cập nhật theo ID, không tạo bản ghi trùng. Có lỗi thì rollback toàn bộ. CSV nguồn không bị sửa.

Kết quả snapshot hiện tại: **27.253 entities, 34.676 chunks, 26.197 relations, 27.253 facts**. Thông số của 39 CSV được giữ nguyên trong cột JSONB của `facts`. Xem [docs/data-format.md](docs/data-format.md).

## Chạy API

Mở Docker Desktop, chạy tại thư mục gốc:

```powershell
docker compose up -d --build --wait backend
```

Truy cập:

- API: http://localhost:28000/
- Kiểm tra API: http://localhost:28000/api/health — trả về `{"status":"ok"}`.
- Kiểm tra kết nối: http://localhost:28000/api/health/connections
- Tài liệu thử API: http://localhost:28000/docs

Trong nhóm **entities** ở Swagger:

1. Gọi `GET /api/entities` với `name=Fire Keeper`, `table_name=npcs`.
2. Lấy `table_name` và `entity_id` trong kết quả, truyền vào `GET /api/entities/{table_name}/{entity_id}`.
3. Xem thực thể, thông số (`facts`), văn bản (`chunks`) và quan hệ hai chiều (`relations`). Văn bản/quan hệ có phân trang riêng, mặc định 20 mục, tối đa 100 mỗi trang.

Tìm tên không phân biệt hoa/thường; có thể tìm một phần tên. Tham số `table_name` giúp lọc bản ghi NPC/vũ khí hoặc stats/upgrades. Chi tiết chỉ lấy đúng bản ghi được chọn; không tự gộp các cấp nâng cấp, NG hoặc thực thể cha. Xem [docs/api.md](docs/api.md).

Backend vẫn khởi động độc lập và chưa mount dataset. `/api/health` chỉ kiểm tra API. `/api/health/connections` kiểm tra ba dịch vụ khi được gọi, trả HTTP 200 nếu tất cả kết nối thành công hoặc HTTP 503 nếu có dịch vụ lỗi. Khởi động hạ tầng trước khi thử endpoint kết nối:

```powershell
docker compose up -d --wait
```

Phép kiểm tra chỉ chạy PostgreSQL `SELECT 1`, Qdrant `/readyz` và Redis `PING`; không tạo bảng, collection, khóa Redis hoặc nạp CSV.

Khi khởi động, log hiển thị `API docs: http://localhost:28000/docs` để Ctrl + click trong terminal. URL này theo cổng host `BACKEND_PORT` của Compose.

Xem log bằng `docker compose logs --tail=100 backend`, dừng riêng API bằng `docker compose stop backend`.

## Phiên bản đã chọn

| Thành phần | Phiên bản |
| --- | --- |
| Python | 3.13.5, Debian Bookworm slim |
| Node.js cho web và bot | 24.22.2 LTS, Debian Bookworm slim |
| PostgreSQL | 18.6, Debian Bookworm |
| Qdrant / Python client | 1.20.0 / 1.20.0 |
| Redis server / Python client | 8.2.11 / 8.1.0 |
| FastAPI / Uvicorn | 0.162.2 / 0.54.0 |
| SQLAlchemy / Psycopg / Alembic | 2.1.8 / 3.3.8 / 1.20.1 |
| React / Vite / TypeScript | 19.3.1 / 8.3.7 / 6.0.3 |
| discord.js | 14.28.1 |

Đối chiếu phiên bản ngày 10/11/2026. Image có tag phiên bản cụ thể; dependency trực tiếp được ghim chính xác trong manifest. Chưa có lockfile hoặc digest pinning nên dependency gián tiếp và các lần cập nhật image cùng tag chưa được khóa hoàn toàn.

Xem lý do chọn phiên bản, cách chạy trên PowerShell và giới hạn tại [docs/operations.md](docs/operations.md).

## Chạy hạ tầng cục bộ

Cần Docker Desktop đang chạy Linux containers và Docker Compose v2 trở lên. Không cần cài Python hoặc Node.js trên máy để chạy container.

Tại thư mục gốc, chạy các lệnh PowerShell sau. Compose đã đặt mật khẩu PostgreSQL cục bộ là `123456` và các cổng bên dưới:

```powershell
docker compose config --quiet
docker compose up -d --wait
docker compose ps
```

Database và user mặc định đều là `ashen_wan`, mật khẩu là `123456`. `.env.example` mô tả các giá trị mặc định và không được Compose tự động nạp. Biến môi trường trong shell có thể ghi đè mật khẩu hoặc cổng host. Không tạo `.env` hoặc cung cấp token Discord trong bước cấu hình này.

Các cổng mặc định chỉ lắng nghe trên máy cục bộ:

| Dịch vụ | Cổng host | Cổng container | Địa chỉ trên máy |
| --- | --- | --- | --- |
| PostgreSQL | 25432 | 15433 | `127.0.0.1:25432` |
| Qdrant HTTP / dashboard | 26333 | 16333 | `http://127.0.0.1:26333/dashboard` |
| Qdrant gRPC | 26334 | 16334 | `127.0.0.1:26334` |
| Redis | 26379 | 16379 | `127.0.0.1:26379` |
| Backend | 28000 | 18000 | `http://127.0.0.1:28000` |
| Web, khi có code và bật profile | 25173 | 15173 | `http://127.0.0.1:25173` |

Các lệnh trên chỉ tạo/chạy dịch vụ hạ tầng. Không tự nạp CSV, tạo collection, tải model, tạo embedding, chạy migration hoặc đăng ký lệnh Discord.

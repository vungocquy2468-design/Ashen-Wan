# Vận hành Docker

Quy trình cài đặt, nạp PostgreSQL và tạo vector nằm trong [README](../README.md). Tra lệnh trong [makefile.md](makefile.md). Các lệnh vận hành chạy tại **gốc dự án**.

## Phạm vi hiện tại

Backend có FastAPI, kiểm tra kết nối, tra cứu PostgreSQL và tìm kiếm vector Qdrant. Chưa triển khai LLM viết câu trả lời, web hoặc bot. Hướng dẫn hiện tại chạy backend và ba dịch vụ lưu trữ.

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

Ctrl+C thoát xem log, không dừng API. Sau khi sửa code, chạy lại `make backend` để build/cập nhật backend tương ứng. Sửa Markdown không cần build.

## Cổng và cấu hình kết nối

| Dịch vụ | Cổng host | Cổng container |
| --- | --- | --- |
| PostgreSQL | 25432 | 15433 |
| Qdrant HTTP | 26333 | 16333 |
| Qdrant gRPC | 26334 | 16334 |
| Redis | 26379 | 16379 |
| Backend | 28000 | 18000 |

Cổng host chỉ publish trên localhost. Trong container, backend kết nối tới `postgres:15433`, `http://qdrant:16333` và `redis://redis:16379/0`.

PostgreSQL mặc định dùng database/user `ashen_wan`, mật khẩu local `123456`. `.env.example` là file tham khảo, không tự được nạp; không cần tạo `.env` để chạy cấu hình mặc định. `config.py` đọc cấu hình từ môi trường khi ứng dụng khởi động.

Đổi mật khẩu trong cấu hình không tự đổi tài khoản PostgreSQL đã khởi tạo. Không xóa volume để áp dụng mật khẩu. Cấu hình hiện tại dành cho máy cục bộ, chưa triển khai public.

## Cấu hình thiết bị

Dockerfile giữ Python 3.13.5, mặc định cài PyTorch CPU. Compose gốc đặt device cpu và không yêu cầu GPU. Người clone dự án dùng [README — CPU](../README.md#docker-cpu). [Cấu hình GPU](makefile.md#gpu) dành riêng cho máy của author: RTX 3050 Laptop GPU 6 GB, driver Windows 621.40; cùng service backend, model cache và dữ liệu. Máy khác cần kiểm tra tương thích trước khi tự chọn GPU.

### Dữ liệu dùng chung

Model/revision, cấu hình embedding và collection Qdrant được giữ nguyên. CPU tiếp tục dùng được vector hiện có.

Model được tải vào `models/huggingface/` khi index. Compose bind mount `./models:/models` và đặt cache ở `/models/huggingface`. API dùng cache đã có, không tự tải model hoặc tạo collection. Thiếu cache/collection hoặc sai cấu hình collection thì API tìm kiếm trả 503. Lần query đầu nạp model vào RAM nên chậm hơn.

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

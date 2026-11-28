# Hướng dẫn Makefile

Trang này giải thích các lệnh trong [Makefile](../Makefile). **Máy mới:** chuẩn bị dữ liệu theo [README](../README.md#fresh-clone), rồi chạy lần lượt các bước ở mục 1. **Đã có dữ liệu và vector:** xem ngay [Bật lại và dừng](#daily-use).

Để phân biệt lệnh nào giữ hoặc xóa database, đọc [bảng tạo, dừng và xóa](#lifecycle).

## 1. Chạy lệnh ở đâu?

Chạy tại **gốc dự án**, nơi có Makefile và docker-compose.yml. Máy cần GNU Make và Docker đang chạy. Python và các thư viện chạy trong container, không cần tạo môi trường Python trên máy.

Dùng nguyên cấu trúc thư mục:

```text
data/categories_vs1/                          ← Bộ CSV nguồn
models/huggingface/                           ← Cache model được tải khi index
```

Make tự lấy các đường dẫn này. Các lệnh dưới đây không cần thêm tham số.

Dùng `docker-compose.yml`; backend và embedding trong Docker chạy bằng CPU. Không cần cài driver GPU, CUDA hoặc PyTorch trên máy.

Luồng chọn thiết bị: Compose đặt `EMBEDDING_DEVICE=cpu` → `config.py` đọc vào `settings.embedding_device` → `embeddings.py` truyền `device="cpu"` cho model. Mặc định `auto` trong `config.py` chỉ được dùng khi không có biến môi trường ghi đè, chẳng hạn chạy Python trực tiếp ngoài Docker; các lệnh Make ở đây luôn truyền CPU qua Compose.

**Nếu chạy lần đầu hoặc vừa dùng `make reset`:** chạy lần lượt tại gốc dự án khi Docker Engine đã hoạt động và đã có CSV trong `data/categories_vs1/`:

```powershell
make build
make migrate
make ingest
make index
make backend
```

Chờ mỗi lệnh hoàn thành trước khi chạy lệnh tiếp theo. Bảng dưới giải thích cùng năm bước trên:

| Bước | Lệnh | Công dụng |
| --- | --- | --- |
| 1 | `make build` | Build image backend CPU, chưa chạy ứng dụng |
| 2 | `make migrate` | Bật hạ tầng và tạo/cập nhật bảng PostgreSQL |
| 3 | `make ingest` | Kiểm tra CSV rồi nhập vào PostgreSQL |
| 4 | `make index` | Đọc văn bản PostgreSQL, tạo vector bằng CPU và ghi Qdrant; lần đầu tải model |
| 5 | `make backend` | Bật hạ tầng, build và chạy API CPU ở nền |

Sau bước 5, mở **http://localhost:28000/docs**. `make backend` không tự nhập CSV hay tạo vector. Lệnh trả lại dấu nhắc terminal khi dịch vụ đã sẵn sàng; API vẫn chạy ở nền.

<a id="lifecycle"></a>

### Phân biệt các lệnh tạo, dừng và xóa

| Lệnh | Tác dụng | Dữ liệu PostgreSQL/Qdrant |
| --- | --- | --- |
| `make build` | Build image backend CPU; chưa bật API | Giữ |
| `make backend` | Build/cập nhật image và bật API cùng hạ tầng | Giữ |
| `make stop` | Dừng container, giữ container/image/network/volume | Giữ |
| `make down` | Xóa container và network, giữ image/volume | Giữ |
| `make clean` | Xóa container, network và image của các service trong Compose, giữ volume | Giữ |
| `make reset` | Xóa container, network, image và các volume dữ liệu của dự án | **Xóa vĩnh viễn** |

Các thành phần trong bảng:

- **Image:** bản đóng gói code, Python và thư viện; backend được build theo `backend/Dockerfile`.
- **Container:** phiên chạy được tạo từ image. Dừng container chỉ dừng chương trình; xóa container gỡ phiên chạy đó.
- **Network:** mạng nội bộ cho container liên lạc. Dự án có `storage` cho backend/database và `app` cho backend/web/bot. Compose tự tạo lại network khi bật dịch vụ.
- **Volume:** nơi lưu bền, tách khỏi container. Dự án dùng `postgres_data`, `qdrant_data` và `qdrant_snapshots`; xóa các volume này sẽ mất dữ liệu bên trong.

Cột dữ liệu chỉ nói tới PostgreSQL/Qdrant. Redis giữ dữ liệu tạm và không lưu bền khi dừng. CSV nguồn trong `data/categories_vs1/` và cache model trong `models/` vẫn được giữ với cả sáu lệnh.

Sau `make down`, dùng `make backend` để tạo lại container/network. Sau `make clean`, build và bật lại theo mục bên dưới. Sau `make reset`, phải tạo bảng, nhập CSV và tạo lại vector như máy mới.

### Lệnh nạp dữ liệu, tạo vector và theo dõi

| Lệnh | Tác dụng | Dữ liệu PostgreSQL/Qdrant |
| --- | --- | --- |
| `make up` | Bật PostgreSQL, Qdrant và Redis; chưa bật API | Giữ dữ liệu đã có |
| `make migrate` | Tạo/cập nhật cấu trúc bảng theo migration | Cập nhật schema PostgreSQL; không tạo vector |
| `make ingest` | Kiểm tra và nhập CSV vào PostgreSQL | Thêm/cập nhật PostgreSQL theo ID; Qdrant giữ nguyên |
| `make index` | Đọc văn bản PostgreSQL và tạo embedding bằng CPU | Giữ PostgreSQL; thêm/cập nhật vector Qdrant |
| `make ps` | Xem trạng thái container | Giữ |
| `make logs` | Theo dõi log PostgreSQL, Qdrant và Redis | Giữ |
| `make logs-backend` | Theo dõi log API | Giữ |
| `make stop-backend` | Dừng riêng API, các database vẫn chạy | Giữ |

Nếu ingest làm thay đổi văn bản, cần chạy index để cập nhật vector tương ứng. Index bỏ qua các đoạn có nội dung và cấu hình embedding không đổi. Khi xem log, Ctrl+C chỉ thoát xem log.

Chạy đúng thứ tự trong README. Các lệnh migrate/ingest/index cần image tương ứng đã build; index cần PostgreSQL đã được nạp dữ liệu. Không chạy các bước nạp/index song song.

## 2. Make gọi các file thế nào?

```text
Makefile                                 ← Tên lệnh ngắn
└── docker-compose.yml                   ← CPU và các dịch vụ lưu trữ
    └── backend/Dockerfile               ← Đóng gói Python, thư viện và code
```

Ví dụ khi nhập CSV:

```text
make ingest
├── up                                   ← Chờ PostgreSQL/Qdrant/Redis healthy
└── Container backend tác vụ
    └── python -m scripts.ingest
        └── app/ingest/pipeline.py        ← Kiểm tra và ghi PostgreSQL
```

Đây là quan hệ gọi lệnh. Cây import Python nằm trong [code-guide.md](code-guide.md).

## 3. Đọc một tác vụ trong Makefile

```makefile
migrate: up
	$(COMPOSE) run --rm -T backend python -m alembic upgrade head
```

Đọc từ trên xuống: chạy `make migrate` → thực hiện `up` trước → chạy dòng lệnh bên dưới. Dòng lệnh thụt bằng ký tự Tab.

| Thành phần | Ý nghĩa |
| --- | --- |
| `#` | Ghi chú |
| `migrate:` | Tên tác vụ |
| `up` sau dấu hai chấm | Tác vụ cần hoàn thành trước |
| `$(COMPOSE)` | Lấy câu lệnh Compose đã khai báo |
| `.DEFAULT_GOAL := help` | Gõ make sẽ hiện help |
| `.PHONY` | Đánh dấu tên tác vụ, tránh nhầm với file |
| `@echo` | In hướng dẫn |
| `build: build-backend` | make build gọi tác vụ build-backend |

## 4. Dữ liệu dùng chung

Các tác vụ dùng chung PostgreSQL, cache model và collection Qdrant. Bật lại API không cần nạp lại CSV hoặc tạo lại vector nếu dữ liệu và cấu hình embedding không đổi.

## 5. Các tùy chọn Docker có trong Makefile

| Tùy chọn | Ý nghĩa |
| --- | --- |
| `-f` | Chọn file Compose |
| `up -d` | Chạy dịch vụ ở nền |
| `--wait` | Chờ running/healthy theo cấu hình |
| `--build` | Build trước khi bật API; phần không đổi có thể dùng cache |
| `run --rm` | Chạy container tác vụ và gỡ nó khi xong, giữ volume |
| `-T` | Không cấp terminal TTY cho tác vụ |
| `--tail=100 -f` | Xem 100 dòng log gần nhất rồi tiếp tục theo dõi |
| `down --rmi all` | Gỡ container/network và image của các service trong Compose; không xóa named volume |
| `--volumes` | Xóa các volume dữ liệu đã khai báo; chỉ dùng trong make reset |

Build tạo image; migrate tạo bảng; ingest nạp văn bản; index tạo vector. Build image không tự thực hiện các bước còn lại.

<a id="daily-use"></a>

## 6. Bật lại và dừng

Đã có dữ liệu PostgreSQL, vector Qdrant và cache model, chỉ cần:

```powershell
make backend
```

Mở **http://localhost:28000/docs**. Lệnh tự bật PostgreSQL, Qdrant và Redis trước khi bật API.

### Theo dõi và dừng

Xem trạng thái và log:

```powershell
make ps
make logs-backend
```

`make logs-backend` liên tục theo dõi log; Ctrl+C chỉ thoát xem log, không dừng API. Dừng dự án bằng:

```powershell
make stop
```

Sau khi sửa code, chạy lại `make backend` để cập nhật image/container. Sửa Markdown không cần build. `make stop`, `make down` và `make clean` giữ dữ liệu PostgreSQL/Qdrant; `make reset` xóa dữ liệu trong volume.

### Xóa container và image để build lại

Docker Engine phải đang chạy. Tại gốc dự án, chạy lần lượt:

```powershell
make clean
make build
make backend
```

`make clean` gọi `docker compose --profile app --profile discord down --rmi all`. PostgreSQL, vector Qdrant, CSV trong `data/` và cache model trong `models/` được giữ lại. Không cần chạy lại migrate/ingest/index khi dữ liệu và cấu hình embedding không đổi.

`make build` build lại image backend và được phép dùng cache build. `make clean` không xóa cache build. Image PostgreSQL/Qdrant/Redis đã xóa sẽ được tải lại khi bật hạ tầng. Docker có thể từ chối xóa image nếu image đó vẫn được container khác sử dụng; lệnh không ép xóa.

### Xóa dữ liệu và nạp lại từ đầu

**`make reset` xóa vĩnh viễn dữ liệu PostgreSQL, vector/snapshot Qdrant cùng container, network và image của các service.** Redis được dừng nên dữ liệu tạm cũng mất. CSV trong `data/categories_vs1/` và cache model trong `models/` được giữ lại.

Docker Engine phải đang chạy. Tại gốc dự án, chạy lần lượt:

```powershell
make reset
make build
make migrate
make ingest
make index
make backend
```

Sau reset phải tạo bảng, nhập CSV và tạo lại vector trước khi dùng đầy đủ chức năng tìm kiếm. Lệnh chỉ nhắm vào tài nguyên của dự án Compose hiện tại, không xóa file ổ đĩa Docker `docker_data.vhdx`.

## 7. Lỗi thường gặp

| Hiện tượng | Kiểm tra |
| --- | --- |
| Không nhận lệnh make | Cài GNU Make và mở lại terminal |
| Không tìm thấy Makefile/Compose | Chạy tại gốc dự án |
| Không kết nối Docker Engine | Bật Docker Desktop, chờ engine sẵn sàng |
| Chưa có image | Chạy make build |
| Không tìm thấy CSV | Kiểm tra data/categories_vs1/ và _reports/source_manifest.csv |
| Chưa có bảng | Chạy make migrate trước make ingest |
| Thiếu model/collection | Chạy make index sau khi nạp PostgreSQL |

Thứ tự cài đặt và nạp dữ liệu được giữ chung trong [README](../README.md#first-run).

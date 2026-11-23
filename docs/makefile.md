# Hướng dẫn Makefile

Đọc trang này để dùng và hiểu [Makefile](../Makefile). Hướng dẫn cài đặt/dataset đầy đủ vẫn nằm trong [README](../README.md).

## 1. Chạy các lệnh ở đâu?

**Thư mục chạy: gốc dự án.** Cần GNU Make và Docker đang chạy. Tất cả lệnh dưới đây chạy Python trong container, không cần `.venv` trên host. Xem danh sách bằng `make help` hoặc chỉ `make`. Nếu chưa có Make, dùng các lệnh Docker đầy đủ trong các phần bên dưới.

Trong [Makefile](../Makefile), mỗi biến/nhóm tác vụ có ghi chú `#` tiếng Việt về mục đích, điều kiện cần và ảnh hưởng đến dữ liệu. Đọc từ phần biến cấu hình xuống tên lệnh cần dùng; ví dụ `migrate: up` nghĩa là hoàn thành tác vụ up trước khi chạy migration.

| Lệnh | Công dụng |
| --- | --- |
| `make config` | Kiểm tra cả cấu hình CPU và GPU, không khởi động container |
| `make up` | Bật PostgreSQL, Qdrant, Redis |
| `make build` hoặc `make build-backend` | Build riêng image backend CPU, không build web/bot |
| `make build-gpu` | Build image backend CUDA |
| `make backend` | Bật hạ tầng, build và chạy backend CPU |
| `make gpu` | Bật hạ tầng, build và chạy backend GPU |
| `make migrate` | Bật hạ tầng, tạo/cập nhật bảng PostgreSQL |
| `make validate-data` | Kiểm tra CSV; chưa ghi database |
| `make ingest` | Bật hạ tầng, nhập CSV vào PostgreSQL |
| `make index` / `make index-gpu` | Bật hạ tầng, tạo vector bằng CPU/GPU |
| `make evaluate` / `make evaluate-gpu` | Đánh giá bộ 20 câu hỏi bằng CPU/GPU |
| `make check-gpu` | Kiểm tra PyTorch CUDA và phép tính GPU trong container |
| `make ps` | Xem trạng thái container |
| `make logs` / `make logs-backend` | Theo dõi log hạ tầng/API; Ctrl+C chỉ thoát xem log |
| `make stop-backend` | Dừng API trước tác vụ GPU dài |
| `make stop` | Dừng các container, giữ dữ liệu |
| `make down` | Gỡ container/network của dự án, giữ named volume và thư mục bind mount |

**Máy mới dùng GPU**, sau khi chuẩn bị dataset theo [bước 1 trong README](../README.md#fresh-clone):

```powershell
make config
make build
make build-gpu
make migrate
make validate-data
make ingest
make check-gpu
make index-gpu LIMIT=100
make index-gpu
make evaluate-gpu
make gpu
```

`make build` chuẩn bị image CPU cho migration và nhập CSV; image CUDA dùng cho index/API GPU. Nếu đã có dữ liệu và vector, chỉ cần `make gpu` hoặc `make backend`. Chọn một cách chạy API tại một thời điểm: hai lệnh đó dùng cùng service backend và thay cấu hình CPU/GPU của nó.

Muốn dùng CPU hoàn toàn, bỏ `make build-gpu`/`make check-gpu`, thay index-gpu/evaluate-gpu/gpu bằng index/evaluate/backend. `LIMIT=100` dùng được cho cả index và index-gpu; không truyền LIMIT sẽ duyệt toàn bộ.

Lệnh index/evaluate không tự build image hoặc nhập CSV. Cần build image tương ứng và nạp PostgreSQL trước. Trước khi chạy index-gpu/evaluate-gpu, nên `make stop-backend` nếu API GPU đang giữ model trong VRAM; khi xong chạy `make gpu` để bật lại. Không gọi các bước nạp/index bằng `make -j`, hãy chạy lần lượt để giữ đúng thứ tự.

Mặc định CSV lấy từ `data/categories_vs1/`, bộ câu hỏi từ `backend/tests/fixtures/semantic_queries.json`; container chỉ được đọc hai thư mục mount này. Nếu dùng đường dẫn khác, có thể truyền thư mục cha dữ liệu và thư mục câu hỏi:

```powershell
make validate-data DATA_DIR="D:/DuLieu/data"
make evaluate-gpu CASES_DIR="D:/DuLieu/cases"
```

Ví dụ trên yêu cầu `D:/DuLieu/data/categories_vs1/` và `D:/DuLieu/cases/semantic_queries.json` tồn tại. Khi dùng Windows, viết đường dẫn với dấu `/` như ví dụ để lệnh Make dễ dùng giữa các terminal.

## 2. Makefile liên hệ với các file nào?

```text
Makefile                                 ← Đặt tên ngắn cho các lệnh Docker
├── docker-compose.yml                   ← Cấu hình CPU và các dịch vụ lưu trữ
│   └── backend/Dockerfile               ← Đóng gói Python, thư viện và code backend
└── docker-compose.gpu.yml                ← Ghi đè image/device và cấp GPU cho backend
```

Đây là quan hệ sử dụng cấu hình, không phải import Python. Make không tự triển khai nghiệp vụ; nó gọi Docker Compose, rồi Compose chạy các script Python.

Ví dụ:

```text
make ingest
├── Chạy tác vụ up                       ← Chờ PostgreSQL/Qdrant/Redis healthy
└── Chạy container backend tác vụ
    └── python -m scripts.ingest
        └── app/ingest/pipeline.py        ← Kiểm tra và ghi PostgreSQL
```

Các cây import Python được giải thích riêng trong [code-guide.md](code-guide.md).

## 3. Đọc cú pháp Makefile

Ví dụ rút từ file đang dùng:

```makefile
migrate: up
	$(COMPOSE) run --rm -T backend python -m alembic upgrade head
```

Đọc là: **khi chạy make migrate, làm up trước, rồi thực hiện dòng lệnh bên dưới**. Dòng lệnh phải thụt bằng ký tự Tab theo cú pháp Make.

| Thành phần | Ý nghĩa |
| --- | --- |
| `# ...` | Ghi chú, không phải lệnh thực thi |
| `migrate:` | Tên tác vụ, gọi bằng make migrate |
| `up` sau dấu hai chấm | Tác vụ phụ thuộc cần hoàn thành trước |
| `$(COMPOSE)` | Lấy giá trị biến COMPOSE để ghép vào lệnh |
| `:=` | Gán giá trị biến ngay lúc Make đọc khai báo |
| `?=` | Gán mặc định nếu biến chưa được đặt |
| `=` | Giá trị được mở rộng khi biến được sử dụng |
| `.DEFAULT_GOAL := help` | Gõ make không kèm lệnh sẽ hiện help |
| `.PHONY` | Đánh dấu tác vụ, tránh nhầm với file trùng tên |
| `@echo` | In hướng dẫn; @ không in lại chính câu lệnh echo |
| `build: build-backend` | build gọi build-backend, không có recipe riêng |

## 4. Các biến cấu hình

| Biến | Mặc định | Vai trò |
| --- | --- | --- |
| COMPOSE | docker compose -f docker-compose.yml | Câu lệnh Compose dùng CPU |
| GPU | COMPOSE + -f docker-compose.gpu.yml | Câu lệnh Compose ghép thêm cấu hình GPU |
| CURDIR | Thư mục đang chạy Make | Make cung cấp, phải chạy tại gốc dự án |
| DATA_DIR | CURDIR/data | Thư mục host được mount vào /data trong tác vụ nhập CSV |
| CASES_DIR | CURDIR/backend/tests/fixtures | Thư mục host được mount vào /cases khi evaluate |
| LIMIT | Rỗng | Không giới hạn số chunk; có giá trị thì chỉ index tối đa số đó |
| INDEX_ARGS | Sinh từ LIMIT | Tạo --limit khi có LIMIT, không thêm cờ khi rỗng |

Tên DATA_DIR là thư mục **cha của categories_vs1**, không phải chính thư mục categories_vs1. CASES_DIR phải chứa file semantic_queries.json.

## 5. Ý nghĩa các tùy chọn Docker thường gặp

| Tùy chọn | Ý nghĩa trong dự án |
| --- | --- |
| `-f` | Chọn file Compose; GPU cần cả file gốc và file override |
| `up -d` | Chạy dịch vụ ở nền |
| `--wait` | Chờ container running/healthy theo cấu hình |
| `--build` | Build image trước khi bật API; các lớp không đổi có thể dùng cache |
| `run --rm` | Chạy container tác vụ riêng, tự gỡ container đó khi xong; không xóa volume |
| `-T` | Không cấp terminal TTY cho tác vụ script |
| `-v "...:/data:ro"` | Gắn thư mục dữ liệu host vào container ở chế độ chỉ đọc |
| `--tail=100 -f` | Xem 100 dòng log gần nhất rồi tiếp tục theo dõi |

build chỉ tạo image; backend/gpu mới chạy API. migrate tạo bảng, ingest nạp văn bản, index tạo vector — đây là những bước riêng, không tự thực hiện chỉ vì build image.

## 6. Những lần chạy sau

Đã có dữ liệu và muốn dùng API GPU:

```powershell
make gpu
make ps
```

Xem log API:

```powershell
make logs-backend
```

Ctrl+C chỉ thoát việc xem log, không dừng API.

Sau khi sửa code, chạy lại make gpu hoặc make backend để build/cập nhật container phù hợp. Nếu chỉ sửa tài liệu Markdown thì không cần rebuild.

Index bằng GPU khi API GPU đang chạy:

```powershell
make stop-backend
make index-gpu
make gpu
```

Dừng nhưng giữ container:

```powershell
make stop
```

Gỡ container và network nhưng vẫn giữ volume:

```powershell
make down
```

Hai lệnh trên giữ dữ liệu PostgreSQL/Qdrant và thư mục models trên host. Không tự thêm --volumes nếu muốn giữ database.

## 7. Lỗi thường gặp

| Hiện tượng | Kiểm tra |
| --- | --- |
| Không nhận lệnh make | Máy cần cài GNU Make; có thể dùng các lệnh Docker đầy đủ trong README |
| Không tìm thấy Makefile/Compose | Mở terminal tại gốc dự án |
| Không kết nối được Docker Engine | Bật Docker Desktop, chờ engine sẵn sàng |
| Không tìm thấy image khi chạy tác vụ | Chạy make build hoặc make build-gpu phù hợp trước |
| Không tìm thấy CSV | Kiểm tra DATA_DIR/categories_vs1 và manifest trong _reports |
| Báo chưa có bảng | Chạy make migrate trước make ingest |
| Báo thiếu model/collection | Chạy make index hoặc make index-gpu trước tìm kiếm/đánh giá |
| CUDA không khả dụng | Kiểm tra driver, Docker GPU và make check-gpu theo [README](../README.md#docker-gpu) |
| Thiếu VRAM khi index/evaluate | make stop-backend trước tác vụ; giảm EMBEDDING_BATCH_SIZE nếu cần |

Các biến embedding được Docker Compose/Pydantic đọc từ môi trường như hướng dẫn trong README; chúng khác với DATA_DIR/CASES_DIR/LIMIT là tham số tiện ích của Makefile. Makefile không có lệnh tự xóa database hay reset volume.

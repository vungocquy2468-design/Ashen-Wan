# Ashen Wan

**CPU mặc định cho người dùng; cấu hình GPU NVIDIA dành riêng cho máy của author.**

Compose gốc dùng PyTorch CPU và `EMBEDDING_DEVICE=cpu`. Phần [GPU NVIDIA](#docker-gpu) dành riêng cho máy của author, dùng chung code, cache model và dữ liệu. Người clone dự án dùng hướng dẫn CPU mặc định.

Backend dữ liệu Dark Souls III dùng chung cho web và Discord bot. Hiện có FastAPI, nhập CSV vào PostgreSQL, tạo embedding bằng Qwen và tìm kiếm vector với Qdrant. LLM viết câu trả lời, web và bot chưa triển khai.

Chạy mọi lệnh tại **gốc dự án**, nơi có `Makefile` và `docker-compose.yml`.

- Đã có dữ liệu và vector: đọc [mục 1](#daily-use).
- Máy mới chưa nạp dữ liệu: đọc [mục 2](#fresh-clone) → [mục 3](#first-run).
- Xem toàn bộ lệnh cần dùng: [docs/makefile.md](docs/makefile.md).
- Xóa dữ liệu database để nạp lại từ đầu: [lệnh make reset](#reset).

<a id="daily-use"></a>

## 1. Bật lại khi đã có dữ liệu

Khi PostgreSQL đã có dữ liệu, Qdrant đã có vector và `models/huggingface/` đã có cache model:

```powershell
make backend
```

Lệnh bật PostgreSQL, Qdrant, Redis trước, rồi build và bật backend CPU ở nền. Lệnh trả lại dấu nhắc terminal khi các dịch vụ đạt điều kiện running/healthy của Compose; không tự nhập CSV, tạo vector hoặc bật web/bot.

Mở **http://localhost:28000/docs**. Không cần chạy lại các bước nạp dữ liệu chỉ để bật API.

Sau khi bật thành công, `make backend` và `make backend-gpu` in địa chỉ `API docs: http://localhost:28000/docs` ngay trong terminal. Giữ **Ctrl + click** vào URL để mở bằng trình duyệt mặc định của Windows ở cửa sổ bên ngoài. `.vscode/settings.json` tắt việc tự mở localhost trong trình duyệt tích hợp của VS Code cho dự án này.

<a id="make"></a>
<a id="fresh-clone"></a>

## 2. Chuẩn bị cho máy mới

Cần Docker đang chạy Linux containers và GNU Make. Python **3.13.5**, PyTorch CPU và các thư viện được cài trong image; không cần tạo `.venv` hoặc cài chúng trên máy.

Dataset và model cache được bỏ qua trong Git. Người clone cần nhận riêng bộ CSV, đặt đúng cấu trúc:

```text
Ashen-Wan/
├── Makefile
├── docker-compose.yml
└── data/
    └── categories_vs1/
        ├── _reports/
        │   └── source_manifest.csv
        ├── rag_entities.csv
        ├── rag_relations.csv
        ├── rag_chunks.csv
        └── 39 CSV danh mục khác
```

Giữ đủ các CSV và báo cáo trong dataset. Image Docker không chứa dataset, model hoặc bản sao database của máy khác.

<a id="first-run"></a>
<a id="infrastructure"></a>
<a id="docker-cpu"></a>

## 3. Chạy lần đầu hoặc nạp lại sau reset

### CPU — mặc định

**Nếu chạy lần đầu hoặc vừa dùng `make reset`:** chạy lần lượt các lệnh dưới đây tại gốc dự án. Docker Engine phải đang chạy và bộ CSV phải có trong `data/categories_vs1/`.

Chờ mỗi lệnh hoàn thành trước khi chạy lệnh tiếp theo. Nếu một bước lỗi, xử lý trước khi sang bước tiếp theo.

```powershell
make build
make migrate
make ingest
make index
make backend
```

| Lệnh | Kết quả |
| --- | --- |
| `make build` | Build image backend với Python 3.13.5 và PyTorch CPU; chưa nạp dữ liệu |
| `make migrate` | Bật hạ tầng và tạo/cập nhật bảng PostgreSQL |
| `make ingest` | Mount CSV chỉ đọc, kiểm tra rồi nhập vào PostgreSQL |
| `make index` | Đọc văn bản PostgreSQL, tạo embedding bằng CPU và ghi vector vào Qdrant |
| `make backend` | Bật API ở nền; dùng cùng dữ liệu và cache model vừa chuẩn bị |

<a id="ingest"></a>
<a id="vectors"></a>

```text
data/categories_vs1/
└── make ingest                             ← Nhập CSV vào PostgreSQL
    └── PostgreSQL: bảng chunks, cột text
        └── make index                      ← Qwen tạo embedding bằng CPU
            └── Qdrant                      ← Lưu vector và payload
```

Với bộ CSV hiện có, kết quả ingest cần có **entities 27.253, facts 27.253, chunks 34.676, relations 26.197**. Đây là số lượng của snapshot này, không phải con số cố định cho mọi dataset.

Lần index đầu cần mạng để tải `Qwen/Qwen3-Embedding-0.6B` vào `models/huggingface/`. Vector lưu trong collection `ashen_chunks_qwen3_v1` của Qdrant; cache model và vector là hai nơi lưu riêng.

Index đầy đủ snapshot trên cần có `processed=34676`, `vector_count=34676`, `complete=true`. `indexed` là số vector tạo/cập nhật, `skipped` là số chunk không đổi được bỏ qua. Nếu bị ngắt, chạy lại `make index`; các batch đã ghi thành công được giữ lại.

<a id="docker-gpu"></a>

### GPU NVIDIA — dành riêng cho máy của author

**Cấu hình và các lệnh GPU dưới đây dành riêng cho máy của author: NVIDIA GeForce RTX 3050 Laptop GPU 6 GB, driver Windows 621.40.** Đây không phải cấu hình GPU dùng chung cho mọi máy. Người clone chạy CPU mặc định; nếu muốn dùng GPU trên máy khác, cần kiểm tra tương thích theo [hướng dẫn Makefile](docs/makefile.md#gpu) trước khi sử dụng.

Máy Windows cần driver NVIDIA tương thích, WSL 2 cập nhật và Docker Desktop dùng WSL 2 backend. Linux cần driver NVIDIA và NVIDIA Container Toolkit đã cấu hình cho Docker. CUDA/PyTorch và Python 3.13.5 nằm trong image; không cần cài CUDA Toolkit hoặc Python trên host. Điều kiện và kết quả kiểm tra nằm trong [hướng dẫn GPU](docs/makefile.md#gpu).

**Nếu muốn dùng GPU cho cả dữ liệu và câu hỏi:** máy mới chưa có dữ liệu chạy lần lượt:

```powershell
make build
make build-gpu
make migrate
make ingest
make index-gpu
make check-gpu
make backend-gpu
```

**Bật lại API cũng dùng GPU, khi đã có dữ liệu, vector và cache model:**

```powershell
make backend-gpu
```

Không cần tạo lại vector khi đổi CPU/GPU. `make backend` chuyển API về CPU; `make backend-gpu` chuyển API sang GPU, cùng địa chỉ **http://localhost:28000/docs**. Hai chế độ thay thế cùng service backend, không chạy hai API song song. Không chạy `make index` cùng lúc với `make index-gpu`; dừng API bằng `make stop-backend` trước khi index GPU để dành VRAM.

<a id="gpu-data-cpu-query"></a>

#### Tạo vector dữ liệu bằng GPU, embedding câu hỏi bằng CPU

**Có thể kết hợp hai thiết bị như vậy.** Trên máy của author, bật Docker Desktop, chuẩn bị CSV trong `data/categories_vs1/`, rồi chạy từng lệnh tại gốc dự án. Chờ mỗi lệnh hoàn thành; nếu lỗi thì xử lý trước khi sang bước tiếp theo.

**Lần đầu hoặc sau khi đã reset database:**

```powershell
make build
make build-gpu
make migrate
make ingest
make index-gpu
make backend
```

Hai lệnh build tạo image CPU/GPU; migrate tạo bảng, ingest nhập CSV; `make index-gpu` dùng GPU tạo vector dữ liệu. Cuối cùng, **`make backend` bật API bằng CPU**, vì vậy câu hỏi người dùng được embedding bằng CPU. Không chạy `make backend-gpu` trong quy trình kết hợp này.

**Đã build hai image và nhập CSV, chỉ còn tạo/cập nhật vector rồi bật API CPU:**

```powershell
make stop-backend
make index-gpu
make backend
```

Chờ index hoàn thành rồi bật API. GPU tạo vector dữ liệu và lưu vào Qdrant; API dùng CPU để embedding câu hỏi người dùng rồi tìm kiếm trong cùng collection. Hai bước dùng chung model, revision và cấu hình không gian vector nên tương thích; không cần tạo lại vector bằng CPU.

**Những lần sau, khi đã có dữ liệu, vector và cache model:**

```powershell
make backend
```

Mở **http://localhost:28000/docs** → `GET /api/search` để nhập câu hỏi. Thiết bị được chọn theo lệnh chạy API, không theo thiết bị đã tạo bộ vector.

<a id="run-api"></a>

## 4. Thử API

Mở **http://localhost:28000/docs** → chọn endpoint → **Try it out** → nhập tham số → **Execute**.

| API | Tham số | Kết quả |
| --- | --- | --- |
| `GET /api/health` | Không cần | `{"status":"ok"}`, xác nhận API phản hồi |
| `GET /api/health/connections` | Không cần | Kiểm tra PostgreSQL, Qdrant, Redis; cả ba cần là `ok` |
| `GET /api/entities` | `name=Fire Keeper` | Các thực thể khớp tên |
| `GET /api/search` | `query=Fire Keeper giúp Ashen One như thế nào?` | Các đoạn liên quan, điểm tương đồng và URL nguồn |

API embedding câu hỏi bằng thiết bị đã chọn, tìm vector trong Qdrant rồi lấy văn bản từ PostgreSQL. Lần tìm kiếm đầu nạp model từ cache nên chậm hơn. API không tự tải model khi nhận request.

Kết quả hiện là các đoạn văn có nguồn, chưa phải câu trả lời do LLM viết. Chi tiết tham số và mã lỗi nằm trong [docs/api.md](docs/api.md).

## 5. Theo dõi và dừng

| Muốn làm gì? | Lệnh |
| --- | --- |
| Xem trạng thái container | `make ps` |
| Theo dõi log API | `make logs-backend` |
| Dừng riêng backend API, PostgreSQL/Qdrant/Redis vẫn chạy | `make stop-backend` |
| Dừng dự án, giữ container và dữ liệu | `make stop` |
| Xóa container/network và image các service, giữ dữ liệu | `make clean` |
| **Xóa cả dữ liệu PostgreSQL, vector/snapshot Qdrant**, container và image | `make reset` |

Ctrl+C khi xem log chỉ thoát xem log. Dùng `make stop` để dừng dịch vụ. Sau khi sửa code, chạy lại `make backend` để build và cập nhật backend; sửa Markdown không cần build.

`make stop-backend` và `make stop` đều giữ dữ liệu PostgreSQL và vector Qdrant. Sau một trong hai lệnh dừng, bật lại API CPU cùng hạ tầng bằng:

```powershell
make backend
```

<a id="reset"></a>

### Xóa toàn bộ dữ liệu database để chạy lại từ đầu

**Lệnh này xóa vĩnh viễn dữ liệu PostgreSQL, vector/snapshot Qdrant, dữ liệu tạm Redis, container, network và image của các service trong dự án.**

Khi Docker Engine đang chạy, tại gốc dự án dùng:

```powershell
make reset
```

CSV trong `data/categories_vs1/` và cache model trong `models/` vẫn được giữ. Sau đó phải build, tạo bảng, nhập CSV và tạo lại vector theo [hướng dẫn nạp lại](docs/makefile.md#xóa-dữ-liệu-và-nạp-lại-từ-đầu).

## 6. Dữ liệu lưu ở đâu?

| Nội dung | Nơi lưu |
| --- | --- |
| Văn bản, thực thể, thông số, quan hệ | Volume `postgres_data` → `/var/lib/postgresql` trong container |
| Vector và payload | Volume `qdrant_data` → `/qdrant/storage` trong container |
| Trọng số model và tokenizer | `models/huggingface/` trên máy, bind mount cho backend |
| Redis | Bộ nhớ và tmpfs, không lưu bền |

Tên volume thường có tiền tố `ashen-wan_`. Dừng hoặc tạo lại container vẫn giữ dữ liệu trong volume. `make down` gỡ container/network nhưng giữ named volume; xóa volume sẽ mất dữ liệu trong đó.

<a id="versions-and-ports"></a>

## 7. Đọc code và tra cứu

| Cần đọc | File |
| --- | --- |
| Tổng hợp kiến thức đã học: Docker, volume, Python, database, embedding và CPU/GPU | [docs/learning-notes.md](docs/learning-notes.md) |
| Lệnh Make, thứ tự gọi Docker, lỗi thường gặp | [docs/makefile.md](docs/makefile.md) |
| Sơ đồ import, hàm gọi nhau và tham số | [docs/code-guide.md](docs/code-guide.md) |
| API và ví dụ truy vấn | [docs/api.md](docs/api.md) |
| Bảng PostgreSQL và payload Qdrant | [docs/data-format.md](docs/data-format.md) |
| Cổng host/container, mount và vận hành | [docs/operations.md](docs/operations.md) |
| Cấu hình model, giới hạn và lịch sử kiểm tra | [docs/decisions.md](docs/decisions.md) |

# Cài Ashen Wan trên máy mới

[Trang chủ](../../README.md) · [Tra lệnh Make](makefile.md) · [Dữ liệu v2](../data/format.md)

<a id="fresh-clone"></a>

## Chuẩn bị

Cần Docker đang chạy Linux containers và GNU Make. Windows: `winget install --id ezwinports.make -e`, thêm `C:\Program Files\Git\usr\bin` (có `sh.exe`) vào cuối PATH người dùng rồi mở lại terminal; xem [lỗi thường gặp](makefile.md#7-lỗi-thường-gặp). Python **3.13.5**, PyTorch CPU và các thư viện được cài trong image; không cần tạo `.venv` hoặc cài chúng trên máy.

Dataset, ảnh và model cache được bỏ qua trong Git. Người clone cần nhận riêng bộ CSV và kho ảnh đã duyệt (để hiển thị ảnh trong chat), đặt đúng cấu trúc:

```text
Ashen-Wan/
├── Makefile
├── docker-compose.yml
└── data/
    ├── categories_vs2/
    │   ├── _reports/
    │   │   └── source_manifest.csv
    │   ├── rag_entities.csv
    │   ├── rag_relations.csv
    │   ├── rag_chunks.csv
    │   └── 39 CSV danh mục khác
    └── media/
        ├── entity_images.csv
        └── images/
```

Giữ đủ các CSV và báo cáo trong dataset. Image Docker không chứa dataset, model hoặc bản sao database của máy khác. Có thể để kho ảnh trống khi chỉ dùng hỏi đáp văn bản. Nếu chưa có `.env`, tạo từ [mẫu cấu hình](../../.env.example), điền OpenAI API key và cấu hình OAuth hoặc chế độ khách nếu muốn sử dụng chat. Trên Linux, thư mục model cần cho UID 10001 ghi cache và kho ảnh cần quyền đọc cho user này.

<a id="first-run"></a>
<a id="infrastructure"></a>
<a id="docker-cpu"></a>

## Chạy lần đầu hoặc nạp lại sau reset

Mặc định trên máy phát triển và VPS là `categories_vs2` và collection `ashen_chunks_qwen3_v2`. Nếu nâng cấp từ v1, kiểm tra `QDRANT_COLLECTION` trong cấu hình cũ và làm theo [hướng dẫn chuyển dữ liệu](makefile.md#data-quality) trước khi khởi động lại backend.

### CPU — mặc định

**Nếu chạy lần đầu hoặc vừa dùng `make reset`:** chạy lần lượt các lệnh dưới đây tại gốc dự án. Docker Engine phải đang chạy và bộ CSV phải có trong `data/categories_vs2/`.

Chờ mỗi lệnh hoàn thành trước khi chạy lệnh tiếp theo. Nếu một bước lỗi, xử lý trước khi sang bước tiếp theo.

```powershell
make build
make migrate
make validate-data
make ingest
make index
make dev
```

| Lệnh | Kết quả |
| --- | --- |
| `make build` | Build image backend với Python 3.13.5 và PyTorch CPU; chưa nạp dữ liệu |
| `make migrate` | Bật hạ tầng và tạo/cập nhật bảng PostgreSQL |
| `make validate-data` | Kiểm tra CSV và danh mục ảnh nếu có, chưa ghi database |
| `make ingest` | Mount CSV và kho ảnh chỉ đọc, kiểm tra rồi nhập vào PostgreSQL; nếu manifest ảnh v2 có mặt, nhập ánh xạ ảnh trong cùng transaction |
| `make index` | Đọc văn bản PostgreSQL, tạo embedding bằng CPU và ghi vector vào Qdrant |
| `make dev` | Bật web, API và hạ tầng. Dùng `make backend` nếu chỉ cần API hoặc `make bot` nếu cần API và bot Discord. |

<a id="ingest"></a>
<a id="vectors"></a>

```text
data/categories_vs2/
└── make ingest                             ← Nhập CSV vào PostgreSQL
    └── PostgreSQL: bảng chunks, cột text
        └── make index                      ← Qwen tạo embedding bằng CPU
            └── Qdrant                      ← Lưu vector và payload
```

Với bộ CSV hiện có, kết quả ingest cần có **entities 27.314, facts 27.314, chunks 34.747, relations 26.258**. Đây là số lượng của snapshot này, không phải con số cố định cho mọi dataset.

Với `data/media/entity_images.csv` và đầy đủ file ảnh, `make ingest` tự kiểm tra file, hash, nguồn, chủ sở hữu và trạng thái duyệt, nhập bảng `entity_images` cùng bốn bảng kiến thức. Kết quả in thêm số dòng ảnh theo trạng thái; nếu chưa chép manifest, bước này báo bỏ qua. Dùng `make ingest INGEST_MEDIA=0` để chỉ nhập kiến thức; các dataset khác v2 mặc định chỉ nhập kiến thức. Lỗi khi nhập catalog có manifest khiến toàn bộ transaction rollback.

Lần index đầu cần mạng để tải `Qwen/Qwen3-Embedding-0.6B` vào `models/huggingface/`. Vector lưu trong collection `ashen_chunks_qwen3_v2` của Qdrant; cache model và vector là hai nơi lưu riêng.

Index đầy đủ snapshot trên cần có `processed=34747`, `vector_count=34747`, `complete=true`. `indexed` là số vector tạo/cập nhật, `skipped` là số chunk không đổi được bỏ qua. Nếu bị ngắt, chạy lại `make index`; các batch đã ghi thành công được giữ lại.

<a id="docker-gpu"></a>

### GPU NVIDIA

Mặc định dùng CPU. Để chạy trên máy có GPU NVIDIA tương thích, xem [điều kiện, lệnh build và kiểm tra CUDA](makefile.md#gpu). Không chạy đồng thời `make index` và `make index-gpu`.

<a id="gpu-data-cpu-query"></a>

Có thể tạo vector bằng GPU rồi phục vụ câu hỏi bằng CPU. Sau khi build cả hai image, migrate và ingest, chạy `make index-gpu`, chờ hoàn tất rồi dùng `make dev` hoặc `make backend`. Hai chế độ dùng chung collection khi model, revision và cấu hình vector khớp nhau.

<a id="run-api"></a>

## Kiểm tra kết quả

Mở **http://localhost:28000/docs** → chọn endpoint → **Try it out** → nhập tham số → **Execute**.

| API | Tham số | Kết quả |
| --- | --- | --- |
| `GET /api/health` | Không cần | `{"status":"ok"}`, xác nhận API phản hồi |
| `GET /api/health/connections` | Không cần | Kiểm tra PostgreSQL, Qdrant, Redis; cả ba cần là `ok` |
| `GET /api/entities` | `name=Fire Keeper` | Các thực thể khớp tên |
| `GET /api/search` | `query=Fire Keeper giúp Ashen One như thế nào?` | Các đoạn liên quan, điểm tương đồng và URL nguồn |
| `POST /api/chat` | `{"query": "Wolf Ring có tác dụng gì?"}` | Câu trả lời của OpenAI kèm nguồn `[1]`; cần `OPENAI_API_KEY` ([chi tiết](../architecture/api.md#hỏi-đáp-có-nguồn-agent)) |

Khi cần tìm vector, API embedding câu hỏi bằng thiết bị đã chọn, tìm trong Qdrant rồi lấy văn bản từ PostgreSQL. Lần đầu cần embedding nạp model từ cache nên chậm hơn. API không tự tải model khi nhận request.

Riêng truy vấn biến thể chính xác lấy trực tiếp PostgreSQL, không gọi model. Ví dụ nhập `Lothric Knight Sword Heavy +10`: xem `mode=structured`, `level=+10`, `infusion=Heavy`, `facts.physical_damage=190` theo snapshot hiện tại. `score=null` ở nhánh này vì không có điểm cosine.

Mở [web local](http://localhost:25173) nếu đã chạy `make dev`. Với [bot Discord](../discord/bot.md), khởi động riêng bằng `make bot`, sau đó kiểm tra bằng `make bot-logs` và `/ping`. Dùng `make evaluate` để kiểm tra tra cứu local. `POST /api/chat` có thể phát sinh chi phí OpenAI.

## Dữ liệu lưu ở đâu?

| Nội dung | Nơi lưu |
| --- | --- |
| Văn bản, thực thể, thông số, quan hệ | Volume `postgres_data` → `/var/lib/postgresql` trong container |
| Vector và payload | Volume `qdrant_data` → `/qdrant/storage` trong container |
| Snapshot Qdrant khi được tạo | Volume `qdrant_snapshots` → `/qdrant/snapshots` trong container |
| Trọng số model và tokenizer | `models/huggingface/` trên máy, bind mount cho backend |
| Redis | Bộ nhớ và tmpfs, không lưu bền |

Tên volume thường có tiền tố `ashen-wan_`. Dừng hoặc tạo lại container vẫn giữ dữ liệu trong volume. `make down` gỡ container/network nhưng giữ named volume; xóa volume sẽ mất dữ liệu trong đó.

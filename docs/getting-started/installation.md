# Cài Ashen Wan trên máy mới

[Trang chủ](../../README.md) · [Tra lệnh Make](makefile.md) · [Dữ liệu v2](../data/format.md)

<a id="fresh-clone"></a>

## Chọn cách chuyển máy

| Bạn đang có gì? | Chọn cách nào? | Thứ mang sang ngoài mã nguồn |
| --- | --- | --- |
| CSV v2, muốn tạo database mới, không lấy tài khoản cũ | [A. Cài từ CSV](#first-run) | `data/categories_vs2/`, có thể kèm ảnh |
| Máy nguồn đã có PostgreSQL và đủ vector, cần giữ cả trạng thái ứng dụng | [B. Khôi phục backup](#restore) | Nguyên thư mục backup của cùng lần sao lưu, kèm file ảnh nếu dùng |

Cách B nhanh hơn khi đã index đầy đủ. **Restore ghi đè PostgreSQL và các collection có trong backup**, gồm cả tài khoản, phiên đăng nhập, hạn mức, lịch sử quản trị và cấu hình kênh bot. Chỉ dùng bản đáng tin trên máy đích trống. Chọn A nếu không muốn chuyển dữ liệu người dùng. Cả hai cách đều cần model embedding để tìm kiếm.

## Chuẩn bị chung

1. Mang mã nguồn đúng phiên bản sang máy mới. Chạy lệnh trong thư mục có `Makefile`. Kiểm tra `make help` có `setup-check`, `model` và `bot`. Git không chứa dataset, bản sao lưu, model, video đăng nhập hay cấu hình riêng.
2. Cài Git, Docker với Compose v2 hỗ trợ `--wait`, GNU Make và Python 3.10+ trên máy cho `setup-check`. Bật Docker ở chế độ Linux containers. Backend có sẵn Python và PyTorch trong image. Windows dùng `winget install --id ezwinports.make -e`, thêm `C:\Program Files\Git\usr\bin` vào cuối PATH người dùng rồi mở lại terminal. Cách B cần Bash, curl, sha256sum và diff. Xem [lỗi thường gặp](makefile.md#7-lỗi-thường-gặp).
3. Nếu chưa có `.env`, dùng `Copy-Item .env.example .env` trong PowerShell hoặc `cp .env.example .env` trên Linux. Điền cấu hình máy đích, giữ `AGENT_MAX_ROUNDS=3`. Chat web cần `OPENAI_API_KEY` và OAuth hoặc `GUEST_CHAT_ENABLED=true`. Để trống `DISCORD_TOKEN` nếu bot đang chạy trên VPS.
4. Chép riêng `data/media/` nếu cần ảnh và `web/public/videos/login.webm`, `login.mp4` nếu cần video. Có thể chép `models/huggingface/` để dùng lại cache, giữ cả thư mục `blobs` và liên kết nếu có. Trên Linux, tạo `models/` trước khi chạy Docker, cấp quyền ghi cho UID 10001 và quyền đọc kho ảnh. Nếu chuyển cache không thành công, chuẩn bị mạng để tải lại model.

Chuyển file qua ổ đĩa hoặc kênh riêng an toàn. Không đưa `.env`, dữ liệu, backup hay file nén vector vào Git. Ví dụ đóng gói tại gốc dự án nguồn, chọn các đường dẫn đang có. Dùng riêng tên file mới để tránh ghi đè gói cũ.

```sh
tar -czf ../ashen-csv.tgz data/categories_vs2
tar -czf ../ashen-media.tgz data/media web/public/videos/login.webm web/public/videos/login.mp4
```

Đặt gói cần dùng ở thư mục cha của dự án đích, giải nén từ gốc dự án với `tar -xzf ../ashen-csv.tgz` hoặc `tar -xzf ../ashen-media.tgz`. Cách B bỏ qua gói CSV. Nếu dùng backup thì ánh xạ ảnh đã nằm trong PostgreSQL, vẫn cần chép các file ảnh trùng với bản sao lưu.

### Kiểm tra trước khi chạy

`make setup-check` kiểm tra cách A. Truyền `BACKUP=backups/20261220-120000` để chọn cách B. Lệnh chỉ đọc file, kiểm tra Docker và cấu hình Compose local, không bật container, tải model hay gọi OpenAI. `[FAIL]` trả mã lỗi, cần sửa rồi kiểm tra lại. `[WARN]` cho biết tính năng có thể thiếu hoặc cần tải thêm. Lệnh không xác thực API key, không chứng minh mọi vector đã được tạo và không thay thế kiểm tra sau cài đặt.

<a id="first-run"></a>
<a id="infrastructure"></a>
<a id="docker-cpu"></a>

## A. Cài từ CSV

Cấu trúc sau khi giải nén như sau. Giữ nguyên toàn bộ dataset, kể cả `_reports/`. Thư mục `media/` là tùy chọn.

```text
data/
├── categories_vs2/
│   ├── _reports/source_manifest.csv
│   ├── rag_entities.csv
│   ├── rag_relations.csv
│   ├── rag_chunks.csv
│   └── 39 CSV danh mục khác
└── media/
    ├── entity_images.csv
    └── images/
```

Mặc định trên máy phát triển và VPS là `categories_vs2` và collection `ashen_chunks_qwen3_v2`. Nếu nâng cấp từ v1, kiểm tra `QDRANT_COLLECTION` trong cấu hình cũ và làm theo [hướng dẫn chuyển dữ liệu](makefile.md#data-quality) trước khi khởi động lại backend.

### CPU — mặc định

**Nếu chạy lần đầu hoặc vừa dùng `make reset`:** chạy lần lượt các lệnh dưới đây tại gốc dự án. Docker Engine phải đang chạy và bộ CSV phải có trong `data/categories_vs2/`.

Chờ mỗi lệnh hoàn thành trước khi chạy lệnh tiếp theo. Nếu một bước lỗi, xử lý trước khi sang bước tiếp theo.

```powershell
make setup-check
make build
make migrate
make validate-data
make ingest
make index
make dev
```

| Lệnh | Kết quả |
| --- | --- |
| `make setup-check` | Kiểm tra tệp RAG, SHA-256 danh mục theo manifest và sự hiện diện của file ảnh nếu có catalog |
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

Với `data/media/entity_images.csv` và đầy đủ file ảnh, `make ingest` tự kiểm tra file, hash, nguồn, chủ sở hữu và trạng thái duyệt, nhập bảng `entity_images` cùng bốn bảng kiến thức. Kết quả in thêm số dòng ảnh theo trạng thái; nếu chưa chép manifest, bước này báo bỏ qua. Nếu chủ động bỏ qua catalog, truyền `INGEST_MEDIA=0` cho cả `make setup-check`, `make validate-data` và `make ingest`. Các dataset khác v2 mặc định chỉ nhập kiến thức. Lỗi khi nhập catalog có manifest khiến toàn bộ transaction rollback.

Lần index đầu cần mạng để tải `Qwen/Qwen3-Embedding-0.6B` vào `models/huggingface/`. Vector lưu trong collection `ashen_chunks_qwen3_v2` của Qdrant; cache model và vector là hai nơi lưu riêng.

Index đầy đủ snapshot trên cần có `processed=34747`, `vector_count=34747`, `complete=true`. `indexed` là số vector tạo/cập nhật, `skipped` là số chunk không đổi được bỏ qua. Nếu bị ngắt, chạy lại `make index`; các batch đã ghi thành công được giữ lại.

<a id="docker-gpu"></a>

### GPU NVIDIA

Mặc định dùng CPU. Để chạy trên máy có GPU NVIDIA tương thích, xem [điều kiện, lệnh build và kiểm tra CUDA](makefile.md#gpu). Không chạy đồng thời `make index` và `make index-gpu`.

<a id="gpu-data-cpu-query"></a>

Có thể tạo vector bằng GPU rồi phục vụ câu hỏi bằng CPU. Sau khi build cả hai image, migrate và ingest, chạy `make index-gpu`, chờ hoàn tất rồi dùng `make dev` hoặc `make backend`. Hai chế độ dùng chung collection khi model, revision và cấu hình vector khớp nhau.

<a id="restore"></a>

## B. Khôi phục backup, dùng lại vector

### Trên máy nguồn

Chờ ingest và index hoàn tất. Dừng tác vụ ghi trong lúc sao lưu vì PostgreSQL và Qdrant được chụp lần lượt. Trên máy local, có thể dùng `make stop` rồi `make up` để chỉ bật ba dịch vụ lưu trữ. Kiểm tra số lượng theo [mục kiểm tra kết quả](#run-api) và chạy lệnh sau.

```sh
make backup
```

Dùng đúng tên thư mục mà lệnh vừa in, thay `20261220-120000` trong mọi ví dụ bên dưới. Chép nguyên thư mục hoặc đóng gói riêng bằng `tar -czf ../ashen-backup.tgz backups/20261220-120000`. Bản mới chứa `postgres.dump`, `qdrant-ashen_chunks_qwen3_v2.snapshot` với cấu hình mặc định, các snapshot khác nếu có và `SHA256SUMS`. Redis, CSV, ảnh, video, model và `.env` nằm ngoài backup.

### Trên máy đích

Dùng cùng phiên bản Qdrant và cùng `QDRANT_COLLECTION`, `EMBEDDING_MODEL`, `EMBEDDING_REVISION`, `EMBEDDING_DIMENSIONS` và `EMBEDDING_MAX_TOKENS` với nguồn. Nếu chuyển gói nén, chạy `tar -xzf ../ashen-backup.tgz` tại gốc dự án. Kiểm tra Docker đang trỏ đến máy đích và tên dự án Compose không trùng dự án đang dùng. Dừng nếu đích đã có dữ liệu cần giữ.

```sh
make setup-check BACKUP=backups/20261220-120000
make build
make model
make up
make restore BACKUP=backups/20261220-120000
make migrate
make dev
```

`make setup-check BACKUP=...` kiểm tra định dạng dump, snapshot theo tên collection, SHA-256 khi có và cảnh báo nếu thiếu tài nguyên phụ. Bản cũ chưa có `SHA256SUMS` cần đối chiếu thủ công với nguồn. `make model` thử nạp Qwen từ cache và có thể tải model khi thiếu. Không cần `make ingest` hay `make index` khi bản sao lưu đã đầy đủ.

`make restore` kiểm lại SHA-256 trước khi ghi nếu backup có danh sách này. Nếu khôi phục lỗi giữa chừng, giữ API và bot tắt vì PostgreSQL và Qdrant có thể chưa đồng bộ. Sửa lỗi rồi khôi phục lại cả bộ. Khi thay dữ liệu đã có cache, tăng `CHAT_CACHE_VERSION` trước khi bật lại backend.

<a id="run-api"></a>

## Kiểm tra kết quả

Với cổng mặc định và hạ tầng đã bật, mở [collection v2 trên Qdrant](http://127.0.0.1:26333/collections/ashen_chunks_qwen3_v2) để xem `result.points_count`. Kiểm tra số chunk PostgreSQL bằng lệnh dưới đây trong PowerShell hoặc Bash.

```sh
docker compose -f docker-compose.yml exec -T postgres sh -c 'psql -h 127.0.0.1 -p "$PGPORT" -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT count(*) FROM chunks"'
```

Đối chiếu kết quả nguồn và đích. Với v2 đã index đầy đủ, cả hai số cần là 34.747. Nếu chỉ có 16 vector do chạy thử với `LIMIT=16`, hoàn tất `make index` trên nguồn trước khi sao lưu lại.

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

Mở [web local](http://localhost:25173) nếu đã chạy `make dev`. Chỉ khi token chưa dùng ở máy khác, có thể khởi động [bot Discord](../discord/bot.md) riêng bằng `make bot`, sau đó kiểm tra bằng `make bot-logs` và `/ping`. Dùng `make evaluate` để kiểm tra tra cứu local. `POST /api/chat` có thể phát sinh chi phí OpenAI.

## Dữ liệu lưu ở đâu?

| Nội dung | Nơi lưu |
| --- | --- |
| Văn bản, thực thể, thông số, quan hệ | Volume `postgres_data` → `/var/lib/postgresql` trong container |
| Vector và payload | Volume `qdrant_data` → `/qdrant/storage` trong container |
| Snapshot Qdrant khi được tạo | Volume `qdrant_snapshots` → `/qdrant/snapshots` trong container |
| Trọng số model và tokenizer | `models/huggingface/` trên máy, bind mount cho backend |
| Redis | Bộ nhớ và tmpfs, không lưu bền |

Tên volume thường có tiền tố `ashen-wan_`. Dừng hoặc tạo lại container vẫn giữ dữ liệu trong volume. `make down` gỡ container/network nhưng giữ named volume; xóa volume sẽ mất dữ liệu trong đó.

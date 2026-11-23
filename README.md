# Ashen Wan

Backend dùng chung cho web và Discord bot, với dữ liệu Dark Souls III. Hiện có FastAPI, PostgreSQL, Qwen embedding, Qdrant và API tìm kiếm có nguồn. Chưa triển khai LLM viết câu trả lời, web hoặc bot.

**Làm lần lượt bước 1 → 6 ngay trong README này.** Các lệnh mặc định bên dưới dùng PowerShell trên Windows. Mỗi bước ghi rõ thư mục chạy:

- **Gốc dự án:** nơi có `README.md` và `docker-compose.yml`.
- **backend/:** nơi có `pyproject.toml` và `requirements.txt`.

```text
data/categories_vs1/
└── Script ingest đọc CSV
    └── PostgreSQL: thực thể, thông số, quan hệ và văn bản
        └── Script index đọc chunks.text, Qwen tạo embedding
            └── Qdrant: vector và thông tin tham chiếu

Câu hỏi → backend → Qdrant tìm vector → PostgreSQL lấy văn bản → kết quả kèm nguồn
```

**CPU/GPU:** script Python local tự chọn CUDA nếu có. Compose mặc định chạy CPU; thêm `docker-compose.gpu.yml` để backend và lệnh index chạy GPU **bên trong container**. Xem [hướng dẫn Docker GPU](#docker-gpu). Model cache và vector là hai thứ khác nhau: trọng số model ở `models/huggingface/`, vector ở volume của Qdrant.

Dữ liệu được chia cho hai dịch vụ và lưu bền ở hai volume riêng:

```text
PostgreSQL container
└── Văn bản gốc, thực thể, thông số và quan hệ
    └── Lưu bền trong volume postgres_data

Qdrant container
└── Vector embedding + payload tham chiếu tới đoạn văn
    └── Lưu bền trong volume qdrant_data
```

`postgres_data` và `qdrant_data` là tên volume trong Compose; tên thực tế do Docker tạo thường có tiền tố tên dự án. Container chạy database, volume giữ dữ liệu khi dừng hoặc tạo lại container, miễn là không xóa volume. Payload giữ chunk_id để backend lấy văn bản từ PostgreSQL khi tìm kiếm.

Máy tác giả đã index 34.676 vector. Máy mới clone chỉ có code đã commit/push, chưa có database, model hoặc vector. Hướng dẫn dưới đây dành cho việc nạp từ đầu; nếu chỉ bật lại dữ liệu đã có, xem [chạy lại và dừng](#daily-use). Muốn làm hoàn toàn bằng Docker/CPU, dùng [phương án Docker ở cuối trang](#docker-only).

- [1. Chuẩn bị dữ liệu](#fresh-clone)
- [2. Bật hạ tầng Docker](#infrastructure)
- [3. Chuẩn bị Python và kích hoạt .venv](#activate-venv)
- [4. Nhập CSV vào PostgreSQL](#ingest)
- [5. Tạo vector vào Qdrant](#vectors)
- [6. Bật API và kiểm tra](#run-api)
- [Kiểm thử và đánh giá](#tests)
- [Chạy hoàn toàn trong Docker với GPU NVIDIA](#docker-gpu)
- [Lệnh ngắn bằng Makefile](#make)

<a id="make"></a>

## Lệnh ngắn bằng Makefile

Chạy tại **gốc dự án**, dùng `make help` để xem lệnh. Make gọi các tác vụ Docker, không cần Python hoặc .venv trên host.

Hướng dẫn riêng: **[docs/makefile.md](docs/makefile.md)** — danh sách lệnh, quy trình CPU/GPU, giải thích biến/cú pháp, điều kiện chạy và lỗi thường gặp. Hướng dẫn từng bước cài đặt, nạp PostgreSQL và tạo vector tiếp tục ở dưới.

<a id="fresh-clone"></a>

## 1. Chuẩn bị dữ liệu

**Thư mục: gốc dự án.**

Cần Docker Desktop đang chạy Linux containers và Python **3.13.5** nếu làm theo quy trình local. Dataset và model được bỏ qua trong Git, nên người clone cần nhận riêng nguyên thư mục `categories_vs1`.

Đặt bộ dữ liệu đúng vị trí, giữ cả 39 CSV danh mục, ba CSV rag và các báo cáo:

```text
Ashen-Wan/
├── README.md
├── docker-compose.yml
├── backend/
└── data/
    └── categories_vs1/
        ├── _reports/
        │   └── source_manifest.csv
        ├── rag_entities.csv
        ├── rag_relations.csv
        ├── rag_chunks.csv
        └── các CSV danh mục khác
```

Database, Docker volume và cache model trên máy tác giả không đi kèm Git. Khôi phục từ backup PostgreSQL/Qdrant là lựa chọn khác, chưa được tự động hóa trong dự án.

**Tiếp:** vẫn ở gốc dự án, bật các dịch vụ lưu trữ.

<a id="infrastructure"></a>

## 2. Bật hạ tầng Docker

**Thư mục chạy: gốc dự án.**

```powershell
docker compose config --quiet
docker compose up -d --wait
docker compose ps
```

Lệnh này chỉ bật PostgreSQL, Qdrant và Redis. Kỳ vọng ba dịch vụ có trạng thái `healthy`; chưa tự tạo bảng ứng dụng, nhập CSV hoặc tạo vector.

PostgreSQL mặc định: database `ashen_wan`, user `ashen_wan`, mật khẩu local `123456`. Các cổng host/container nằm ở [bảng cấu hình cuối trang](#versions-and-ports). `.env.example` chỉ là file tham khảo, không được tự động nạp.

**Tiếp:** chuyển vào backend để chuẩn bị Python.

<a id="activate-venv"></a>

## 3. Chuẩn bị Python và kích hoạt .venv

**Thư mục chạy: backend/.** Nếu đang ở gốc theo bước 2:

```powershell
cd backend
python --version
```

Phiên bản phải là **Python 3.13.5**. Nếu chưa có `.venv`, tạo bằng Python này:

```powershell
python -m venv .venv
```

Kích hoạt trong PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

<details>
<summary>Nếu dùng Git Bash hoặc macOS/Linux</summary>

Vẫn chạy tại `backend/`, chọn lệnh đúng với terminal/hệ điều hành đã tạo môi trường.

Windows — Git Bash:

```bash
source .venv/Scripts/activate
```

macOS/Linux — Bash hoặc Zsh:

```bash
source .venv/bin/activate
```

</details>

Sau khi kích hoạt, terminal thường hiện `(.venv)`. Kiểm tra lại phiên bản và cài thư viện:

```powershell
python --version
python -m pip install -r requirements.txt
```

Các lệnh sau chỉ dùng `python`; không cần ghi đường dẫn tới interpreter. Mở terminal mới thì kích hoạt lại môi trường. Dùng `deactivate` khi muốn thoát.

Nếu muốn index bằng GPU, cài bản PyTorch CUDA tương thích. Cấu hình đã kiểm tra là RTX 3050 Laptop 6 GB, driver 621.01, CUDA 13.2:

```powershell
python -m pip install "torch==2.15.0+cu132" --index-url https://download.pytorch.org/whl/cu132
```

Nếu không dùng GPU, bỏ qua lệnh CUDA và chạy CPU. `requirements.txt` là danh sách runtime dùng chung cho local, pyproject và Docker; dependency kiểm thử thuộc nhóm dev.

**Tiếp:** giữ nguyên terminal đã kích hoạt và thư mục backend/.

<a id="ingest"></a>

## 4. Nhập CSV vào PostgreSQL

**Thư mục chạy: backend/, môi trường Python đã kích hoạt.**

```powershell
python -m alembic upgrade head
python -m scripts.ingest --validate-only
python -m scripts.ingest
```

Ba lệnh lần lượt: tạo/cập nhật bảng → kiểm tra nguồn → nhập dữ liệu.

Script mặc định đọc `data/categories_vs1/` tại gốc dự án. `--validate-only` chỉ đọc file, không kết nối database. Muốn dùng thư mục khác, truyền `--data-dir PATH`; đường dẫn tương đối được tính từ thư mục terminal.

Kết quả kỳ vọng với snapshot hiện tại:

```text
entities:  27253
facts:     27253
chunks:    34676
relations: 26197
```

Kết quả được in ra terminal; dữ liệu thật nằm trong PostgreSQL. CSV nguồn được giữ nguyên. Nhập lại cùng snapshot cập nhật theo ID, không nhân bản; lỗi trong transaction sẽ rollback toàn bộ.

**Tiếp:** văn bản đã nằm trong bảng chunks, dùng nó để tạo vector.

<a id="vectors"></a>

## 5. Tạo vector từ PostgreSQL vào Qdrant

**Thư mục chạy: backend/, cùng môi trường Python ở bước 3.**

Có thể thử trước với 100 chunk:

```powershell
python -m scripts.index_vectors --limit 100
```

Sau đó index toàn bộ:

```powershell
python -m scripts.index_vectors
```

Script đọc **chunks.text từ PostgreSQL**, không cần truyền đường dẫn CSV. Qwen tạo embedding rồi ghi vector/payload vào Qdrant; văn bản gốc vẫn ở PostgreSQL.

Lần đầu script được tải model vào `models/huggingface/`. Local tự chọn CUDA nếu khả dụng, nếu không dùng CPU. Batch embedding mặc định 16; có thể giảm bằng biến môi trường `EMBEDDING_BATCH_SIZE`.

Qdrant dùng collection `ashen_chunks_qwen3_v1`, vector 1.024 chiều, Cosine. JSON cuối lệnh cần có:

```text
processed:    34676
vector_count: 34676
complete:     true
```

`indexed` là số point cần tạo/cập nhật trong lượt này, `skipped` là số chunk không đổi được bỏ qua. Nếu toàn bộ đã có, kỳ vọng `indexed=0`, `skipped=34676`. Nếu bị ngắt, chạy lại cùng lệnh để tiếp tục; các batch đã ghi được giữ lại. Tiến độ chỉ in sau mỗi 1.024 chunk và khi kết thúc.

**Tiếp:** quay về gốc dự án để bật API trong Docker. Model cache vừa tải sẽ được container dùng lại.

<a id="run-api"></a>

## 6. Bật API và kiểm tra

**Thư mục chạy: gốc dự án.** Nếu đang ở backend theo bước 5:

```powershell
cd ..
docker compose up -d --build --wait backend
```

Chỉ bật backend, không bật web hoặc bot. Lệnh Compose trên dùng CPU; [lệnh GPU](#docker-gpu) dùng thêm file override. Cả hai mount `./models:/models` để dùng cache model; API không tự tải model hoặc tạo collection khi có request.

Mở **http://localhost:28000/docs**, thử lần lượt:

1. `GET /api/health`: API phản hồi `{"status":"ok"}`.
2. `GET /api/health/connections`: PostgreSQL, Qdrant và Redis đều `ok`.
3. `GET /api/entities`: nhập `name=Fire Keeper`, `table_name=npcs`; lấy table_name/entity_id của một item để gọi API chi tiết.
4. `GET /api/search`: nhập `query=Fire Keeper giúp Ashen One như thế nào?`, `limit=5`, `table_name=npcs`.

API tìm kiếm trả các đoạn văn, điểm tương đồng và URL nguồn, chưa có LLM viết câu trả lời. Lần query đầu nạp model vào RAM nên chậm hơn; các lần sau dùng lại model.

Tìm kiếm vector có thể trả nhiều biến thể/cấp nâng cấp hoặc thực thể gần tên. Chưa có bộ lọc chính xác theo level/infusion/section; thông số cần tra đúng thực thể trong PostgreSQL. `score` không phải xác suất câu trả lời đúng. Chi tiết tham số API nằm trong [docs/api.md](docs/api.md).

Log lúc khởi động có `API docs: http://localhost:28000/docs` để Ctrl + click. Docker healthcheck backend chỉ kiểm tra cổng TCP, không tự gọi endpoint kiểm tra database và không tạo HTTP access log liên tục.

<a id="daily-use"></a>

## Những lần chạy sau và cách dừng

**Thư mục chạy: gốc dự án.** Nếu dữ liệu và vector đã có, chỉ cần:

```powershell
docker compose up -d --wait
docker compose up -d --wait backend
```

Code thay đổi thì thêm `--build` khi chạy backend. Không cần nhập CSV hoặc tạo lại vector chỉ để bật ứng dụng.

Xem log và dừng:

```powershell
docker compose logs --tail=100 backend
docker compose stop
```

PostgreSQL và Qdrant giữ dữ liệu trong named volume; Redis chỉ giữ dữ liệu tạm. `models/huggingface/` là cache model trên host. Không xóa volume để áp dụng cấu hình hoặc thử nhập lại. `docker compose down` giữ named volume; thêm `--volumes` sẽ xóa volume và dữ liệu trong đó.

<a id="tests"></a>

## Kiểm thử và đánh giá tìm kiếm

**Thư mục chạy: backend/, môi trường Python đã kích hoạt.**

Cài công cụ kiểm thử và chạy:

```powershell
python -m pip install -e ".[dev]"
python -m pytest -q -p no:cacheprovider
```

Muốn bật cả test PostgreSQL và Qdrant thật, khởi động hạ tầng trước rồi chạy tại backend:

```powershell
$env:TEST_POSTGRES = '1'
$env:TEST_QDRANT = '1'
python -m pytest -q -p no:cacheprovider
Remove-Item Env:TEST_POSTGRES, Env:TEST_QDRANT
```

Test ghi PostgreSQL được rollback. Test Qdrant tích hợp tạo collection thử có tên riêng rồi chỉ xóa collection đó. Các test thông thường không tải model, dùng dữ liệu thử hoặc model giả.

Sau khi index đủ, đánh giá model thật bằng bộ 20 câu hỏi Việt/Anh:

```powershell
python -m scripts.evaluate --cases tests/fixtures/semantic_queries.json
```

Kết quả có hits_at_5, hit_rate_at_5, thời gian nạp model, thời gian query trung vị và kết quả từng câu. Đây là kiểm tra tìm thực thể mong đợi trong top 5, không đo độ chính xác câu trả lời RAG hoặc tính đầy đủ mọi nguồn.

Lượt nghiệm thu đã thực hiện: 63 test đạt, 34.676 vector, chạy lại không thêm point trùng, 20/20 câu tìm được thực thể mong đợi ở top 5 trên bộ thử nhỏ. Kết quả không bảo đảm mọi câu hỏi thực tế đều đúng.

<a id="docker-gpu"></a>

## Chạy hoàn toàn trong Docker với GPU NVIDIA

**Thư mục chạy: gốc dự án. Không cần .venv, Python, PyTorch hay CUDA Toolkit trên host.** Máy vẫn cần GPU NVIDIA thật và driver tương thích. Trên Windows cần Docker Desktop dùng WSL 2 và driver hỗ trợ GPU trong WSL; Linux cần NVIDIA Container Toolkit. Xem [Docker Compose GPU](https://docs.docker.com/compose/how-tos/gpu-support/) và [Docker Desktop GPU](https://docs.docker.com/desktop/features/gpu/).

`docker-compose.yml` giữ cấu hình CPU. `docker-compose.gpu.yml` chọn image `ashen-wan-backend:gpu`, PyTorch `2.15.0+cu132`, đặt `EMBEDDING_DEVICE=cuda` và cấp một GPU NVIDIA. Luôn dùng **cả hai file** khi chạy backend GPU; không cần sửa cấu hình CPU.

Đã kiểm tra ngày 24/11/2026 trên RTX 3050 Laptop 6 GB: Qwen chạy ở `cuda:0` trong container, tạo vector 1.024 chiều và bộ thử 20 câu đạt 20/20 Hit@5. Không cần tạo lại các vector đã có khi chuyển sang GPU.

Bật hạ tầng và build image GPU (lần đầu tải thư viện CUDA nên image lớn hơn CPU):

```powershell
docker compose up -d --wait
docker compose -f docker-compose.yml -f docker-compose.gpu.yml build backend
```

Kiểm tra GPU trong container, lệnh phải in tên GPU và kết thúc thành công:

```powershell
docker compose -f docker-compose.yml -f docker-compose.gpu.yml run --rm backend python -c "import torch; assert torch.cuda.is_available(), 'CUDA unavailable'; print(torch.__version__, torch.version.cuda, torch.cuda.get_device_name(0))"
```

**Nếu máy mới chưa có dữ liệu**, đặt dataset theo bước 1 rồi tạo bảng/nhập CSV (cũng chạy trong container):

```powershell
docker compose -f docker-compose.yml -f docker-compose.gpu.yml run --rm backend python -m alembic upgrade head
docker compose -f docker-compose.yml -f docker-compose.gpu.yml run --rm -v "${PWD}/data:/data:ro" backend python -m scripts.ingest --data-dir /data/categories_vs1 --validate-only
docker compose -f docker-compose.yml -f docker-compose.gpu.yml run --rm -v "${PWD}/data:/data:ro" backend python -m scripts.ingest --data-dir /data/categories_vs1
```

Tạo vector bằng GPU trong container, rồi bật API GPU:

```powershell
docker compose -f docker-compose.yml -f docker-compose.gpu.yml run --rm backend python -m scripts.index_vectors
docker compose -f docker-compose.yml -f docker-compose.gpu.yml up -d --wait backend
```

Nếu vector đã có và nội dung không đổi, index bỏ qua thay vì tạo lại. Chuyển CPU/GPU không thay model/revision/collection; không phải nhập lại PostgreSQL hoặc xóa vector. Khi cần index hoặc đánh giá lâu, dừng backend trước để không giữ hai bản model trong GPU cùng lúc:

```powershell
docker compose stop backend
docker compose -f docker-compose.yml -f docker-compose.gpu.yml run --rm -v "${PWD}/backend/tests/fixtures:/cases:ro" backend python -m scripts.evaluate --cases /cases/semantic_queries.json
docker compose -f docker-compose.yml -f docker-compose.gpu.yml up -d --wait backend
```

Lệnh evaluate mount bộ câu hỏi chỉ đọc vào `/cases`, vì image runtime không COPY thư mục tests.

Sửa code cần build lại bằng cùng hai file: `docker compose -f docker-compose.yml -f docker-compose.gpu.yml up -d --build --wait backend`. Muốn trở lại CPU, chạy `docker compose up -d --build --wait backend` không thêm file GPU. Docker sẽ tạo lại backend theo cấu hình đã chọn, vẫn giữ các volume.

Nếu CUDA không khả dụng, cấu hình GPU báo lỗi thay vì âm thầm chuyển CPU. GPU/VRAM dùng chung với ứng dụng trên host; một process backend nạp một bản model. Không bật nhiều worker hoặc chạy nhiều tác vụ GPU đồng thời khi chưa đo đủ VRAM.

<a id="docker-only"></a>

<details>
<summary>Tuỳ chọn: nạp dữ liệu và tạo vector hoàn toàn bằng Docker/CPU</summary>

Cách này thay cho các bước Python local ở trên, không cần cài Python trên host. Chuẩn bị dataset như bước 1, mở Docker Desktop, rồi chạy tại **gốc dự án** trong PowerShell:

```powershell
docker compose up -d --wait
docker compose build backend
docker compose run --rm backend python -m alembic upgrade head
docker compose run --rm -v "${PWD}/data:/data:ro" backend python -m scripts.ingest --data-dir /data/categories_vs1 --validate-only
docker compose run --rm -v "${PWD}/data:/data:ro" backend python -m scripts.ingest --data-dir /data/categories_vs1
docker compose run --rm backend python -m scripts.index_vectors
docker compose up -d --wait backend
```

`--data-dir` là đường dẫn trong container. Mount `:ro` chỉ cho đọc dataset; backend mặc định không mount CSV. `run --rm` xóa container tác vụ khi xong, không xóa volume database hoặc cache model bind mount. Lần index đầu tải model và chạy CPU nên có thể chậm hơn GPU local.

Sau đó thử API theo bước 6. Hướng dẫn dòng lệnh này dùng cú pháp PowerShell trên Windows.

</details>

<details>
<summary>Chi tiết kiểm tra dữ liệu, index lại và giới hạn hiện tại</summary>

Manifest `_reports/source_manifest.csv` xác định 39 CSV danh mục và hash SHA-256 processed. Ba CSV rag được kiểm tra schema, ID duy nhất, liên kết, số chunk và hash nội dung. Nhập theo thứ tự entities → facts → chunks → relations.

Pandas đọc nhóm 1.000 hàng, chuyển thành dict để SQLAlchemy/Psycopg upsert theo batch 1.000. `dtype=str`, `na_filter=False` giữ ID, N/A, NULL và ô trống; csv.reader kiểm tra cấu trúc trước. Validation giữ các tập ID/số lượng, không tải toàn bộ nội dung CSV vào RAM.

Lần nhập PostgreSQL dùng một transaction, kiểm tra ràng buộc, tổng bốn bảng, facts theo danh mục và hash file nguồn trước commit. Snapshot mới bỏ ID nhưng database còn hàng cũ sẽ bị từ chối và rollback; script chưa tự đồng bộ xóa. Không chạy downgrade hoặc xóa volume để nhập lại.

Qwen được ghim theo revision trong config.py. Token được đếm bằng tokenizer Qwen, giới hạn 2.048 tính cả instruction query; vượt giới hạn sẽ báo lỗi, không âm thầm cắt text. Token_count cl100k_base trong CSV không phải số token Qwen.

Bước index chỉ đọc snapshot PostgreSQL, ghi từng batch vào Qdrant; không có transaction chung giữa hai database. Point ID là UUID ổn định từ chunk_id; payload có chunk_id, table_name, entity_id, section, source_url, content_hash và embedding_id.

Collection khác model/revision/cấu hình sẽ bị từ chối, kể cả cùng số chiều; code không tự xóa collection hiện có. Chạy lại bỏ qua point có hash text/embedding_id không đổi. Script chưa tự xóa point của chunk đã bị xóa khỏi PostgreSQL; index đầy đủ sẽ báo sai số lượng nếu còn dữ liệu thừa. Trường hợp này cần collection mới hoặc quy trình đồng bộ riêng.

API chỉ dùng model cache có sẵn. Vector có text nguồn đổi hoặc chunk bị xóa sẽ bị bỏ qua khi trả kết quả; cần index lại để cập nhật. Các bản ghi cha/canonical, NG và infusion không được tự gộp.

</details>

<a id="versions-and-ports"></a>

<details>
<summary>Phiên bản, cổng và cấu hình mặc định</summary>

| Thành phần | Phiên bản |
| --- | --- |
| Python | 3.13.5, Debian Bookworm slim |
| Node.js cho web và bot | 24.22.2 LTS, Debian Bookworm slim |
| PostgreSQL | 18.6, Debian Bookworm |
| Qdrant / Python client | 1.20.0 / 1.20.0 |
| Redis server / Python client | 8.2.11 / 8.1.0 |
| FastAPI / Uvicorn | 0.162.2 / 0.54.0 |
| SQLAlchemy / Psycopg / Alembic | 2.1.8 / 3.3.8 / 1.20.1 |
| Sentence Transformers / Transformers / PyTorch | 6.3.0 / 5.23.0 / 2.15.0 |
| React / Vite / TypeScript | 19.3.1 / 8.3.7 / 6.0.3 |
| discord.js | 14.28.1 |

PyTorch Docker mặc định là CPU, file Compose GPU chọn cu132; local cũng có thể dùng cu132. Phiên bản nền tảng đối chiếu ngày 10/11/2026, thư viện embedding bổ sung ngày 15/11/2026, cấu hình Docker GPU bổ sung ngày 24/11/2026. Dependency trực tiếp được ghim; chưa có lockfile hoặc digest pinning để khóa hoàn toàn dependency gián tiếp và thay đổi image cùng tag.

| Dịch vụ | Cổng host | Cổng container | Địa chỉ trên máy |
| --- | --- | --- | --- |
| PostgreSQL | 25432 | 15433 | 127.0.0.1:25432 |
| Qdrant HTTP / dashboard | 26333 | 16333 | http://127.0.0.1:26333/dashboard |
| Qdrant gRPC | 26334 | 16334 | 127.0.0.1:26334 |
| Redis | 26379 | 16379 | 127.0.0.1:26379 |
| Backend | 28000 | 18000 | http://127.0.0.1:28000 |
| Web, khi có code và bật profile | 25173 | 15173 | http://127.0.0.1:25173 |

Cổng chỉ publish trên localhost. Biến môi trường trong shell có thể ghi đè cấu hình; `.env.example` chỉ mô tả mặc định. Đổi mật khẩu trong Compose không tự đổi tài khoản của database đã khởi tạo.

</details>

## Tài liệu để đọc sâu hơn

README là nơi duy nhất hướng dẫn cài đặt, nạp PostgreSQL và tạo vector theo từng bước. Các trang còn lại dùng để tra cứu:

- [Cây nhánh import và vai trò các file Python](docs/code-guide.md).
- [Tham số API và mã trạng thái](docs/api.md).
- [Định dạng dữ liệu PostgreSQL/Qdrant](docs/data-format.md).
- [Lý do chọn model và các phép đo](docs/decisions.md).
- [Chi tiết vận hành Docker](docs/operations.md).

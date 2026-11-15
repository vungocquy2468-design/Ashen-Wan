# Đọc code theo công việc đã hoàn thành

Tài liệu chia theo **3 công việc đã làm**. Trong mỗi công việc, đọc theo thứ tự file, rồi lần theo **bên gọi → hàm nhận → tham số → kết quả trả về**.

| Công việc | Đã hoàn thành | Đọc ở đâu |
| --- | --- | --- |
| 1. API tối thiểu | FastAPI, cấu hình, kiểm tra kết nối 3 dịch vụ | Mục 1 |
| 2. Nạp dữ liệu PostgreSQL | Migration, đọc CSV, kiểm tra và nhập dữ liệu | Mục 2 |
| 3. Tra cứu PostgreSQL | Tìm tên, xem chi tiết, thông số, văn bản và quan hệ | Mục 3 |

Embedding, tìm kiếm vector và LLM chưa triển khai. Danh mục từng file Python được đặt ở phụ lục để tra khi cần, không phải thứ tự đọc chính.

## Cách hiểu một lời gọi hàm

Ví dụ có thật trong dự án:

```python
# Bên gọi: backend/scripts/ingest.py
counts = ingest(args.data_dir, validate_only=args.validate_only)

# Hàm nhận: backend/app/ingest/pipeline.py
def ingest(directory, validate_only=False):
```

| Giá trị ở bên gọi | Tham số ở hàm nhận | Ví dụ |
| --- | --- | --- |
| args.data_dir | directory | Path trỏ tới thư mục categories_vs1 |
| args.validate_only | validate_only | True khi có cờ --validate-only; mặc định False |
| Kết quả return từ ingest | counts ở bên gọi | Dict số lượng các bảng |

**Tên ở hai bên không cần giống nhau.** Với đối số theo vị trí, Python ghép theo thứ tự; với `validate_only=...`, Python ghép theo tên tham số.

Sơ đồ dưới đây minh họa luồng công việc. FastAPI/Alembic có các bước import và xử lý nội bộ không được liệt kê hết. Trong Markdown Preview hỗ trợ Mermaid, khối mermaid hiển thị thành hình; các bảng và sơ đồ chữ vẫn đọc được nếu trình xem chưa hỗ trợ.

## 1. Công việc đã hoàn thành: API tối thiểu

### 1.1. Đọc file theo thứ tự nào?

| Thứ tự | File | Đọc phần nào |
| --- | --- | --- |
| 1 | [main.py](../backend/app/main.py) | app = FastAPI(...), include_router, lifespan, root |
| 2 | [config.py](../backend/app/config.py) | class Settings và settings = Settings() |
| 3 | [api/router.py](../backend/app/api/router.py) | Prefix /api và các include_router |
| 4 | [routes/health.py](../backend/app/api/routes/health.py) | health() và connections(response) |
| 5 | [postgres/connection.py](../backend/app/storage/postgres/connection.py) | check_connection() |
| 6 | [qdrant/client.py](../backend/app/storage/qdrant/client.py) | check_connection() |
| 7 | [redis/client.py](../backend/app/storage/redis/client.py) | check_connection() |

### 1.2. Luồng khởi động

```mermaid
flowchart LR
    A["Docker gọi Uvicorn app.main:app"] --> B["main.py tạo FastAPI app"]
    B --> C["Đăng ký router /api"]
    B --> D["FastAPI gọi lifespan(app)"]
    D --> E["Đọc settings.api_public_url và in link /docs"]
    E --> F["yield: chờ xử lý request"]
    F --> G["Khi dừng: engine.dispose()"]
```

- Uvicorn tìm biến `app` trong module `app.main`.
- `include_router` đăng ký URL, không tự chạy các endpoint. FastAPI gọi endpoint khi có request phù hợp.
- `Settings()` đọc biến môi trường, ghi đè mặc định trong config.py. Nó không tự đọc .env.example và không tự kết nối database.
- `lifespan(_app)` nhận đối tượng FastAPI từ framework; người dùng không truyền tham số này trong Swagger.

Ví dụ `POSTGRES_HOST` là `postgres` và `POSTGRES_PORT` là `15433` trong Docker. Khi chạy local với mặc định config.py, hai giá trị là `127.0.0.1` và `25432`.

### 1.3. Khi bạn kiểm tra kết nối

```mermaid
flowchart TD
    A["GET /api/health/connections"] --> B["health.py: connections(response)"]
    B --> P["check_postgres(): SELECT 1"]
    B --> Q["check_qdrant(): HTTP /readyz"]
    B --> R["check_redis(): PING"]
    P --> C["Gom kết quả thành services"]
    Q --> C
    R --> C
    C --> D["Trả JSON, HTTP 200 hoặc 503"]
```

| Bên gọi | Hàm nhận | Truyền/nhận gì? | Kết quả về đâu? |
| --- | --- | --- | --- |
| FastAPI | health() | Không có đối số | Dict status=ok → trình duyệt |
| FastAPI | connections(response) | Response do FastAPI tạo | Hàm đặt response.status_code và trả dict |
| connections | check_postgres() | Không truyền đối số; hàm tự đọc settings | Thành công: None; lỗi: exception |
| connections | check_qdrant() | Tự đọc settings.qdrant_url | Thành công: None; lỗi: exception |
| connections | check_redis() | Tự đọc settings.redis_url | Thành công: None; lỗi: exception |

`check_postgres`, `check_qdrant`, `check_redis` là tên import alias của ba hàm cùng tên `check_connection` trong ba file khác nhau.

Riêng PostgreSQL: `check_connection()` gọi `await asyncio.to_thread(_check_connection)`. Hàm `_check_connection()` đọc settings, mở kết nối Psycopg đồng bộ, chạy `SELECT 1` rồi đóng kết nối. Chạy trong thread giúp tương thích event loop mặc định của Windows và không chặn các phép kiểm tra Qdrant/Redis.

Ba phép thử chạy song song, giới hạn khoảng 3 giây mỗi phép thử. `results` chứa None hoặc exception; route chuyển thành `ok/error` trong `services`. Tất cả thành công trả 200; có lỗi trả 503.

Phân biệt: `/api/health` chỉ xác nhận API phản hồi; Docker healthcheck chỉ kiểm tra cổng TCP 18000. Cả hai không tự chạy endpoint kiểm tra 3 dịch vụ.

## 2. Công việc đã hoàn thành: nạp dữ liệu PostgreSQL

Công việc này có hai phần độc lập: **tạo bảng bằng migration**, rồi **chạy script nhập CSV**. API khởi động không tự thực hiện chúng.

### 2.1. Phần tạo bảng: đọc và gọi hàm theo thứ tự

```text
alembic upgrade head
  → backend/alembic.ini: trỏ tới migrations/
  → migrations/env.py: run_migrations()
  → postgres/connection.py: get_engine()
  → Alembic gọi revision.upgrade()
  → PostgreSQL có 4 bảng, khóa và index
```

| Thứ tự đọc | File | Đầu vào → đầu ra |
| --- | --- | --- |
| 1 | [models.py](../backend/app/storage/postgres/models.py) | Mô tả entities/chunks/relations/facts bằng Table và MetaData |
| 2 | [alembic.ini](../backend/alembic.ini) | Cấu hình thư mục migration |
| 3 | [migrations/env.py](../backend/migrations/env.py) | run_migrations() nhận context từ Alembic, không có đối số Python trực tiếp |
| 4 | [connection.py](../backend/app/storage/postgres/connection.py) | get_engine() đọc settings, trả Engine |
| 5 | [revision đầu tiên](../backend/migrations/versions/4bc9fdc599f6_create_knowledge_tables.py) | upgrade() được Alembic gọi để tạo bảng/index |

`models.py` không tự tạo bảng khi import. Alembic dùng metadata để so sánh schema, còn lệnh upgrade thực thi code trong file revision. `downgrade()` có thể xóa bảng và dữ liệu, không chạy để thử trên database hiện tại.

### 2.2. Phần nhập CSV: thứ tự đọc chính

| Thứ tự | File | Hàm cần đọc |
| --- | --- | --- |
| 1 | [scripts/ingest.py](../backend/scripts/ingest.py) | main() |
| 2 | [ingest/pipeline.py](../backend/app/ingest/pipeline.py) | ingest(directory, validate_only=False) |
| 3 | [ingest/readers.py](../backend/app/ingest/readers.py) | validate_dataset, read_csv, file_hash, unique_key |
| 4 | pipeline.py | entity_rows, chunk_rows, relation_rows |
| 5 | [postgres/repositories.py](../backend/app/storage/postgres/repositories.py) | upsert_rows, get_counts |

Ví dụ lệnh khi đang đứng ở `backend`:

```powershell
.\.venv\Scripts\python.exe -B -m scripts.ingest --validate-only
```

Đây là lệnh kiểm tra nguồn, chưa ghi database. Bỏ --validate-only sẽ thực hiện nhập dữ liệu; không cần nhập lại chỉ để học code.

### 2.3. Theo tham số directory từ đầu đến cuối

```mermaid
sequenceDiagram
    actor You as Bạn gõ lệnh
    participant S as scripts/ingest.py
    participant P as ingest/pipeline.py
    participant R as ingest/readers.py
    participant W as postgres/repositories.py
    participant DB as PostgreSQL
    You->>S: python -m scripts.ingest
    S->>P: ingest(args.data_dir, validate_only=False)
    P->>R: validate_dataset(directory)
    R-->>P: source gồm counts, category_files, facts_by_table, hashes
    P->>P: entity_rows(path), chunk_rows(path), relation_rows(path)
    P->>W: upsert_rows(connection, table, rows)
    W->>DB: INSERT hoặc UPDATE theo batch
    P->>W: get_counts(connection)
    W-->>P: counts
    P->>DB: COMMIT khi mọi kiểm tra hợp lệ
    P-->>S: counts
    S-->>You: In JSON số lượng ra terminal
```

| Chặng | Lời gọi có thật | Tham số nhận và giá trị |
| --- | --- | --- |
| 1 | parser.parse_args() | Đọc --data-dir và --validate-only từ terminal vào args |
| 2 | ingest(args.data_dir, validate_only=args.validate_only) | directory nhận Path thư mục; validate_only nhận bool |
| 3 | Path(directory).resolve() | Gán lại directory thành Path tuyệt đối |
| 4 | validate_dataset(directory) | directory của hàm kiểm tra nhận cùng đường dẫn |
| 5 | entity_rows(directory / "rag_entities.csv") | path nhận đường dẫn tới một file |
| 6 | read_csv(path) bên trong entity_rows | path tiếp tục được truyền xuống; Pandas đọc nhóm 1.000 hàng, rồi yield từng dict |
| 7 | upsert_rows(connection, entities, entity_rows(...)) | connection là kết nối; table nhận Table entities; rows nhận generator từ entity_rows |
| 8 | get_counts(connection) | Dùng cùng kết nối để đếm 4 bảng |
| 9 | return counts trong ingest | main nhận vào biến counts rồi print |

Với mặc định của dự án:

```text
args.data_dir
  → directory trong ingest
  → directory trong validate_dataset

Cả ba cùng trỏ tới:
D:\Workspace\Ashen-Wan\data\categories_vs1

directory / "rag_entities.csv"
  → path trong entity_rows
  → path trong read_csv

Đường dẫn file:
D:\Workspace\Ashen-Wan\data\categories_vs1\rag_entities.csv
```

Đường dẫn mặc định lấy từ `Path(__file__).resolve().parents[2] / "data/categories_vs1"`. Với scripts/ingest.py: parents[0] là scripts, parents[1] là backend, parents[2] là gốc dự án.

Nếu truyền `--data-dir "D:\DuLieuKhac"`, directory nhận Path của D:\DuLieuKhac. Nếu truyền đường dẫn tương đối, resolve dựa trên thư mục terminal đang đứng. Resolve không tạo thư mục, không tạo file và không in kết quả.

**Nhánh validate_only=True:** ingest trả source["counts"] ngay sau validate_dataset, chưa tạo engine/kết nối PostgreSQL.

### 2.4. Đọc sâu các hàm được gọi bên trong

| Hàm | Tham số cụ thể | Return/yield/tác dụng |
| --- | --- | --- |
| validate_dataset(directory) | Path thư mục snapshot | source: counts, category_files, facts_by_table, hashes |
| read_csv(path, required=()) | Path file; required là tuple cột bắt buộc | Kiểm tra cấu trúc; Pandas đọc nhóm 1.000 hàng và yield dict; giữ nguyên chuỗi/ô trống |
| file_hash(path) | Path file | Chuỗi SHA-256 |
| unique_key(seen, key, source) | Set ID đã gặp; ID mới; tên nguồn để báo lỗi | Thêm ID vào seen hoặc báo lỗi; không trả dữ liệu |
| entity_rows(path) | Path rag_entities.csv | Yield dict cho bảng entities, chuyển chunk_count sang int |
| chunk_rows(path) | Path rag_chunks.csv | Yield dict cho chunks, chuyển token_count sang int |
| relation_rows(path) | Path rag_relations.csv | Yield dict cho relations |
| upsert_rows(connection, table, rows, batch_size=1000) | Connection, Table, luồng dict, kích thước batch | Ghi từng batch; chưa tự commit |
| get_counts(connection) | Connection trong transaction đang nhập | Dict số lượng 4 bảng |

Luồng đọc với Pandas trong `read_csv`:

```text
path + required
  → csv.reader kiểm tra header và số cột
  → pd.read_csv(stream, dtype=str, na_filter=False, chunksize=1000)
  → frame: DataFrame chứa tối đa 1.000 hàng
  → frame.to_dict(orient="records"): danh sách dict
  → yield từng dict cho entity_rows / chunk_rows / relation_rows
  → upsert_rows(connection, table, rows): SQLAlchemy + Psycopg ghi PostgreSQL
```

`required` chỉ dùng để kiểm tra các cột bắt buộc, không lọc bỏ cột khác. Đọc dưới dạng chuỗi và tắt nhận diện NA giúp giữ nguyên `0012`, `+10`, `N/A` và ô trống. Pandas được khai báo trong `backend/requirements.txt`.

39 CSV danh mục được đọc qua vòng for trong ingest, tạo rows có `table_name=path.stem`, `entity_id=row["entity_id"]` và `data=row`, rồi truyền vào `upsert_rows(connection, facts, rows)`.

`with engine.begin() as connection` quản lý một transaction cho toàn lần nhập. Các ID đã có được cập nhật, không tạo hàng trùng. Có lỗi thì rollback. Chỉ commit sau khi số lượng, liên kết và hash nguồn hợp lệ.

Kết quả nhập nằm ở PostgreSQL; counts chỉ in ra terminal. Chương trình không tạo file CSV kết quả và không sửa file nguồn.

## 3. Công việc đã hoàn thành: tra cứu PostgreSQL qua API

Hai luồng dùng chung kết nối API và hàm page, nhưng có tham số đầu vào khác nhau.

### 3.1. Tìm thực thể theo tên

**Thứ tự đọc:**

```text
api/router.py: đăng ký entities.router
  → routes/entities.py: search(...)
  → api/dependencies.py: get_connection() cấp Connection
  → postgres/repositories.py: search_entities(...)
  → repositories.py: page(...)
  → PostgreSQL
  → dict kết quả → FastAPI trả JSON cho Swagger
```

FastAPI thực hiện cấp dependency trước khi gọi search; danh sách trên chỉ dẫn bạn mở file để hiểu từng phần.

Ví dụ URL:

```text
GET /api/entities?name=Fire%20Keeper&table_name=npcs&limit=5&offset=0
```

| Tham số của search | Giá trị nhận | Ai truyền? |
| --- | --- | --- |
| name | "Fire Keeper", str | FastAPI lấy query name; route strip khoảng trắng |
| table_name | "npcs", str | FastAPI lấy query; nếu bỏ qua thì None |
| limit | 5, int | Query, mặc định 20, hợp lệ 1–100 |
| offset | 0, int | Query, mặc định 0, không âm |
| connection | SQLAlchemy Connection | Depends(get_connection); không phải ô người dùng nhập |

Route gọi:

```python
return search_entities(connection, name, table_name, limit, offset)
```

Các giá trị được truyền theo vị trí sang hàm cùng tên tham số trong repositories.py. Repository tạo biểu thức SELECT, tìm tên không phân biệt hoa/thường và lọc table_name nếu có.

Tiếp theo:

```python
return page(connection, statement, limit, offset)
```

- `statement` là đối tượng SQLAlchemy mô tả SELECT, chưa phải kết quả.
- `connection.scalar(...)` đếm total, `connection.execute(...)` lấy trang dữ liệu.
- page trả dict `items, total, limit, offset` → search_entities trả tiếp → route search trả tiếp → FastAPI gửi JSON.
- limit=5, offset=0 là 5 mục đầu; limit=5, offset=5 là tối đa 5 mục tiếp theo.

### 3.2. Chi tiết thực thể theo ID

**Thứ tự đọc:**

```text
routes/entities.py: detail(...)
  → dependencies.py: get_connection() cấp Connection
  → repositories.py: get_entity_details(...)
  → SELECT entities theo cả table_name và entity_id
      ├─ Không có → return None → route báo 404
      └─ Có → lấy facts, chunks và relations
                → page(...) cho chunks và relations
                → return dict → Swagger
```

Lấy entity_id từ kết quả Search, không nhập tên NPC vào ô ID.

| Tham số của detail | Ví dụ | Nguồn |
| --- | --- | --- |
| table_name | npcs | Đoạn URL /entities/npcs/... |
| entity_id | ID sao chép từ Search | Đoạn URL sau table_name |
| chunks_limit, chunks_offset | 5, 0 | Query; mặc định 20, 0 |
| relations_limit, relations_offset | 5, 0 | Query; mặc định 20, 0 |
| connection | Connection do dependency cấp | FastAPI |

Lời gọi sang repository:

```python
result = get_entity_details(
    connection, table_name, entity_id,
    chunks_limit, chunks_offset,
    relations_limit, relations_offset,
)
```

Repository nhận đúng **7 đối số theo thứ tự trên** và trả:

```text
entity     → thông tin thực thể
facts      → hàng thông số gốc, hoặc null nếu không có
chunks     → items, total, limit, offset
relations  → items, total, limit, offset
```

Quan hệ có cả chiều đi ra và đi vào, giữ hướng from/to và thêm tên hai đầu. Chunks giữ thứ tự các phần văn bản. Muốn xem phần tiếp theo, tăng offset của đúng danh sách. Không tự gộp cha/canonical hoặc các cấp nâng cấp.

### 3.3. Hàm get_connection nhận tham số ở đâu?

Hàm này **không nhận đối số trực tiếp**:

```python
connection: Connection = Depends(get_connection)
```

Nghĩa là FastAPI gọi get_connection(), lấy giá trị yield, rồi gán vào tham số connection của search/detail.

```mermaid
sequenceDiagram
    participant F as FastAPI
    participant D as dependencies.py
    participant E as Engine và pool
    participant R as search hoặc detail
    participant P as repositories.py
    F->>D: get_connection()
    D->>E: engine.connect()
    E-->>D: Connection
    D->>D: SET TRANSACTION READ ONLY và timeout
    D-->>F: yield connection
    F->>R: Truyền query/path và connection
    R->>P: Truyền connection cùng điều kiện tìm
    P-->>R: Dict kết quả
    R-->>F: Dict kết quả
    F->>D: Hoàn tất dependency
    D->>E: Thoát with, trả Connection về pool
```

Engine được tạo bằng get_engine() từ connection.py khi module dependencies được import. Tạo Engine chưa tự mở kết nối thật; engine.connect() mới lấy/mở kết nối khi xử lý request tra cứu. Transaction chỉ đọc có timeout truy vấn 5 giây. Lỗi SQLAlchemy chuyển thành 503 an toàn. Khi app dừng, lifespan dispose pool.

### 3.4. Những tên giống nhau nhưng nghĩa khác nhau

| Tên | Cách hiểu đúng trong luồng hiện tại |
| --- | --- |
| table_name="npcs" | Nhãn danh mục nguồn lưu trong cột table_name; bảng vật lý PostgreSQL vẫn là entities/facts/chunks/relations |
| table trong upsert_rows | Đối tượng Table như entities hoặc facts, không phải chuỗi npcs |
| directory / path | Một bên là thư mục snapshot, một bên là đường dẫn file |
| rows / row | Luồng nhiều dict / một dict; yield truyền dần, không phải tự ghi database |
| source trong pipeline.py | Dict kết quả validation |
| source trong repositories.py | Alias SQL của entities để lấy tên đầu quan hệ |
| metadata trong models.py | MetaData mô tả schema |
| cột metadata | JSONB giữ hàng nguồn |
| engine / connection | Bộ quản lý pool / kết nối dùng để gửi SQL |
| response trong health.py | Đối tượng FastAPI để đặt status_code, không phải dữ liệu nhập từ query |

## 4. Đọc phần kiểm thử sau khi hiểu 3 công việc

| Công việc | File kiểm thử |
| --- | --- |
| CSV hợp lệ/không hợp lệ | [test_ingest.py](../backend/tests/unit/test_ingest.py) |
| Kết nối PostgreSQL trên event loop mặc định, upsert, FK, rollback | [test_storage.py](../backend/tests/integration/test_storage.py) |
| Tham số API và lỗi database | [test_entities_api.py](../backend/tests/unit/test_entities_api.py) |
| Tìm tên và xem chi tiết với dữ liệu thật | [test_entities.py](../backend/tests/integration/test_entities.py) |
| Dữ liệu thử dùng chung | [conftest.py](../backend/tests/conftest.py) |

Pytest gọi các hàm test_*; Swagger không gọi chúng. Các tham số client, engine, dataset, tmp_path, monkeypatch được pytest cấp qua fixture. Các tham số có parametrize lấy từ bộ giá trị khai báo trên test. Helper find_sword(client, table_name="weapons") trong test_entities.py được các test gọi để lấy ID vũ khí.

Tests PostgreSQL tích hợp chỉ chạy khi TEST_POSTGRES=1; xem lệnh trong [ingestion.md](ingestion.md). Các thao tác ghi thử trong test_storage được rollback.

**Cách học:** chọn một công việc → mở file đầu tiên → tìm tên hàm đang gọi → nhìn đối số trong ngoặc → mở hàm nhận → đối chiếu tham số → tìm return/yield → quay lại nơi nhận kết quả.

## Phụ lục: danh mục từng file Python

Đường dẫn bên dưới tính từ gốc dự án và bấm được để mở file. File rỗng chỉ là bộ khung: chưa có xử lý, không thể suy ra chức năng đã hoạt động từ tên file. Các file `__init__.py` hiện rỗng, đánh dấu package và không có lệnh xử lý.

### File đã có code

| File | Vai trò và đầu vào |
| --- | --- |
| [backend/app/api/dependencies.py](../backend/app/api/dependencies.py) | Tạo engine dùng chung; get_connection() yield Connection chỉ đọc, giới hạn truy vấn và chuyển lỗi SQL thành 503. |
| [backend/app/api/router.py](../backend/app/api/router.py) | Ghép health.router và entities.router dưới prefix /api; không có hàm riêng. |
| [backend/app/api/routes/entities.py](../backend/app/api/routes/entities.py) | search(name, table_name, limit, offset, connection) và detail(table_name, entity_id, các limit/offset, connection). Xem mục 3.1–3.2. |
| [backend/app/api/routes/health.py](../backend/app/api/routes/health.py) | health() trả liveness; connections(response) gọi song song 3 phép kiểm tra. Xem mục 1.3. |
| [backend/app/config.py](../backend/app/config.py) | Settings và settings: đọc biến môi trường, cung cấp mặc định và che mật khẩu khi biểu diễn. |
| [backend/app/ingest/pipeline.py](../backend/app/ingest/pipeline.py) | ingest(directory, validate_only=False) điều phối kiểm tra và nhập; entity_rows/chunk_rows/relation_rows nhận path rồi yield dict. |
| [backend/app/ingest/readers.py](../backend/app/ingest/readers.py) | read_csv(path, required), file_hash(path), unique_key(seen, key, source), validate_dataset(directory). Xem mục 2. |
| [backend/app/main.py](../backend/app/main.py) | Tạo FastAPI app; lifespan(_app) in URL và đóng pool; root() trả thông tin ứng dụng. |
| [backend/app/storage/postgres/connection.py](../backend/app/storage/postgres/connection.py) | get_engine() tạo SQLAlchemy Engine; check_connection() gọi _check_connection() trong thread để chạy SELECT 1 bằng Psycopg; cả hai đọc settings. |
| [backend/app/storage/postgres/models.py](../backend/app/storage/postgres/models.py) | Khai báo metadata và 4 Table: entities, chunks, relations, facts; khóa, ràng buộc và index. |
| [backend/app/storage/postgres/repositories.py](../backend/app/storage/postgres/repositories.py) | upsert_rows/get_counts phục vụ nhập; search_entities/get_entity_details/page phục vụ tra cứu. Connection do bên gọi truyền vào. |
| [backend/app/storage/qdrant/client.py](../backend/app/storage/qdrant/client.py) | check_connection() dùng HTTPX gọi /readyz theo settings; chưa tìm vector. |
| [backend/app/storage/redis/client.py](../backend/app/storage/redis/client.py) | check_connection() dùng Redis client PING theo settings; chưa ghi cache. |
| [backend/migrations/env.py](../backend/migrations/env.py) | run_migrations() do Alembic nạp, kết nối theo settings và chạy các revision. |
| [backend/migrations/versions/4bc9fdc599f6_create_knowledge_tables.py](../backend/migrations/versions/4bc9fdc599f6_create_knowledge_tables.py) | upgrade() tạo 4 bảng/index/ràng buộc; downgrade() gỡ chúng. Không chứa dữ liệu CSV. |
| [backend/scripts/ingest.py](../backend/scripts/ingest.py) | main() đọc --data-dir/--validate-only, gọi ingest rồi in counts. Điểm bắt đầu luồng CLI. |
| [backend/tests/conftest.py](../backend/tests/conftest.py) | write_csv(path, rows) và fixture dataset(tmp_path) tạo nguồn thử trong thư mục tạm. |
| [backend/tests/integration/test_entities.py](../backend/tests/integration/test_entities.py) | Fixture client, helper find_sword(client, table_name); tests API trên PostgreSQL thật. Cần TEST_POSTGRES=1. |
| [backend/tests/integration/test_storage.py](../backend/tests/integration/test_storage.py) | Fixture engine; kiểm tra kết nối với event loop mặc định; tests dùng engine/dataset kiểm tra upsert, JSONB, FK và rollback. Cần TEST_POSTGRES=1. |
| [backend/tests/unit/test_entities_api.py](../backend/tests/unit/test_entities_api.py) | Tests 422/503; dùng query từ parametrize và monkeypatch mô phỏng lỗi kết nối. |
| [backend/tests/unit/test_ingest.py](../backend/tests/unit/test_ingest.py) | Tests validation CSV; nhận dataset và các giá trị từ parametrize. |

### File còn rỗng

| File | Trạng thái hiện tại |
| --- | --- |
| [backend/app/__init__.py](../backend/app/__init__.py) | Package initializer rỗng; không có hàm hoặc xử lý. |
| [backend/app/api/__init__.py](../backend/app/api/__init__.py) | Package initializer rỗng; không có hàm hoặc xử lý. |
| [backend/app/api/errors.py](../backend/app/api/errors.py) | Bộ khung, chưa có code và chưa được dùng để thực hiện chức năng. |
| [backend/app/api/routes/__init__.py](../backend/app/api/routes/__init__.py) | Package initializer rỗng; không có hàm hoặc xử lý. |
| [backend/app/api/routes/chat.py](../backend/app/api/routes/chat.py) | Bộ khung, chưa có code và chưa được dùng để thực hiện chức năng. |
| [backend/app/api/routes/conversations.py](../backend/app/api/routes/conversations.py) | Bộ khung, chưa có code và chưa được dùng để thực hiện chức năng. |
| [backend/app/api/schemas/__init__.py](../backend/app/api/schemas/__init__.py) | Package initializer rỗng; không có hàm hoặc xử lý. |
| [backend/app/api/schemas/chat.py](../backend/app/api/schemas/chat.py) | Bộ khung, chưa có code và chưa được dùng để thực hiện chức năng. |
| [backend/app/api/schemas/conversation.py](../backend/app/api/schemas/conversation.py) | Bộ khung, chưa có code và chưa được dùng để thực hiện chức năng. |
| [backend/app/api/schemas/source.py](../backend/app/api/schemas/source.py) | Bộ khung, chưa có code và chưa được dùng để thực hiện chức năng. |
| [backend/app/context.py](../backend/app/context.py) | Bộ khung, chưa có code và chưa được dùng để thực hiện chức năng. |
| [backend/app/ingest/__init__.py](../backend/app/ingest/__init__.py) | Package initializer rỗng; không có hàm hoặc xử lý. |
| [backend/app/ingest/chunker.py](../backend/app/ingest/chunker.py) | Bộ khung, chưa có code và chưa được dùng để thực hiện chức năng. |
| [backend/app/ingest/cleaner.py](../backend/app/ingest/cleaner.py) | Bộ khung, chưa có code và chưa được dùng để thực hiện chức năng. |
| [backend/app/ingest/indexer.py](../backend/app/ingest/indexer.py) | Bộ khung, chưa có code và chưa được dùng để thực hiện chức năng. |
| [backend/app/ingest/metadata.py](../backend/app/ingest/metadata.py) | Bộ khung, chưa có code và chưa được dùng để thực hiện chức năng. |
| [backend/app/middleware.py](../backend/app/middleware.py) | Bộ khung, chưa có code và chưa được dùng để thực hiện chức năng. |
| [backend/app/rag/__init__.py](../backend/app/rag/__init__.py) | Package initializer rỗng; không có hàm hoặc xử lý. |
| [backend/app/rag/citations.py](../backend/app/rag/citations.py) | Bộ khung, chưa có code và chưa được dùng để thực hiện chức năng. |
| [backend/app/rag/embeddings.py](../backend/app/rag/embeddings.py) | Bộ khung, chưa có code và chưa được dùng để thực hiện chức năng. |
| [backend/app/rag/generator.py](../backend/app/rag/generator.py) | Bộ khung, chưa có code và chưa được dùng để thực hiện chức năng. |
| [backend/app/rag/pipeline.py](../backend/app/rag/pipeline.py) | Bộ khung, chưa có code và chưa được dùng để thực hiện chức năng. |
| [backend/app/rag/reranker.py](../backend/app/rag/reranker.py) | Bộ khung, chưa có code và chưa được dùng để thực hiện chức năng. |
| [backend/app/rag/retriever.py](../backend/app/rag/retriever.py) | Bộ khung, chưa có code và chưa được dùng để thực hiện chức năng. |
| [backend/app/services/__init__.py](../backend/app/services/__init__.py) | Package initializer rỗng; không có hàm hoặc xử lý. |
| [backend/app/services/chat_service.py](../backend/app/services/chat_service.py) | Bộ khung, chưa có code và chưa được dùng để thực hiện chức năng. |
| [backend/app/services/conversation_service.py](../backend/app/services/conversation_service.py) | Bộ khung, chưa có code và chưa được dùng để thực hiện chức năng. |
| [backend/app/storage/__init__.py](../backend/app/storage/__init__.py) | Package initializer rỗng; không có hàm hoặc xử lý. |
| [backend/app/storage/postgres/__init__.py](../backend/app/storage/postgres/__init__.py) | Package initializer rỗng; không có hàm hoặc xử lý. |
| [backend/app/storage/qdrant/__init__.py](../backend/app/storage/qdrant/__init__.py) | Package initializer rỗng; không có hàm hoặc xử lý. |
| [backend/app/storage/qdrant/collections.py](../backend/app/storage/qdrant/collections.py) | Bộ khung, chưa có code và chưa được dùng để thực hiện chức năng. |
| [backend/app/storage/qdrant/vector_store.py](../backend/app/storage/qdrant/vector_store.py) | Bộ khung, chưa có code và chưa được dùng để thực hiện chức năng. |
| [backend/app/storage/redis/__init__.py](../backend/app/storage/redis/__init__.py) | Package initializer rỗng; không có hàm hoặc xử lý. |
| [backend/app/storage/redis/cache.py](../backend/app/storage/redis/cache.py) | Bộ khung, chưa có code và chưa được dùng để thực hiện chức năng. |
| [backend/app/storage/redis/rate_limit.py](../backend/app/storage/redis/rate_limit.py) | Bộ khung, chưa có code và chưa được dùng để thực hiện chức năng. |
| [backend/scripts/evaluate.py](../backend/scripts/evaluate.py) | Bộ khung, chưa có code và chưa được dùng để thực hiện chức năng. |
| [backend/tests/integration/test_chat_api.py](../backend/tests/integration/test_chat_api.py) | Bộ khung, chưa có code và chưa được dùng để thực hiện chức năng. |
| [backend/tests/unit/test_chunker.py](../backend/tests/unit/test_chunker.py) | Bộ khung, chưa có code và chưa được dùng để thực hiện chức năng. |
| [backend/tests/unit/test_citations.py](../backend/tests/unit/test_citations.py) | Bộ khung, chưa có code và chưa được dùng để thực hiện chức năng. |
| [backend/tests/unit/test_retriever.py](../backend/tests/unit/test_retriever.py) | Bộ khung, chưa có code và chưa được dùng để thực hiện chức năng. |

# Cây nhánh đọc các file theo import

**Chọn một công việc, bắt đầu từ file ở gốc rồi đọc từng nhánh con.** Mỗi nhánh con là file được file cha import; phần trong `[ngoặc vuông]` ghi tên được lấy sang, còn `←` bên phải giải thích vai trò của file. Các nhánh mô tả quan hệ import, không phải thứ tự các hàm chạy.

Đường dẫn trong sơ đồ tính từ `backend/`. Đọc xong file con, quay về file cha tìm chỗ sử dụng tên vừa import. Khi gặp lại file đã đọc, dùng lại ghi chú.

- [1. Khởi động API và kiểm tra kết nối](#api)
- [2. Nhập CSV vào PostgreSQL](#ingest)
- [3. Tìm tên và xem chi tiết](#lookup)
- [4. Embedding, index Qdrant và tìm kiếm ngữ nghĩa](#vectors)
- [Tạo bảng bằng migration](#migration)

Cây dùng các ký hiệu `├──`, `└──`, `│`, đọc trực tiếp trong file Markdown hoặc Preview. File dùng chung có thể xuất hiện ở nhiều nhánh; chỉ cần đọc kỹ lần đầu.

<a id="api"></a>

## 1. Khởi động API và kiểm tra kết nối

### 1.1. Bắt đầu ở app/main.py

```text
app/main.py                                              ← Khởi động API FastAPI
├── app/api/router.py [router]                           ← Ghép các nhóm API
│   ├── app/api/routes/health.py [health]                ← API kiểm tra tình trạng và kết nối
│   ├── app/api/routes/entities.py [entities]            ← API tìm tên và xem chi tiết
│   └── app/api/routes/search.py [search]                ← API tìm kiếm ngữ nghĩa
├── app/api/dependencies.py [engine]                     ← Cấp kết nối PostgreSQL cho API
│   └── app/storage/postgres/connection.py [get_engine]  ← Chuẩn bị hoặc kiểm tra kết nối PostgreSQL
│       └── app/config.py [settings]                     ← Cung cấp cấu hình
├── app/config.py [settings]                             ← Cung cấp cấu hình
└── app/storage/qdrant/client.py [close_client]          ← Cấp, đóng hoặc kiểm tra client Qdrant
```

**Đường đọc:** [main.py](../backend/app/main.py) → [router.py](../backend/app/api/router.py) → chọn [health.py](../backend/app/api/routes/health.py) hoặc [entities.py](../backend/app/api/routes/entities.py). Nhánh `engine`: main.py → [dependencies.py](../backend/app/api/dependencies.py) → [connection.py](../backend/app/storage/postgres/connection.py) → [config.py](../backend/app/config.py).

Quay về main.py, tìm `app.include_router(router)`: router được import ở đầu file được gắn vào FastAPI ở đây. `engine` được dùng trong `lifespan()` để đóng pool lúc dừng; `settings` cung cấp địa chỉ /docs.

Uvicorn khởi động API bằng `app.main:app`, lấy **đối tượng app**. File này không có hàm `main()`. Các lệnh ở cấp module như `settings = Settings()`, `engine = get_engine()` chạy khi module được nạp lần đầu; import một hàm không tự gọi thân hàm đó.

### 1.2. Nhánh kiểm tra PostgreSQL, Qdrant, Redis

```text
app/api/routes/health.py                                                     ← API kiểm tra tình trạng và kết nối
├── app/storage/postgres/connection.py [check_connection as check_postgres]  ← Chuẩn bị hoặc kiểm tra kết nối PostgreSQL
│   └── app/config.py [settings]                                             ← Cung cấp cấu hình
├── app/storage/qdrant/client.py [check_connection as check_qdrant]          ← Cấp, đóng hoặc kiểm tra client Qdrant
│   └── app/config.py [settings]                                             ← Cung cấp cấu hình
└── app/storage/redis/client.py [check_connection as check_redis]            ← Kiểm tra kết nối Redis
    └── app/config.py [settings]                                             ← Cung cấp cấu hình
```

**Đường đọc:** [health.py](../backend/app/api/routes/health.py) → lần lượt mở ba file client → quay lại `connections(response)` trong health.py xem cách dùng chúng.

Phần `as ...` trong ba nhánh client là cách đặt tên khác cho các hàm cùng tên `check_connection`. Ví dụ:

```python
from app.storage.postgres.connection import check_connection as check_postgres
```

Khi gọi `GET /api/health/connections`, FastAPI gọi `connections(response)`; hàm này chạy ba phép kiểm tra song song. PostgreSQL chạy `SELECT 1` qua `_check_connection()` trong thread, Qdrant gọi `/readyz`, Redis gửi `PING`. Kết quả được gom thành JSON, trả 200 nếu tất cả thành công hoặc 503 nếu có lỗi.

`GET /` gọi `main.py:root()`; `GET /api/health` gọi `health.py:health()`. Hai hàm này chỉ trả thông tin API, không truy vấn database.

<a id="ingest"></a>

## 2. Nhập CSV vào PostgreSQL

Bắt đầu ở **[scripts/ingest.py](../backend/scripts/ingest.py)**. File này có `main()` riêng cho lệnh nhập dữ liệu.

```text
scripts/ingest.py                                                                ← Bắt đầu nhập CSV
└── app/ingest/pipeline.py [ingest]                                              ← Điều phối kiểm tra và nhập dữ liệu
    ├── app/ingest/readers.py [file_hash, read_csv, validate_dataset]            ← Pandas đọc CSV, kiểm tra dữ liệu
    ├── app/storage/postgres/connection.py [get_engine]                          ← Chuẩn bị hoặc kiểm tra kết nối PostgreSQL
    │   └── app/config.py [settings]                                             ← Cung cấp cấu hình
    ├── app/storage/postgres/models.py [chunks, entities, facts, relations]      ← Mô tả các bảng PostgreSQL
    └── app/storage/postgres/repositories.py [get_counts, upsert_rows]           ← Truy vấn hoặc INSERT/UPDATE PostgreSQL
        └── app/storage/postgres/models.py [chunks, entities, facts, relations]  ← Mô tả các bảng PostgreSQL
```

**Đường đọc:** scripts/ingest.py → [pipeline.py](../backend/app/ingest/pipeline.py) → đọc từng nhánh [readers.py](../backend/app/ingest/readers.py), [connection.py](../backend/app/storage/postgres/connection.py)/[config.py](../backend/app/config.py), [models.py](../backend/app/storage/postgres/models.py), [repositories.py](../backend/app/storage/postgres/repositories.py) → quay về pipeline → quay về script.

Trong pipeline.py, tìm các tên đã import ở những chỗ sau:

| Tên import | Chỗ sử dụng | Hiểu đơn giản |
| --- | --- | --- |
| `validate_dataset` | `source = validate_dataset(directory)` | Kiểm tra nguồn, lấy danh sách file và số lượng |
| `read_csv` | Trong các hàm tạo hàng và vòng lặp facts | Pandas đọc nhóm 1.000 hàng, cấp từng dict |
| `file_hash` | Kiểm tra nguồn trước commit | Xác nhận file không đổi trong lúc nhập |
| `get_engine` | `engine = get_engine()` | SQLAlchemy dùng driver Psycopg; cấu hình lấy từ settings |
| `entities, facts, chunks, relations` | Đối số Table của `upsert_rows(...)` | Cho biết dữ liệu ghi vào bảng nào |
| `upsert_rows` | Bốn lượt ghi trong `ingest()` | Thêm mới hoặc cập nhật theo khóa chính |
| `get_counts` | `counts = get_counts(connection)` | Đếm lại trước khi commit |

Quay lại scripts/ingest.py. Khi chạy `python -m scripts.ingest` tại backend/, luồng gọi hàm bắt đầu như sau:

```text
scripts/ingest.py
└── if __name__ == "__main__":
    └── main()
        ├── Đọc tham số dòng lệnh bằng parser.parse_args()
        ├── Gọi ingest(...) trong app/ingest/pipeline.py
        └── Nhận counts và in kết quả ra terminal
```

Đây là **luồng gọi hàm**, khác với cây quan hệ import phía trên. `scripts/ingest.py` là file bắt đầu của tác vụ nhập CSV; `app/main.py` là điểm khởi động API. Dữ liệu được lưu ở PostgreSQL, còn counts chỉ là thống kê được in ra terminal.

Đối chiếu lời gọi:

```python
counts = ingest(args.data_dir, validate_only=args.validate_only)
```

- `args.data_dir` đi vào tham số `directory` của `ingest()`.
- `args.validate_only` đi vào `validate_only`; nếu True thì chỉ kiểm tra, chưa mở kết nối database.
- `return counts` từ pipeline được gán vào `counts` của script, rồi in ra terminal.

`entity_rows()`, `chunk_rows()`, `relation_rows()` và `read_csv()` có `yield`: dữ liệu được cấp dần khi repository duyệt generator. `connection.execute(statement, batch)` trong repository mới là chỗ ghi SQL. Transaction nằm ở `with engine.begin()` của pipeline; thành công thì commit, có lỗi thì rollback.

**Vai trò ba thư viện:** Pandas đọc CSV → SQLAlchemy dựng/thực thi SQL → Psycopg giao tiếp PostgreSQL. Lệnh chạy và quy tắc nhập lại nằm trong [README — Nhập dữ liệu](../README.md#ingest).

<a id="migration"></a>

### 2.1. Nhánh tạo bảng bằng Alembic

```text
migrations/env.py                                    ← Môi trường chạy migration Alembic
├── app/storage/postgres/connection.py [get_engine]  ← Chuẩn bị hoặc kiểm tra kết nối PostgreSQL
│   └── app/config.py [settings]                     ← Cung cấp cấu hình
└── app/storage/postgres/models.py [metadata]        ← Mô tả các bảng PostgreSQL
```

**Đường đọc:** [env.py](../backend/migrations/env.py) → connection.py/config.py và models.py → quay về `run_migrations()` cuối env.py.

Alembic nạp môi trường này, rồi gọi `upgrade()` trong [revision cần áp dụng](../backend/migrations/versions/4bc9fdc599f6_create_knowledge_tables.py). Đây là lời gọi do Alembic điều phối, không phải một dòng import từ env.py sang revision. Import models.py chỉ mô tả schema, không tự tạo bảng thật.

<a id="lookup"></a>

## 3. Tìm tên và xem chi tiết

### 3.1. Nhánh import từ routes/entities.py

```text
app/api/routes/entities.py                                                      ← API tìm tên và xem chi tiết
├── app/api/dependencies.py [get_connection]                                    ← Cấp kết nối PostgreSQL cho API
│   └── app/storage/postgres/connection.py [get_engine]                         ← Chuẩn bị hoặc kiểm tra kết nối PostgreSQL
│       └── app/config.py [settings]                                            ← Cung cấp cấu hình
└── app/storage/postgres/repositories.py [get_entity_details, search_entities]  ← Truy vấn hoặc INSERT/UPDATE PostgreSQL
    └── app/storage/postgres/models.py [chunks, entities, facts, relations]     ← Mô tả các bảng PostgreSQL
```

**Đường đọc:** từ main.py → router.py → [routes/entities.py](../backend/app/api/routes/entities.py). Mở nhánh [dependencies.py](../backend/app/api/dependencies.py) để hiểu kết nối; mở [repositories.py](../backend/app/storage/postgres/repositories.py) và [models.py](../backend/app/storage/postgres/models.py) để hiểu truy vấn. Các nhánh đã đọc ở công việc 2 thì dùng lại ghi chú.

### 3.2. Quay lại route để xem hàm nào gọi hàm nào

| Trong routes/entities.py | Hàm được gọi | Kết quả đi đâu? |
| --- | --- | --- |
| `search(name, table_name, limit, offset, connection)` | `search_entities(connection, name, table_name, limit, offset)` | Repository gọi `page()`, trả dict → route → JSON |
| `detail(...)` | `get_entity_details(connection, table_name, entity_id, chunks_limit, chunks_offset, relations_limit, relations_offset)` | Trả entity/facts/chunks/relations; nếu không có thì route trả 404 |
| `Depends(get_connection)` | FastAPI gọi `get_connection()` trước khi vào thân route | Connection được yield vào tham số connection, rồi trả về pool sau khi xử lý |

Ví dụ dùng API: tìm `name=Fire Keeper`, `table_name=npcs`; chọn một item, lấy `table_name` và `entity_id` đưa vào API chi tiết. `npcs` là nhãn danh mục, không phải bảng PostgreSQL riêng. Xem các tham số và ví dụ tại [api.md](api.md).

<a id="vectors"></a>

## 4. Embedding, index Qdrant và tìm kiếm ngữ nghĩa

**Chọn CPU/GPU không đổi cây import Python:** `docker-compose.gpu.yml` ghi đè build arg `TORCH_VARIANT=cu132` trong Dockerfile, đặt `EMBEDDING_DEVICE=cuda` và cấp một GPU NVIDIA cho backend. `config.py` nhận device; `embeddings.py:get_model()` nạp model lên CUDA và dùng FP16. Compose gốc giữ device cpu. Hướng dẫn chạy nằm trong [README — Docker GPU](../README.md#docker-gpu).

### 4.1. Nhánh lệnh tạo vector

```text
scripts/index_vectors.py                                                     ← Bắt đầu tạo và lưu vector
├── app/ingest/indexer.py [index_vectors]                                    ← Đọc chunks, điều phối index vector
│   ├── app/config.py [settings]                                             ← Cung cấp cấu hình
│   ├── app/rag/embeddings.py [encode]                                       ← Qwen tạo embedding và kiểm tra đầu vào
│   ├── app/storage/postgres/connection.py [get_engine]                      ← Chuẩn bị hoặc kiểm tra kết nối PostgreSQL
│   ├── app/storage/postgres/models.py [chunks]                              ← Mô tả các bảng PostgreSQL
│   ├── app/storage/postgres/repositories.py [chunk_batches]                 ← Truy vấn hoặc INSERT/UPDATE PostgreSQL
│   ├── app/storage/qdrant/client.py [get_client]                            ← Cấp, đóng hoặc kiểm tra client Qdrant
│   ├── app/storage/qdrant/collections.py [ensure_collection]                ← Kiểm tra hoặc tạo collection phù hợp
│   └── app/storage/qdrant/vector_store.py [pending_chunks, upsert_vectors]  ← Bỏ qua chunk không đổi, ghi hoặc tìm vector
└── app/storage/qdrant/client.py [close_client]                              ← Cấp, đóng hoặc kiểm tra client Qdrant
```

**Đường đọc:** [scripts/index_vectors.py](../backend/scripts/index_vectors.py) → [indexer.py](../backend/app/ingest/indexer.py) → từng file con → quay lại `index_vectors(limit)` → quay lại `main()` của script.

| Tên cần tìm | Hàm nào dùng? | Đầu vào và kết quả |
| --- | --- | --- |
| `args.limit` | Script gọi `index_vectors(args.limit)` | Giới hạn số chunk thử; bỏ cờ là đọc toàn bộ |
| `ensure_collection(client, create=True)` | `index_vectors()` | Kiểm tra số chiều, Cosine và cấu hình model; chỉ tạo khi chưa có |
| `chunk_batches(connection, limit=limit)` | `index_vectors()` | Đọc PostgreSQL theo nhóm 64 hàng, snapshot chỉ đọc |
| `pending_chunks(client, rows)` | `index_vectors()` | Trả các chunk mới/đổi text hoặc embedding_id; chunk không đổi được bỏ qua |
| `encode(texts, allow_download=True)` | `index_vectors()` | Nạp model một lần, kiểm tra tokenizer, encode và chuẩn hóa vector; được tải model vào cache nếu thiếu |
| `upsert_vectors(client, pending, vectors)` | `index_vectors()` | Ghi Qdrant theo UUID ổn định, giữ ID nguồn trong payload |
| `return {...}` | Từ indexer về script | In số processed/indexed/skipped/vector_count và complete ra terminal |

Trong [embeddings.py](../backend/app/rag/embeddings.py), `encode()` gọi `get_model()` trong cùng file. Model nạp bằng Sentence Transformers/PyTorch khi thực sự cần; import module này không tự nạp model. Lock giữ một lượt inference tại một thời điểm để tránh dùng VRAM đồng thời trong một process.

Trong [collections.py](../backend/app/storage/qdrant/collections.py), `embedding_config()` lấy từ embeddings.py và được lưu trong metadata collection. Trong [vector_store.py](../backend/app/storage/qdrant/vector_store.py), `embedding_id()` lấy từ cùng file embedding; `point_id()` và `content_hash()` là helper nội bộ. Đổi cấu hình sẽ bị phát hiện trước khi index/query vào nhầm collection.

### 4.2. Nhánh API tìm kiếm ngữ nghĩa

```text
app/api/routes/search.py                                                   ← API tìm kiếm ngữ nghĩa
├── app/api/dependencies.py [get_connection]                               ← Cấp kết nối PostgreSQL cho API
├── app/rag/embeddings.py [EmbeddingError]                                 ← Qwen tạo embedding và kiểm tra đầu vào
├── app/rag/retriever.py [retrieve]                                        ← Tìm vector rồi lấy văn bản từ PostgreSQL
│   ├── app/rag/embeddings.py [encode]                                     ← Qwen tạo embedding và kiểm tra đầu vào
│   ├── app/storage/postgres/repositories.py [get_chunks_by_ids]           ← Truy vấn hoặc INSERT/UPDATE PostgreSQL
│   ├── app/storage/qdrant/collections.py [ensure_collection]              ← Kiểm tra hoặc tạo collection phù hợp
│   └── app/storage/qdrant/vector_store.py [content_hash, search_vectors]  ← Bỏ qua chunk không đổi, ghi hoặc tìm vector
├── app/storage/qdrant/client.py [get_client]                              ← Cấp, đóng hoặc kiểm tra client Qdrant
└── app/storage/qdrant/collections.py [VectorStoreError]                   ← Kiểm tra hoặc tạo collection phù hợp
```

**Đường đọc:** main.py → router.py → [routes/search.py](../backend/app/api/routes/search.py) → [retriever.py](../backend/app/rag/retriever.py) → các nhánh embedding, Qdrant và PostgreSQL → quay lại route nhận kết quả.

FastAPI lấy query/limit/table_name từ URL, cấp Connection và QdrantClient qua `Depends`, rồi gọi `search()`. Route gọi `retrieve(connection, client, query, limit, table_name)`.

Trong retriever, `ensure_collection()` chỉ kiểm tra, không tạo collection. `encode([query], query=True)` thêm instruction tiếng Anh cho câu hỏi; text tài liệu được encode không có instruction. Model phải đã có trong cache, API không tự tải. `search_vectors()` hỏi Qdrant; `get_chunks_by_ids()` lấy văn bản hiện tại từ PostgreSQL. Hàm giữ thứ tự điểm số và bỏ vector lỗi thời khi hash text không khớp. Dict items/limit trả ngược về route và trình duyệt. Đây là tìm đoạn văn có nguồn, chưa có LLM viết câu trả lời.

### 4.3. Đọc phần kiểm tra

[scripts/evaluate.py](../backend/scripts/evaluate.py) có `main()` đọc `--cases`, gọi `evaluate(cases_path)`. Hàm này nạp model rồi gọi `retrieve()` cho từng câu trong [semantic_queries.json](../backend/tests/fixtures/semantic_queries.json), đo tỷ lệ tìm thấy thực thể mong đợi ở top 5 và thời gian. Bộ câu hỏi chỉ là kiểm tra nhỏ, không đại diện toàn bộ chất lượng RAG.

Đọc các test [embedding](../backend/tests/unit/test_embeddings.py), [vector store](../backend/tests/unit/test_vector_store.py), [API search](../backend/tests/unit/test_search_api.py), rồi [index hai lần với Qdrant thật](../backend/tests/integration/test_vectors.py). Lệnh chạy nằm trong [README — Tạo vector](../README.md#vectors).

## Nên đọc file Markdown nào?

| File | Dùng khi nào? |
| --- | --- |
| [README.md](../README.md) | Toàn bộ quy trình cài đặt, kích hoạt .venv, nhập PostgreSQL, tạo vector, chạy API và kiểm thử |
| **code-guide.md** — trang này | Xem sơ đồ import và tra vai trò file Python |
| [operations.md](operations.md) | Docker, cổng, phiên bản, volume và dừng dịch vụ |
| [data-format.md](data-format.md) | Hiểu bốn bảng và dữ liệu nguồn |
| [api.md](api.md) | Thử tìm tên, xem chi tiết, phân trang và mã lỗi |
| [decisions.md](decisions.md) | Model, revision và cấu hình embedding đã chọn; giới hạn của bước hiện tại |

`reading-flow.md` đã được gộp vào trang này để chỉ còn một nơi hướng dẫn đọc code. `architecture.md` đang rỗng, giữ làm bộ khung ban đầu; hiện chưa cần đọc. Các Markdown trong `data/` là tài liệu nguồn, còn `rag/prompts/` là bộ khung prompt, không thuộc phần dọn tài liệu hướng dẫn.

<details>
<summary>Tra cứu vai trò từng file Python — mở khi cần</summary>

## Phụ lục: danh mục từng file Python

Đường dẫn bên dưới tính từ gốc dự án và bấm được để mở file. File rỗng chỉ là bộ khung: chưa có xử lý, không thể suy ra chức năng đã hoạt động từ tên file. Các file `__init__.py` hiện rỗng, đánh dấu package và không có lệnh xử lý.

### File đã có code

| File | Vai trò và đầu vào |
| --- | --- |
| [backend/app/api/dependencies.py](../backend/app/api/dependencies.py) | Tạo engine dùng chung; get_connection() yield Connection chỉ đọc, giới hạn truy vấn và chuyển lỗi SQL thành 503. |
| [backend/app/api/router.py](../backend/app/api/router.py) | Ghép health.router, entities.router và search.router dưới prefix /api; không có hàm riêng. |
| [backend/app/api/routes/entities.py](../backend/app/api/routes/entities.py) | search(name, table_name, limit, offset, connection) và detail(table_name, entity_id, các limit/offset, connection). Xem mục 3.1–3.2. |
| [backend/app/api/routes/health.py](../backend/app/api/routes/health.py) | health() trả liveness; connections(response) gọi song song 3 phép kiểm tra. Xem mục 1.2. |
| [backend/app/config.py](../backend/app/config.py) | Settings và settings: đọc biến môi trường, cung cấp mặc định và che mật khẩu khi biểu diễn. |
| [backend/app/ingest/pipeline.py](../backend/app/ingest/pipeline.py) | ingest(directory, validate_only=False) điều phối kiểm tra và nhập; entity_rows/chunk_rows/relation_rows nhận path rồi yield dict. |
| [backend/app/ingest/readers.py](../backend/app/ingest/readers.py) | read_csv(path, required), file_hash(path), unique_key(seen, key, source), validate_dataset(directory). Xem mục 2. |
| [backend/app/main.py](../backend/app/main.py) | Tạo FastAPI app; lifespan(_app) in URL và đóng pool PostgreSQL/Qdrant client; root() trả thông tin ứng dụng. |
| [backend/app/storage/postgres/connection.py](../backend/app/storage/postgres/connection.py) | get_engine() tạo SQLAlchemy Engine; check_connection() gọi _check_connection() trong thread để chạy SELECT 1 bằng Psycopg; cả hai đọc settings. |
| [backend/app/storage/postgres/models.py](../backend/app/storage/postgres/models.py) | Khai báo metadata và 4 Table: entities, chunks, relations, facts; khóa, ràng buộc và index. |
| [backend/app/storage/postgres/repositories.py](../backend/app/storage/postgres/repositories.py) | upsert_rows/get_counts phục vụ nhập CSV; chunk_batches/get_chunks_by_ids phục vụ vector; search_entities/get_entity_details/page phục vụ tra cứu. Connection do bên gọi truyền vào. |
| [backend/app/storage/qdrant/client.py](../backend/app/storage/qdrant/client.py) | get_client() cache QdrantClient; close_client() đóng client và xóa cache; check_connection() dùng HTTPX gọi /readyz theo settings. |
| [backend/app/storage/redis/client.py](../backend/app/storage/redis/client.py) | check_connection() dùng Redis client PING theo settings; chưa ghi cache. |
| [backend/migrations/env.py](../backend/migrations/env.py) | run_migrations() do Alembic nạp, kết nối theo settings và chạy các revision. |
| [backend/migrations/versions/4bc9fdc599f6_create_knowledge_tables.py](../backend/migrations/versions/4bc9fdc599f6_create_knowledge_tables.py) | upgrade() tạo 4 bảng/index/ràng buộc; downgrade() gỡ chúng. Không chứa dữ liệu CSV. |
| [backend/scripts/ingest.py](../backend/scripts/ingest.py) | main() đọc --data-dir/--validate-only, gọi ingest rồi in counts. Điểm bắt đầu luồng CLI. |
| [backend/tests/conftest.py](../backend/tests/conftest.py) | write_csv(path, rows) và fixture dataset(tmp_path) tạo nguồn thử trong thư mục tạm. |
| [backend/tests/integration/test_entities.py](../backend/tests/integration/test_entities.py) | Fixture client, helper find_sword(client, table_name); tests API trên PostgreSQL thật. Cần TEST_POSTGRES=1. |
| [backend/tests/integration/test_storage.py](../backend/tests/integration/test_storage.py) | Fixture engine; kiểm tra kết nối với event loop mặc định; tests dùng engine/dataset kiểm tra upsert, JSONB, FK và rollback. Cần TEST_POSTGRES=1. |
| [backend/tests/unit/test_entities_api.py](../backend/tests/unit/test_entities_api.py) | Tests 422/503; dùng query từ parametrize và monkeypatch mô phỏng lỗi kết nối. |
| [backend/tests/unit/test_ingest.py](../backend/tests/unit/test_ingest.py) | Tests validation CSV; nhận dataset và các giá trị từ parametrize. |
| [backend/app/ingest/indexer.py](../backend/app/ingest/indexer.py) | index_vectors(limit) đọc snapshot PostgreSQL, bỏ qua chunk không đổi, encode và upsert Qdrant; trả thống kê. Xem mục 4.1. |
| [backend/app/rag/embeddings.py](../backend/app/rag/embeddings.py) | embedding_config/embedding_id mô tả cấu hình; get_model(allow_download) nạp Qwen dùng chung; encode(texts, query, allow_download) kiểm tra token và trả vector chuẩn hóa. |
| [backend/app/rag/retriever.py](../backend/app/rag/retriever.py) | retrieve(connection, client, query, limit, table_name) tìm vector rồi lấy text mới nhất từ PostgreSQL, trả items/limit. Xem mục 4.2. |
| [backend/app/storage/qdrant/collections.py](../backend/app/storage/qdrant/collections.py) | VectorStoreError; ensure_collection(client, create=False) kiểm tra cấu hình, chỉ tạo collection nếu create=True và chưa có. |
| [backend/app/storage/qdrant/vector_store.py](../backend/app/storage/qdrant/vector_store.py) | point_id/content_hash là helper; pending_chunks tìm hàng cần index; upsert_vectors ghi point; search_vectors truy vấn theo embedding_id và danh mục. |
| [backend/scripts/evaluate.py](../backend/scripts/evaluate.py) | main() nhận --cases, gọi evaluate(cases_path); đọc bộ câu hỏi JSON, đo Hit@5 theo thực thể và thời gian, không sửa dữ liệu. |
| [backend/scripts/index_vectors.py](../backend/scripts/index_vectors.py) | main() nhận --limit, gọi index_vectors(limit), in thống kê rồi đóng Qdrant client. |
| [backend/app/api/routes/search.py](../backend/app/api/routes/search.py) | search(query, limit, table_name, connection, client) do FastAPI gọi cho GET /api/search; gọi retrieve, trả kết quả hoặc lỗi 422/503 an toàn. |
| [backend/tests/unit/test_embeddings.py](../backend/tests/unit/test_embeddings.py) | Kiểm tra instruction query/document, chuỗi trống, giới hạn token, vector lỗi và nhận diện phiên bản; dùng model giả, không tải trọng số. |
| [backend/tests/unit/test_vector_store.py](../backend/tests/unit/test_vector_store.py) | Qdrant in-memory: UUID ổn định, upsert không trùng, skip theo hash, chống nhầm model, lọc danh mục và bỏ vector lỗi thời. |
| [backend/tests/unit/test_search_api.py](../backend/tests/unit/test_search_api.py) | Kiểm tra tham số, truyền query đã trim và phản hồi lỗi 503 không lộ chi tiết; dependency được thay trong test. |
| [backend/tests/integration/test_vectors.py](../backend/tests/integration/test_vectors.py) | TEST_QDRANT=1: dùng PostgreSQL/Qdrant thật, index hai lần với embedding giả; chỉ xóa collection thử có tên riêng. |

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
| [backend/app/ingest/metadata.py](../backend/app/ingest/metadata.py) | Bộ khung, chưa có code và chưa được dùng để thực hiện chức năng. |
| [backend/app/middleware.py](../backend/app/middleware.py) | Bộ khung, chưa có code và chưa được dùng để thực hiện chức năng. |
| [backend/app/rag/__init__.py](../backend/app/rag/__init__.py) | Package initializer rỗng; không có hàm hoặc xử lý. |
| [backend/app/rag/citations.py](../backend/app/rag/citations.py) | Bộ khung, chưa có code và chưa được dùng để thực hiện chức năng. |
| [backend/app/rag/generator.py](../backend/app/rag/generator.py) | Bộ khung, chưa có code và chưa được dùng để thực hiện chức năng. |
| [backend/app/rag/pipeline.py](../backend/app/rag/pipeline.py) | Bộ khung, chưa có code và chưa được dùng để thực hiện chức năng. |
| [backend/app/rag/reranker.py](../backend/app/rag/reranker.py) | Bộ khung, chưa có code và chưa được dùng để thực hiện chức năng. |
| [backend/app/services/__init__.py](../backend/app/services/__init__.py) | Package initializer rỗng; không có hàm hoặc xử lý. |
| [backend/app/services/chat_service.py](../backend/app/services/chat_service.py) | Bộ khung, chưa có code và chưa được dùng để thực hiện chức năng. |
| [backend/app/services/conversation_service.py](../backend/app/services/conversation_service.py) | Bộ khung, chưa có code và chưa được dùng để thực hiện chức năng. |
| [backend/app/storage/__init__.py](../backend/app/storage/__init__.py) | Package initializer rỗng; không có hàm hoặc xử lý. |
| [backend/app/storage/postgres/__init__.py](../backend/app/storage/postgres/__init__.py) | Package initializer rỗng; không có hàm hoặc xử lý. |
| [backend/app/storage/qdrant/__init__.py](../backend/app/storage/qdrant/__init__.py) | Package initializer rỗng; không có hàm hoặc xử lý. |
| [backend/app/storage/redis/__init__.py](../backend/app/storage/redis/__init__.py) | Package initializer rỗng; không có hàm hoặc xử lý. |
| [backend/app/storage/redis/cache.py](../backend/app/storage/redis/cache.py) | Bộ khung, chưa có code và chưa được dùng để thực hiện chức năng. |
| [backend/app/storage/redis/rate_limit.py](../backend/app/storage/redis/rate_limit.py) | Bộ khung, chưa có code và chưa được dùng để thực hiện chức năng. |
| [backend/tests/integration/test_chat_api.py](../backend/tests/integration/test_chat_api.py) | Bộ khung, chưa có code và chưa được dùng để thực hiện chức năng. |
| [backend/tests/unit/test_chunker.py](../backend/tests/unit/test_chunker.py) | Bộ khung, chưa có code và chưa được dùng để thực hiện chức năng. |
| [backend/tests/unit/test_citations.py](../backend/tests/unit/test_citations.py) | Bộ khung, chưa có code và chưa được dùng để thực hiện chức năng. |
| [backend/tests/unit/test_retriever.py](../backend/tests/unit/test_retriever.py) | Bộ khung, chưa có code và chưa được dùng để thực hiện chức năng. |

</details>

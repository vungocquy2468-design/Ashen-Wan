# Cây nhánh đọc các file theo import

Chưa biết backend gồm những phần nào thì đọc [sơ đồ tổng quan trong README](../README.md#architecture) trước.

**Chọn một công việc, bắt đầu từ file ở gốc rồi đọc từng nhánh con.** Mỗi nhánh con là file được file cha import; phần trong `[ngoặc vuông]` ghi tên được lấy sang, còn `←` bên phải giải thích vai trò của file. Các nhánh mô tả quan hệ import, không phải thứ tự các hàm chạy.

Đường dẫn trong sơ đồ tính từ `backend/`. Đọc xong file con, quay về file cha tìm chỗ sử dụng tên vừa import. Khi gặp lại file đã đọc, dùng lại ghi chú.

- [1. Khởi động API và kiểm tra kết nối](#api)
- [2. Nhập CSV vào PostgreSQL](#ingest)
- [3. Tìm tên và xem chi tiết](#lookup)
- [4. Embedding, index Qdrant và tra cứu kết hợp](#vectors)
- [4.3. Đánh giá 40 câu và phân biệt các file kiểm thử](#43-đọc-phần-kiểm-tra)
- [5. Hỏi đáp một lượt bằng Gemini](#chat)
- [6. Giao diện chat React](#frontend)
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
│   ├── app/api/routes/search.py [search]                ← API tra cứu kết hợp SQL/vector
│   └── app/api/routes/chat.py [chat]                    ← API hỏi đáp một lượt bằng Gemini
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

## 4. Embedding, index Qdrant và tra cứu kết hợp

**CPU mặc định, GPU tùy chọn:** `docker-compose.yml` đặt `EMBEDDING_DEVICE=cpu`; ghép `docker-compose.gpu.yml` đặt `cuda`. `config.py` đọc biến môi trường này, ghi đè mặc định `embedding_device="auto"`; `embeddings.py:get_model()` truyền device cho model, dùng FP32 trên CPU và FP16 trên CUDA. Dockerfile chọn wheel CPU/CUDA qua `TORCH_VARIANT`. `scripts/check_gpu.py` → `embeddings.encode(query=True)` thử model trong cache, không ghi database. Hướng dẫn chạy nằm trong [README](../README.md#first-run).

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

### 4.2. Nhánh API tra cứu kết hợp

```text
app/api/routes/search.py                                                   ← API tra cứu SQL chính xác hoặc kết hợp vector
├── app/api/dependencies.py [get_connection]                               ← Cấp kết nối PostgreSQL cho API
├── app/rag/embeddings.py [EmbeddingError]                                 ← Qwen tạo embedding và kiểm tra đầu vào
├── app/rag/retriever.py [retrieve]                                        ← Chọn SQL chính xác hoặc kết hợp thứ hạng
│   ├── app/rag/search_query.py [parse_query]                              ← Trả SearchQuery gồm tên, +N, infusion và cảnh báo
│   ├── app/rag/entity_resolution.py [resolve_entities, expand_query, is_service_query] ← Nhận tên ngắn, loại đối tượng và ý định dịch vụ
│   ├── app/rag/query_intent.py [learning_topic]                           ← Nhận ý định tìm người dạy và nhóm phép
│   ├── app/rag/embeddings.py [encode]                                     ← Qwen tạo embedding và kiểm tra đầu vào
│   ├── app/storage/postgres/repositories.py                               ← Tìm tên/alias/bằng chứng theo tên hoặc người dạy, lấy chunk theo ID
│   ├── app/storage/qdrant/collections.py [ensure_collection]              ← Chỉ kiểm tra collection đã có, không tạo khi tra cứu
│   └── app/storage/qdrant/vector_store.py [content_hash, search_vectors]  ← Kiểm tra hash văn bản và tìm vector
├── app/storage/qdrant/client.py [get_client]                              ← Cấp, đóng hoặc kiểm tra client Qdrant
└── app/storage/qdrant/collections.py [VectorStoreError]                   ← Kiểm tra hoặc tạo collection phù hợp
```

**Đường đọc:** main.py → router.py → [routes/search.py](../backend/app/api/routes/search.py) → [retriever.py](../backend/app/rag/retriever.py) → các nhánh embedding, Qdrant và PostgreSQL → quay lại route nhận kết quả.

FastAPI lấy query/limit/table_name từ URL, cấp Connection và QdrantClient qua `Depends`, rồi gọi `search()`. Route gọi `retrieve(connection, client, query, limit, table_name)`.

Đọc `retrieve()` theo thứ tự: `find_query_names(connection, query, table_name)` lấy tên đầy đủ đang có trong câu → `parse_query(query, names)` trả SearchQuery. Nếu chưa nhận ra tên hoặc câu hỏi nói về dịch vụ, gọi `find_alias_candidates(connection, alias_tokens(query), table_name)` rồi `resolve_entities(query, candidates)`. Nhiều lựa chọn thì lấy bằng chứng cho tối đa 3 đối tượng (NPC trước) bằng `find_named_chunks()`, xen kẽ bằng `interleave()` và kèm cảnh báo `Ambiguous name`; không hỏi lại. Một lựa chọn thì `expand_query(query, match)` chỉ mở rộng tên cho parser. Sau đó hai bước sửa SearchQuery: `correct_typo_name()` — câu hỏi biến thể (có +N, từ infusion hoặc hỏi chỉ số như "sát thương", "stats") mà chưa nhận ra thực thể thật thì gọi `find_similar_name()` (pg_trgm) để sửa tên gõ sai, ví dụ `Claymor Heavy +10` → Claymore; `drop_infusion_word()` — câu không có cấp mà đối tượng không có biến thể nâng cấp nào thì bỏ infusion, ví dụ "dark" trong `Karla dark sorceries`. Câu hỏi thông số thiếu cấp/infusion dùng `pick_variants()` để lấy biến thể có thật thay vì hỏi lại. Dùng tên/cấp/infusion đã nhận để gọi `find_named_chunks(...)`. Có cấp/infusion cụ thể thì trả SQL trực tiếp; không có đúng biến thể thì trả rỗng/cảnh báo. Nhánh này không nạp model. Câu hỏi gốc được giữ cho Gemini; riêng nhánh tìm người dạy dưới đây có bổ sung từ khóa cho embedding.

Nhánh tên ngắn đọc như sau:

```text
retriever.py: retrieve(connection, client, query, limit, table_name)
├── entity_resolution.py: alias_tokens(query)           ← Từ tên dài ít nhất 4 ký tự, bỏ từ gọi chung
├── repositories.py: find_alias_candidates(connection, tokens, table_name)
│   └── entities                                      ← Chỉ đọc ứng viên gốc, bỏ view/detail
├── entity_resolution.py: resolve_entities(query, candidates)
│   ├── Ưu tiên tên đầy đủ nếu được nêu rõ             ← Tránh hiểu Soul of Rosaria thành NPC
│   ├── Nhận tên ngắn NPC và các đối tượng cùng tên    ← Tên khác trong câu chưa chắc là cùng một tên mơ hồ
│   └── Xét loại và ý định dịch vụ                    ← Nếu vẫn nhiều ứng viên, lấy bằng chứng cho tối đa 3
└── Một lựa chọn: expand_query(query, match)
    └── search_query.py: parse_query(...)              ← Nhận canonical name/cấp/infusion như luồng cũ
```

Nếu chọn NPC vì câu hỏi dịch vụ, tìm bằng chứng trong npcs và ưu tiên general_information/facts. Nếu chỉ nhắc NPC để hỏi vật phẩm liên quan, giữ phạm vi vector theo table_name gốc; nhờ vậy nhận ra Andre vẫn tìm được Estus Shard. Khi chưa có bộ lọc, một tên ngắn có thể khớp NPC, vật phẩm hoặc covenant; không chọn ứng viên đầu tiên theo thứ tự SQL.

Nhánh câu hỏi tìm người dạy, khi chưa nhận tên cụ thể:

```text
retriever.py: retrieve(..., query, ...)
├── query_intent.py: learning_topic(query)              ← Ý học/dạy + đúng một nhóm phép
│   └── app/text.py: intent_text(query)                ← Chuẩn hóa chữ/dấu để xét thuật ngữ
├── repositories.py: find_teaching_chunks(connection, topic, limit)
│   └── chunks của npcs                                ← Nhóm phép + vai trò dạy/bán, không tra tên viết sẵn
└── retriever.py: semantic_items(..., vector_query, ..., "npcs")
    ├── Câu gốc + tên nhóm phép + teacher/trainer/learn  ← Bổ sung từ khóa cho embedding
    └── merge_results(...)                             ← Gộp bằng chứng của người dạy tìm được
```

`learning_topic()` trả LearningTopic có name, stem và pattern; khi câu thiếu hoặc có nhiều nhóm rõ ràng thì trả None và dùng luồng cũ. Nhánh này không đổi model/revision hoặc vector tài liệu. Query gốc vẫn được chat_service gửi Gemini. Bộ lọc table_name khác npcs được giữ. Kiểm thử thuật ngữ trong [test_query_intent.py](../backend/tests/unit/test_query_intent.py), kiểm thử PostgreSQL thật nằm trong test_retrieval.py.

Thứ tự section do tầng RAG quyết định: `query_intent.py:section_priority(query, level, infusion)` nhận dấu hiệu dịch vụ/lore/thông số và trả một trong `SERVICE_SECTIONS`, `LORE_SECTIONS`, `STATS_SECTIONS`, `GENERAL_SECTIONS`. `repositories.py:find_named_chunks(connection, names, sections, limit, …)` chỉ chạy SQL: tạo `priority` theo thứ tự đó và lấy tối đa limit hàng. Câu hỏi chung ưu tiên general_information/description/facts/lore; câu có dấu hiệu thông số hoặc cấp/infusion ưu tiên stats/upgrade. Nhờ vậy những hàng stats theo NG không mặc định chiếm hết ngữ cảnh khi hỏi vai trò/dịch vụ NPC. Các ca mới trong `tests/integration/test_retrieval.py` kiểm tra câu hỏi dịch vụ Andre tiếng Việt/Anh và việc câu hỏi HP vẫn lấy stats trước.

Với câu mô tả/lore, `semantic_items()` gọi `ensure_collection()` để kiểm tra, không tạo collection → `encode([query], query=True)` → `search_vectors(..., exclude_tables=UPGRADE_TABLES)` (loại weapons_upgrades/shields_upgrades ngay trong Qdrant, trừ khi câu lọc đúng bảng đó; nếu không, ~22.000 dòng nâng cấp gần trùng chữ chiếm hết top vector) → `get_chunks_by_ids()`. Vector lỗi thời bị bỏ khi hash không khớp. `retrieve()` bỏ biến thể level khi đã có chunk gốc khớp tên, rồi gọi `merge_results(structured, semantic, limit)` để bỏ trùng chunk_id và gộp thứ hạng RRF. Helper này chỉ xử lý danh sách trong bộ nhớ, không gọi database/model. `score` giữ cosine hoặc null; `retrieval_score` là RRF. Trả items/limit/mode/warnings về route. Đây vẫn là bằng chứng có nguồn, chưa có LLM trả lời.

### 4.3. Đọc phần kiểm tra

[scripts/evaluate.py](../backend/scripts/evaluate.py) có `main()` đọc `--cases`, gọi `evaluate(cases_path)`. `make evaluate` dùng [retrieval_queries.json](../backend/tests/fixtures/retrieval_queries.json), gồm 40 câu (bộ hồi quy cố định); `make evaluate RETRIEVAL_CASES=retrieval_queries_extended.json` dùng [bộ mở rộng](../backend/tests/fixtures/retrieval_queries_extended.json) 46 câu chia nhóm chat_regression/typo/rare_keyword/infusion_word/multi_hop để đo từng bước trong [roadmap](roadmap.md). `check_case(case, items)` kiểm tra đúng tên, mọi kết quả thuộc đúng biến thể nếu có expected_fields, thông số nếu có expected_facts, nguồn và trường hợp cần trả rỗng. Bộ semantic_queries.json 20 câu cũ được giữ làm tham chiếu. Đây vẫn là kiểm tra nhỏ, không đại diện toàn bộ chất lượng RAG.

Đọc thêm [test_search_query.py](../backend/tests/unit/test_search_query.py) → [test_retriever.py](../backend/tests/unit/test_retriever.py) → [test_evaluate.py](../backend/tests/unit/test_evaluate.py) → [test_retrieval.py](../backend/tests/integration/test_retrieval.py). Test integration mới chỉ đọc PostgreSQL; không cần tạo lại vector.

#### Phân biệt ba file đánh giá và kiểm thử

| File | Vai trò | Dữ liệu đầu vào và cách chạy |
| --- | --- | --- |
| [scripts/evaluate.py](../backend/scripts/evaluate.py) | Chạy tra cứu trên 40 câu, chấm từng ca và in báo cáo. | `make evaluate` truyền đường dẫn JSON vào `main()` → `evaluate(cases_path)`; dùng PostgreSQL, Qdrant và model thực. |
| [unit/test_evaluate.py](../backend/tests/unit/test_evaluate.py) | Kiểm tra chính hàm chấm `check_case()`, tránh chấm sai thành đúng. | Pytest gọi các hàm `test_*`; từng hàm tự tạo `case` và `items` trong bộ nhớ rồi truyền vào `check_case(case, items)`. Không đọc bộ 40 câu, không kết nối database hoặc chạy model. |
| [integration/test_retrieval.py](../backend/tests/integration/test_retrieval.py) | Kiểm tra nhánh tra cứu SQL với dữ liệu PostgreSQL thật. | Pytest cấp fixture `connection`, truyền câu hỏi vào `retrieve(connection, None, query)`. Cần `TEST_POSTGRES=1` và dataset đã nhập; thiếu biến này thì các test trong file bị bỏ qua. Nhánh được kiểm tra không cần model hoặc Qdrant. |

```text
Chạy đánh giá: make evaluate
└── scripts/evaluate.py
    └── main() → evaluate(cases_path)
        ├── Đọc retrieval_queries.json       ← Lấy query và điều kiện kỳ vọng
        ├── retrieve(..., query, limit=5)    ← Lấy items từ hệ thống tra cứu
        └── check_case(case, items)          ← Chấm rồi tổng hợp báo cáo

Kiểm thử bộ chấm: pytest
└── tests/unit/test_evaluate.py
    └── Các hàm test_*
        └── check_case(case, items)          ← Nhận dữ liệu do test tự tạo
            └── assert                      ← Đối chiếu hit với đúng/sai kỳ vọng

Kiểm thử tra cứu SQL: pytest, bật TEST_POSTGRES=1
└── tests/integration/test_retrieval.py
    ├── connection()                        ← Mở PostgreSQL, đặt transaction chỉ đọc
    └── Các hàm test_*(connection, ...)
        └── retrieve(connection, None, query)
            └── assert                      ← Kiểm tra items, facts, nguồn và cảnh báo
```

Trong `test_evaluate.py`, các tình huống cụ thể là: đúng tên nhưng sai cấp phải trượt; thông số `1900` không được coi là `190`; yêu cầu trả rỗng phải thực sự rỗng; một kết quả đúng không che được kết quả sai biến thể đi kèm.

Trong `test_retrieval.py`, `test_variant_uses_exact_postgres_facts()` nhận các bộ `infusion, level, damage` từ `pytest.mark.parametrize`: Heavy +0, Heavy +10, Sharp +10 và Chaos +5. Test kiểm tra mode `structured`, danh sách không rỗng, đúng cấp/infusion, sát thương và nguồn. Hai hàm còn lại kiểm tra biến thể không có hoặc mơ hồ phải trả rỗng kèm cảnh báo, và bộ lọc `table_name="npcs"` không trả nhầm vũ khí. Fixture đóng kết nối và giải phóng engine sau test; không nhập lại dữ liệu.

Ba file này không gọi nối tiếp nhau: `make evaluate` chỉ chạy script đánh giá; Pytest chạy hai file kiểm thử riêng. Thứ tự đọc dễ theo dõi là **evaluate.py → test_evaluate.py → test_retrieval.py**. Ý nghĩa các trường JSON, bốn nhóm câu hỏi và cách đọc báo cáo nằm ở [learning-notes.md — mục 12](learning-notes.md#12-bộ-40-câu-hỏi-json-dùng-để-làm-gì).

Đọc các test [embedding](../backend/tests/unit/test_embeddings.py), [vector store](../backend/tests/unit/test_vector_store.py), [API search](../backend/tests/unit/test_search_api.py), rồi [index hai lần với Qdrant thật](../backend/tests/integration/test_vectors.py). Quy trình tạo vector nằm trong [README](../README.md#vectors).

<a id="chat"></a>

## 5. Hỏi đáp một lượt bằng Gemini

Điểm vào là `POST /api/chat`; FastAPI gọi hàm `chat()` trong route, không chạy script mới. Đọc request/response trong [schemas/chat.py](../backend/app/api/schemas/chat.py) trước để biết dữ liệu đi vào và đi ra.

```text
app/api/routes/chat.py [chat]                          ← Nhận ChatRequest, chuyển lỗi thành HTTP an toàn
├── app/middleware.py [note_query]                      ← Ghi câu hỏi vào dòng log truy cập
├── app/api/dependencies.py [get_connection]            ← FastAPI cấp kết nối PostgreSQL chỉ đọc
├── app/storage/qdrant/client.py [get_client]           ← FastAPI cấp client Qdrant
├── app/api/schemas/chat.py [ChatRequest, HistoryTurn, ChatResponse] ← Query/limit/bảng/2 lượt trước và câu trả lời
│   └── app/api/schemas/source.py [Source]              ← ID, URL và đoạn bằng chứng
└── app/services/chat_service.py [answer_question]      ← Điều phối tra cứu, sinh và kiểm tra nguồn
    ├── identity_answer()                               ← "Bạn là ai/tên gì" trả cố định "Ashen Wan", không tra cứu
    ├── retrieve_with_history()                         ← Câu tiếp nối thiếu đối tượng thì ghép câu hỏi trước
    ├── app/rag/retriever.py [retrieve]                 ← Dùng lại tra cứu SQL/vector ở mục 4
    ├── app/rag/evidence.py [gather_evidence]           ← Câu phức: planner tra thêm (mục 7); dựng bảng chỉ số từ facts
    ├── app/api/schemas/chat.py [ChatResponse]           ← Đóng gói kết quả một lượt
    ├── app/api/schemas/source.py [Source]              ← Đánh số bằng chứng, giữ URL từ PostgreSQL
    ├── app/rag/generator.py [generate]                 ← Lượt Gemini duy nhất: gọi REST bằng httpx, đọc JSON
    │   ├── app/config.py [settings]                   ← Key dạng SecretStr và model ID
    │   └── prompts/answer.md                          ← Được đọc bằng Path, không phải import Python
    ├── app/rag/evidence.py [check_answer]              ← Chỉ câu agentic: lược câu có số/tên không có nguồn (B4b)
    └── app/rag/citations.py [select_sources, format_answer] ← Kiểm tra ID và định dạng ký hiệu nguồn
        └── app/rag/generator.py [GeminiError]          ← Lỗi trích dẫn, không trả chi tiết provider
```

Đường dẫn prompt đầy đủ là [app/rag/prompts/answer.md](../backend/app/rag/prompts/answer.md). Cây trên thể hiện các nhánh chính; `Path.read_text()` đọc nội dung prompt khi cần gọi Gemini lần đầu và cache trong process.

Luồng gọi và tham số:

1. `chat(request, http_request, connection, client)` lấy `request.query`, `request.limit`, `request.table_name`, `request.history` (tối đa 2 lượt trước do web gửi); Pydantic đã kiểm tra và bỏ khoảng trắng đầu/cuối. `note_query()` ghi câu hỏi cho dòng log.
2. Route gọi `answer_question(connection, client, query, limit, table_name, history=...)`.
3. Câu hỏi về chính bot ("bạn là ai", "who are you") được `identity_answer()` trả ngay "Tôi là Ashen Wan…", không tra cứu, không gọi Gemini. Câu khác: `retrieve_with_history()` gọi `retrieve()` với câu gốc (quy tắc + vector, giống GET /api/search). Nếu chưa tìm ra đối tượng (không có bằng chứng, hoặc chỉ có kết quả vector mà câu có từ tiếp nối như "nó", "it") thì tra lại với câu hỏi trước ghép vào, mới nhất trước. Không có bước Gemini phân tích câu hỏi; mỗi request gọi Gemini tối đa một lần ở bước 5.
4. `gather_evidence(connection, client, query, retrieved, agentic=settings.agentic_chat)` (mục 7): câu phức thì planner tra thêm và gộp với bằng chứng pipeline (tối đa 12 đoạn), `mode="agentic"`; mọi câu (trừ câu chỉ tìm theo nghĩa) có bảng chỉ số đọc từ `facts`. `build_sources(items, stats)` giữ chunk có văn bản và URL HTTP/HTTPS, đánh số từ 1 và giới hạn text mỗi chunk 8.000 ký tự. Không có bằng chứng dùng được: trả insufficient_evidence=true, không gọi Gemini. Có bằng chứng: `generate(query, evidence, history=..., follow_up_of=...)`, mỗi evidence có id, tên, bảng, cấp, infusion, text và `stats` (nếu bản ghi có facts), không có URL hoặc key. `follow_up_of` là câu hỏi trước đã dùng để tra (nếu có).
5. `generate()` lấy key/model từ `settings`, đọc prompt, gọi REST Interactions API với `store=false`, nhận JSON thành `GeneratedAnswer(answer, citations, insufficient_evidence, needs_clarification)`. Key đi trong header, không đi trong prompt hoặc URL. `history` chỉ để hiểu "nó", "cái đó"; prompt cấm dùng nó làm bằng chứng.
6. Nếu model báo câu hỏi không nêu đối tượng nào (`needs_clarification`), service trả câu hỏi lại của model với sources rỗng. Nếu model báo thiếu bằng chứng, service trả thông báo cố định với sources rỗng. Nếu có câu trả lời, `select_sources(draft, sources)` kiểm tra ID có tồn tại và không có URL tự sinh; các ký hiệu đã viết phải khớp danh sách ID trong JSON. `format_answer(draft)` tách `[1, 2]` thành `[1] [2]` hoặc thêm ký hiệu từ danh sách ID nếu model chưa viết trong nội dung. Chỉ giữ các nguồn đã được trích dẫn. Với câu agentic, trước bước này `_checked()` gọi `check_answer()` bỏ từng câu có số hoặc tên nhiều chữ không nằm trong bằng chứng đã trích (gồm cả `stats` của nó), thêm ghi chú vào `warnings`; bỏ hết thì trả insufficient_evidence.
7. Service trả `ChatResponse` (kèm `stats`) về route → FastAPI xuất JSON. Backend không lưu lịch sử hội thoại (chỉ dùng `history` có trong request), không sửa dữ liệu hoặc tạo lại embedding dữ liệu.
8. `log_requests()` trong [middleware.py](../backend/app/middleware.py) in một dòng cho mỗi lượt gọi: giờ, địa chỉ khách đã mở, mã khách, request, mã trả về, thời gian, câu hỏi. Xem bằng `make logs-api`.

Cấu hình đi theo nhánh `.env` gốc → hai biến `GEMINI_API_KEY`/`GEMINI_MODEL` trong Compose → môi trường container → `config.py:settings` → `generator.py`. Python không tự đọc file `.env` trên host; Compose truyền hai biến này. Sau khi đổi key, chạy `make backend` để cập nhật container. Không cần thêm dependency vì đã có httpx/Pydantic.

Đọc tiếp kiểm thử: [test_generator.py](../backend/tests/unit/test_generator.py) dùng HTTP giả để kiểm tra request/JSON, key thiếu, lỗi quyền, quota và timeout → [test_chat.py](../backend/tests/unit/test_chat.py) kiểm tra luồng service và nguồn → [test_chat_route.py](../backend/tests/unit/test_chat_route.py) kiểm tra request, OpenAPI và mã lỗi. Các test này không gọi Google thật. Bộ 40 câu ở mục 4.3 vẫn chỉ chấm tra cứu.

Phần tên ngắn: [test_entity_resolution.py](../backend/tests/unit/test_entity_resolution.py) kiểm tra Rosaria/Andre/Siegward, tên trùng, loại đối tượng và tên đầy đủ → [test_retrieval.py](../backend/tests/integration/test_retrieval.py) kiểm tra alias trên PostgreSQL thật. test_chat.py kiểm tra mỗi câu gọi Gemini đúng một lần, hỏi lại từ lượt viết đáp án và bỏ lượt viết đáp án khi không có bằng chứng. Các test này giả lập lời gọi Gemini, không tiêu thụ key thật.

## Nên đọc file Markdown nào?

| File | Dùng khi nào? |
| --- | --- |
| [README.md](../README.md) | Quy trình Docker + Make: chuẩn bị, nhập PostgreSQL, tạo vector, chạy API và dừng |
| [architecture.md](architecture.md) | Xem nhanh toàn dự án bằng 10 sơ đồ Mermaid trước khi đọc từng file |
| [makefile.md](makefile.md) | Tra lệnh Make, thứ tự gọi Docker và lỗi thường gặp |
| **code-guide.md** — trang này | Xem sơ đồ import và tra vai trò file Python |
| [operations.md](operations.md) | Docker, cổng, volume và dừng dịch vụ |
| [data-format.md](data-format.md) | Hiểu bốn bảng và dữ liệu nguồn |
| [api.md](api.md) | Thử tìm tên, xem chi tiết, phân trang và mã lỗi |
| [frontend.md](frontend.md) | Chạy web, sơ đồ import React và luồng gửi câu hỏi |
| [decisions.md](decisions.md) | Model, revision và cấu hình embedding đã chọn; giới hạn của bước hiện tại |
| [learning-notes.md — mục 12](learning-notes.md#12-bộ-40-câu-hỏi-json-dùng-để-làm-gì) | Hiểu bộ 40 câu JSON, điều kiện đạt/sai và báo cáo đánh giá |
| [chat-evaluation.md](chat-evaluation.md) | Báo cáo lịch sử khi kiểm tra chat thật (thời điểm còn planner) |

<details>
<summary>Tra cứu vai trò từng file Python — mở khi cần</summary>

## Phụ lục: danh mục từng file Python

Đường dẫn bên dưới tính từ gốc dự án và bấm được để mở file. Danh mục chỉ liệt kê các file đã có code.

### File đã có code

| File | Vai trò và đầu vào |
| --- | --- |
| [backend/app/api/dependencies.py](../backend/app/api/dependencies.py) | Tạo engine dùng chung; get_connection() yield Connection chỉ đọc, giới hạn truy vấn và chuyển lỗi SQL thành 503. |
| [backend/app/api/router.py](../backend/app/api/router.py) | Ghép health.router, entities.router, search.router và chat.router dưới prefix /api; không có hàm riêng. |
| [backend/app/api/routes/entities.py](../backend/app/api/routes/entities.py) | search(name, table_name, limit, offset, connection) và detail(table_name, entity_id, các limit/offset, connection). Xem mục 3.1–3.2. |
| [backend/app/api/routes/health.py](../backend/app/api/routes/health.py) | health() trả liveness; connections(response) gọi song song 3 phép kiểm tra. Xem mục 1.2. |
| [backend/app/config.py](../backend/app/config.py) | Settings và settings: đọc biến môi trường, cung cấp mặc định và che mật khẩu khi biểu diễn. |
| [backend/app/ingest/pipeline.py](../backend/app/ingest/pipeline.py) | ingest(directory, validate_only=False) điều phối kiểm tra và nhập; entity_rows/chunk_rows/relation_rows nhận path rồi yield dict. |
| [backend/app/ingest/readers.py](../backend/app/ingest/readers.py) | read_csv(path, required), file_hash(path), unique_key(seen, key, source), validate_dataset(directory). Xem mục 2. |
| [backend/app/main.py](../backend/app/main.py) | Tạo FastAPI app, gắn middleware log truy cập; lifespan(_app) in URL và đóng pool PostgreSQL/Qdrant client; root() trả thông tin ứng dụng. |
| [backend/app/middleware.py](../backend/app/middleware.py) | setup_access_log() cấu hình logger; log_requests() in mỗi lượt gọi một dòng (địa chỉ khách đã mở qua X-Forwarded-Host/Host, mã khách X-Visitor-Id đã lọc ký tự, request, mã trả về, thời gian); note_query() để route chat thêm câu hỏi. Docker Desktop không giữ IP thật nên không log IP. |
| [backend/app/storage/postgres/connection.py](../backend/app/storage/postgres/connection.py) | get_engine() tạo SQLAlchemy Engine; check_connection() gọi _check_connection() trong thread để chạy SELECT 1 bằng Psycopg; cả hai đọc settings. |
| [backend/app/storage/postgres/models.py](../backend/app/storage/postgres/models.py) | Khai báo metadata và 4 Table: entities, chunks, relations, facts; khóa, ràng buộc và index. |
| [backend/app/storage/postgres/repositories.py](../backend/app/storage/postgres/repositories.py) | upsert_rows/get_counts phục vụ nhập CSV; chunk_batches/get_chunks_by_ids phục vụ vector; search_entities/get_entity_details/page phục vụ thực thể; find_query_names/find_alias_candidates/find_named_chunks phục vụ tên/biến thể; find_similar_name dùng strict_word_similarity của pg_trgm tìm tên gần đúng khi gõ sai (trả None nếu dưới 0,65 hoặc hòa điểm); find_teaching_chunks tìm người dạy; find_entity_tables/rank_upgrade_facts/find_related_entities phục vụ tool agent (bảng có đúng tên; xếp biến thể theo chỉ số; quan hệ theo tên, hai chiều); get_facts lấy facts theo (table_name, entity_id) cho bảng chỉ số; find_phrase_chunks tìm đoạn nhắc đúng cụm tên không có bản ghi riêng (regex PostgreSQL, loại phần đầu của tên dài hơn); get_upgrade_variants đọc level/infusion để chọn biến thể thật khi câu hỏi thiếu điều kiện. Connection do bên gọi truyền vào. |
| [backend/app/storage/qdrant/client.py](../backend/app/storage/qdrant/client.py) | get_client() cache QdrantClient; close_client() đóng client và xóa cache; check_connection() dùng HTTPX gọi /readyz theo settings. |
| [backend/app/storage/redis/client.py](../backend/app/storage/redis/client.py) | check_connection() dùng Redis client PING theo settings; chưa ghi cache. |
| [backend/migrations/env.py](../backend/migrations/env.py) | run_migrations() do Alembic nạp, kết nối theo settings và chạy các revision. |
| [backend/migrations/versions/4bc9fdc599f6_create_knowledge_tables.py](../backend/migrations/versions/4bc9fdc599f6_create_knowledge_tables.py) | upgrade() tạo 4 bảng/index/ràng buộc; downgrade() gỡ chúng. Không chứa dữ liệu CSV. |
| [backend/migrations/versions/7d2e9a1c3b5f_enable_pg_trgm.py](../backend/migrations/versions/7d2e9a1c3b5f_enable_pg_trgm.py) | upgrade() bật extension pg_trgm cho khớp tên gần đúng; không tạo index vì index GIN không hỗ trợ chiều "tên ngắn nằm trong câu dài". downgrade() gỡ extension. |
| [backend/scripts/ingest.py](../backend/scripts/ingest.py) | main() đọc --data-dir/--validate-only, gọi ingest rồi in counts. Điểm bắt đầu luồng CLI. |
| [backend/tests/conftest.py](../backend/tests/conftest.py) | write_csv(path, rows) và fixture dataset(tmp_path) tạo nguồn thử trong thư mục tạm. |
| [backend/tests/integration/test_entities.py](../backend/tests/integration/test_entities.py) | Fixture client, helper find_sword(client, table_name); tests API trên PostgreSQL thật. Cần TEST_POSTGRES=1. |
| [backend/tests/integration/test_storage.py](../backend/tests/integration/test_storage.py) | Fixture engine; kiểm tra kết nối với event loop mặc định; tests dùng engine/dataset kiểm tra upsert, JSONB, FK và rollback. Cần TEST_POSTGRES=1. |
| [backend/tests/unit/test_entities_api.py](../backend/tests/unit/test_entities_api.py) | Tests 422/503; dùng query từ parametrize và monkeypatch mô phỏng lỗi kết nối. |
| [backend/tests/unit/test_ingest.py](../backend/tests/unit/test_ingest.py) | Tests validation CSV; nhận dataset và các giá trị từ parametrize. |
| [backend/app/ingest/indexer.py](../backend/app/ingest/indexer.py) | index_vectors(limit) đọc snapshot PostgreSQL, bỏ qua chunk không đổi, encode và upsert Qdrant; trả thống kê. Xem mục 4.1. |
| [backend/app/rag/embeddings.py](../backend/app/rag/embeddings.py) | embedding_config/embedding_id mô tả cấu hình; get_model(allow_download) nạp Qwen dùng chung; encode(texts, query, allow_download) kiểm tra token và trả vector chuẩn hóa. |
| [backend/app/rag/search_query.py](../backend/app/rag/search_query.py) | Import lại normalize/intent_text/contains_name/term_pattern từ app/text.py; parse_query(query, candidates) trả SearchQuery gồm names/level/infusion/warnings; không gọi database hoặc model. |
| [backend/app/rag/entity_resolution.py](../backend/app/rag/entity_resolution.py) | alias_tokens() lấy từ tên; is_service_query() nhận dấu hiệu ý định (dùng intent_text() của app/text.py); resolve_entities() trả các EntityMatch; expand_query() mở rộng tên cho parser. Xử lý trong bộ nhớ, không gọi database hoặc LLM. |
| [backend/app/rag/query_intent.py](../backend/app/rag/query_intent.py) | LearningTopic mô tả nhóm phép; learning_topic(query) nhận ý học/dạy và một nhóm Pyromancy/Sorcery/Miracles bằng thuật ngữ, không chứa tên NPC; section_priority(query, level, infusion) chọn thứ tự section (dịch vụ/lore/chỉ số/chung) cho find_named_chunks; LOCATION_SECTIONS dùng cho aspect location của tool. |
| [backend/app/rag/evidence.py](../backend/app/rag/evidence.py) | B5: gather_evidence() chạy planner (savepoint, lỗi thì dùng pipeline), gộp bằng chứng (tối đa 12) và dựng bảng chỉ số theo (table, entity_id); check_answer() lấy tên nhiều chữ trong câu trả lời rồi gọi drop_unsupported(). Không gọi LLM. |
| [backend/app/rag/stats.py](../backend/app/rag/stats.py) | Bảng chỉ số (B3a): ATTRIBUTES khai báo (khóa facts, nhãn) theo loại; stat_row(table, data) và stat_rows(facts) dựng dòng {entity, table, level, infusion, attributes, source_url}. Thuần, không gọi database/LLM. |
| [backend/app/text.py](../backend/app/text.py) | normalize(value), intent_text(query) bỏ dấu tiếng Việt, term_pattern/contains_name khớp theo ranh giới từ. Không import module nào của dự án, nên cả RAG lẫn storage dùng chung được. |
| [backend/app/rag/retriever.py](../backend/app/rag/retriever.py) | retrieve() chọn luồng SQL chính xác hoặc kết hợp; correct_typo_name() sửa tên gõ sai trong câu hỏi biến thể hoặc hỏi chỉ số; drop_infusion_word() bỏ infusion giả với đối tượng không có biến thể; semantic_items() lấy bằng chứng vector (bỏ UPGRADE_TABLES khỏi truy vấn Qdrant), format_item() tạo item, merge_results() bỏ trùng và gộp thứ hạng. Xem mục 4.2. |
| [backend/app/storage/qdrant/collections.py](../backend/app/storage/qdrant/collections.py) | VectorStoreError; ensure_collection(client, create=False) kiểm tra cấu hình, chỉ tạo collection nếu create=True và chưa có. |
| [backend/app/storage/qdrant/vector_store.py](../backend/app/storage/qdrant/vector_store.py) | point_id/content_hash là helper; pending_chunks tìm hàng cần index; upsert_vectors ghi point; search_vectors truy vấn theo embedding_id và danh mục, loại các bảng trong exclude_tables bằng must_not trước khi lấy top limit. |
| [backend/scripts/evaluate.py](../backend/scripts/evaluate.py) | main() nhận --cases (và --agentic: chấm bằng chứng gộp pipeline + planner như /api/chat), gọi evaluate(cases_path); check_case(case, items) kiểm tra tên, biến thể, facts, nguồn, trả rỗng hoặc đủ mọi đối tượng (`expect_all_entities`); dùng cho bộ 40 câu cũ và bộ mở rộng retrieval_queries_extended.json; chỉ đọc dữ liệu. |
| [backend/scripts/evaluate_chat.py](../backend/scripts/evaluate_chat.py) | main() nhận --cases/--only, gọi evaluate(); run_case() gọi answer_question() với Gemini thật và thử lại khi 429/503/504; check_case(case, response) chấm answer/clarify/insufficient trên chat_cases.json; trường tùy chọn `expect_all_entities` (nguồn có mọi đối tượng), `mode` (ví dụ agentic), `expect_stats` (có bảng chỉ số). Tốn hạn mức Gemini. |
| [backend/scripts/check_gpu.py](../backend/scripts/check_gpu.py) | main() kiểm tra CUDA, encode một câu hỏi từ cache và in thiết bị/số chiều/embedding_id; không đọc hoặc ghi database. |
| [backend/scripts/index_vectors.py](../backend/scripts/index_vectors.py) | main() nhận --limit, gọi index_vectors(limit), in thống kê rồi đóng Qdrant client. |
| [backend/app/api/routes/search.py](../backend/app/api/routes/search.py) | search(query, limit, table_name, connection, client) do FastAPI gọi cho GET /api/search; gọi retrieve, trả kết quả hoặc lỗi 422/503 an toàn. |
| [backend/app/api/routes/chat.py](../backend/app/api/routes/chat.py) | chat(request, http_request, connection, client) ghi câu hỏi cho log, gọi answer_question() kèm history, khai báo response_model và chuyển lỗi Gemini/tra cứu thành HTTP. Xem mục 5. |
| [backend/app/api/errors.py](../backend/app/api/errors.py) | RETRIEVAL_ERRORS: nhóm lỗi hạ tầng tra cứu (embedding, Qdrant, mạng) dùng chung cho /api/search và /api/chat, trả 503 không lộ chi tiết. |
| [backend/app/api/schemas/chat.py](../backend/app/api/schemas/chat.py) | ChatRequest kiểm tra query/limit/bảng/history (tối đa MAX_HISTORY_TURNS=2 HistoryTurn gồm question/answer) và có ví dụ Swagger chỉ query; ChatResponse mô tả answer/sources/trạng thái và needs_clarification/options; ClarificationOption có name/table_name. |
| [backend/app/api/schemas/source.py](../backend/app/api/schemas/source.py) | Source giữ ID tham chiếu, khóa dữ liệu, URL và văn bản bằng chứng; URL lấy từ dữ liệu đã tra cứu. |
| [backend/app/services/chat_service.py](../backend/app/services/chat_service.py) | answer_question() trả lời cố định câu hỏi tên (identity_answer), dùng retrieve_with_history() để tra câu tiếp nối bằng câu hỏi trước, gọi gather_evidence() (planner cho câu phức, bảng chỉ số), tạo evidence kèm stats, gọi generate() đúng 1 lần, lược câu không có nguồn với câu agentic (_checked), chọn nguồn và trả ChatResponse có stats; recent_history() giữ 2 lượt và cắt đáp án dài; không lưu chat. |
| [backend/app/rag/generator.py](../backend/app/rag/generator.py) | request_json(system_prompt, payload, response_model) gọi REST với timeout, phân loại lỗi, schema và model dự phòng; generate(query, evidence, history=, follow_up_of=) cấp prompt và GeneratedAnswer cho lượt viết đáp án duy nhất, bỏ trường rỗng khỏi payload. |
| [backend/app/rag/citations.py](../backend/app/rag/citations.py) | select_sources() đối chiếu citations với ID đã cấp và ký hiệu nếu có; format_answer() chuẩn hóa/thêm ký hiệu nguồn. Không kiểm chứng ngữ nghĩa từng phát biểu. |
| [backend/tests/unit/test_embeddings.py](../backend/tests/unit/test_embeddings.py) | Kiểm tra instruction query/document, chuỗi trống, giới hạn token, vector lỗi và nhận diện phiên bản; dùng model giả, không tải trọng số. |
| [backend/tests/unit/test_vector_store.py](../backend/tests/unit/test_vector_store.py) | Qdrant in-memory: UUID ổn định, upsert không trùng, skip theo hash, chống nhầm model, lọc danh mục, loại bảng trước khi lấy top, retriever bỏ bảng nâng cấp trừ khi được yêu cầu và bỏ vector lỗi thời. |
| [backend/tests/unit/test_search_api.py](../backend/tests/unit/test_search_api.py) | Kiểm tra tham số, truyền query đã trim và phản hồi lỗi 503 không lộ chi tiết; dependency được thay trong test. |
| [backend/tests/unit/test_search_query.py](../backend/tests/unit/test_search_query.py) | Kiểm tra nhận diện tên, cấp, infusion và yêu cầu mơ hồ; dùng chuỗi và danh sách tên trong bộ nhớ. |
| [backend/tests/unit/test_entity_resolution.py](../backend/tests/unit/test_entity_resolution.py) | Tên ngắn nhiều NPC, giới hạn từ gọi chung, danh tính trùng ở bảng phụ, loại đối tượng, ý định dịch vụ và trường hợp còn nhiều ứng viên; không dùng model. |
| [backend/tests/unit/test_query_intent.py](../backend/tests/unit/test_query_intent.py) | Kiểm tra cách gọi phép tiếng Việt/Anh và ý học/dạy; không gán nhóm phép cho câu thông số, câu chưa rõ hoặc nhiều nhóm; section_priority theo dịch vụ/lore/chỉ số/cấp. |
| [backend/tests/unit/test_architecture.py](../backend/tests/unit/test_architecture.py) | Đọc import bằng ast (không chạy code): app/text.py không phụ thuộc dự án; storage không import rag/services/api (trừ nợ K2 của Qdrant, ghi rõ); rag không import services. |
| [backend/tests/unit/test_retriever.py](../backend/tests/unit/test_retriever.py) | Kiểm tra chọn nhánh SQL, không gọi embedding với biến thể rõ ràng, gộp kết quả và bỏ vector lỗi thời, sửa tên gõ sai chỉ với câu hỏi biến thể, bỏ infusion giả với NPC nhưng giữ với vũ khí; mô phỏng các phụ thuộc (fixture autouse tắt khớp mờ mặc định). |
| [backend/tests/unit/test_evaluate.py](../backend/tests/unit/test_evaluate.py) | Truyền case/items tự tạo vào check_case(); kiểm tra không chấm nhầm cấp, thông số, danh sách kết quả lẫn biến thể, hoặc câu nhiều đối tượng chỉ có bằng chứng cho một. Xem mục 4.3. |
| [backend/tests/unit/test_generator.py](../backend/tests/unit/test_generator.py) | MockTransport giả HTTP Gemini, kiểm tra JSON, key/header, store=false, lỗi provider, timeout và phản hồi không hợp lệ; không dùng key thật. |
| [backend/tests/unit/test_chat.py](../backend/tests/unit/test_chat.py) | Mô phỏng retrieve/generate để kiểm tra nguồn, giới hạn ngữ cảnh, thiếu bằng chứng, ID trích dẫn sai, mỗi câu gọi Gemini đúng một lần, hỏi lại từ lượt viết đáp án, câu hỏi tên "Ashen Wan", câu tiếp nối dùng 2 lượt trước; câu agentic: `stats` gửi Gemini và trả trong response, lược câu có số không có nguồn (kèm ghi chú), lược hết thì báo thiếu bằng chứng, số chỉ có trong bảng chỉ số vẫn được tính là có nguồn. |
| [backend/tests/unit/test_middleware.py](../backend/tests/unit/test_middleware.py) | Kiểm tra dòng log truy cập: địa chỉ khách, mã khách, mã trả về, câu hỏi cắt ngắn, lỗi 500 và header không chèn được dòng log giả. |
| [backend/tests/unit/test_evaluate_chat.py](../backend/tests/unit/test_evaluate_chat.py) | Kiểm tra check_case() của evaluate_chat (gồm câu so sánh thiếu nguồn một đối tượng, sai mode, thiếu bảng chỉ số), cách thử lại lỗi tạm thời và định dạng chat_cases.json; không gọi Gemini thật. |
| [backend/tests/unit/test_chat_route.py](../backend/tests/unit/test_chat_route.py) | TestClient kiểm tra POST /api/chat, validation/OpenAPI, truyền history và giới hạn 2 lượt, mã lỗi; không kết nối database/Gemini. |
| [backend/tests/integration/test_retrieval.py](../backend/tests/integration/test_retrieval.py) | TEST_POSTGRES=1: tra biến thể/facts, cảnh báo, lọc bảng và khớp tên gõ sai bằng pg_trgm (cần đã `make migrate`) trên PostgreSQL thật trong transaction chỉ đọc; không chạy model/Qdrant. Xem mục 4.3. |
| [backend/tests/integration/test_vectors.py](../backend/tests/integration/test_vectors.py) | TEST_QDRANT=1: dùng PostgreSQL/Qdrant thật, index hai lần với embedding giả; chỉ xóa collection thử có tên riêng. |
| [backend/app/rag/agent/tools.py](../backend/app/rag/agent/tools.py) | Lớp tool cho agent (B1): EvidenceStore lưu bằng chứng theo chunk_id và trả bản rút gọn; ToolContext giữ connection/client/evidence; 9 tool resolve_entity, get_entity_info (aspect general/lore/stats/service/location), list_variants, get_variant_stats, find_teachers, search_text, rank_variants, related_entities, find_mentions; run_tool(ctx, name, arguments) gọi theo tên, lỗi tham số trả {"error": ...}. Chưa gọi LLM. Xem mục 7. |
| [backend/tests/unit/test_agent_tools.py](../backend/tests/unit/test_agent_tools.py) | EvidenceStore bỏ trùng/rút gọn, tool lạ và tham số sai, cấp `10` → `+10`, biến thể không có không bị thay, nhóm cấp theo infusion, giá trị không hợp lệ, thứ tự khớp tên; mô phỏng repository. |
| [backend/tests/integration/test_agent_tools.py](../backend/tests/integration/test_agent_tools.py) | TEST_POSTGRES=1: các tool trên PostgreSQL thật — khớp tên Claymore/claymore/Rosaria/Claymor, Claymore Heavy +10 = 255, +99 trả rỗng, xếp hạng giảm dần, Karla và Cornyx. |
| [backend/app/rag/agent/planner.py](../backend/app/rag/agent/planner.py) | Planner bằng code (B3b): recognized_names (tên đầy đủ + tên ngắn NPC, K5); make_plan(ctx, query) → Plan(reason, names, steps, evidence) hoặc None; kế hoạch _entities/_ranking/_multi_step theo lý do router; combined_evidence(plan, pipeline_items) gộp planner trước, pipeline sau. 0 request LLM. |
| [backend/tests/unit/test_agent_planner.py](../backend/tests/unit/test_agent_planner.py) | Đọc chỉ số/cấp/infusion/bảng khi xếp hạng (gồm bẫy "Tôi" ≠ Dark), tra từng đối tượng và biến thể, câu đơn không gọi tool, không có bằng chứng → None, K5, gộp bằng chứng; tool được thay bằng hàm giả. |
| [backend/tests/integration/test_agent_planner.py](../backend/tests/integration/test_agent_planner.py) | TEST_POSTGRES=1: Karla+Cornyx, hai vũ khí Heavy +10, Moonlight Greatsword → Soul of Consumed Oceiros → boss Oceiros (có location), người dạy pyromancy → vị trí, xếp hạng giảm dần, câu đơn → None. |
| [backend/app/rag/agent/router.py](../backend/app/rag/agent/router.py) | Router (B2): route(query, entity_names) trả Route(use_agent, reason) — multiple_entities (≥2 tên và có từ nối), comparison, multi_step, ranking hoặc simple; escalate(retrieval) nâng lên agent khi pipeline không có bằng chứng hoặc từ chối vì nhiều biến thể. Chỉ rule. |
| [backend/app/rag/agent/validator.py](../backend/app/rag/agent/validator.py) | Validator (B4): validate_answer(answer, cited_ids, evidence, question, known_names) trả Validation(ok, problems) — phải trích dẫn, chunk_id có thật, số liệu và tên nằm trong chunk đã trích; number_values đọc cả 9,5 và 10.000. Chỉ code. |
| [backend/tests/unit/test_stats.py](../backend/tests/unit/test_stats.py) | Dòng chỉ số đủ 5 hệ sát thương theo thứ tự, scaling kèm % khi có, bỏ giá trị rỗng, loại không có thuộc tính không ra dòng, bỏ trùng bản ghi; dữ liệu mẫu lấy từ facts thật. |
| [backend/tests/integration/test_stats_facts.py](../backend/tests/integration/test_stats_facts.py) | TEST_POSTGRES=1: retriever → get_facts → stat_rows cho câu biến thể và câu chỉ số thiếu cấp; mỗi loại (vũ khí, giáp, nhẫn, phép, khiên nâng cấp, boss) khớp khóa facts thật. |
| [backend/tests/unit/test_agent_router.py](../backend/tests/unit/test_agent_router.py) | Câu phức đi agent kèm lý do; câu đơn ở pipeline, gồm bẫy bỏ dấu (hồn/hơn, rơi/rồi) và hai tên không có từ nối; escalate. |
| [backend/tests/unit/test_agent_validator.py](../backend/tests/unit/test_agent_validator.py) | Câu trả lời đúng bằng chứng thì đạt; thiếu/sai trích dẫn, số lấy từ chunk không được trích, tên không có trong bằng chứng thì báo lỗi cụ thể; số từ câu hỏi được phép; drop_unsupported chỉ bỏ câu sai, giữ xuống dòng. |
| [backend/tests/integration/test_evidence.py](../backend/tests/integration/test_evidence.py) | gather_evidence trên PostgreSQL thật: câu so sánh có dòng chỉ số cho từng biến thể, câu đơn vẫn có bảng, cờ tắt không chạy planner, planner lỗi thì dùng pipeline và transaction còn dùng được. |

</details>

<a id="frontend"></a>

## 6. Giao diện chat React

Đọc `web/index.html` → `web/src/main.tsx` → `App.tsx` → `pages/ChatPage.tsx`. Trang dùng `useChat()` quản lý request và truyền callback cho các component. Luồng gửi: `MessageInput.submit()` → `ChatPage.send()` → `useChat.send()` → `api/chat.ts: askQuestion()` → `api/client.ts: apiRequest()` → backend `/api/chat`.

Sơ đồ nhánh đầy đủ có dấu `←`, vai trò từng file, luồng tham số và lệnh chạy nằm trong [frontend.md](frontend.md#đọc-file-theo-import-và-hàm-gọi). Phần này dùng đường dẫn từ `web/`, khác với các cây backend ở trên.

<a id="agent-tools"></a>

## 7. Agentic RAG — lớp tool (B1)

Đã nối vào `/api/chat` qua [evidence.py](../backend/app/rag/evidence.py) (B5, sơ đồ cuối mục); trạng thái từng bước nằm trong [roadmap.md](roadmap.md#phần-b--agentic-rag-đúng-1-request-llm-mỗi-câu).

```text
app/rag/agent/tools.py
├── run_tool(ctx, name, arguments)           ← Model chọn tool bằng tên; kiểm tra tham số rồi gọi
│   └── TOOLS[name](ctx, **arguments)
├── resolve_entity / get_entity_info / list_variants / get_variant_stats / find_teachers / rank_variants
│   └── app/storage/postgres/repositories.py ← Dùng lại SQL sẵn có (+ find_entity_tables, rank_upgrade_facts)
├── search_text
│   └── app/rag/retriever.py [semantic_items] ← Vector, đã bỏ dòng nâng cấp
└── EvidenceStore.add(items)                 ← Lưu theo chunk_id, trả bản rút gọn cho model
```

**Đường đọc:** `run_tool()` → một tool, ví dụ `get_variant_stats()` → `_level()` chuẩn hóa cấp và `_canonical()` chuẩn hóa tên → `find_named_chunks()` → `_evidence()` → `EvidenceStore.add()` → `summarize()`. Tool trả dict JSON được (`found`, `evidence`, `warning`/`error`) vì sau này sẽ gửi lại cho Gemini dưới dạng kết quả function call.

Đọc test: [unit/test_agent_tools.py](../backend/tests/unit/test_agent_tools.py) (không cần database) → [integration/test_agent_tools.py](../backend/tests/integration/test_agent_tools.py) (`TEST_POSTGRES=1`).

**Router và validator (B2, B4)** — hàm thuần, không gọi database hay LLM; planner dùng router, chat_service dùng validator sau request Gemini duy nhất:

```text
Câu hỏi + tên đã nhận diện
└── app/rag/agent/router.py: route(query, entity_names)      ← Route(use_agent, reason)
    ├── app/text.py: normalize / intent_text                 ← Tiếng Việt khớp có dấu, tiếng Anh khớp không dấu
    └── escalate(retrieval)                                  ← Sau pipeline cũ: rỗng/từ chối → thử agent một lần

Câu trả lời của agent
└── app/rag/agent/validator.py: validate_answer(...)          ← Validation(ok, problems)
    ├── chunk_id trích dẫn ⊂ EvidenceStore.items
    ├── numbers_in(answer) ⊂ numbers_in(chunk đã trích + câu hỏi)
    └── tên trong known_names nhắc ở câu trả lời ⊂ chunk đã trích
└── drop_unsupported(...)                                     ← B4b: tách câu, bỏ câu có lỗi số/tên → (còn lại, số câu bỏ)
```

**Bảng chỉ số (B3a)** — số liệu dựng bằng code, không qua LLM:

```text
Bằng chứng (items có table_name, entity_id)
└── app/storage/postgres/repositories.py: get_facts(connection, keys)   ← facts.data theo đúng thứ tự bằng chứng
    └── app/rag/stats.py: stat_rows(facts)                               ← mỗi bản ghi một dòng
        └── stat_row(table, data)                                        ← ATTRIBUTES[table]: (khóa, nhãn) → giá trị, kèm source_url
```

**Planner (B3b)** — code chọn và chạy tool, 0 request LLM:

```text
app/rag/agent/planner.py: make_plan(ctx, query)
├── recognized_names(connection, query)        ← tên đầy đủ (find_query_names + parse_query) + tên ngắn NPC (K5)
├── router.route(query, names)                 ← simple → None (pipeline hiện tại)
└── PLANS[reason](ctx, plan, query)            ← mỗi lời gọi tool qua _call() → run_tool() và ghi trace
    ├── _entities    → get_variant_stats mọi đối tượng trước, rồi get_entity_info (2 đoạn khi câu nêu cấp/infusion)
    ├── _ranking     → rank_variants (chỉ số/cấp/infusion/bảng đọc từ câu)
    └── _multi_step  → get_entity_info → related_entities → find_mentions → get_entity_info(aspect=location)
combined_evidence(plan, pipeline_items)        ← bằng chứng planner trước, pipeline sau, bỏ trùng
```

**Nối vào chat (B5)** — vẫn đúng 1 request Gemini:

```text
app/services/chat_service.py: answer_question()
├── retrieve_with_history()                                   ← pipeline hiện tại
├── app/rag/evidence.py: gather_evidence(..., agentic)        ← Gathered(items, stats, agentic, steps)
│   ├── _plan() → planner.make_plan()                         ← trong savepoint; lỗi → None, dùng pipeline
│   ├── planner.combined_evidence()[:12]
│   └── evidence_stats() → get_facts() → stats.stat_row()     ← {(table, entity_id): dòng chỉ số}, tối đa 10
├── build_sources(items, stats)                               ← evidence gửi Gemini có thêm "stats"
├── generator.generate()                                      ← request Gemini duy nhất
└── _checked() → evidence.check_answer()                      ← chỉ câu agentic
    └── validator.drop_unsupported()                          ← bỏ từng câu có số/tên không có nguồn (B4b)
```

Trace planner (lý do, tên, tool đã chạy, số bằng chứng, thời gian) ghi bằng `logger.info` — xem `make logs-api`. Tắt bằng `AGENTIC_CHAT=false` trong `.env` rồi `make backend`.

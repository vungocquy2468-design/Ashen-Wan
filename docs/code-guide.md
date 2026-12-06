# Cây nhánh đọc các file theo import

**Log thao tác, số câu hỏi, lọc tài khoản, bỏ cột role — 05/12/2026, nhánh `codex/admin-audit-usage`:** admin xem lịch sử khóa/mở chat (ai, lúc nào, lý do), số câu hỏi hôm nay/7 ngày của từng tài khoản (chỉ đếm, không lưu nội dung), lọc theo tên/nhà cung cấp/quyền chat; bỏ cột users.role không dùng, quyền admin chỉ từ ADMIN_DISCORD_IDS. [Chi tiết](admin-account-access.md#log-thao-tác-số-câu-hỏi-lọc-và-bỏ-cột-role--05122026).

**Chế độ khách — 05/12/2026, nhánh `codex/guest-chat`:** `GUEST_CHAT_ENABLED=true` thêm lại nút "Vào với tư cách khách": chat không cần đăng nhập, dành cho máy vào bằng IP Wi-Fi/Radmin (Google/Discord không nhận redirect IP). Tắt cờ (mặc định) thì chat vẫn bắt buộc đăng nhập. [Chi tiết](admin-account-access.md#chế-độ-khách). Hạn mức khách: `api/client_ip.py` → `services/guest_quota.py` → `storage/redis/rate_limit.py` ([thiết kế](guest-quota.md)).

**Quyền chat và quản lý tài khoản — 05/12/2026, nhánh `codex/admin-account-access`:** bỏ Dùng thử, chat yêu cầu đăng nhập; chỉ admin xem danh sách tài khoản và khóa/mở quyền chat. Trạng thái lưu trong `users.chat_blocked`, kiểm lại mỗi request, không mất khi login lại. [Hợp đồng, API và kiểm chứng](admin-account-access.md). Các đợt mô tả trước thay đổi này bên dưới là lịch sử; không tiếp tục trial/quota/thống kê hoặc mở rộng quyền quản trị cũ.

**Phân quyền admin Discord (05/12):** `api/dependencies.py` có `get_current_user`/`require_admin`, dùng `auth_service.current_user` và provider/ID do `accounts.session_user` đọc từ DB. `config.py` kiểm `ADMIN_DISCORD_IDS`; service tính role theo allowlist rồi loại provider/ID khỏi đầu ra. `models.py` chỉ đổi comment, không đổi schema/migration. [Hợp đồng và kiểm thử](discord-admin.md).

**Đọc luồng đăng nhập Google/Discord (05/12):** `App.tsx` → `api/auth.ts` → `api/routes/auth.py` → `services/auth_service.py` → `services/google_oauth.py` hoặc `services/discord_oauth.py` / `storage/postgres/accounts.py` / `storage/redis/oauth_state.py`. `models.py` và migration users/sessions đã có, không sửa lại. [Cấu hình, API và kiểm chứng](google-login.md).

**Bắt đầu lại khi thiếu bằng chứng (04/12/2026):** service cho chạy lại từ lượt 1 đúng một lần khi không có thông tin hoặc nguồn hợp lệ. Mỗi lần tối đa ba lượt; tổng tối đa sáu lượt/câu hỏi. Hai lần vẫn thiếu thì trả thông báo cố định và đề nghị làm rõ, không hiển thị đáp án model chưa kiểm. Direct/clarify và lỗi API không kích hoạt bắt đầu lại. Prompt giữ nguyên. [Hợp đồng và kiểm thử](chat-restart.md).

**Chuyển OpenAI ngày 04/12/2026:** backend hiện gọi Responses API với gpt-6-luna/low, trần output 16.384 token/lượt, tối đa ba lượt mỗi lần chạy và một retry HTTP trong lượt; không model dự phòng. Prompt giữ nguyên. Xem [cấu hình, retry, usage và kiểm chứng](openai-migration.md). Các báo cáo/số đo trước ngày chuyển là lịch sử nhà cung cấp cũ, không phải kết quả OpenAI mới.

Chưa biết backend gồm những phần nào thì đọc [sơ đồ tổng quan trong README](../README.md#architecture) trước.

**Chọn một công việc, bắt đầu từ file ở gốc rồi đọc từng nhánh con.** Mỗi nhánh con là file được file cha import; phần trong `[ngoặc vuông]` ghi tên được lấy sang, còn `←` bên phải giải thích vai trò của file. Các nhánh mô tả quan hệ import, không phải thứ tự các hàm chạy.

Đường dẫn trong sơ đồ tính từ `backend/`. Đọc xong file con, quay về file cha tìm chỗ sử dụng tên vừa import. Khi gặp lại file đã đọc, dùng lại ghi chú.

- [1. Khởi động API và kiểm tra kết nối](#api)
- [2. Nhập CSV vào PostgreSQL](#ingest)
- [3. Tìm tên và xem chi tiết](#lookup)
- [4. Embedding, index Qdrant và tra cứu kết hợp](#vectors)
- [4.3. Đánh giá 40 câu và phân biệt các file kiểm thử](#43-đọc-phần-kiểm-tra)
- [5. Hỏi đáp một lượt bằng OpenAI](#chat)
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
│   └── app/api/routes/chat.py [chat]                    ← API hỏi đáp một lượt bằng OpenAI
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

**Ảnh bổ sung (02/12/2026, bước 1–7):** collect_images.py → ingest/media.py thu/duyệt; import_images.py → ingest/media_import.py → storage/postgres/media.py nhập metadata. GET /api/media/{image_id} → media_service.py → storage kiểm approved/path/hash. Sau check_answer, chat_service.py gọi services/answer_images.py → lookup canonical/parent + read_image, gộp image_id/source_ids và dựng schemas/image.py:AnswerImage. ChatResponse kiểm quan hệ với sources; Redis serialize/validate toàn metadata. Web api/chat.ts kiểm images (kể cả credit) và chuẩn hóa trường vắng thành []; MessageList → AnswerImages.tsx map toàn bộ images vào gallery, không có state/nút mở rộng; giữ dialog native và lazy loading. Theo yêu cầu 02/12/2026, caption nối trực tiếp link nguồn, dòng credit không render; metadata vẫn giữ. Request không cần Pillow, không gọi model thêm. [Hợp đồng](answer-images.md), [dữ liệu/lệnh](../data/media/README.md), [kiểm chứng UI](chat-gallery-evaluation.json).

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

Đọc `retrieve()` theo thứ tự: `find_query_names(connection, query, table_name)` lấy tên đầy đủ đang có trong câu → `parse_query(query, names)` trả SearchQuery. Nếu chưa nhận ra tên hoặc câu hỏi nói về dịch vụ, gọi `find_alias_candidates(connection, alias_tokens(query), table_name)` rồi `resolve_entities(query, candidates)`. Nhiều lựa chọn thì lấy bằng chứng cho tối đa 3 đối tượng (NPC trước) bằng `find_named_chunks()`, xen kẽ bằng `interleave()` và kèm cảnh báo `Ambiguous name`; không hỏi lại. Một lựa chọn thì `expand_query(query, match)` chỉ mở rộng tên cho parser. Sau đó hai bước sửa SearchQuery: `correct_typo_name()` — câu hỏi biến thể (có +N, từ infusion hoặc hỏi chỉ số như "sát thương", "stats") mà chưa nhận ra thực thể thật thì gọi `find_similar_name()` (pg_trgm) để sửa tên gõ sai, ví dụ `Claymor Heavy +10` → Claymore; `drop_infusion_word()` — câu không có cấp mà đối tượng không có biến thể nâng cấp nào thì bỏ infusion, ví dụ "dark" trong `Karla dark sorceries`. Câu hỏi thông số thiếu cấp/infusion dùng `pick_variants()` để lấy biến thể có thật thay vì hỏi lại. Dùng tên/cấp/infusion đã nhận để gọi `find_named_chunks(...)`. Có cấp/infusion cụ thể thì trả SQL trực tiếp; không có đúng biến thể thì trả rỗng/cảnh báo. Nhánh này không nạp model. Câu hỏi gốc được giữ cho OpenAI; riêng nhánh tìm người dạy dưới đây có bổ sung từ khóa cho embedding.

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

`learning_topic()` trả LearningTopic có name, stem và pattern; khi câu thiếu hoặc có nhiều nhóm rõ ràng thì trả None và dùng luồng cũ. Nhánh này không đổi model/revision hoặc vector tài liệu. Query gốc vẫn được chat_service gửi OpenAI. Bộ lọc table_name khác npcs được giữ. Kiểm thử thuật ngữ trong [test_query_intent.py](../backend/tests/unit/test_query_intent.py), kiểm thử PostgreSQL thật nằm trong test_retrieval.py.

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

## 5. Hỏi đáp bằng agent OpenAI

`storage/postgres/repositories.py:find_entity_chunks()` dùng `row_number()` chia theo nhóm section cấp đầu khi agent yêu cầu nhiều nhóm, rồi xếp theo số thứ tự trong nhóm và thứ tự nhóm được yêu cầu trước khi LIMIT. Vẫn một truy vấn SELECT, giữ thứ tự chunk trong nhóm và không trả cột xếp hạng nội bộ. Không có/một nhóm thì `row_number()` chia theo bảng (một chunk mỗi bảng trước chunk thứ hai), nên lọc một bảng vẫn giữ thứ tự cũ. Khóa sắp trong nhóm thêm `ng` (số) và `variant` sau unit_index/unit_part/chunk_index, vì mọi dòng `*_stats` đều có unit_index 0. Prompt hướng dẫn câu hỏi dịch vụ/giảng dạy/điều kiện NPC lấy general_information ngay lượt đầu; không thêm router hoặc phân loại ý định ở server. [Báo cáo trước/sau](chat-section-coverage-evaluation.json) phân biệt độ phủ xác định với biến động chọn công cụ của OpenAI. Tham khảo [SQLAlchemy 2.1 window functions](https://docs.sqlalchemy.org/en/21/tutorial/data_select.html#using-window-functions) và [PostgreSQL 18](https://www.postgresql.org/docs/18/tutorial-window.html).

Điểm vào là `POST /api/chat`; FastAPI gọi hàm `chat()` trong route. Đọc request/response trong [schemas/chat.py](../backend/app/api/schemas/chat.py) trước để biết dữ liệu đi vào và đi ra.

```text
app/api/routes/chat.py [chat]                          ← Nhận ChatRequest, chuyển lỗi thành HTTP an toàn
├── app/middleware.py [note_query]                      ← Ghi câu hỏi vào dòng log truy cập
├── app/api/dependencies.py [get_connection]            ← FastAPI cấp kết nối PostgreSQL chỉ đọc
├── app/storage/qdrant/client.py [get_client]           ← FastAPI cấp client Qdrant
└── app/services/chat_service.py [answer_question]      ← Giao câu hỏi cho agent, dựng ChatResponse
    ├── recent_history()                                ← Tối đa 2 lượt trước, cắt đáp án dài
    ├── app/rag/agent/loop.py [run_agent]               ← Vòng lặp agent, ngân sách AGENT_MAX_ROUNDS
    │   ├── system_prompt()                             ← prompts/agent.md + danh mục đọc từ DB một lần
    │   ├── app/rag/generator.py [call_agent]           ← 1 request/lượt, tool_choice required/forced function, một retry HTTP
    │   └── app/rag/agent/tools.py [run_tool]           ← Chạy công cụ agent gọi, trong savepoint
    │       └── app/storage/postgres/repositories.py, app/storage/qdrant/vector_store.py
    ├── app/rag/agent/answer.py [check_answer]          ← Đối chiếu đoạn trích, đánh số lại [n], chọn dòng chỉ số
    └── app/api/schemas/chat.py [ChatResponse], source.py [Source]
```

Luồng gọi và tham số:

1. `chat(request, http_request, connection, client)` lấy `query`, `limit`, `table_name`, `history`; Pydantic đã kiểm tra và bỏ khoảng trắng đầu/cuối. `note_query()` ghi câu hỏi cho dòng log.
2. Route mở phép đo riêng cho request và gọi `answer_question(..., history=..., use_cache=...)`. Service rút gọn history và gọi `chat_cache.answer_cached()`: hit thì trả response đã kiểm; miss/bypass thì `_generate_answer()` tạo `ToolContext` và gọi `run_agent()` như bên dưới. Xem [cache và đo hiệu năng](chat-performance.md).
3. `run_agent()` gửi `user_input` (JSON gồm `question`, `history` nếu có). Mỗi lượt gọi `call_agent(prompt, inputs, DECLARATIONS, allowed)`; lượt cuối `allowed=["final_answer"]`. Step OpenAI trả về (thought, function_call) được nối nguyên văn vào `inputs`.
4. Mỗi `function_call` (tối đa `max_calls` mỗi lượt) đi qua `run_tool(ctx, name, arguments)`: Pydantic kiểm tham số, công cụ chạy trong `connection.begin_nested()`; lỗi trả `{"error": ...}`. Kết quả gửi lại dạng `function_result` kèm `turns_left`. Bằng chứng lưu trong `ctx.evidence`; OpenAI thấy preview 400 ký tự và `source_text` tối đa 8.000 ký tự để dịch toàn văn (mỗi chunk chỉ thêm toàn văn một lần vào lịch sử).
5. Gặp `final_answer` thì dừng, trả `AgentRun(final, evidence, requests, steps)`. Không có lời gọi nào, hoặc `final_answer` sai schema → `OpenAIError` (502). Hai nhánh này ghi agent_output_error với reason/trace/lượt/model; lỗi schema chỉ ghi tối đa 20 field/type đã lọc và tổng số lỗi. generator._post giữ last_model trong ChatMetrics để nhận đúng model fallback; event không giữ nguyên đầu ra. [Cách đọc](chat-performance.md#chẩn-đoán-lỗi-đầu-ra-502--bước-1-02122026).
6. Service xử lý theo `final.status`: `direct` trả nguyên câu; `clarify` trả câu hỏi lại; `insufficient` trả câu của agent với `insufficient_evidence=true`; `answer` gọi `check_answer(final, evidence)` rồi dựng `Source` (id từ 1, text tối đa 8.000 ký tự) và `stats`. Không còn nguồn hợp lệ thì trả `UNVERIFIED` ("Không xác minh được nguồn…") với `unverified=true`, để phân biệt lỗi trích dẫn với dữ liệu thật sự thiếu.
7. Service trả `ChatResponse` (kèm `stats`, `requests`, `steps`, `http_requests`, `cache_hit`), lưu cache đáp án đủ điều kiện bằng `storage/redis/cache.py`. Cache hit đặt bộ đếm về 0 và `steps=[]`. Không lưu lịch sử hội thoại như một kho memory; không sửa dữ liệu game.
8. Route chat lưu `answer.requests` vào `http_request.state.agent_requests`. `log_requests()` trong [middleware.py](../backend/app/middleware.py) in `requests=N` ngay trên dòng HTTP/câu hỏi của terminal (`make dev`, `make logs-api`); khi có câu hỏi nhưng lỗi trước kết quả đếm thì hiện `requests=?`. Trạng thái này thuộc từng request, không dùng bộ đếm chung. `loop.py` vẫn ghi `Agent finished requests=… steps=…` ở mức INFO và trích dẫn bị bỏ ở mức WARNING.

Để ưu tiên kết thúc ở lượt 2, `find_entity` trả ngay bằng chứng tối đa 3 ứng viên, ưu tiên các tên khớp chính xác và giữ toàn bộ danh sách tên để agent lựa chọn; `get_entity` đọc chính xác trước rồi dùng cùng cơ chế tìm tên gần đúng nếu không có chunk. Cả hai trả chỉ số gốc; mỗi bảng chỉ số chỉ xuất hiện một lần mỗi đối tượng trong từng kết quả đọc. `search(read_sections=[...])` đọc một chunk mỗi nhóm section được yêu cầu cho tối đa 3 ứng viên, tối đa 3 nhóm, bỏ trùng chunk. Agent tự chọn việc đọc thêm; server không phân tích ý câu hỏi. Ở lượt 2, system prompt nhắc đối chiếu bằng chứng/chỉ số đã có trước khi gọi thêm công cụ. Trần 3 được kiểm tra ở `config.py` và `run_agent()`.

Khi đọc thêm ngữ cảnh, pool RRF tăng từ 2 × `limit` lên 4 × `limit` (tối đa 32). Công cụ chỉ tính đối tượng có chunk của nhóm section đầu vào giới hạn 3 đối tượng, rồi đọc thêm các nhóm còn lại. Nếu `get_entity` không có nhóm section yêu cầu nhưng tên chính xác có chunk khác, nó trả overview của đúng đối tượng kèm `requested_sections_missing`, trước khi cân nhắc tên gần đúng.

Trong `check_answer()`, sau khi kiểm quote và lập danh sách nguồn hợp lệ, cả ký hiệu số và mã SHA-256 trong ngoặc đều được quy về số nguồn cuối cùng. Một nhóm có thể trộn `[1, chunk_id, ...]`; mã không được trích hợp lệ bị bỏ, ký hiệu trùng được gộp. Đây là chuẩn hóa tham chiếu để hiển thị, không thêm bằng chứng hoặc viết lại nội dung trả lời và không gọi OpenAI.

Cấu hình đi theo `.env` gốc → Compose (`OPENAI_*`, `AGENT_MAX_ROUNDS`, `AGENT_MAX_TOOL_CALLS`) → môi trường container → `config.py:settings`. Sau khi đổi, chạy `make dev` hoặc `make backend`.

Đọc tiếp kiểm thử: [test_agent_loop.py](../backend/tests/unit/test_agent_loop.py) (OpenAI giả theo lượt: kết thúc sớm, gửi lại step, lượt cuối chỉ final_answer, giới hạn công cụ mỗi lượt) → [test_agent_tools.py](../backend/tests/unit/test_agent_tools.py) → [test_agent_answer.py](../backend/tests/unit/test_agent_answer.py) → [test_chat.py](../backend/tests/unit/test_chat.py) → [test_generator.py](../backend/tests/unit/test_generator.py) (HTTP giả: payload tool_choice, lỗi và retry có giới hạn). Không test nào gọi OpenAI thật.

## Nên đọc file Markdown nào?

| File | Dùng khi nào? |
| --- | --- |
| [README.md](../README.md) | Quy trình Docker + Make: chuẩn bị, nhập PostgreSQL, tạo vector, chạy API và dừng |
| [architecture.md](architecture.md) | Xem nhanh toàn dự án bằng 10 sơ đồ Mermaid trước khi đọc từng file |
| [CLAUDE.md](../CLAUDE.md) | Claude Code tự nạp mỗi phiên: đọc gì trước, quy ước, cách chạy test, hạn mức OpenAI |
| [makefile.md](makefile.md) | Tra lệnh Make, thứ tự gọi Docker và lỗi thường gặp |
| **code-guide.md** — trang này | Xem sơ đồ import và tra vai trò file Python |
| [operations.md](operations.md) | Docker, cổng, volume và dừng dịch vụ |
| [data-format.md](data-format.md) | Hiểu bốn bảng và dữ liệu nguồn |
| [api.md](api.md) | Thử tìm tên, xem chi tiết, phân trang và mã lỗi |
| [frontend.md](frontend.md) | Chạy web, sơ đồ import React và luồng gửi câu hỏi |
| [decisions.md](decisions.md) | Model, revision và cấu hình embedding đã chọn; giới hạn của bước hiện tại |
| [learning-notes.md — mục 12](learning-notes.md#12-bộ-40-câu-hỏi-json-dùng-để-làm-gì) | Hiểu bộ 40 câu JSON, điều kiện đạt/sai và báo cáo đánh giá |
| [chat-evaluation.md](chat-evaluation.md) | Báo cáo lịch sử khi kiểm tra chat thật (thời điểm còn planner OpenAI, trước Phần B và C) |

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
| [backend/app/middleware.py](../backend/app/middleware.py) | setup_access_log() cấu hình logger; log_requests() in mỗi lượt gọi một dòng (địa chỉ khách đã mở qua X-Forwarded-Host/Host, mã khách X-Visitor-Id đã lọc ký tự, request, mã trả về, thời gian); note_query() để route chat thêm câu hỏi. Có cột IP khách (masked_ip): Docker Desktop chỉ thấy gateway, production che bớt. |
| [backend/app/storage/postgres/connection.py](../backend/app/storage/postgres/connection.py) | get_engine() tạo SQLAlchemy Engine; check_connection() gọi _check_connection() trong thread để chạy SELECT 1 bằng Psycopg; cả hai đọc settings. |
| [backend/app/storage/postgres/models.py](../backend/app/storage/postgres/models.py) | Khai báo metadata và 4 Table: entities, chunks, relations, facts; khóa, ràng buộc và index. |
| [backend/app/storage/postgres/repositories.py](../backend/app/storage/postgres/repositories.py) | upsert_rows/get_counts phục vụ nhập CSV; chunk_batches/get_chunks_by_ids phục vụ vector; search_entities/get_entity_details/page phục vụ thực thể; find_query_names/find_alias_candidates/find_named_chunks/find_similar_name/find_teaching_chunks/find_phrase_chunks/get_upgrade_variants phục vụ pipeline /api/search; công cụ agent dùng search_chunks_text (full-text, các từ OR, cụm liền nhau rồi đủ từ xếp trước), search_entity_names (word_similarity, hòa điểm thì đối tượng nhiều chunk trước), find_entity_chunks, find_variant_chunks, rank_upgrade_facts, find_related_entities (loại quan hệ trong exclude), list_entity_tables/list_section_groups (danh mục); get_facts lấy facts theo khóa. Connection do bên gọi truyền vào |
| [backend/app/storage/qdrant/client.py](../backend/app/storage/qdrant/client.py) | get_client() cache QdrantClient; close_client() đóng client và xóa cache; check_connection() dùng HTTPX gọi /readyz theo settings. |
| [backend/app/storage/redis/client.py](../backend/app/storage/redis/client.py) | check_connection() dùng Redis client PING theo settings; thao tác cache nằm riêng trong cache.py. |
| [backend/app/storage/redis/cache.py](../backend/app/storage/redis/cache.py) | read/write chuỗi JSON với TTL, timeout ngắn và không retry; không phụ thuộc schema API. |
| [backend/app/storage/redis/rate_limit.py](../backend/app/storage/redis/rate_limit.py) | consume() chạy script Lua kiểm mọi giới hạn rồi mới tăng (nguyên tử, đặt TTL lần đầu); Redis lỗi → RateLimitUnavailable. |
| [backend/app/services/guest_quota.py](../backend/app/services/guest_quota.py) | consume(khóa khách) tính ba bộ đếm phút/ngày/tổng theo giờ Việt Nam, trả lý do, Retry-After và lượt còn lại. |
| [backend/app/api/client_ip.py](../backend/app/api/client_ip.py) | client_ip() lấy IP từ cuối X-Forwarded-For theo TRUSTED_PROXY_HOPS hoặc CLIENT_IP_HEADER, IPv6 gom /64; guest_key() theo GUEST_CLIENT_KEY; masked_ip() cho log. |
| [backend/app/services/chat_cache.py](../backend/app/services/chat_cache.py) | Khóa theo câu hỏi/history/cấu hình/phiên bản, chỉ lưu đáp án đủ nguồn/dịch, gộp miss cùng khóa trong tiến trình, fallback khi Redis lỗi. |
| [backend/app/telemetry.py](../backend/app/telemetry.py) | ContextVar cho bộ đếm/thời gian từng request; log JSON HTTP, model, công cụ, cache và tổng kết. |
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
| [backend/app/rag/agent/loop.py](../backend/app/rag/agent/loop.py) | run_agent(ctx, question, history, max_rounds, max_calls) chạy vòng lặp: call_agent mỗi lượt, run_tool cho từng lời gọi, ép final_answer ở lượt cuối, trả AgentRun(final, evidence, requests, steps); system_prompt() ghép prompts/agent.md với danh mục DB. Xem mục 7 |
| [backend/app/rag/agent/answer.py](../backend/app/rag/agent/answer.py) | check_answer(final, evidence) đối chiếu từng trích dẫn (chunk_id có trong Evidence, đoạn trích có nguyên văn), bỏ ký hiệu sai và đánh số lại, xóa URL, chọn dòng chỉ số theo stat_ids; trả Checked. Không gọi LLM |
| [backend/app/rag/prompts/agent.md](../backend/app/rag/prompts/agent.md) | System prompt của agent: ngân sách, cách chọn công cụ, cách trả lời và trích dẫn; `{max_rounds}`, `{catalog}` được điền khi chạy |
| [backend/scripts/judge_prompt.md](../backend/scripts/judge_prompt.md) | Prompt của bộ chấm offline (`make evaluate-chat JUDGE=1`) |
| [backend/migrations/versions/9a4c1e7b2d60_chunks_fulltext_index.py](../backend/migrations/versions/9a4c1e7b2d60_chunks_fulltext_index.py) | upgrade() tạo index GIN `ix_chunks_text_fts` trên `to_tsvector('english', text)` cho công cụ search; downgrade() gỡ index |
| [backend/tests/unit/test_agent_loop.py](../backend/tests/unit/test_agent_loop.py) | OpenAI giả theo lượt: câu chào hỏi 1 request, gửi lại step và function_result kèm turns_left, lượt cuối chỉ final_answer, lời gọi vượt giới hạn trả Skipped, thiếu/sai final_answer là lỗi |
| [backend/tests/unit/test_agent_answer.py](../backend/tests/unit/test_agent_answer.py) | Đoạn trích ghép nhiều phần, bỏ qua dấu câu; trích từ dòng chỉ số; trích dẫn sai/lạ bị bỏ và đánh số lại; trùng chunk giữ một nguồn; chỉ dòng chỉ số có thật, URL bị xóa |
| [backend/app/rag/stats.py](../backend/app/rag/stats.py) | Bảng chỉ số (B3a): ATTRIBUTES khai báo (khóa facts, nhãn) theo loại; stat_row(table, data) và stat_rows(facts) dựng dòng {entity, table, level, infusion, attributes, source_url}. Thuần, không gọi database/LLM. |
| [backend/app/text.py](../backend/app/text.py) | normalize(value), intent_text(query) bỏ dấu tiếng Việt, term_pattern/contains_name khớp theo ranh giới từ. Không import module nào của dự án, nên cả RAG lẫn storage dùng chung được. |
| [backend/app/rag/retriever.py](../backend/app/rag/retriever.py) | retrieve() chọn luồng SQL chính xác hoặc kết hợp; correct_typo_name() sửa tên gõ sai trong câu hỏi biến thể hoặc hỏi chỉ số; drop_infusion_word() bỏ infusion giả với đối tượng không có biến thể; semantic_items() lấy bằng chứng vector (bỏ UPGRADE_TABLES khỏi truy vấn Qdrant), format_item() tạo item, merge_results() bỏ trùng và gộp thứ hạng. Xem mục 4.2. |
| [backend/app/storage/qdrant/collections.py](../backend/app/storage/qdrant/collections.py) | VectorStoreError; ensure_collection(client, create=False) kiểm tra cấu hình, chỉ tạo collection nếu create=True và chưa có. |
| [backend/app/storage/qdrant/vector_store.py](../backend/app/storage/qdrant/vector_store.py) | point_id/content_hash là helper; pending_chunks tìm hàng cần index; upsert_vectors ghi point; search_vectors truy vấn theo embedding_id và danh mục, loại các bảng trong exclude_tables bằng must_not trước khi lấy top limit. |
| [backend/scripts/evaluate.py](../backend/scripts/evaluate.py) | main() nhận --cases (và --search-tool: chấm công cụ search của agent với nguyên câu hỏi làm chuỗi tìm kiếm), gọi evaluate(cases_path); check_case(case, items) kiểm tra tên, biến thể, facts, nguồn, trả rỗng hoặc đủ mọi đối tượng (`expect_all_entities`); dùng cho bộ 40 câu cũ và bộ mở rộng; chỉ đọc dữ liệu |
| [backend/scripts/evaluate_chat.py](../backend/scripts/evaluate_chat.py) | main() nhận --cases/--only/--judge, gọi evaluate(); run_case() gọi answer_question() với OpenAI thật và thử lại khi 429/503/504; check_case(case, response) chấm answer/clarify/insufficient; báo cáo ghi `requests`, `steps` từng câu và `agent_requests` (tổng, trung bình, tối đa); --judge gọi judge() (request_json + judge_prompt.md) chấm faithful/complete. Tốn hạn mức OpenAI |
| [backend/scripts/check_gpu.py](../backend/scripts/check_gpu.py) | main() kiểm tra CUDA, encode một câu hỏi từ cache và in thiết bị/số chiều/embedding_id; không đọc hoặc ghi database. |
| [backend/scripts/index_vectors.py](../backend/scripts/index_vectors.py) | main() nhận --limit, gọi index_vectors(limit), in thống kê rồi đóng Qdrant client. |
| [backend/app/api/routes/search.py](../backend/app/api/routes/search.py) | search(query, limit, table_name, connection, client) do FastAPI gọi cho GET /api/search; gọi retrieve, trả kết quả hoặc lỗi 422/503 an toàn. |
| [backend/app/api/routes/chat.py](../backend/app/api/routes/chat.py) | chat(request, http_request, connection, client) ghi câu hỏi cho log, gọi answer_question() kèm history, khai báo response_model và chuyển lỗi OpenAI/tra cứu thành HTTP. Xem mục 5. |
| [backend/app/api/errors.py](../backend/app/api/errors.py) | RETRIEVAL_ERRORS: nhóm lỗi hạ tầng tra cứu (embedding, Qdrant, mạng) dùng chung cho /api/search và /api/chat, trả 503 không lộ chi tiết. |
| [backend/app/api/schemas/chat.py](../backend/app/api/schemas/chat.py) | ChatRequest kiểm tra query/limit/bảng/history (tối đa MAX_HISTORY_TURNS=2 HistoryTurn); ChatResponse mô tả answer/sources/trạng thái, stats (StatRow), requests, steps, needs_clarification/options, unverified |
| [backend/app/api/schemas/source.py](../backend/app/api/schemas/source.py) | Source giữ ID tham chiếu, khóa dữ liệu, URL và văn bản bằng chứng; URL lấy từ dữ liệu đã tra cứu. |
| [backend/app/services/chat_service.py](../backend/app/services/chat_service.py) | answer_question() tạo ToolContext, gọi run_agent() với ngân sách từ settings, xử lý status của final_answer (direct/clarify/insufficient/answer), gọi check_answer() và dựng ChatResponse có sources, stats, requests, steps; recent_history() giữ 2 lượt và cắt đáp án dài; không lưu chat |
| [backend/app/rag/generator.py](../backend/app/rag/generator.py) | OpenAI Responses qua SDK `OpenAI`/HTTPX2/Bearer, SDK retry tắt; call_agent replay output native, strict schema qua rag/schemas.py; request_json dùng text.format=json_schema. _with_retry giữ một retry HTTP cùng model trong deadline, tôn trọng Retry-After. Không fallback hoặc chạy lại câu; incomplete không tự sửa. Usage được cộng trước khi kiểm status; không log key/payload. |
| [backend/tests/unit/test_embeddings.py](../backend/tests/unit/test_embeddings.py) | Kiểm tra instruction query/document, chuỗi trống, giới hạn token, vector lỗi và nhận diện phiên bản; dùng model giả, không tải trọng số. |
| [backend/tests/unit/test_vector_store.py](../backend/tests/unit/test_vector_store.py) | Qdrant in-memory: UUID ổn định, upsert không trùng, skip theo hash, chống nhầm model, lọc danh mục, loại bảng trước khi lấy top, retriever bỏ bảng nâng cấp trừ khi được yêu cầu và bỏ vector lỗi thời. |
| [backend/tests/unit/test_search_api.py](../backend/tests/unit/test_search_api.py) | Kiểm tra tham số, truyền query đã trim và phản hồi lỗi 503 không lộ chi tiết; dependency được thay trong test. |
| [backend/tests/unit/test_search_query.py](../backend/tests/unit/test_search_query.py) | Kiểm tra nhận diện tên, cấp, infusion và yêu cầu mơ hồ; dùng chuỗi và danh sách tên trong bộ nhớ. |
| [backend/tests/unit/test_entity_resolution.py](../backend/tests/unit/test_entity_resolution.py) | Tên ngắn nhiều NPC, giới hạn từ gọi chung, danh tính trùng ở bảng phụ, loại đối tượng, ý định dịch vụ và trường hợp còn nhiều ứng viên; không dùng model. |
| [backend/tests/unit/test_query_intent.py](../backend/tests/unit/test_query_intent.py) | Kiểm tra cách gọi phép tiếng Việt/Anh và ý học/dạy; không gán nhóm phép cho câu thông số, câu chưa rõ hoặc nhiều nhóm; section_priority theo dịch vụ/lore/chỉ số/cấp. |
| [backend/tests/unit/test_architecture.py](../backend/tests/unit/test_architecture.py) | Đọc import bằng ast (không chạy code): app/text.py không phụ thuộc dự án; storage không import rag/services/api (trừ nợ K2 của Qdrant, ghi rõ); rag không import services. |
| [backend/tests/unit/test_retriever.py](../backend/tests/unit/test_retriever.py) | Kiểm tra chọn nhánh SQL, không gọi embedding với biến thể rõ ràng, gộp kết quả và bỏ vector lỗi thời, sửa tên gõ sai chỉ với câu hỏi biến thể, bỏ infusion giả với NPC nhưng giữ với vũ khí; mô phỏng các phụ thuộc (fixture autouse tắt khớp mờ mặc định). |
| [backend/tests/unit/test_evaluate.py](../backend/tests/unit/test_evaluate.py) | Truyền case/items tự tạo vào check_case(); kiểm tra không chấm nhầm cấp, thông số, danh sách kết quả lẫn biến thể, hoặc câu nhiều đối tượng chỉ có bằng chứng cho một. Xem mục 4.3. |
| [backend/tests/unit/test_generator.py](../backend/tests/unit/test_generator.py) | MockTransport giả HTTP OpenAI: payload call_agent (tools, tool_choice allowed_tools, store=false, key ở header), request_json theo schema, lỗi provider, model dự phòng, timeout và phản hồi không hợp lệ; không dùng key thật |
| [backend/tests/unit/test_openai_sdk.py](../backend/tests/unit/test_openai_sdk.py) | SDK thật qua HTTPX2 MockTransport: endpoint cố định, raw output/trường mới giữ nguyên, client được đóng, không log prompt/key và SDK không thêm retry 408/409/500. |
| [backend/tests/unit/test_chat.py](../backend/tests/unit/test_chat.py) | Thay run_agent bằng kết quả cố định: nguồn và bảng chỉ số đã kiểm, requests/steps, table_name thành bộ lọc search, trích dẫn sai hết thì báo thiếu bằng chứng, các status direct/clarify/insufficient, lịch sử 2 lượt cắt ngắn |
| [backend/tests/unit/test_guest_quota.py](../backend/tests/unit/test_guest_quota.py) | Nhận diện khách (IP giả ở đầu XFF bị bỏ, số lớp proxy, IPv6 /64, header Cloudflare, mã trình duyệt, che IP production), ba giới hạn, 0 = tắt, ranh giới 00:00 giờ Việt Nam, bị chặn không tăng đếm, route 429/503 không gọi model, tài khoản không bị đếm. Integration `tests/integration/test_guest_quota.py` (TEST_REDIS=1): script Lua thật, TTL, 30 request song song không vượt giới hạn. |
| [backend/tests/unit/test_middleware.py](../backend/tests/unit/test_middleware.py) | Kiểm tra dòng log truy cập: địa chỉ khách, mã khách, mã trả về, câu hỏi cắt ngắn, lỗi 500 và header không chèn được dòng log giả. |
| [backend/tests/unit/test_evaluate_chat.py](../backend/tests/unit/test_evaluate_chat.py) | Kiểm tra check_case() của evaluate_chat (gồm câu so sánh thiếu nguồn một đối tượng, sai mode, thiếu bảng chỉ số), cách thử lại lỗi tạm thời và định dạng chat_cases.json; không gọi OpenAI thật. |
| [backend/tests/unit/test_chat_route.py](../backend/tests/unit/test_chat_route.py) | TestClient kiểm tra POST /api/chat, validation/OpenAPI, truyền history và giới hạn 2 lượt, mã lỗi; không kết nối database/OpenAI. |
| [backend/tests/integration/test_retrieval.py](../backend/tests/integration/test_retrieval.py) | TEST_POSTGRES=1: tra biến thể/facts, cảnh báo, lọc bảng và khớp tên gõ sai bằng pg_trgm (cần đã `make migrate`) trên PostgreSQL thật trong transaction chỉ đọc; không chạy model/Qdrant. Xem mục 4.3. |
| [backend/tests/integration/test_vectors.py](../backend/tests/integration/test_vectors.py) | TEST_QDRANT=1: dùng PostgreSQL/Qdrant thật, index hai lần với embedding giả; chỉ xóa collection thử có tên riêng. |
| [backend/app/rag/agent/tools.py](../backend/app/rag/agent/tools.py) | Công cụ của agent (Phần C): model tham số Pydantic, Tool/TOOLS, Evidence (chunk + dòng chỉ số theo id), ToolContext, run_tool() (kiểm tham số, savepoint, lỗi → error), strict_schema(), catalog(). Xem mục 7 |
| [backend/tests/unit/test_agent_tools.py](../backend/tests/unit/test_agent_tools.py) | Khai báo công cụ không còn $ref/title/null, Evidence rút gọn và stat_id, công cụ lạ/tham số thừa, lỗi công cụ trả error, get_variant chuẩn hóa cấp và không thay biến thể, thiếu cấp trả thấp nhất/cao nhất, rank chỉ nhận khóa khai báo, search gộp keyword + vector và bỏ dòng nâng cấp, related, catalog; repository được thay bằng hàm giả |
| [backend/tests/integration/test_agent_tools.py](../backend/tests/integration/test_agent_tools.py) | TEST_POSTGRES=1: find_entity (Claymore, claymor, Cornyx → NPC, Andre), search keyword (Velka → Red Hilted Halberd, Coiled Sword ưu tiên cụm liền), get_variant Heavy +10 = 255 và +99 rỗng, get_entity section location, rank (Great Mace 320), related (Soul of Consumed Oceiros), danh mục từ DB |
| [backend/tests/unit/test_stats.py](../backend/tests/unit/test_stats.py) | Dòng chỉ số đủ 5 hệ sát thương theo thứ tự, scaling kèm % khi có, bỏ giá trị rỗng, loại không có thuộc tính không ra dòng, bỏ trùng bản ghi; dữ liệu mẫu lấy từ facts thật. |
| [backend/tests/integration/test_stats_facts.py](../backend/tests/integration/test_stats_facts.py) | TEST_POSTGRES=1: retriever → get_facts → stat_rows cho câu biến thể và câu chỉ số thiếu cấp; mỗi loại (vũ khí, giáp, nhẫn, phép, khiên nâng cấp, boss) khớp khóa facts thật. |

</details>

<a id="frontend"></a>

## 6. Giao diện chat React

`MessageList` giữ câu trả lời AI ở đầu, sau đó render `AnswerImages`, `StatTable` và `SourceContent`. `SourceContent.tsx` ghép `sources[].text_vi` vào khung Trích nội dung; text gốc xem qua [n]/SourceDialog. SourceList không còn được MessageList import/render theo yêu cầu bỏ mục nguồn lặp. Bản dịch toàn văn được OpenAI tạo trong cùng `final_answer.source_translations`; `check_answer` chỉ gắn vào nguồn đã kiểm quote, service trả thêm `text_vi`. Không gọi lượt dịch riêng; thiếu bản dịch thì UI báo rõ. Cây import và quy tắc hiển thị nằm trong [frontend.md](frontend.md).

`SourceContent` có details.source-disclosure mặc định đóng; summary.source-section-toggle mở/đóng bản dịch mà không request. AnswerBody.CitedText mở SourceDialog theo Source.id của chính lượt, có text gốc/link nguồn, bấm ngoài/Escape để đóng, vòng Tab và trả focus; không có × và không gọi API/model. MarkdownAnswer memo giữ nguyên nút đang focus khi mở/đóng, dialog nằm ngoài wrapper Markdown. [Component](../web/src/components/SourceDialog.tsx), [kiểm chứng mới](citation-outside-evaluation.json).

`MessageList` hiển thị nhãn người hỏi Ashen One. `prompts/agent.md` định nghĩa riêng vai người chơi Ashen One và trợ lý Ashen Wan; câu chỉ nhận diện vai nhân vật chính có thể kết thúc bằng direct ngay lượt 1, giải thích “chính là bạn”. Mô tả `FinalAnswer.status` trong `tools.py` đồng bộ ngoại lệ hẹp này. Không có router/regex xử lý ý định; các câu cốt truyện hoặc chỉ số vẫn theo công cụ và citation như trước.

Đọc `web/index.html` → `web/src/main.tsx` → `App.tsx` → `pages/ChatPage.tsx`. `App.tsx` kiểm `/api/auth/me` và config trước, có phiên thì vào `ChatPage`; nếu chưa thì hiện `pages/LoginPage.tsx` với Google/Discord mở riêng khi backend có cấu hình tương ứng, cùng Dùng thử. Lựa chọn khách vẫn nhớ bằng sessionStorage; phiên đăng nhập chỉ qua cookie HttpOnly. Trang dùng `useChat()` quản lý request và truyền callback cho các component. Luồng gửi: `MessageInput.submit()` → `ChatPage.send()` → `useChat.send()` → `api/chat.ts: askQuestion()` → `api/client.ts: apiRequest()` → backend `/api/chat`.

Sơ đồ nhánh đầy đủ có dấu `←`, vai trò từng file, luồng tham số và lệnh chạy nằm trong [frontend.md](frontend.md#đọc-file-theo-import-và-hàm-gọi). Phần này dùng đường dẫn từ `web/`, khác với các cây backend ở trên.

<a id="agent-tools"></a>

## 7. Agent: công cụ, vòng lặp, kiểm trích dẫn

Trạng thái và số đo: [roadmap.md — Phần C](roadmap.md#phần-c--agent-điều-phối-model-tự-chọn-công-cụ). Sơ đồ: [architecture.md — mục 6](architecture.md#6-vòng-lặp-agent-và-bộ-công-cụ).

```text
app/rag/agent/tools.py
├── Params (Pydantic) + Tool(name, description, params, run)  ← một công cụ = một model tham số + một hàm
├── TOOLS: search · find_entity · get_entity · get_variant · rank · related · final_answer
│   ├── search      → repositories.search_chunks_text (full-text) + _vector_items (Qdrant) → retriever.merge_results (RRF)
│   ├── find_entity → repositories.search_entity_names (pg_trgm word_similarity)
│   ├── get_entity  → repositories.find_entity_chunks (lọc nhóm section)
│   ├── get_variant → repositories.find_variant_chunks + get_upgrade_variants (cấp có thật)
│   ├── rank        → repositories.rank_upgrade_facts (chỉ số phải nằm trong stats.ATTRIBUTES)
│   └── related     → repositories.find_related_entities (bỏ upgrade_of/stats_of/view_of)
├── strict_schema(model)        ← JSON Schema của Pydantic → dạng OpenAPI rút gọn cho OpenAI
├── Evidence.add(items)         ← lưu chunk + dòng chỉ số theo id, trả bản rút gọn
├── run_tool(ctx, name, args)   ← kiểm tham số, savepoint, lỗi → {"error": ...}
└── catalog(tables, sections)   ← danh mục từ DB ghép vào system prompt

app/rag/agent/loop.py: run_agent(ctx, question, history, max_rounds, max_calls)
├── system_prompt()             ← prompts/agent.md.format(max_rounds, catalog)
├── generator.call_agent(...)   ← mỗi lượt 1 request; lượt cuối chỉ cho final_answer
├── run_tool(...)               ← tối đa max_calls công cụ mỗi lượt, còn lại trả "Skipped"
└── AgentRun(final, evidence, requests, steps)

app/rag/agent/answer.py: check_answer(final, evidence)
├── _supports(quote, chunk, stats)   ← mỗi phần đoạn trích (tách ; , | …) có nguyên văn trong chunk/dòng chỉ số
├── đánh số lại [n], bỏ ký hiệu của trích dẫn sai, xóa URL trong chữ
└── Checked(answer, sources, stats, dropped)
```

**Thêm một công cụ mới:** viết model tham số kế thừa `Params` (mỗi trường có `description` để agent hiểu), viết hàm `fn(ctx, params) -> dict`, thêm `Tool(...)` vào `TOOLS`. Khai báo gửi OpenAI tự sinh; không cần sửa vòng lặp. Mô tả công cụ và prompt là chỗ "dạy" agent, không thêm quy tắc đoán ý ở server.

**Bảng chỉ số** — số liệu dựng bằng code, không qua LLM: `Evidence.add()` gọi `stats.stat_row(table, facts)` cho mỗi chunk có facts và gán `stat_id = "table:entity_id"`; agent chọn `stat_ids` trong `final_answer`, `check_answer()` chỉ giữ id đã có trong `Evidence`.

Đọc test: [unit/test_agent_tools.py](../backend/tests/unit/test_agent_tools.py), [unit/test_agent_loop.py](../backend/tests/unit/test_agent_loop.py), [unit/test_agent_answer.py](../backend/tests/unit/test_agent_answer.py) (không cần database) → [integration/test_agent_tools.py](../backend/tests/integration/test_agent_tools.py) (`TEST_POSTGRES=1`).

## Thu và duyệt danh mục ảnh

scripts/collect_image_catalog.py → ingest/media_catalog.py: mặc định chọn thực thể canonical không parent từ 24 bảng (1.582 đích), thu tuần tự qua ingest/media.py, checkpoint báo cáo và kiểm file/nguồn để chạy tiếp. media.py hỗ trợ main-image/bộ giáp, ảnh khu vực từ link gốc, infobox vật thể/covenant, icon chỉ số và đúng hàng của bảng endings; chi tiết giới hạn ở image-catalog.md. Alias file first-party và redirect trang HTTP đúng host được chuyển thành request HTTPS, giữ DNS pin/kiểm host/cổng/credentials/fragment. scripts/review_image_catalog.py → review_images nhận quyết định cho từng image_id đã xem, kiểm tất cả trước khi ghi manifest một lần; không tự duyệt ảnh mới. import_images tiếp tục nạp metadata/file qua validator cũ, không ingest lại dữ liệu game hoặc reindex vector.

Danh mục hiện phủ 1.450/1.582 đích, riêng ngoài tám ô 246/371; [quy trình/ngoại lệ](image-catalog.md), [báo cáo mới](extra-image-catalog-evaluation.json). Không có router, embedding ảnh, công cụ hoặc lượt OpenAI mới. Ảnh vị trí nhặt chưa triển khai vì nguồn chưa xác minh. Quy ước Fire Keeper trong prompts/agent.md và SourceTranslation.text_vi là tự xưng tôi/của tôi, gọi người chơi người/của người; không sửa text/quote gốc hoặc thay từ ở frontend.

## Chân thanh bên và bảng tài khoản — 05/12/2026

Sidebar render AccountMenu với account, trạng thái khả dụng, trạng thái đăng xuất/lỗi và callback hành động từ App qua ChatPage. AccountMenu giữ details/summary mở bảng bằng nút bánh răng, tự đóng khi click ngoài/rời focus/Escape hoặc sidebar không khả dụng; chỉ hiển thị vai trò server đã trả, không cấp quyền. ChatPage đưa summary vào vòng Tab trên điện thoại. CSS account-* trong styles/index.css điều khiển bố cục và trạng thái tương tác. Hành vi/kiểm chứng/file thay đổi: [frontend.md](frontend.md#bảng-tài-khoản-từ-nút-cài-đặt--05122026).

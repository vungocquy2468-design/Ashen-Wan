# Ashen Wan

**CPU mặc định cho người dùng; cấu hình GPU NVIDIA dành riêng cho máy của author.**

Compose gốc dùng PyTorch CPU và `EMBEDDING_DEVICE=cpu`. Phần [GPU NVIDIA](#docker-gpu) dành riêng cho máy của author, dùng chung code, cache model và dữ liệu. Người clone dự án dùng hướng dẫn CPU mặc định.

Backend dữ liệu Dark Souls III dùng chung cho web và Discord bot. Hiện có FastAPI, nhập CSV vào PostgreSQL, embedding bằng Qwen, tìm kiếm Qdrant và API hỏi đáp một lượt bằng Gemini có nguồn. Web đã có màn hình chat; bot, đăng nhập và lịch sử hội thoại trên server chưa triển khai.

Tra cứu kết hợp tên trong PostgreSQL với vector. Câu có tên/cấp/infusion như `Lothric Knight Sword Heavy +10` lấy đúng biến thể và facts; không tìm thấy thì cảnh báo, không thay bằng cấp gần giống. Gõ sai tên như `Claymor Heavy +10` vẫn được sửa thành Claymore. `/api/search` trả bằng chứng, còn `/api/chat` dùng Gemini tổng hợp câu trả lời từ bằng chứng đó. Chi tiết response ở [docs/api.md](docs/api.md).

<a id="architecture"></a>

### Backend hoạt động thế nào?

Có hai giai đoạn: **nạp dữ liệu** (làm một lần) và **trả lời câu hỏi** (mỗi request).

**Giai đoạn A — nạp dữ liệu** (`make ingest`, `make index`):

```text
CSV Dark Souls III ──► PostgreSQL: bảng entities (tên, bảng, ID) + chunks (đoạn văn, URL nguồn)
                              │
                              ▼  Qwen3-Embedding (chạy local, CPU/GPU)
                        Qdrant: mỗi chunk thành 1 vector 1.024 chiều
```

**Giai đoạn B — trả lời câu hỏi** (`POST /api/chat`):

```text
routes/chat.py          ← Nhận request, đổi lỗi thành mã HTTP
└── chat_service.py     ← Điều phối
    ├── retriever.py: retrieve()        ← TÌM bằng chứng (không tốn request Gemini)
    │   ├── search_query.py             ← Tách tên, cấp +N, infusion
    │   ├── entity_resolution.py        ← Hiểu tên ngắn ("Andre" → Blacksmith Andre)
    │   ├── query_intent.py             ← Nhận câu "học phép ở ai"
    │   ├── PostgreSQL (SQL)            ← Khớp chính xác tên/biến thể; pg_trgm sửa tên gõ sai
    │   └── Qdrant (vector)             ← Tìm theo nghĩa
    ├── evidence.py: gather_evidence()  ← Câu phức (so sánh, xếp hạng, nhiều bước): planner bằng code
    │   │                                  tra thêm từng đối tượng; dựng bảng chỉ số từ facts (0 request)
    │   └── agent/ (router, planner, tools)
    ├── build_sources()                 ← Giữ đoạn có URL hợp lệ, đánh số [1] [2]…, kèm chỉ số
    ├── generator.py: generate()        ← GỌI GEMINI 1 LẦN, chỉ dựa vào bằng chứng
    ├── agent/validator.py              ← Câu phức: lược câu có số/tên không có nguồn
    └── citations.py                    ← Kiểm tra ID nguồn, chặn URL Gemini tự bịa
```

Luồng đầy đủ dạng chữ, có đánh dấu đoạn nào là agent: [architecture.md — mục 0](docs/architecture.md#0-luồng-một-câu-hỏi--đọc-nhanh). Mỗi câu hỏi tốn **đúng 1 request Gemini**. Response có thêm `stats`: bảng chỉ số đọc thẳng từ database, mỗi dòng có nguồn, web hiện thành bảng dưới câu trả lời. Tắt planner bằng `AGENTIC_CHAT=false` trong `.env`.

Code chia thành các tầng: **API** (`app/api`, nhận/trả HTTP) → **service** (`app/services`, điều phối) → **RAG** (`app/rag`, tìm bằng chứng và sinh câu trả lời) → **storage** (`app/storage`, PostgreSQL/Qdrant). Mỗi tầng chỉ gọi tầng bên dưới; [test_architecture.py](backend/tests/unit/test_architecture.py) kiểm tra chiều import, nợ còn lại ghi trong [roadmap](docs/roadmap.md#kiến-trúc--sửa-dần). `GET /api/search` dùng chung bước tìm bằng chứng nhưng dừng trước Gemini. Sơ đồ chi tiết từng file nằm trong [code-guide.md](docs/code-guide.md); sơ đồ trực quan bằng Mermaid (hệ thống, tầng, luồng chat, dữ liệu) nằm trong [architecture.md](docs/architecture.md).

Chạy mọi lệnh tại **gốc dự án**, nơi có `Makefile` và `docker-compose.yml`.

- Đã có dữ liệu và vector: đọc [mục 1](#daily-use).
- Máy mới chưa nạp dữ liệu: đọc [mục 2](#fresh-clone) → [mục 3](#first-run).
- Xem toàn bộ lệnh cần dùng: [docs/makefile.md](docs/makefile.md).
- Xóa dữ liệu database để nạp lại từ đầu: [lệnh make reset](#reset).
- Muốn hiểu backend chạy thế nào: [sơ đồ tổng quan](#architecture).

<a id="daily-use"></a>

## 1. Bật lại khi đã có dữ liệu

### Mở giao diện chat

Khi đã có dữ liệu, vector và cache model, chạy tại gốc dự án:

```powershell
make dev
```

Mở **http://localhost:25173**. Lệnh build/bật web, backend CPU và ba dịch vụ lưu trữ; không nhập CSV hoặc tạo lại vector. Giao diện dùng ảnh Firelink Shrine làm nền và PNG Darksign làm favicon. Lịch sử chỉ giữ trong phiên trang đang mở; mỗi câu hỏi gửi kèm 2 lượt trước để hỏi tiếp được ("Tìm nó ở đâu?"). Sau khi bật, lệnh in địa chỉ các cổng rồi theo dõi lượt gọi API; Ctrl+C chỉ thoát xem log. Muốn máy khác trong LAN/Radmin VPN vào, đặt `WEB_BIND=0.0.0.0` trong `.env`. Chi tiết: [hướng dẫn frontend](docs/frontend.md).

Dừng riêng web bằng `make stop-web`; dừng toàn bộ bằng `make stop`. Cả hai giữ database và vector.

### Chỉ bật API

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
| `POST /api/chat` | `{"query": "Wolf Ring có tác dụng gì?"}` | Câu trả lời của Gemini kèm nguồn `[1]`; cần `GEMINI_API_KEY` ([chi tiết](#gemini-chat)) |

Khi cần tìm vector, API embedding câu hỏi bằng thiết bị đã chọn, tìm trong Qdrant rồi lấy văn bản từ PostgreSQL. Lần đầu cần embedding nạp model từ cache nên chậm hơn. API không tự tải model khi nhận request.

Riêng truy vấn biến thể chính xác lấy trực tiếp PostgreSQL, không gọi model. Ví dụ nhập `Lothric Knight Sword Heavy +10`: xem `mode=structured`, `level=+10`, `infusion=Heavy`, `facts.physical_damage=190` theo snapshot hiện tại. `score=null` ở nhánh này vì không có điểm cosine.

Để kiểm tra chất lượng trên bộ 40 câu tên, thông số/biến thể, lore và yêu cầu không có kết quả:

```powershell
make evaluate
```

Bộ mở rộng (gõ sai tên, từ khóa hiếm, từ trùng infusion, câu nhiều đối tượng) dùng để đo từng bước cải tiến trong [docs/roadmap.md](docs/roadmap.md):

```powershell
make evaluate RETRIEVAL_CASES=retrieval_queries_extended.json
```

Ý nghĩa bộ 40 câu và cách đọc báo cáo nằm trong [learning-notes.md — mục 12](docs/learning-notes.md#12-bộ-40-câu-hỏi-json-dùng-để-làm-gì); vai trò script và hai file kiểm thử nằm trong [code-guide.md — mục 4.3](docs/code-guide.md#43-đọc-phần-kiểm-tra). Kết quả và giới hạn của lượt đo đã được ghi trong [docs/decisions.md](docs/decisions.md). Không cần ingest/index lại chỉ để dùng thay đổi tra cứu này.

**Sau mỗi lần sửa RAG/chat, chạy bộ hồi quy chat** để biết sửa câu này có làm hỏng câu khác không. Bộ [chat_cases.json](backend/tests/fixtures/chat_cases.json) gồm câu thông thường, biến thể +N, câu phải từ chối, câu phải hỏi lại, câu tự nhiên/mơ hồ và câu phức nhóm `agentic` (so sánh, xếp hạng, nhiều bước — phải có nguồn của từng đối tượng và bảng chỉ số); mỗi câu ghi rõ kết quả mong đợi. Lệnh gọi Gemini thật: mỗi câu đúng 1 request, cả bộ 42 câu khoảng 42 request trên hạn mức 500 request/ngày của Gemini 3.5 Flash-Lite, nên khi chỉ sửa một phần nhỏ hãy chạy riêng vài câu bằng `ONLY`. Lỗi 429/5xx được thử lại và báo riêng là `error`, không tính là sai. Chạy `make build` trước nếu vừa sửa code.

```powershell
make evaluate-chat
```

Chạy riêng vài câu: `make evaluate-chat ONLY="C26 C33"`. Lệnh trả mã lỗi khi có câu `fail`. Thêm câu mới vào JSON mỗi khi phát hiện lỗi, để lỗi đó không quay lại.

Kết quả `/api/search` là các đoạn văn có nguồn. Muốn nhận câu trả lời do Gemini tổng hợp, dùng `/api/chat` bên dưới. Chi tiết tham số và mã lỗi nằm trong [docs/api.md](docs/api.md).

<a id="gemini-chat"></a>

### Hỏi đáp có nguồn bằng Gemini

Dùng [Gemini 3.5 Flash-Lite](https://aistudio.google.com/docs/models/gemini-3.5-flash-lite), model ID `gemini-3.5-flash-lite`, để sinh câu trả lời. Qwen vẫn làm embedding; không cần tạo lại vector.

Đặt `GEMINI_API_KEY` trong `.env` tại gốc dự án; `GEMINI_MODEL=gemini-3.5-flash-lite`. Xem hai biến trong [.env.example](.env.example), giữ các cấu hình khác ở mặc định. Máy này đã có `.env`; người clone cần tự cung cấp key. File thật được loại khỏi Git và Docker build context; không ghi key vào code hoặc tài liệu.

Chạy `make backend`, mở **http://localhost:28000/docs** → **POST /api/chat** → **Try it out**, nhập:

```json
{"query": "Lothric Knight Sword Heavy +10 có sát thương vật lý bao nhiêu?"}
```

Nhấn **Execute**: response có `answer`, `sources`, `insufficient_evidence`, `mode`, `warnings` và `stats` (bảng chỉ số đọc thẳng từ database, mỗi dòng có nguồn). Ký hiệu `[1]` trong câu trả lời trỏ tới nguồn có `id=1`. Không có bằng chứng thì trả thiếu thông tin và không gọi Gemini. Đổi key trong `.env` rồi chạy lại `make backend` để cập nhật container.

Tên gọi ngắn của NPC được đối chiếu với tên trong PostgreSQL. Ví dụ `Rosaria có thể làm gì cho người chơi phân bổ gì ấy nhỉ` nhận diện NPC Rosaria, Mother of Rebirth và ưu tiên thông tin dịch vụ. Nếu chỉ nhập `Rosaria`, câu trả lời nêu lần lượt NPC, vật phẩm và covenant cùng tên (tối đa 3, NPC trước) thay vì hỏi lại. Muốn chỉ một đối tượng thì dùng tên đầy đủ hoặc `table_name`. Ví dụ mặc định trong Swagger chỉ điền query, không còn giá trị mẫu `table_name="string"`.

Có thể hỏi không nêu tên NPC, chẳng hạn `tôi muốn học phép thuật hỏa thì học ở ai`. Backend nhận nhóm Pyromancy, tìm các đoạn mô tả NPC dạy/bán nhóm phép này trong PostgreSQL và kết hợp vector trong npcs. Tên người dạy lấy từ dữ liệu, không viết sẵn trong code. Một số cách gọi Pyromancy, Sorcery và Miracles được hỗ trợ; câu chưa rõ nhóm hoặc hỏi nhiều nhóm vẫn cần thêm đánh giá.

### Một lượt Gemini cho mỗi câu hỏi

`POST /api/chat` không có bước phân tích câu hỏi bằng Gemini. Quy tắc (tên đầy đủ, tên ngắn, cấp/infusion, chủ đề học phép) và tìm kiếm vector chọn bằng chứng giống `GET /api/search`; sau đó Gemini được gọi **đúng một lần** để viết đáp án theo [answer.md](backend/app/rag/prompts/answer.md). Không có bằng chứng dùng được thì không gọi Gemini.

Câu phức (so sánh, nhiều đối tượng, xếp hạng, nhiều bước) đi thêm **planner bằng code** ([evidence.py](backend/app/rag/evidence.py), [agent/](backend/app/rag/agent/)): router nhận dạng câu bằng quy tắc, planner tra từng đối tượng/biến thể/bước trong PostgreSQL rồi gộp với bằng chứng tra cứu, `mode="agentic"`. Phần này không gọi Gemini, nên vẫn đúng 1 request. Tắt bằng `AGENTIC_CHAT=false` trong `.env` rồi `make backend`.

Câu chưa rõ được trả lời thay vì hỏi lại: `Rosaria` nêu từng đối tượng trùng tên (NPC trước); `Lothric Knight Sword Heavy có sát thương bao nhiêu?` trả sát thương ở +0 và +10; `Claymore +10 physical damage?` dùng nhánh nâng cấp chuẩn. Chỉ câu không có đối tượng nào như `Cái đó dùng ở đâu?` mới được hỏi lại, và chính lượt viết đáp án trả `needs_clarification=true`. Khi model chính hết hạn mức (429) hoặc quá tải (503), backend dùng `GEMINI_FALLBACK_MODEL=gemini-3.1-flash-lite` trong `.env`.

Compose truyền rõ hai biến Gemini vào backend; Python đọc qua `settings`. Backend gọi REST Interactions API bằng `httpx` đã có, timeout 30 giây, không tự thử lại, `store=false`. Bước trả lời nhận tối đa 5 đoạn bằng chứng (câu phức có planner: tối đa 12), mỗi đoạn tối đa 8.000 ký tự. Không gửi toàn bộ database hoặc API key trong nội dung prompt. Lời gọi tiêu thụ hạn mức/chi phí của project Google. Mỗi câu gọi Gemini một lượt; backend không lưu lịch sử hoặc stream câu trả lời, chỉ dùng tối đa 2 lượt trước do web gửi kèm.

Backend kiểm tra JSON và ID nguồn, lấy URL từ dữ liệu PostgreSQL. Với câu phức, validator còn lược những câu có số hoặc tên không nằm trong nguồn đã trích (ghi chú trong `warnings`). Điều này vẫn chưa chứng minh mọi phát biểu của LLM đều đúng. Bộ 40 câu hiện đánh giá tra cứu, chưa đánh giá đầy đủ chất lượng câu trả lời LLM.

## 5. Theo dõi và dừng

| Muốn làm gì? | Lệnh |
| --- | --- |
| Xem trạng thái container | `make ps` |
| Theo dõi log API | `make logs-backend` |
| Dừng riêng backend API, PostgreSQL/Qdrant/Redis vẫn chạy | `make stop-backend` |
| Dừng dự án, giữ container và dữ liệu | `make stop` |
| Xóa container/network và image các service, giữ dữ liệu | `make clean` |
| **Xóa cả dữ liệu PostgreSQL, vector/snapshot Qdrant**, container và image | `make reset` |

Ctrl+C khi xem log chỉ thoát xem log. Dùng `make stop` để dừng dịch vụ. Sau khi sửa code hoặc prompt trong backend/app/rag/prompts/, chạy lại `make backend` để cập nhật image/container. Chỉ sửa README/docs thì không cần build.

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

`make clean` và `make reset` dùng Compose CPU, nên image GPU riêng có thể vẫn còn. Điều này không thay đổi việc `make reset` xóa các volume database/vector đã nêu.

## 6. Dữ liệu lưu ở đâu?

| Nội dung | Nơi lưu |
| --- | --- |
| Văn bản, thực thể, thông số, quan hệ | Volume `postgres_data` → `/var/lib/postgresql` trong container |
| Vector và payload | Volume `qdrant_data` → `/qdrant/storage` trong container |
| Snapshot Qdrant khi được tạo | Volume `qdrant_snapshots` → `/qdrant/snapshots` trong container |
| Trọng số model và tokenizer | `models/huggingface/` trên máy, bind mount cho backend |
| Redis | Bộ nhớ và tmpfs, không lưu bền |

Tên volume thường có tiền tố `ashen-wan_`. Dừng hoặc tạo lại container vẫn giữ dữ liệu trong volume. `make down` gỡ container/network nhưng giữ named volume; xóa volume sẽ mất dữ liệu trong đó.

<a id="versions-and-ports"></a>

## 7. Đọc code và tra cứu

| Cần đọc | File |
| --- | --- |
| Tổng hợp kiến thức đã học: Docker, volume, Python, database, embedding và CPU/GPU | [docs/learning-notes.md](docs/learning-notes.md) |
| Lệnh Make, thứ tự gọi Docker, lỗi thường gặp | [docs/makefile.md](docs/makefile.md) |
| Sơ đồ Mermaid toàn dự án: hệ thống, tầng, nạp dữ liệu, luồng chat, planner, dữ liệu, web, kiểm thử | [docs/architecture.md](docs/architecture.md) |
| Sơ đồ import, hàm gọi nhau và tham số | [docs/code-guide.md](docs/code-guide.md) |
| API và ví dụ truy vấn | [docs/api.md](docs/api.md) |
| Giao diện chat, cách chạy npm/Docker và sơ đồ import frontend | [docs/frontend.md](docs/frontend.md) |
| Báo cáo lịch sử: kiểm tra 90 câu chat, lỗi đã tái hiện và cách đã sửa (thời điểm còn planner) | [docs/chat-evaluation.md](docs/chat-evaluation.md) |
| Bảng PostgreSQL và payload Qdrant | [docs/data-format.md](docs/data-format.md) |
| Cổng host/container, mount và vận hành | [docs/operations.md](docs/operations.md) |
| Cấu hình model, giới hạn và lịch sử kiểm tra | [docs/decisions.md](docs/decisions.md) |

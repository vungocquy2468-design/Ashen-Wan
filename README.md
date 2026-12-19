# Ashen Wan

Hỏi đáp có nguồn về Dark Souls III. Chat dùng một agent OpenAI Responses (`gpt-6-luna`/low) tự chọn công cụ tra cứu, tối đa ba lượt mỗi lần chạy và bắt đầu lại một lần khi thiếu bằng chứng ([openai-migration](docs/openai-migration.md), [chat-restart](docs/chat-restart.md)). Đăng nhập Google/Discord (cookie HttpOnly, DB chỉ giữ SHA-256, không lưu email; [Google](docs/google-login.md), [Discord](docs/discord-login.md)); admin theo Discord User ID trong `ADMIN_DISCORD_IDS` khóa/mở chat và xem log ([quản lý tài khoản](docs/admin-account-access.md)); chế độ khách tùy chọn có [hạn mức](docs/guest-quota.md). Câu trả lời kèm ảnh nhận diện đã duyệt cho 1.450/1.588 thực thể gốc ([hợp đồng ảnh](docs/answer-images.md)). Đang chạy tại https://ashenwan.io.vn ([deploy](docs/deploy.md)).

**CPU mặc định cho người dùng; cấu hình GPU NVIDIA dành riêng cho máy của author.**

Compose gốc dùng PyTorch CPU và `EMBEDDING_DEVICE=cpu`. Phần [GPU NVIDIA](#docker-gpu) dành riêng cho máy của author, dùng chung code, cache model và dữ liệu. Người clone dự án dùng hướng dẫn CPU mặc định.

Backend dữ liệu Dark Souls III dùng chung cho web và Discord bot. Hiện có FastAPI, nhập CSV vào PostgreSQL, embedding bằng Qwen, tìm kiếm Qdrant và API hỏi đáp agentic bằng OpenAI có nguồn. Web có chat và đăng nhập Google/Discord phía server. [Bot Discord](docs/discord-bot.md) dùng slash commands hoặc chat thường trong một kênh đã cấu hình và xác thực riêng tới backend; lịch sử hội thoại trên server chưa triển khai.

Tra cứu kết hợp tên trong PostgreSQL với vector. Câu có tên/cấp/infusion như `Lothric Knight Sword Heavy +10` lấy đúng biến thể và facts; không tìm thấy thì cảnh báo, không thay bằng cấp gần giống. Gõ sai tên như `Claymor Heavy +10` vẫn được sửa thành Claymore. `/api/search` trả bằng chứng, còn `/api/chat` dùng OpenAI tổng hợp câu trả lời từ bằng chứng đó. Chi tiết response ở [docs/api.md](docs/api.md).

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

**Giai đoạn B — trả lời câu hỏi** (`POST /api/chat`), agentic RAG một agent:

```text
routes/chat.py          ← Nhận request, đổi lỗi thành mã HTTP
└── chat_service.py     ← Giao câu hỏi cho agent, dựng response
    ├── chat_cache.py              ← Redis: hit trả đáp án đã kiểm; miss/bypass chạy agent bên dưới
    ├── agent/loop.py               ← VÒNG LẶP AGENT: tối đa 3 lượt, mỗi lượt gọi OpenAI (HTTP có thể retry)
    │   ├── generator.py: call_agent()  ← OpenAI TỰ CHỌN công cụ (function calling)
    │   └── agent/tools.py              ← Server chỉ chạy công cụ agent gọi (0 request):
    │       ├── search                  ←   full-text PostgreSQL + vector Qdrant, gộp RRF
    │       ├── find_entity             ←   tên ngắn / gõ sai → tên thật + bằng chứng
    │       ├── get_entity              ←   đoạn văn một đối tượng; nhiều section lấy luân phiên trong limit
    │       ├── get_variant · rank      ←   chỉ số đúng cấp/infusion, xếp hạng
    │       ├── related                 ←   quan hệ (tạo từ gì, rơi ra gì…)
    │       └── final_answer            ←   câu trả lời + trích dẫn; lượt cuối chỉ được gọi cái này
    └── agent/answer.py             ← Đối chiếu đoạn trích với bằng chứng, dựng bảng chỉ số từ facts
```

Agent quyết định mọi bước: tra gì, viết chuỗi tìm kiếm nào, khi nào trả lời. Server không có router, planner hay regex đoán ý câu hỏi. Mục tiêu: **lượt 1 lấy bằng chứng, lượt 2 trả lời**, lượt 3 chỉ dự phòng khi thiếu thông tin. **Trần cứng ba lượt mỗi lần chạy**, tối đa hai lần chạy nếu thiếu bằng chứng; cấu hình `AGENT_MAX_ROUNDS` chỉ nhận 1–3. Chào hỏi có thể kết thúc ở lượt 1. Luồng dạng chữ: [architecture.md — mục 0](docs/architecture.md#0-luồng-một-câu-hỏi--đọc-nhanh). Response có `stats` (bảng chỉ số agent chọn, số đọc thẳng từ database), `requests` (số lượt agent, chưa cộng riêng HTTP request do retry) và `steps` (công cụ agent đã gọi).

Đo chất lượng chat: [chat-evaluation.md](docs/chat-evaluation.md); lý do thiết kế: [decisions.md](docs/decisions.md#chat-agentic-rag-một-agent).

Terminal của `make dev` hoặc `make logs-api` hiện `requests=N http_requests=M cache=... trace_id=...` trên dòng câu hỏi. `requests` đếm lượt agent, `http_requests` đếm lần thử HTTP OpenAI kể cả retry; lỗi chưa có kết quả đếm có thể hiện `requests=?`. Log JSON đo từng lượt model/công cụ/cache và tổng thời gian. Cache Redis mặc định 10 phút, chỉ lưu đáp án đã kiểm nguồn và có bản dịch; hit trả `cache_hit=true`, hai bộ đếm bằng 0. Khóa xét cả history; `use_cache=false` bỏ qua cache. Sau khi thay dữ liệu cần tăng `CHAT_CACHE_VERSION`. Xem [đo hiệu năng và cache](docs/chat-performance.md). Lỗi đầu ra 502 có thêm `agent_output_error` để biết thiếu lời gọi công cụ hay sai cấu trúc trả lời, kèm trường lỗi đã lọc; [hướng dẫn chẩn đoán](docs/chat-performance.md#chẩn-đoán-lỗi-đầu-ra-502).

Câu trả lời dùng số nguồn ngắn `[1]`, `[2]` thay cho mã chunk dài. Backend chuẩn hóa cả khi OpenAI chèn mã SHA-256 trong ngoặc, chỉ giữ ký hiệu của nguồn đã kiểm tra; phần Nguồn tham khảo vẫn mở được như trước.

Sau câu trả lời AI, web hiển thị ảnh/Thông số (nếu có) rồi khung **Trích nội dung** gộp bản dịch tiếng Việt của các nguồn. Bản gốc xem bằng cách bấm số nguồn [n] ngay trong câu trả lời; mục Nguồn tham khảo thu gọn bên dưới đã bỏ theo yêu cầu. OpenAI dịch toàn văn ngay trong `final_answer.citations[].text_vi`, giữ trần 3 lượt mỗi lần chạy. Bản dịch dài có thể tăng thời gian trả lời.

**Trích nội dung** mặc định thu gọn, bấm tiêu đề để mở/đóng. Bấm số nguồn `[n]` trong câu trả lời mở hộp riêng cho đúng nguồn; bấm ra ngoài hoặc Escape đóng hộp và trả focus về số vừa bấm. Hộp không có nút ×, dùng dữ liệu đã nhận, không gọi thêm OpenAI/API.

Tin nhắn người hỏi mang nhãn **Ashen One**; trợ lý vẫn là **Ashen Wan**. Câu hỏi chỉ xác định nhân vật chính/Ashen One được trả lời từ quy ước vai của ứng dụng: đó là nhân vật người chơi điều khiển, “chính là bạn”. Câu hỏi về cốt truyện, nhiệm vụ, chỉ số… vẫn tra và trích nguồn.

Khi dịch lời thoại Fire Keeper, cô tự xưng **“tôi”** (của tôi), gọi người chơi là **“người”** (của người); không dùng “ta”/“ngươi”. Áp dụng cho câu trả lời và Trích nội dung mới. Văn bản nguồn và quote dùng để kiểm chứng giữ nguyên. Quy ước nằm trong prompt/mô tả công cụ; chưa đo lại mọi lời thoại bằng OpenAI thật.

Code chia thành các tầng: **API** (`app/api`, nhận/trả HTTP) → **service** (`app/services`, điều phối) → **RAG** (`app/rag`, tìm bằng chứng và sinh câu trả lời) → **storage** (`app/storage`, PostgreSQL/Qdrant). Mỗi tầng chỉ gọi tầng bên dưới; [test_architecture.py](backend/tests/unit/test_architecture.py) kiểm tra chiều import, nợ còn lại ghi trong [roadmap](docs/roadmap.md#việc-còn-mở). `GET /api/search` dùng pipeline tra cứu theo quy tắc (`retriever.py`), không gọi OpenAI; luồng chat không dùng pipeline này. Sơ đồ chi tiết từng file nằm trong [code-guide.md](docs/code-guide.md); sơ đồ trực quan bằng Mermaid (hệ thống, tầng, luồng chat, dữ liệu) nằm trong [architecture.md](docs/architecture.md).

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

Mở **http://localhost:25173**. Lệnh build, migrate rồi bật web, backend CPU và ba dịch vụ lưu trữ. Nếu `DISCORD_TOKEN` có giá trị, lệnh tự build, đăng ký slash command và bật bot theo [cấu hình Discord](docs/discord-bot.md). Lệnh không nhập CSV hoặc tạo lại vector. Giao diện dùng ảnh Firelink Shrine làm nền và PNG Darksign làm favicon. Lịch sử chỉ giữ trong phiên trang đang mở; mỗi câu hỏi gửi kèm 2 lượt trước để hỏi tiếp được ("Tìm nó ở đâu?"). Sau khi bật, lệnh in địa chỉ các cổng rồi theo dõi lượt gọi API; Ctrl+C chỉ thoát xem log. Muốn máy khác trong LAN/Radmin VPN vào, đặt `WEB_BIND=0.0.0.0` trong `.env`; máy đó không đăng nhập Google/Discord được qua IP, nên đặt thêm `GUEST_CHAT_ENABLED=true` để họ chat với tư cách khách ([chế độ khách](docs/admin-account-access.md#chế-độ-khách)), có [hạn mức](docs/guest-quota.md) để giới hạn token. Chi tiết: [hướng dẫn frontend](docs/frontend.md).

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

Cần Docker đang chạy Linux containers và GNU Make. Windows: `winget install --id ezwinports.make -e`, thêm `C:\Program Files\Git\usr\bin` (có `sh.exe`) vào cuối PATH người dùng rồi mở lại terminal; xem [lỗi thường gặp](docs/makefile.md#7-lỗi-thường-gặp). Python **3.13.5**, PyTorch CPU và các thư viện được cài trong image; không cần tạo `.venv` hoặc cài chúng trên máy.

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

Giữ đủ các CSV và báo cáo trong dataset. Image Docker không chứa dataset, model hoặc bản sao database của máy khác. Có thể để kho ảnh trống khi chỉ dùng hỏi đáp văn bản. Tạo `.env` từ `.env.example`, điền OpenAI API key và cấu hình OAuth hoặc chế độ khách nếu muốn sử dụng chat. Trên Linux, thư mục model cần cho UID 10001 ghi cache và kho ảnh cần quyền đọc cho user này.

<a id="first-run"></a>
<a id="infrastructure"></a>
<a id="docker-cpu"></a>

## 3. Chạy lần đầu hoặc nạp lại sau reset

Mặc định trên máy phát triển và VPS là `categories_vs2` và collection `ashen_chunks_qwen3_v2`. Nếu nâng cấp từ v1, kiểm tra `QDRANT_COLLECTION` trong cấu hình cũ và làm theo [hướng dẫn chuyển dữ liệu](docs/makefile.md#data-quality) trước khi khởi động lại backend.

### CPU — mặc định

**Nếu chạy lần đầu hoặc vừa dùng `make reset`:** chạy lần lượt các lệnh dưới đây tại gốc dự án. Docker Engine phải đang chạy và bộ CSV phải có trong `data/categories_vs2/`.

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
| `make ingest` | Mount CSV và kho ảnh chỉ đọc, kiểm tra rồi nhập vào PostgreSQL; nếu manifest ảnh v2 có mặt, nhập ánh xạ ảnh trong cùng transaction |
| `make index` | Đọc văn bản PostgreSQL, tạo embedding bằng CPU và ghi vector vào Qdrant |
| `make backend` | Bật API ở nền; dùng cùng dữ liệu và cache model vừa chuẩn bị |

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

**Có thể kết hợp hai thiết bị như vậy.** Trên máy của author, bật Docker Desktop, chuẩn bị CSV trong `data/categories_vs2/`, rồi chạy từng lệnh tại gốc dự án. Chờ mỗi lệnh hoàn thành; nếu lỗi thì xử lý trước khi sang bước tiếp theo.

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
| `POST /api/chat` | `{"query": "Wolf Ring có tác dụng gì?"}` | Câu trả lời của OpenAI kèm nguồn `[1]`; cần `OPENAI_API_KEY` ([chi tiết](#openai-chat)) |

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

**Đo tìm kiếm trên local.** [Bộ 340 câu hỏi người chơi](docs/chat-evaluation.md#bộ-câu-hỏi-người-chơi-trên-local) bao phủ 19 nhóm. Sau `make build`, dùng `make check-player` để đối chiếu nguồn trong CSV và `make evaluate-player` để đo top 5 trên 310 câu độc lập. Thêm `GROUP=farming` để chỉ đo 20 câu về farm. Hai lệnh này không gọi OpenAI.

Dùng `make check-holdout` để kiểm tra [100 câu tiếng Việt](backend/tests/fixtures/holdout_cases.json) đã dùng để chỉnh tìm kiếm và `make evaluate-holdout` để đo 90 câu có nguồn. Hybrid có thể tìm theo tác dụng, ngoại hình và hành động dù người chơi chưa biết tên. Với [50 câu giai đoạn 5](backend/tests/fixtures/pilot_cases.json), dùng `make check-player PLAYER_CASES=pilot_cases.json` hoặc `make evaluate-player PLAYER_CASES=pilot_cases.json`. Các lệnh này chỉ chạy local, không gọi OpenAI. [Cách đọc kết quả](docs/chat-evaluation.md#giai-đoạn-5).

Bộ [200 câu giai đoạn 7](backend/tests/fixtures/challenge_cases.json) có 175 truy vấn độc lập, 15 câu nối tiếp và 10 câu cần hỏi lại hoặc thiếu dữ liệu. Dùng `make check-player PLAYER_CASES=challenge_cases.json` để kiểm nguồn. [Cách chấm lại bằng dữ liệu đã lưu](docs/chat-evaluation.md#giai-đoạn-7) không gọi OpenAI.

**Hồi quy chat trả phí.** Bộ mặc định `chat_cases.json` có 44 ca. `make evaluate-chat` gọi OpenAI thật, tính phí theo token. Chỉ chạy khi được phép, ưu tiên `ONLY` khi kiểm một phần. Mỗi lần chạy agent tối đa ba lượt, có thể bắt đầu lại một lần nếu thiếu thông tin hoặc nguồn hợp lệ. Retry HTTP có thể tăng số request. Chạy `make build` trước nếu vừa sửa code.

```powershell
make evaluate-chat
```

Chạy riêng vài câu: `make evaluate-chat ONLY="C26 C33"`. Thêm `JUDGE=1` để OpenAI chấm độ trung thực của từng câu trả lời so với nguồn (thêm 1 request mỗi câu, chỉ chạy offline). Lệnh trả mã lỗi khi có câu `fail`. Thêm câu mới vào JSON mỗi khi phát hiện lỗi, để lỗi đó không quay lại.

Kết quả `/api/search` là các đoạn văn có nguồn. Muốn nhận câu trả lời do OpenAI tổng hợp, dùng `/api/chat` bên dưới. Chi tiết tham số và mã lỗi nằm trong [docs/api.md](docs/api.md).

<a id="openai-chat"></a>

### Hỏi đáp có nguồn bằng OpenAI

Dùng [GPT-6 Luna](https://developers.openai.com/api/docs/models/gpt-6-luna), model ID gpt-6-luna, qua OpenAI Responses. Qwen vẫn làm embedding; không cần tạo lại vector.

Đặt `OPENAI_API_KEY` trong `.env` tại gốc dự án; `OPENAI_MODEL=gpt-6-luna`. Xem các biến trong [.env.example](.env.example), giữ các cấu hình khác ở mặc định. Máy này đã có `.env`; người clone cần tự cung cấp key. File thật được loại khỏi Git và Docker build context; không ghi key vào code hoặc tài liệu.

Chạy `make backend`, mở **http://localhost:28000/docs** → **POST /api/chat** → **Try it out**, nhập:

```json
{"query": "Lothric Knight Sword Heavy +10 có sát thương vật lý bao nhiêu?"}
```

Nhấn **Execute**: response có `answer`, `sources`, `insufficient_evidence`, `mode` (`agentic`), `warnings`, `stats` (bảng chỉ số đọc thẳng từ database, mỗi dòng có nguồn), `requests` và `steps`. Ký hiệu `[1]` trong câu trả lời trỏ tới nguồn có `id=1`. Đổi key trong `.env` rồi chạy lại `make backend` để cập nhật container.

Agent tự xử lý tên ngắn, tên gõ sai và câu không nêu tên: ví dụ `Rosaria ở đâu?` → agent gọi `find_entity(name="Rosaria", table="npcs", sections=["location"])`, nhận tên và bằng chứng ngay trong cùng kết quả. `get_entity` cũng tìm tên gần đúng nếu tên chính xác không có. Câu hỏi tìm người/vật và vị trí dùng `search(read_sections=["location"])` để lấy cả ngữ cảnh trong lần tra đầu. Yêu cầu STR/DEX lấy từ chỉ số gốc của `get_entity`; sát thương/scaling phụ thuộc cấp dùng `get_variant`. Cấp không tồn tại (`+99`) trả `insufficient_evidence` kèm các cấp có thật, không thay bằng cấp khác.

Tìm kiếm hybrid của agent có thể bổ sung đoạn giải thích cho ghi chú ngắn hoặc công dụng của món đồ ngay trong giới hạn kết quả. Khi tra nâng cấp, `get_variant` có thể trả tên gần đúng kèm chỉ số đúng hệ và cấp để agent đối chiếu. Với câu so sánh, agent được hướng dẫn lấy nguồn của từng bên trong cùng lượt. Xem [cách chọn bằng chứng](docs/agent-turns-and-tools.md#chọn-bằng-chứng-cho-câu-hỏi-có-nhiều-phần).

### Agent và ngân sách request

POST /api/chat chạy vòng lặp agent ([loop.py](backend/app/rag/agent/loop.py), prompt [agent.md](backend/app/rag/prompts/agent.md)). Model bắt buộc gọi công cụ, tối đa bốn công cụ được thực thi mỗi lượt mặc định; lượt cuối chỉ final_answer. final_answer kết thúc ngay, kể cả khi response còn tool khác. Không chuyển model dự phòng.

Compose truyền OPENAI_API_KEY, OPENAI_MODEL, OPENAI_REASONING_EFFORT, OPENAI_MAX_OUTPUT_TOKENS và AGENT_MAX_ROUNDS/AGENT_MAX_TOOL_CALLS vào backend. Transport dùng SDK chính thức `openai==3.63.0` (`from openai import OpenAI`) qua Responses, HTTPX2 và `max_retries=0`; vòng retry của dự án giữ tối đa một lần. `store=false`, replay output gồm reasoning mã hóa. Trần output mặc định 16.384/lượt; judge offline 2.048. Source preview 400 ký tự và source_text tối đa 8.000 ký tự giữ nguyên, gửi toàn văn mỗi chunk một lần; history tối đa hai lượt. Key không vào prompt.

Mạng/timeout/5xx, 429 rate limit tạm thời và JSON HTTP lỗi được retry tối đa một lần trong lượt; không dự phòng hoặc chạy lại câu. Không retry auth/quyền/config, hết credit hoặc incomplete/đầu ra sai schema. Agent timeout đầu 120 giây, cửa sổ tổng 150 giây; judge 30/60 giây. Số lượt vẫn tối đa ba, HTTP tối đa hai/lượt. Xem [hợp đồng chuyển provider](docs/openai-migration.md).

Agent trích nguyên văn từng nguồn và dịch sang tiếng Việt. Khi mất nguồn được dẫn hoặc thiếu nguồn riêng cho một bên so sánh đã khai báo, backend chặn đáp án và áp dụng [giới hạn bắt đầu lại](docs/chat-restart.md). Các số chưa khớp, nguồn chưa đánh dấu và bản dịch thiếu được báo trong `warnings`. Các kiểm tra tự động chưa đánh giá hết ý nghĩa của câu trả lời.

## 5. Theo dõi và dừng

Triển khai lên VPS (HTTPS, sao lưu/khôi phục): [docs/deploy.md](docs/deploy.md).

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

CSV trong `data/categories_vs2/` và cache model trong `models/` vẫn được giữ. Sau đó phải build, tạo bảng, nhập CSV và tạo lại vector theo [hướng dẫn nạp lại](docs/makefile.md#xóa-dữ-liệu-và-nạp-lại-từ-đầu).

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
| Giải thích từ 5 ảnh: 3 lượt OpenAI, 7 công cụ, nhiều lời gọi trong một lượt và cách đếm request | [docs/agent-turns-and-tools.md](docs/agent-turns-and-tools.md) |
| Tổng hợp kiến thức đã học: Docker, volume, Python, database, embedding và CPU/GPU | [docs/learning-notes.md](docs/learning-notes.md) |
| Lệnh Make, thứ tự gọi Docker, lỗi thường gặp | [docs/makefile.md](docs/makefile.md) |
| Sơ đồ Mermaid toàn dự án: hệ thống, tầng, nạp dữ liệu, luồng chat, vòng lặp agent, dữ liệu, web, kiểm thử | [docs/architecture.md](docs/architecture.md) |
| Hướng dẫn cho Claude Code: đọc gì trước, quy ước làm việc, cách chạy test, hạn mức OpenAI (tự nạp mỗi phiên) | [CLAUDE.md](CLAUDE.md) |
| Sơ đồ import, hàm gọi nhau và tham số | [docs/code-guide.md](docs/code-guide.md) |
| API và ví dụ truy vấn | [docs/api.md](docs/api.md) |
| Giao diện chat, cách chạy npm/Docker và sơ đồ import frontend | [docs/frontend.md](docs/frontend.md) |
| Báo cáo lịch sử: kiểm tra 90 câu chat, lỗi đã tái hiện và cách đã sửa (thời điểm còn planner) | [docs/chat-evaluation.md](docs/chat-evaluation.md) |
| Bảng PostgreSQL và payload Qdrant | [docs/data-format.md](docs/data-format.md) |
| Cổng host/container, mount và vận hành | [docs/operations.md](docs/operations.md) |
| Cấu hình model, giới hạn và lịch sử kiểm tra | [docs/decisions.md](docs/decisions.md) |

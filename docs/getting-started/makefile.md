# Hướng dẫn Makefile

Cache đáp án Redis và log đo hiệu năng: [performance.md](../agent/performance.md). Sau khi thay dữ liệu qua ingest/index, tăng `CHAT_CACHE_VERSION` trong `.env` rồi chạy `make backend`/`make dev`. `make evaluate-chat` luôn bỏ qua cache và vẫn tốn quota OpenAI; cache hit khi chat thông thường có thể dùng 0 lượt/0 HTTP OpenAI.

Trang này giải thích các lệnh trong [Makefile](../../Makefile). **Máy mới:** làm theo [hướng dẫn cài đặt](installation.md#fresh-clone). **Đã có dữ liệu và vector:** xem ngay [Bật lại và dừng](#daily-use).

Để phân biệt lệnh nào giữ hoặc xóa database, đọc [bảng tạo, dừng và xóa](#lifecycle).

Báo cáo `make evaluate-chat` ghi `results`, `steps`, `requests` và `agent_requests.by_rounds`. Bộ mặc định có 44 ca. Mỗi ca gọi service một lần, agent có thể bắt đầu lại một lần nếu thiếu thông tin hoặc nguồn hợp lệ. Retry HTTP nằm trong lượt lỗi. `JUDGE=1` thêm một lượt chấm có usage riêng cho từng đáp án có nguồn. Không suy số HTTP request thực từ số lượt agent. Điểm `pass` giữ tiêu chí gốc. `pass_with_alternatives` tính thêm những trường hợp có nguồn tương đương đã duyệt, liệt kê trong `equivalent_only`.

Terminal đang theo dõi API qua `make dev` hoặc `make logs-api` cũng hiện `requests=N` trên từng dòng chat, lấy từ số lượt agent trong kết quả câu hỏi. Ví dụ: `POST /api/chat → 200 (2.8s) requests=2 "Uchigatana yêu cầu những chỉ số gì?"`. `requests=?` nghĩa là câu hỏi bị lỗi trước khi có kết quả đếm; không suy ra đã dùng 0 lượt. Sau khi backend được tạo lại, mở lại `make logs-api` nếu terminal theo dõi container cũ đã dừng.

## Kiểm tra máy mới

| Lệnh | Phạm vi |
| --- | --- |
| `make setup-check` | Kiểm tra Docker Linux, Compose local, `.env`, dataset, manifest và file ảnh. Nhận cùng `DATA_DIR`, `DATASET` và `INGEST_MEDIA` với ingest. Kho ảnh luôn ở `data/media/` của dự án. |
| `make setup-check BACKUP=backups/20261220-120000` | Kiểm tra dump, snapshot theo collection, SHA-256 nếu có và ứng dụng đang chạy trên máy đích. Không yêu cầu CSV. |
| `make model` | Sau `make build`, thử nạp model từ cache, cho phép tải khi thiếu. Dùng khi đã có vector. |

`setup-check` dùng Python 3.10+ trên host, không ghi database. Có thể chỉ định `SETUP_PYTHON=python3`. Xử lý `[FAIL]` trước khi tiếp tục. Xem [thứ tự cài đặt và cách đọc cảnh báo](installation.md#fresh-clone).

## Kiểm tra tài liệu

`make docs-check` dùng Git và Python 3.10+ trên host. Lệnh chỉ đọc file, trả mã lỗi khi liên kết nội bộ, đích trong trang hoặc lệnh Make không hợp lệ. Xem [phạm vi kiểm tra](../README.md#kiểm-tra-tài-liệu).

<a id="data-quality"></a>

## Kiểm tra dữ liệu local

Các lệnh `data-*` dùng môi trường Python của `Scraping-ds3` có gói `ds3_rag`, mặc định tại `../Scraping/Scraping-ds3/.venv`. Có thể truyền `SCRAPER_DIR` hoặc `QUALITY_PYTHON`. Khi dựng hoặc đối chiếu v2, cần `data/archive/categories_vs1.zip`, `data/media/entity_images.csv` và nguồn bổ sung trong `data/quality_sources`. Script kiểm SHA-256 toàn bộ ZIP trước khi giải nén vào thư mục tạm. Giữ nguyên bản ZIP gốc vì nén lại có thể làm đổi hash. Các lệnh nhập, lập chỉ mục, tra cứu và thu ảnh chỉ dùng v2.

| Lệnh | Tác dụng |
| --- | --- |
| `make data-audit` | Đếm đoạn trùng, nhiễu, trang lỗi, chỉ số trống và quan hệ chưa nối trong v2 và so sánh với v1 nếu có ZIP. Khi có `Scraping-ds3/data/raw`, đối chiếu ô HP, Poise, Souls trống của bản mới nhất theo URL, biến thể và NG. |
| `make data-clean` | Dùng curl tải trang còn thiếu và bảng sát thương Regulation 1.35 đã ghim SHA-256 vào `quality_sources`, tạo bảng, quan hệ và chunk trong thư mục tạm rồi công bố `categories_vs2`. Khi v2 đã tồn tại, lệnh kiểm tra lại bản đó. |
| `make data-validate` | Kiểm SHA-256 đầu vào và lore, thứ tự phần tiếp nối, token, chủ sở hữu ảnh, bốn dòng sát thương đã đối chiếu và liên kết Two-handing với Strength, rồi chạy validator nhập liệu bằng Docker. |
| `make validate-data` | Kiểm tra cấu trúc, hash CSV và file của danh mục ảnh v2 nếu có manifest bằng Docker. |

`make ingest` và `make validate-data` mặc định đọc `categories_vs2`. Cả hai kiểm ảnh từ `data/media/` (mount `/media` như API) nếu có manifest; ingest nhập metadata ảnh cùng transaction kiến thức. Nếu thiếu manifest, kết quả báo `images.status=skipped`. `INGEST_MEDIA=0` chỉ kiểm/nhập CSV; các dataset khác v2 mặc định tắt bước nhập ảnh và có thể dùng `INGEST_MEDIA=1` nếu kho ảnh tương ứng. Với database trống, dùng `make ingest` rồi `make index` với collection mặc định `ashen_chunks_qwen3_v2`. Nếu đang chạy v1, sao lưu trước, kiểm tra v2 trong database và collection riêng rồi chuyển đồng bộ bốn bảng kiến thức và collection, giữ tài khoản và ảnh. Ingest từ chối khi còn ID cũ dư. Đặt lại `QDRANT_COLLECTION` nếu cấu hình cũ ghi đè mặc định, tăng `CHAT_CACHE_VERSION` khi thay dữ liệu rồi tạo lại backend. Khi khôi phục bản v1, dùng đúng database v1 và `ashen_chunks_qwen3_v1`.

## Mở giao diện chat

Bot Discord dùng profile `discord`. Cấu hình token, application ID, server ID và khóa bot trong `.env`. `make bot` tự kiểm tra cấu hình, build backend và bot, migrate, chờ API sẵn sàng, đăng ký lệnh rồi bật bot. `make bot-register` chỉ thực hiện đến bước đăng ký. `make bot-logs` xem log, `make stop-bot` dừng container. `/bot-control` tạm dừng hoặc bật hỏi đáp. `/ask-control` chọn cách hỏi. [Hướng dẫn bot](../discord/bot.md).

Đã có dữ liệu và vector, chạy tại gốc dự án:

```powershell
make dev
```

Mở **http://localhost:25173**. Lệnh gọi `up`, build và migrate backend, bật API/web, chờ healthcheck. Bot chỉ khởi động khi chạy riêng `make bot`. Sau đó lệnh in địa chỉ và theo dõi log API. Dữ liệu và vector đã nhập được sử dụng lại.

| Lệnh | Tác dụng | Dữ liệu PostgreSQL/Qdrant |
| --- | --- | --- |
| `make dev` | Build và bật web, API CPU và hạ tầng, in địa chỉ rồi theo dõi lượt gọi API (Ctrl+C chỉ thoát xem log) | Giữ |
| `make bot` | Chuẩn bị backend, đăng ký lệnh và bật bot Discord ở nền. Không khởi động web | Giữ |
| `make logs-api` | Theo dõi lượt gọi API, mỗi lượt một dòng: giờ, địa chỉ khách đã mở (localhost/Wi-Fi/Radmin), mã khách theo trình duyệt, IP khách (Docker Desktop chỉ thấy gateway 172.x; VPS thấy IP thật, production che bớt), request, mã trả về, thời gian, câu hỏi chat | Giữ |
| `make urls` | In địa chỉ mọi cổng đang mở; `make dev` tự gọi ở cuối. Khi `WEB_BIND=0.0.0.0` (trong `.env`) in thêm IP LAN/Radmin cho máy khác | Giữ |
| `make stop-web` | Chỉ dừng web, API vẫn chạy | Giữ |
| `make logs-web` | Theo dõi log web; Ctrl+C thoát xem log | Giữ |

`make backend` vẫn chỉ bật API và hạ tầng. `make stop` dừng cả web nếu đang chạy. Khi sửa frontend chạy lại `make dev`; thư viện trong image được cài từ `web/package-lock.json` bằng `npm ci`. Hướng dẫn npm, sơ đồ import và giới hạn hiện tại ở [frontend.md](../architecture/frontend.md).

## 1. Chạy lệnh ở đâu?

Chạy tại **gốc dự án**, nơi có Makefile và docker-compose.yml. Máy cần GNU Make và Docker đang chạy. Python và các thư viện chạy trong container, không cần tạo môi trường Python trên máy.

Dùng nguyên cấu trúc thư mục:

```text
data/categories_vs2/                          ← Bộ CSV nguồn
data/media/                                   ← Manifest và ảnh đã duyệt (tùy chọn)
models/huggingface/                           ← Cache model được tải khi index
```

Make tự lấy các đường dẫn này. Các lệnh dưới đây không cần thêm tham số.

Dùng `docker-compose.yml`; backend và embedding trong Docker chạy bằng CPU. Không cần cài driver GPU, CUDA hoặc PyTorch trên máy.

Luồng CPU: Compose đặt `EMBEDDING_DEVICE=cpu` → `config.py` → `embeddings.py` truyền `device="cpu"`. Các lệnh có hậu tố `-gpu` ghép thêm `docker-compose.gpu.yml` để chọn `cuda`; không cần sửa code. Mặc định `auto` trong Python chỉ có tác dụng khi không có biến môi trường ghi đè.

### CPU — mặc định

Xem [thứ tự build, migrate, nhập dữ liệu và index](installation.md#first-run). Kết thúc bằng `make dev` cho web, `make bot` cho Discord hoặc `make backend` để chỉ chạy API cùng hạ tầng. Lệnh `make backend` chạy ở nền, không tự nhập CSV hay tạo vector.

Sau khi `make backend` hoặc `make backend-gpu` bật thành công, terminal in dòng `API docs: http://localhost:28000/docs`. URL lấy từ cấu hình của container đang chạy. Giữ **Ctrl + click** vào URL để mở bằng trình duyệt mặc định của Windows ở cửa sổ bên ngoài. `.vscode/settings.json` đặt `workbench.browser.openLocalhostLinks=false`, tắt việc tự mở localhost bằng trình duyệt tích hợp trong workspace này.

<a id="lifecycle"></a>

### Phân biệt các lệnh tạo, dừng và xóa

| Lệnh | Tác dụng | Dữ liệu PostgreSQL/Qdrant |
| --- | --- | --- |
| `make setup-check` | Kiểm tra trước khi cài đặt | Giữ |
| `make model` | Chuẩn bị cache model CPU | Giữ |
| `make build` | Build image backend CPU; chưa bật API | Giữ |
| `make backend` | Build/cập nhật image và bật API cùng hạ tầng | Giữ |
| `make stop` | Dừng container, giữ container/image/network/volume | Giữ |
| `make down` | Xóa container và network, giữ image/volume | Giữ |
| `make clean` | Xóa container, network và image của các service trong Compose, giữ volume | Giữ |
| `make reset` | Xóa container, network, image và các volume dữ liệu của dự án | **Xóa vĩnh viễn** |

Các thành phần trong bảng:

- **Image:** bản đóng gói code, Python và thư viện; backend được build theo `backend/Dockerfile`.
- **Container:** phiên chạy được tạo từ image. Dừng container chỉ dừng chương trình; xóa container gỡ phiên chạy đó.
- **Network:** mạng nội bộ cho container liên lạc. Dự án có `storage` cho backend/database và `app` cho backend/web/bot. Compose tự tạo lại network khi bật dịch vụ.
- **Volume:** nơi lưu bền, tách khỏi container. Dự án dùng `postgres_data`, `qdrant_data` và `qdrant_snapshots`; xóa các volume này sẽ mất dữ liệu bên trong.

Cột dữ liệu chỉ nói tới PostgreSQL/Qdrant. Redis giữ dữ liệu tạm và không lưu bền khi dừng. CSV nguồn trong `data/categories_vs2/` và cache model trong `models/` vẫn được giữ với cả sáu lệnh.

Sau `make down`, dùng `make backend` để tạo lại container/network. Sau `make clean`, build và bật lại theo mục bên dưới. Sau `make reset`, phải tạo bảng, nhập CSV và tạo lại vector như máy mới.

### Lệnh nạp dữ liệu, tạo vector và theo dõi

| Lệnh | Tác dụng | Dữ liệu PostgreSQL/Qdrant |
| --- | --- | --- |
| `make up` | Bật PostgreSQL, Qdrant và Redis; chưa bật API | Giữ dữ liệu đã có |
| `make migrate` | Tạo/cập nhật cấu trúc bảng theo migration | Cập nhật schema PostgreSQL; không tạo vector |
| `make ingest` | Kiểm tra và nhập CSV cùng danh mục ảnh v2 (nếu có manifest) vào PostgreSQL | Thêm/cập nhật PostgreSQL theo ID; Qdrant giữ nguyên |
| `make index` | Đọc văn bản PostgreSQL và tạo embedding bằng CPU | Giữ PostgreSQL; thêm/cập nhật vector Qdrant |
| `make evaluate` | Chạy 40 câu kiểm tra tên, biến thể/thông số, ngữ nghĩa và trường hợp phải trả rỗng; `RETRIEVAL_CASES=retrieval_queries_extended.json` chạy bộ mở rộng 46 câu (sai chính tả, từ khóa hiếm, từ trùng infusion, nhiều đối tượng); `SEARCH_TOOL=1` chấm công cụ `search` của agent (full-text + vector, RRF) với nguyên câu hỏi làm chuỗi tìm kiếm. Dùng `make evaluate SEARCH_TOOL=1 RETRIEVAL_CASES=agent_search_queries.json` cho 10 truy vấn gameplay | Chỉ đọc PostgreSQL/Qdrant; không index lại |
| `make check-player` | Kiểm [340 câu mô phỏng tình huống chơi](../agent/evaluation.md#bộ-câu-hỏi-người-chơi-trên-local) và nguồn trong `rag_chunks.csv`. Có thể lọc `GROUP=followup` hoặc `ONLY="P041 P311"` | Đọc CSV local, không gọi OpenAI. Dùng `PLAYER_CASES=challenge_cases.json` để kiểm 200 câu giai đoạn 7 hoặc `PLAYER_CASES=pilot_cases.json` để kiểm cả nguồn tương đương của F043. |
| `make evaluate-player` | Kiểm CSV rồi đo top 5 của `search` trên 310 câu độc lập. Hỗ trợ `GROUP=farming` hoặc `ONLY="P041 P281"` | Chỉ đọc PostgreSQL và Qdrant local, dùng Qwen, không gọi OpenAI |
| `make check-holdout` | Đối chiếu [100 câu hồi quy](../../backend/tests/fixtures/holdout_cases.json) với VS2. `GROUP=boundary` chọn 10 câu hỏi lại hoặc thiếu dữ liệu. | Đọc CSV local, không gọi OpenAI |
| `make evaluate-holdout` | Chấm top 5 trên 90 câu có đáp án của bộ H đã dùng để điều chỉnh tìm kiếm. Hỗ trợ `ONLY` và `GROUP`. | PostgreSQL, Qdrant và Qwen local |
| `make evaluate-player PLAYER_CASES=pilot_cases.json` | Đối chiếu 50 câu giai đoạn 5 với CSV, đo 45 câu có đáp án. Thay `evaluate-player` bằng `check-player` để chỉ kiểm dữ liệu. | Local, không gọi OpenAI |
| `make evaluate-chat` | Mặc định chạy [44 câu hồi quy](../../backend/tests/fixtures/chat_cases.json). `ONLY="C26 C33"` chọn vài ca. `CHAT_CASES=player_cases.json` đổi sang bộ 340 câu, nên giới hạn bằng `ONLY`. `JUDGE=1` chấm thêm từng đáp án có nguồn | Gọi OpenAI thật, tốn hạn mức |
| `make ps` | Xem trạng thái container | Giữ |
| `make logs` | Theo dõi log PostgreSQL, Qdrant và Redis | Giữ |
| `make logs-backend` | Theo dõi log API | Giữ |
| `make stop-backend` | Dừng riêng API, các database vẫn chạy | Giữ |

Nếu ingest làm thay đổi văn bản, cần chạy index để cập nhật vector tương ứng. Index bỏ qua các đoạn có nội dung và cấu hình embedding không đổi. Khi xem log, Ctrl+C chỉ thoát xem log.

`make evaluate` dùng image CPU đã build và bộ câu hỏi JSON, không chạy các file kiểm thử Pytest. Nếu vừa sửa code Python, chạy `make build` để cập nhật image trước khi đánh giá. Cách đọc từng nhóm câu và báo cáo nằm trong [notes.md — mục 12](../learning/notes.md#12-bộ-40-câu-hỏi-json-dùng-để-làm-gì); quan hệ giữa script đánh giá và các file test nằm trong [code-guide.md — mục 4.3](../architecture/code-guide.md#43-đọc-phần-kiểm-tra).

Chạy đúng thứ tự trong README. Các lệnh migrate/ingest/index cần image tương ứng đã build; index cần PostgreSQL đã được nạp dữ liệu. Không chạy các bước nạp/index song song.

<a id="gpu"></a>

### GPU NVIDIA — dành riêng cho máy của tác giả

**Cấu hình GPU và các lệnh trong phần này dành riêng cho máy của tác giả:** NVIDIA GeForce RTX 3050 Laptop GPU 6 GB, driver Windows 621.40. Người clone dự án dùng phần CPU mặc định. Máy khác muốn dùng GPU cần tự kiểm tra khả năng tương thích; không mặc định sao chép các lệnh GPU bên dưới.

| Hệ điều hành | Chuẩn bị trên máy host |
| --- | --- |
| Windows | Driver NVIDIA tương thích, WSL 2 cập nhật, Docker Desktop bật WSL 2 backend; xem [Docker GPU](https://docs.docker.com/desktop/features/gpu/) |
| Linux | Driver NVIDIA, Docker Engine + Compose và [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html) được cấu hình cho Docker |

Python 3.13.5, PyTorch 2.15.0+cu132 và CUDA runtime 13.2 được đóng gói trong image GPU. Không cần cài Python, PyTorch hoặc CUDA Toolkit trên host. Image CPU không chứa dependency CUDA và không yêu cầu GPU.

**Đã chạy trên:** RTX 3050 Laptop 6 GB, driver Windows 621.40; container nhận GPU, model ở `cuda:0`, embedding một câu hỏi thành công với 1.024 chiều bằng cache có sẵn. Đây là thử nghiệm một văn bản, chưa phải nghiệm thu toàn bộ index GPU hoặc benchmark mọi độ dài văn bản.

**Dùng GPU cho cả dữ liệu và câu hỏi — lần đầu, chưa có dữ liệu:** chạy lần lượt:

```powershell
make build
make build-gpu
make migrate
make ingest
make index-gpu
make check-gpu
make backend-gpu
```

`make build` chuẩn bị image CPU cho migrate/ingest; `make build-gpu` chuẩn bị image GPU cho embedding. `make index-gpu` có thể tải model nếu cache chưa có. `make check-gpu` dùng model đã cache, thử embedding một câu hỏi, không đọc/ghi database.

**Bật lại API dùng GPU, đã có vector và cache:**

```powershell
make backend-gpu
```

| Lệnh | Tác dụng |
| --- | --- |
| `make build-gpu` | Build image GPU riêng, không thay image CPU hoặc dữ liệu |
| `make check-gpu` | In tên GPU, phiên bản Torch/CUDA, thiết bị model, số chiều và embedding_id |
| `make index-gpu` | Đọc PostgreSQL, thêm/cập nhật vector Qdrant bằng GPU |
| `make backend-gpu` | Build và bật API embedding câu hỏi bằng GPU |
| `make backend` | Chuyển cùng API về CPU |

#### Kết hợp: GPU tạo vector dữ liệu, CPU xử lý câu hỏi

**Khả thi:** tạo vector dữ liệu bằng GPU và embedding câu hỏi bằng CPU vẫn tìm kiếm được trong cùng collection. Đây là quy trình kết hợp dành cho máy của tác giả.

**Lần đầu hoặc sau khi đã reset database:** bật Docker Desktop, chuẩn bị CSV trong `data/categories_vs2/`, chạy tại gốc dự án theo đúng thứ tự:

```powershell
make build
make build-gpu
make migrate
make ingest
make index-gpu
make backend
```

| Bước | Lệnh | Kết quả |
| --- | --- | --- |
| 1 | `make build` | Build image CPU cho migrate, ingest và API |
| 2 | `make build-gpu` | Build image GPU cho tạo vector dữ liệu |
| 3 | `make migrate` | Bật hạ tầng, tạo/cập nhật bảng PostgreSQL |
| 4 | `make ingest` | Nhập CSV vào PostgreSQL |
| 5 | `make index-gpu` | GPU embedding văn bản PostgreSQL, ghi vector vào Qdrant |
| 6 | `make backend` | Bật API CPU; câu hỏi người dùng được embedding bằng CPU |

Chờ mỗi bước hoàn thành; nếu lỗi thì xử lý trước khi chạy bước tiếp theo. **Lệnh cuối là `make backend`, không phải `make backend-gpu`.** Sau đó mở **http://localhost:28000/docs** và dùng `GET /api/search` để hỏi.

**Đã build hai image và nhập CSV, cần tạo/cập nhật vector rồi bật API CPU:**

```powershell
make stop-backend
make index-gpu
make backend
```

Chạy lần lượt, chờ index hoàn thành trước khi bật API:

```text
Văn bản trong PostgreSQL
└── make index-gpu              ← GPU tạo vector dữ liệu
    └── Qdrant                  ← Lưu vector và payload

Câu hỏi người dùng
└── API chạy bằng make backend  ← CPU tạo vector câu hỏi
    └── Qdrant                  ← Tìm trong cùng bộ vector dữ liệu
```

Thiết bị tạo vector dữ liệu không quyết định thiết bị của API. Cùng model, revision và cấu hình không gian vector thì GPU và CPU tương thích; không cần tạo lại vector dữ liệu bằng CPU.

**Những lần sau, khi dữ liệu/vector và cache đã có, không đổi:**

```powershell
make backend
```

Không chạy hai tác vụ index cùng lúc. Trước khi index GPU, dùng `make stop-backend` để dành VRAM. Sau đó dùng `make backend` nếu muốn câu hỏi chạy CPU; chỉ dùng `make backend-gpu` nếu muốn câu hỏi cũng chạy GPU. GPU dùng batch 4 để giảm bộ nhớ trên RTX 3050 6 GB; CPU dùng batch 16. Batch size và thiết bị không đổi embedding_id. Model/revision, 1.024 chiều, giới hạn 2.048 token, normalization và prompt giữ nguyên; cùng collection, volume và model cache. Sai khác số học FP16/FP32 nhỏ có thể xảy ra, không cần tạo hai bộ vector.

Nếu GPU lỗi, chương trình không tự chuyển CPU: kiểm tra thông báo driver/CUDA/cache/VRAM, hoặc dùng `make index` và `make backend`. Docker cũng có thể từ chối tạo container khi host chưa hỗ trợ GPU.

**Máy khác:** dùng CPU mặc định. Nếu muốn tự thiết lập GPU, cần đối chiếu [wheel PyTorch](https://download.pytorch.org/whl/cu132/torch/) và [NVIDIA CUDA Compatibility](https://docs.nvidia.com/deploy/cuda-compatibility/): kiến trúc GPU phải được PyTorch hỗ trợ, driver phù hợp CUDA runtime và đủ VRAM. Khi đã xác nhận tương thích, có thể tái sử dụng cấu hình của author; nếu không, cần image tương thích khác hoặc tiếp tục dùng CPU. Không có một image đảm bảo chạy mọi GPU NVIDIA; cấu hình này không dành cho AMD/Intel.

`make stop`, `make down`, `make ps` và `make logs-backend` vẫn dùng được với API GPU vì cùng dự án/service. `make clean`/`make reset` dùng Compose CPU để xóa image các service; image GPU riêng có thể vẫn còn trên máy. Tác động giữ/xóa volume không đổi.

## 2. Make gọi các file thế nào?

```text
Makefile                                 ← Tên lệnh ngắn
└── docker-compose.yml                   ← CPU và các dịch vụ lưu trữ
    └── backend/Dockerfile               ← Đóng gói Python, thư viện và code
```

GPU ghép thêm `docker-compose.gpu.yml`, chọn wheel CUDA bằng build arg `TORCH_VARIANT` trong cùng Dockerfile. Hai image riêng giúp build GPU không ghi đè image CPU.

Production (VPS) ghép thêm `docker-compose.prod.yml`: web build bằng `web/Dockerfile.prod` thành image Caddy `ashen-wan-web-prod` (không đè image web dev), dùng `deploy/Caddyfile`. Xem [Production](#production-vps).

Ví dụ khi nhập CSV:

```text
make ingest
├── up                                   ← Chờ PostgreSQL/Qdrant/Redis healthy
└── Container backend tác vụ
    └── python -m scripts.ingest
        └── app/ingest/pipeline.py        ← Kiểm tra và ghi PostgreSQL
```

Đây là quan hệ gọi lệnh. Cây import Python nằm trong [code-guide.md](../architecture/code-guide.md).

## 3. Đọc một tác vụ trong Makefile

```makefile
migrate: up
	$(COMPOSE) run --rm -T backend python -m alembic upgrade head
```

Đọc từ trên xuống: chạy `make migrate` → thực hiện `up` trước → chạy dòng lệnh bên dưới. Dòng lệnh thụt bằng ký tự Tab.

| Thành phần | Ý nghĩa |
| --- | --- |
| `#` | Ghi chú |
| `migrate:` | Tên tác vụ |
| `up` sau dấu hai chấm | Tác vụ cần hoàn thành trước |
| `$(COMPOSE)` | Lấy câu lệnh Compose đã khai báo |
| `.DEFAULT_GOAL := help` | Gõ make sẽ hiện help |
| `.PHONY` | Đánh dấu tên tác vụ, tránh nhầm với file |
| `@echo` | In hướng dẫn |
| `build: build-backend` | `make build` gọi tác vụ `build-backend` |

## 4. Dữ liệu dùng chung

Các tác vụ dùng chung PostgreSQL, cache model và collection Qdrant. Bật lại API không cần nạp lại CSV hoặc tạo lại vector nếu dữ liệu và cấu hình embedding không đổi.

## 5. Các tùy chọn Docker có trong Makefile

| Tùy chọn | Ý nghĩa |
| --- | --- |
| `-f` | Chọn file Compose |
| `up -d` | Chạy dịch vụ ở nền |
| `--wait` | Chờ running/healthy theo cấu hình |
| `--build` | Build trước khi bật API; phần không đổi có thể dùng cache |
| `run --rm` | Chạy container tác vụ và gỡ nó khi xong, giữ volume |
| `-T` | Không cấp terminal TTY cho tác vụ |
| `--tail=100 -f` | Xem 100 dòng log gần nhất rồi tiếp tục theo dõi |
| `down --rmi all` | Gỡ container/network và image của các service trong Compose; không xóa named volume |
| `--volumes` | Xóa các volume dữ liệu đã khai báo; chỉ dùng trong make reset |

Build tạo image; migrate tạo bảng; ingest nạp văn bản; index tạo vector. Build image không tự thực hiện các bước còn lại.

<a id="daily-use"></a>

## 6. Bật lại và dừng

Đã có dữ liệu PostgreSQL, vector Qdrant và cache model, chỉ cần:

```powershell
make backend
```

Mở **http://localhost:28000/docs**. Lệnh tự bật PostgreSQL, Qdrant và Redis trước khi bật API.

### Theo dõi và dừng

Xem trạng thái và log:

```powershell
make ps
make logs-backend
```

`make logs-backend` liên tục theo dõi log; Ctrl+C chỉ thoát xem log, không dừng API.

Dừng riêng backend API, để PostgreSQL, Qdrant và Redis tiếp tục chạy:

```powershell
make stop-backend
```

Dừng toàn bộ dự án, gồm backend, PostgreSQL, Qdrant và Redis:

```powershell
make stop
```

**Cả hai lệnh dừng đều giữ dữ liệu PostgreSQL và vector Qdrant.** Để bật lại API CPU cùng hạ tầng sau khi dừng:

```powershell
make backend
```

Sau khi sửa code hoặc prompt trong backend/app/rag/prompts/, chạy lại `make backend` để cập nhật image/container; prompt được COPY vào image và cache trong process. Chỉ sửa README/docs thì không cần build. `make stop`, `make down` và `make clean` giữ dữ liệu PostgreSQL/Qdrant; `make reset` xóa dữ liệu trong volume.

### Cấu hình hỏi đáp OpenAI

Từ 05/12, backend dùng SDK Python chính thức `openai==3.63.0` với HTTPX2. SDK retry tắt (`max_retries=0`); deadline và một retry HTTP vẫn do dự án quản lý. Cập nhật dependency cần build lại backend; không chỉ restart container cũ.

Đặt key thật vào `OPENAI_API_KEY` trong `.env` tại gốc dự án; `OPENAI_MODEL=gpt-6-luna`. [.env.example](../../.env.example) có hai tên biến nhưng để key trống. Sau đó dùng chính `make backend`, không có lệnh khởi động OpenAI riêng. Đổi key rồi chạy lại lệnh này để Compose cập nhật môi trường container. `make backend-gpu` cũng nhận cùng cấu hình OpenAI; CPU/GPU chỉ quyết định thiết bị embedding local.

Để thử `POST /api/chat`, cần có quyền chat và khóa OpenAI hợp lệ. Câu hỏi mới có thể tốn token. Xem [request, response và mã lỗi](../architecture/api.md#hỏi-đáp-có-nguồn-agent), [ngân sách lượt](../agent/restart.md) và [retry HTTP](../agent/openai.md). `make dev` tự chạy migration. Nếu chỉ dùng `make backend`, hãy chạy `make migrate` sau khi build.

### Xóa container và image để build lại

Docker Engine phải đang chạy. Tại gốc dự án, chạy lần lượt:

```powershell
make clean
make build
make backend
```

`make clean` gọi `docker compose --profile app --profile discord down --rmi all`. PostgreSQL, vector Qdrant, CSV trong `data/` và cache model trong `models/` được giữ lại. Không cần chạy lại migrate/ingest/index khi dữ liệu và cấu hình embedding không đổi.

`make build` build lại image backend và được phép dùng cache build. `make clean` không xóa cache build. Image PostgreSQL/Qdrant/Redis đã xóa sẽ được tải lại khi bật hạ tầng. Docker có thể từ chối xóa image nếu image đó vẫn được container khác sử dụng; lệnh không ép xóa.

### Xóa dữ liệu và nạp lại từ đầu

**`make reset` xóa vĩnh viễn dữ liệu PostgreSQL, vector/snapshot Qdrant cùng container, network và image của các service.** Redis được dừng nên dữ liệu tạm cũng mất. CSV trong `data/categories_vs2/` và cache model trong `models/` được giữ lại.

Docker Engine phải đang chạy. Tại gốc dự án, chạy lần lượt:

```powershell
make reset
make build
make migrate
make ingest
make index
make backend
```

Sau reset phải tạo bảng, nhập CSV và tạo lại vector trước khi dùng đầy đủ chức năng tìm kiếm. Lệnh chỉ nhắm vào tài nguyên của dự án Compose hiện tại, không xóa file ổ đĩa Docker `docker_data.vhdx`.

## 7. Lỗi thường gặp

| Hiện tượng | Kiểm tra |
| --- | --- |
| Không nhận lệnh make | Cài GNU Make (Windows: `winget install --id ezwinports.make -e`) và mở lại terminal |
| Windows: `make help` in cả dấu ngoặc kép, `make restore` báo `test` không phải lệnh | Make không thấy `sh.exe` nên chạy recipe bằng cmd. Thêm `C:\Program Files\Git\usr\bin` vào cuối PATH người dùng, mở lại terminal |
| Không tìm thấy Makefile/Compose | Chạy tại gốc dự án |
| Không kết nối Docker Engine | Bật Docker Desktop, chờ engine sẵn sàng |
| Chưa có image | Chạy make build |
| Không tìm thấy CSV | Kiểm tra data/categories_vs2/ và _reports/source_manifest.csv |
| Chưa có bảng | Chạy make migrate trước make ingest |
| Thiếu model/collection | Chạy make index sau khi nạp PostgreSQL |
| `/api/chat` trả 429 | Kiểm tra Limits/credit của đúng OpenAI project. Rate limit tạm thời chỉ retry HTTP một lần theo Retry-After nếu còn deadline; hết credit không retry. Dùng ONLY khi đánh giá để kiểm soát phí, không suy quota từ số lượt agent. |
| `/api/chat` trả 503 | Thiếu `OPENAI_API_KEY` trong `.env`, chưa chạy lại `make backend` sau khi đổi key, hoặc Qdrant/model cache chưa sẵn sàng (thử `GET /api/health/connections`) |

Thứ tự cài đặt và nạp dữ liệu được giữ chung trong [hướng dẫn cài đặt](installation.md#first-run).

## Đăng nhập Google/Discord localhost

Admin tùy chọn: đặt User ID Discord trong `ADMIN_DISCORD_IDS` ở `.env`, phân cách dấu phẩy; để trống thì không có admin. Chạy `make backend` sau khi đổi để nạp lại environment; không cần migration. [Quyền hiệu lực, helper API và kiểm chứng](../authentication/admin.md#quyền-admin-bằng-discord-user-id).

`make dev` tiếp tục build → migration head → chạy backend/web. Dùng `make bot` riêng để khởi động bot. `.env` cần GOOGLE_CLIENT_ID/GOOGLE_CLIENT_SECRET; biến origin/cookie/TTL trong `.env.example` có mặc định local. Truy cập http://localhost:25173, callback `/api/auth/google/callback`; Discord dùng DISCORD_CLIENT_ID/DISCORD_CLIENT_SECRET và `/api/auth/discord/callback`, xem [Discord](../authentication/discord.md). Không dùng lẫn hostname/cổng. Thay environment phải recreate backend. Auth không cần VPS/billing/Identity Platform.

Kiểm riêng không gọi model: backend `TEST_POSTGRES=1 TEST_REDIS=1 python -m pytest tests/unit tests/integration/test_auth.py tests/integration/test_users_storage.py -q` (PowerShell đặt `$env:TEST_POSTGRES='1'; $env:TEST_REDIS='1'` trước); web `npm test`, `npm run build`. Chạy Python host không tự đọc `.env`; Compose truyền credentials chỉ cho backend. [Hướng dẫn, production HTTPS và file thay đổi](../authentication/google.md).

## Production (VPS)

Các lệnh dưới ghép `docker-compose.yml` + `docker-compose.prod.yml`. Hướng dẫn đầy đủ từ VPS trống: [deploy.md](../deployment/deploy.md).

| Lệnh | Việc |
| --- | --- |
| `make prod-config` | Kiểm compose production (`make config` cũng kiểm) |
| `make prod-model` | Tải Qwen3-Embedding vào `./models` một lần; backend thường chỉ đọc cache |
| `make prod-up` | Bật hạ tầng → build backend + web Caddy → `alembic upgrade head` → bật tất cả; chạy lại sau `git pull` hoặc sau khi sửa `deploy/Caddyfile` |
| `make prod-ps` / `make prod-logs` / `make prod-down` | Trạng thái, log backend + Caddy, dừng (giữ dữ liệu) |
| `make backup` | `scripts/backup.sh`: `pg_dump` + snapshot mọi collection Qdrant vào `backups/<thời điểm>/`, giữ 7 bản mới có `SHA256SUMS` (`KEEP=` chỉ nhận số nguyên dương) |
| `make restore BACKUP=backups/<thời điểm>` | `scripts/restore.sh`: **ghi đè** PostgreSQL và collection Qdrant từ bản đó |

Các thư mục cũ chưa có `SHA256SUMS` cần quản lý dung lượng riêng. `make restore` kiểm tra toàn bộ file trong danh sách SHA-256 trước khi ghi. Backup cũ vẫn dùng được và có cảnh báo.

`make backup`/`restore` dùng được cả ở máy local (Git Bash có `curl`). Trên Windows hai lệnh gọi `/usr/bin/bash` (bash của Git, vì recipe chạy trong `sh.exe` của Git) thay vì `bash`: `bash` trong PATH có thể là WSL (`System32`/`WindowsApps`) và báo `execvpe(/bin/bash) failed`; đó là cách chuyển dữ liệu lên VPS mà không ingest/index lại. Thử production trên máy: đặt `HTTP_PORT=8080 HTTPS_PORT=8443 SITE_ADDRESS=localhost` cùng biến auth HTTPS trong môi trường; sau đó `make dev` để về chế độ dev.

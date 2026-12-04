# Ghi chép kiến thức đã học qua dự án Ashen-Wan

**Cập nhật provider 04/12/2026:** luồng chat hiện dùng OpenAI Responses (gpt-6-luna/low), prompt giữ nguyên và tối đa ba lượt; không còn model dự phòng nhà cung cấp cũ hoặc retry toàn câu. Xem [hợp đồng/cấu hình/log mới và kiểm chứng](openai-migration.md). Các mô tả, ảnh chụp và số đo nhà cung cấp cũ phía dưới thuộc triển khai trước lần chuyển này; không dùng làm benchmark OpenAI. Luồng dữ liệu/ảnh/kiểm nguồn không đổi.

Tổng hợp các câu hỏi từ lúc tạo bộ khung đến chạy Docker, nhập dữ liệu, tạo vector, tra cứu và hỏi đáp nhà cung cấp cũ. Đối chiếu với dự án ngày 29/11/2026. Các đường dẫn và số lượng dưới đây là của máy/dataset hiện tại, có thể thay đổi về sau.

Đọc lần lượt từ mục 1 đến 13. Muốn chạy ngay, đọc [README](../README.md); muốn tra từng lệnh, đọc [Makefile](makefile.md). Phần đánh giá tra cứu được bổ sung ngày 29/11/2026 ở mục 12.

## 1. Dự án có những phần nào?

```text
Ashen-Wan
├── backend/                 ← Python + FastAPI, xử lý dữ liệu và tra cứu chung
├── web/                     ← React + TypeScript + Vite, giao diện dự kiến
├── bot/                     ← TypeScript + discord.js, Discord bot dự kiến
├── data/categories_vs1/     ← CSV nguồn
├── models/huggingface/      ← Cache model và tokenizer
├── docs/                    ← Tài liệu
├── Makefile                 ← Tên lệnh ngắn để thao tác Docker
├── docker-compose.yml      ← Hạ tầng và backend CPU mặc định
└── docker-compose.gpu.yml  ← Cấu hình GPU riêng cho máy của author
```

Web và bot sẽ gọi cùng backend. Không xây hai hệ thống RAG riêng.

Bộ khung file rỗng chỉ giúp tổ chức dự án. Muốn chạy được cần có code, dependency và cấu hình. Hiện backend đã có API, nhập dữ liệu, tìm kiếm và hỏi đáp một lượt bằng nhà cung cấp cũ; web đã có màn chat. Bot, đăng nhập và lịch sử hội thoại trên server chưa triển khai. Lịch sử trong web chỉ giữ ở bộ nhớ của phiên trang. Backend không nhớ hội thoại: web gửi kèm 2 lượt trước trong mỗi request để hỏi tiếp được. Xem [frontend.md](frontend.md).

## 2. Docker, image, container và Compose

| Từ | Hiểu thế nào? |
| --- | --- |
| Docker | Công cụ đóng gói, tạo và quản lý container |
| Docker Desktop | Ứng dụng trên máy, quản lý Docker Engine và môi trường Linux cần thiết |
| Dockerfile | Các bước build image: chọn Python, cài thư viện, chép code, đặt lệnh chạy |
| Image | Bản đóng gói để tạo container; chưa phải chương trình đang chạy |
| Container | Phiên chạy từ image, có tiến trình, mạng và hệ thống file riêng |
| Docker Compose | Khai báo và quản lý nhiều service cùng network, volume, cấu hình |
| Makefile | Gọi các lệnh Compose bằng tên ngắn như make backend |

```text
Makefile
└── Docker Compose
    ├── Build backend/Dockerfile → Image backend → Container backend
    ├── Image PostgreSQL có sẵn  → Container PostgreSQL
    ├── Image Qdrant có sẵn      → Container Qdrant
    └── Image Redis có sẵn       → Container Redis
```

Compose có thể dùng image có sẵn, không bắt buộc mọi service phải có Dockerfile. Backend có Dockerfile riêng vì cần đóng gói code và thư viện của dự án.

Container không phải một máy ảo đầy đủ. Trên Windows, Docker Desktop dùng môi trường Linux qua WSL 2 để chạy Linux containers. Nhiều container dùng chung Linux kernel của môi trường đó.

Chạy trong container giúp môi trường nhất quán, nhưng vẫn phụ thuộc hệ điều hành, kiến trúc CPU, tài nguyên và driver nếu dùng GPU. Container không bảo đảm mọi loại máy đều chạy được mọi image.

## 3. Mount, bind mount và named volume

**Mount** là gắn một nơi lưu trữ vào một đường dẫn trong container để chương trình đọc/ghi tại đường dẫn đó.

| Cách mount | Ai chọn nơi lưu trên host? | Ví dụ của dự án |
| --- | --- | --- |
| Named volume | Docker tạo và quản lý vị trí lưu | postgres_data |
| Bind mount | Người cấu hình chỉ định đường dẫn | ./models |

Bind mount không bắt buộc nằm trong dự án. Dự án chọn `models/` vì thuận tiện quản lý.

### Đọc dòng khai báo volume

```yaml
volumes:
  - postgres_data:/var/lib/postgresql
```

```text
postgres_data                          ← Tên volume do Docker quản lý
└── /var/lib/postgresql trong container ← Chỗ PostgreSQL truy cập dữ liệu
```

Đây là **named volume mount**, không phải bind mount. Phần bên trái là tên volume, không phải một thư mục có tên postgres_data nằm trong dự án.

### Đọc dòng khai báo bind mount

```yaml
volumes:
  - ./models:/models
```

```text
D:\Workspace\Ashen-Wan\models trên host
└── /models trong container backend
```

Hai đường dẫn truy cập cùng vùng dữ liệu được mount, không phải hai bản sao đồng bộ định kỳ. Đổi file qua một phía thì phía kia nhìn thấy thay đổi. Chương trình đang giữ dữ liệu trong RAM có thể cần nạp lại mới sử dụng nội dung mới.

Khi nhập CSV, lệnh Make còn gắn `data/` trên host vào `/data` trong container tác vụ với chế độ `ro` — chỉ đọc. Mount này phục vụ tác vụ nhập CSV, không phải mount thường trực của API.

### Xóa có ảnh hưởng gì?

- Xóa container: named volume và file bind mount trên host vẫn còn.
- Xóa file trong bind mount bằng quyền ghi: dữ liệu tương ứng trên host cũng bị xóa.
- Xóa named volume: dữ liệu lưu trong volume bị mất; container không có một bản sao độc lập để giữ lại.
- Gắn volume vào đường dẫn container không có nghĩa dữ liệu nằm trong image.

Không sửa trực tiếp file nội bộ của PostgreSQL/Qdrant khi database đang chạy. Muốn thay đổi dữ liệu, dùng chương trình hoặc công cụ của database.

## 4. Dữ liệu Docker thực sự nằm ở đâu trên máy?

Vị trí đã kiểm tra trên máy của author:

```text
C:\Users\Riley\AppData\Local\Docker\wsl\disk\docker_data.vhdx
```

Đây là file ổ đĩa Linux ảo nằm trên ổ cứng vật lý của máy. “Ảo” nói về cách tổ chức ổ đĩa, không có nghĩa dữ liệu không nằm trên máy.

Docker lưu image, dữ liệu container và named volume trong vùng lưu này. Hai dự án dùng chung Docker Desktop có các volume riêng trong cùng vùng lưu:

```text
docker_data.vhdx
├── IndexBeast
│   ├── index-beast_pgdata
│   └── index-beast_qdrant
└── Ashen-Wan
    ├── ashen-wan_postgres_data
    ├── ashen-wan_qdrant_data
    └── ashen-wan_qdrant_snapshots
```

**Đây là sơ đồ phân nhóm để dễ hiểu, không phải cây thư mục thực tế bên trong VHDX.** Không xóa VHDX để dọn riêng Ashen-Wan: dữ liệu Docker của IndexBeast cũng bị ảnh hưởng.

| Nơi lưu | Đường dẫn container | Nội dung |
| --- | --- | --- |
| postgres_data | /var/lib/postgresql | PostgreSQL |
| qdrant_data | /qdrant/storage | Vector và payload |
| qdrant_snapshots | /qdrant/snapshots | Snapshot nếu được tạo |
| Bind mount models/ | /models | Model và tokenizer |
| tmpfs | /data của Redis | Dữ liệu tạm trong bộ nhớ, không lưu bền |

Việc có volume snapshots không có nghĩa đã có bản sao lưu. Snapshot chỉ có khi thực sự được tạo.

Vị trí cài ứng dụng Docker Desktop và vị trí lưu dữ liệu Docker là hai việc khác nhau. Muốn đổi ổ lưu dữ liệu, dùng **Settings → Resources → Advanced → Disk image location**, chờ các tác vụ hoàn thành trước khi di chuyển. Không tự kéo VHDX khi Docker đang sử dụng.

Máy đã được kiểm tra có C và D là hai phân vùng trên cùng SSD NVMe. Chuyển dữ liệu Docker sang D chủ yếu giúp phân bổ dung lượng; không tạo thêm dung lượng tổng và không tự tăng tốc GPU.

PostgreSQL/MySQL được cài riêng trên Windows không tự trở thành database của dự án. Chương trình kết nối tới server nào phụ thuộc host, port, tên database và thông tin đăng nhập trong cấu hình.

## 5. Network, host và port

Network cho các container liên lạc với nhau, không phải nơi lưu dữ liệu. Dự án có mạng `storage` và `app`; backend tham gia cả hai.

```text
Windows host
└── localhost:25432           ← Cổng PostgreSQL được publish cho host

Container backend
└── postgres:15433            ← Tên service và cổng nội bộ PostgreSQL
```

Trong container, `localhost` chỉ chính container đó. Backend dùng tên service `postgres` để gọi container PostgreSQL qua mạng Compose. `postgres:15433` là địa chỉ kết nối, không phải lệnh shell.

| Service | Cổng host | Cổng container |
| --- | --- | --- |
| Backend | 28000 | 18000 |
| PostgreSQL | 25432 | 15433 |
| Qdrant HTTP | 26333 | 16333 |
| Qdrant gRPC | 26334 | 16334 |
| Redis | 26379 | 16379 |

Các cổng publish hiện chỉ nghe trên `127.0.0.1`. Đây là cấu hình local của dự án, không phải địa chỉ public cho máy khác truy cập.

Xóa một container riêng không tự đồng nghĩa network đã bị xóa. `make down` gỡ container và network của dự án. Không cần xóa image để xóa network.

## 6. Build, chạy, xem log và dừng

| Lệnh | Công việc | Dữ liệu PostgreSQL/Qdrant |
| --- | --- | --- |
| make build | Build image backend CPU | Giữ |
| make build-gpu | Build image GPU riêng cho máy của author | Giữ |
| make backend | Build và bật API CPU cùng hạ tầng | Giữ |
| make backend-gpu | Build và bật API GPU | Giữ |
| make stop-backend | Dừng riêng API, database vẫn chạy | Giữ |
| make stop | Dừng toàn bộ service của dự án | Giữ |
| make down | Gỡ container và network | Giữ |
| make clean | Gỡ container/network và image các service theo Compose CPU | Giữ |
| make reset | Gỡ cả volume database/vector/snapshot | **Xóa vĩnh viễn** |

Bảng này để tra cứu, không phải danh sách phải chạy lần lượt. Image GPU riêng có thể vẫn còn sau clean/reset vì các lệnh đó dùng cấu hình Compose CPU. File CSV nguồn và model bind mount không bị xóa bởi reset.

Chỉ dùng reset khi chủ động muốn mất dữ liệu database và tạo lại từ đầu. Không cần reset để cập nhật code.

### Những tùy chọn đã gặp

| Lệnh/tùy chọn | Ý nghĩa |
| --- | --- |
| docker compose config --quiet | Kiểm tra cấu hình Compose; không bật ứng dụng |
| docker compose up backend | Chạy và theo dõi log trong terminal; Ctrl+C thường dừng dịch vụ đang được chạy theo cách này |
| up -d | Chạy ở nền, terminal trả lại dấu nhắc |
| --build | Build trước khi chạy; được phép dùng cache build |
| build --no-cache | Không dùng cache các bước build; không phải lệnh xóa database |
| --wait | Chờ service running/healthy theo điều kiện Compose |
| make ps | Xem trạng thái container |
| make logs-backend | Theo dõi log API; Ctrl+C chỉ thoát xem log |

Trong chế độ Compose theo dõi trực tiếp, các phím `v`, `o`, `w`, `d` trên màn hình là menu: mở Docker Desktop, xem cấu hình, bật Watch, hoặc tách khỏi chế độ theo dõi. Watch chỉ hoạt động theo cấu hình phù hợp; không phải mọi lần sửa code đều tự cập nhật container.

### Khi nào build lại?

- Code được COPY vào image, dependency hoặc Dockerfile thay đổi: cần build để container mới nhận thay đổi.
- File đã bind mount: nội dung được nhìn thấy trực tiếp; việc chương trình có tự nạp lại hay không tùy cách chạy.
- Chỉ sửa README/docs: không cần build backend. Sửa prompt Markdown trong backend/app/rag/prompts/ cần make backend vì prompt nằm trong image và được cache khi chạy.
- Đổi cấu hình Compose: có thể cần tạo lại container; không phải mọi đổi cấu hình đều cần build image.
- Tạo lại container từ image cũ vẫn nhận code cũ nếu code mới chưa được build vào image.

Backend hiện COPY code vào image; bind mount models/ không làm code Python tự cập nhật. Chạy lại `make backend` sau khi sửa code backend.

Image dùng để tạo container mới; nút Start của container dùng để bật lại container đã tồn tại. Xóa container không làm mất image. Nếu image vẫn được container của dự án khác sử dụng, Docker có thể từ chối xóa image; không nên ép xóa tài nguyên của dự án khác.

## 7. Healthcheck, API và terminal

Healthcheck là một phép kiểm tra định kỳ, không phải yêu cầu người dùng phải gọi API liên tục. `healthy` chỉ chứng minh điều kiện được kiểm tra đã đạt, không bảo đảm mọi chức năng đều đúng.

Healthcheck backend hiện thử mở TCP port 18000 để tránh sinh access log HTTP liên tục. `/api/health` xác nhận API phản hồi; `/api/health/connections` kiểm tra PostgreSQL, Qdrant và Redis.

Mỗi lượt gọi API in một dòng như `14:32:55  26.208.111.151  khách f5409b POST /api/chat → 200 (0.2s)  "Bạn là ai?"`: giờ, địa chỉ khách đã mở (localhost, IP Wi-Fi hay IP Radmin), mã khách theo trình duyệt, request, mã trả về, thời gian và câu hỏi. Request có thể đến từ người dùng hoặc công cụ kiểm tra (curl không có mã khách nên hiện `-`). Trước đây healthcheck HTTP gây nhiều dòng log; hiện kiểm tra TCP nên không tạo loại log đó. Xem bằng `make logs-api`.

PostgreSQL lần khởi tạo đầu có thể chạy server tạm, tắt rồi bật server chính. Cần đọc các dòng sau cùng, như `ready to accept connections`, để xác định trạng thái. Không kết luận lỗi chỉ vì có dòng shutdown trong quá trình khởi tạo.

```text
make backend
└── API chạy ở nền
    └── Terminal in http://localhost:28000/docs
        └── Ctrl + click → Trình duyệt ngoài VS Code
```

Workspace đặt `workbench.browser.openLocalhostLinks=false` trong `.vscode/settings.json`. Nếu VS Code chưa nhận cấu hình, dùng Developer: Reload Window. Backend chạy ở nền nên terminal trả dấu nhắc ngay là bình thường; `.venv` hiện trên dấu nhắc chỉ báo môi trường Python của terminal đang được kích hoạt.

### Nhập đúng tham số Swagger

- Mở endpoint → Try it out → nhập tham số → Execute.
- `GET /api/entities`: `name` là tên cần tìm, ví dụ Fire Keeper hoặc Iudex.
- `table_name` là tên danh mục như npcs, bosses hoặc weapons; không nhập tên nhân vật vào ô này.
- Có thể để trống table_name để tìm trên nhiều danh mục.
- Muốn dùng `GET /api/entities/{table_name}/{entity_id}`, lấy đúng cặp table_name/entity_id từ kết quả tìm kiếm, không tự đoán ID.
- HTTP 200 với items rỗng là truy vấn thành công nhưng không có kết quả khớp, không tự chứng minh database bị lỗi.

## 8. PostgreSQL, Qdrant và Redis dùng làm gì?

| Hệ thống | Vai trò trong dự án |
| --- | --- |
| PostgreSQL | Văn bản, thực thể, thông số và quan hệ; lịch sử chat là định hướng chưa triển khai |
| Qdrant | Vector và payload phục vụ tìm kiếm, tham chiếu tới chunk |
| Redis | Cache/dữ liệu tạm có TTL là định hướng; hiện đã có kiểm tra kết nối, chưa có cache tra cứu |

```text
CSV nguồn
└── PostgreSQL                        ← Dữ liệu đã nhập
    └── chunks.text
        └── Model embedding
            └── Qdrant                ← Vector và payload tham chiếu
```

Không phải toàn bộ dự án tự được đưa vào container. Dockerfile chỉ COPY những đường dẫn được khai báo; dữ liệu/model có thể được đưa vào bằng mount hoặc chương trình nhập dữ liệu. PostgreSQL và Qdrant ghi dữ liệu bền vào volume tương ứng.

### Những CSV nào làm gì?

| Nguồn | Công dụng |
| --- | --- |
| 39 CSV danh mục | Thông số/dữ kiện có cấu trúc, nhập vào facts để tra cứu |
| rag_entities.csv | Danh tính thực thể và metadata, nhập vào entities |
| rag_relations.csv | Liên kết giữa thực thể, nhập vào relations |
| rag_chunks.csv | Các đoạn văn đã chuẩn bị, nhập vào chunks; text là đầu vào embedding |
| _reports/ | Manifest, kiểm tra nguồn và tính toàn vẹn; không embedding |
| File .md | Tài liệu hướng dẫn/giải thích; không đưa vào luồng embedding hiện tại |

Bộ dữ liệu có **42 CSV chính = 39 danh mục + 3 CSV RAG**, chưa tính báo cáo. Không phải 38 file không chunk và 1 file làm chunk. Chunk là đoạn văn; file rag_chunks.csv chứa nhiều chunk đã tạo sẵn.

Snapshot hiện tại: entities 27.253, facts 27.253, chunks 34.676, relations 26.197. Đây là số lượng dữ liệu, không phải số lượng file hay thông số cố định của phần mềm.

## 9. Đọc code Python: file bắt đầu, import và tham số

Không phải mọi tác vụ đều bắt đầu ở main.py. API bắt đầu từ đối tượng `app` trong app/main.py; tác vụ nhập CSV có điểm vào riêng.

```text
make ingest
└── python -m scripts.ingest
    └── backend/scripts/ingest.py
        └── if __name__ == "__main__":
            └── main()
                ├── Đọc tham số dòng lệnh
                ├── ingest(args.data_dir, validate_only=args.validate_only)
                └── Nhận counts và in kết quả
```

### Nhánh import khi nhập CSV

```text
backend/scripts/ingest.py                  ← Điểm chạy tác vụ
└── app/ingest/pipeline.py                 ← Hàm ingest điều phối
    ├── app/ingest/readers.py              ← Pandas đọc CSV, kiểm tra dữ liệu
    ├── app/storage/postgres/connection.py ← Tạo kết nối PostgreSQL
    │   └── app/config.py                 ← Đọc cấu hình
    ├── app/storage/postgres/models.py     ← Mô tả entities/facts/chunks/relations
    └── app/storage/postgres/repositories.py ← Upsert và đọc số lượng
```

`import` lấy đối tượng/hàm từ module khác; khi import lần đầu, Python thực thi phần cấp module. Thân hàm thông thường chạy khi có lời gọi hàm, không phải chỉ vì đã import tên hàm đó.

### directory nhận giá trị từ đâu?

```text
Make gắn data/ của host vào /data trong container
└── --data-dir /data/categories_vs1
    └── argparse → args.data_dir là Path("/data/categories_vs1")
        └── ingest(args.data_dir, ...)
            └── Tham số directory nhận Path đó
                └── Path(directory).resolve()
```

`directory` là tên tham số do người viết đặt, không tự mang nghĩa một thư mục cố định. `Path(directory).resolve()` chuẩn hóa thành đường dẫn tuyệt đối theo môi trường đang chạy; không tạo thư mục, không chép file và không tự kết nối database. Trong container nó là đường dẫn Linux, không phải D:\Workspace trên Windows.

`main()` nhận kết quả counts để in ra terminal. Các bản ghi đã nhập nằm trong PostgreSQL; không phải được xuất thành một file kết quả mới trong dự án.

### Pandas, SQLAlchemy và Psycopg

```text
Pandas                           ← Đọc/biến đổi dữ liệu CSV thành các hàng
└── SQLAlchemy                   ← Tạo SQL, quản lý kết nối/transaction
    └── Psycopg                  ← Driver giao tiếp PostgreSQL
        └── PostgreSQL server
```

Pandas có thể ghi bảng bằng to_sql khi dùng kết nối phù hợp, nhưng không thay thế vai trò driver PostgreSQL. Dự án hiện không dùng to_sql: Pandas đọc CSV theo nhóm 1.000 hàng, repository dùng SQLAlchemy + Psycopg để upsert theo ID.

readers.py vẫn dùng csv.reader để kiểm tra số cột trước khi Pandas đọc; không còn dùng csv.DictReader làm luồng đọc chính. ID, chuỗi N/A và ô trống được giữ nguyên để tránh tự đổi kiểu làm sai dữ liệu.

`connection.py:get_engine()` tạo SQLAlchemy engine với URL postgresql+psycopg. Phép kiểm tra kết nối dùng Psycopg thực thi SELECT 1. Đó là nơi code Python thực sự giao tiếp PostgreSQL, không phải chỉ nhờ import một thư viện.

Ingest dùng một transaction: thành công thì commit; lỗi thì rollback các thay đổi trong lần nhập đó. Upsert là thêm mới hoặc cập nhật theo khóa, không phải cứ chạy lại là nhân đôi dữ liệu. Ingest không tự xóa toàn bộ bản ghi cũ khi đổi dataset.

Sơ đồ hàm và tham số chi tiết hơn nằm trong [code-guide.md](code-guide.md).

## 10. Embedding, vector, GPU và CPU

Embedding là phép biến văn bản thành một dãy số biểu diễn đặc trưng. Vector là kết quả; model là chương trình/trọng số dùng để tính ra kết quả đó.

```text
Văn bản → Model embedding → Vector 1.024 chiều → Qdrant
```

Dự án dùng Qwen/Qwen3-Embedding-0.6B cho embedding, không dùng model này để viết câu trả lời hội thoại. Model cache nằm ở models/huggingface/; vector nằm trong Qdrant. Tải model xong không tự đồng nghĩa database đã có vector.

### Có hai bộ vector CPU/GPU không?

Không tạo hai bộ riêng chỉ vì dùng hai thiết bị. CPU/GPU là nơi tính toán. Muốn dùng chung không gian vector cần giữ đúng model, revision, số chiều, normalization và quy tắc xử lý văn bản/prompt.

```text
Dữ liệu PostgreSQL
└── make index-gpu            ← GPU tạo vector dữ liệu
    └── Qdrant

Câu hỏi người dùng
└── make backend              ← API dùng CPU embedding câu hỏi
    └── Qdrant                ← So sánh với vector dữ liệu đã có
```

Kết hợp này khả thi trong dự án. Không bắt buộc câu hỏi và dữ liệu được embedding bằng cùng loại thiết bị. FP16 trên GPU và FP32 trên CPU có thể có sai khác số học nhỏ; không hiểu score là kết quả luôn giống tuyệt đối từng bit.

| Lệnh | Thiết bị làm embedding |
| --- | --- |
| make index | CPU cho dữ liệu |
| make index-gpu | GPU cho dữ liệu |
| make backend | CPU cho câu hỏi qua API |
| make backend-gpu | GPU cho câu hỏi qua API |

Compose gốc đặt EMBEDDING_DEVICE=cpu; Compose GPU đặt cuda. config.py đọc vào settings.embedding_device; embeddings.py dùng giá trị đó để nạp model. Python có chế độ auto khi không có cấu hình ghi đè, nhưng các lệnh Make trên chọn thiết bị rõ ràng. Chọn GPU mà không dùng được sẽ báo lỗi, không âm thầm chuyển CPU.

### GPU trong container là GPU nào?

Container dùng GPU vật lý trên host thông qua driver/runtime. Nó không tự tạo GPU riêng. Có GPU không có nghĩa mọi CUDA/PyTorch image đều tương thích; CUDA không ánh xạ một phiên bản duy nhất cho mỗi mẫu GPU.

Cấu hình GPU của author đã thử trên RTX 3050 Laptop 6 GB, driver Windows 621.40, PyTorch 2.15.0+cu132, Python 3.13.5. Không bảo đảm nguyên image đó chạy mọi GPU NVIDIA. Người clone dùng CPU mặc định; muốn GPU cần đối chiếu điều kiện trong [hướng dẫn GPU](makefile.md#gpu).

CUDA runtime và PyTorch nằm trong image, nhưng host vẫn cần driver và khả năng cấp GPU cho Docker. Dùng GPU trong container là cách triển khai hợp lệ; “chuyên nghiệp” không có nghĩa buộc phải dùng CPU hoặc buộc mọi thứ phải nằm trong container.

### Người clone có phải tạo lại vector không?

- Clone Git không tự mang theo CSV bị ignore, model cache hoặc named volume trên máy author.
- Theo quy trình hiện tại, người dùng nhận CSV riêng, nhập PostgreSQL rồi tự index bằng CPU.
- Nếu có bản sao lưu PostgreSQL và Qdrant tương thích, có thể phục hồi thay vì tính lại; dự án chưa cung cấp quy trình chia sẻ bản sao lưu hoàn chỉnh.
- Chỉ đổi CPU/GPU không phải lý do cần index lại. Đổi model/revision hoặc cấu hình không gian vector cần xử lý tương thích riêng.

Thời gian index phụ thuộc độ dài văn bản, batch, phần cứng và cache. Không coi ước tính thời gian trong chat là benchmark toàn bộ dataset. Chạy lại có thể nhanh hơn vì những chunk không đổi được bỏ qua. Không chạy hai tác vụ index song song vào cùng collection.

## 11. Tra cứu vector khác hỏi đáp LLM thế nào?

**Cập nhật tra cứu kết hợp:** `search_query.py` nhận diện tên có trong PostgreSQL, cấp `+N` và infusion tiếng Anh. Khi có biến thể rõ ràng, retriever lấy đúng metadata/facts bằng SQL, không embedding; không có bản ghi thì cảnh báo và trả rỗng. Các câu còn lại kết hợp thứ hạng SQL/vector bằng RRF. `score` của kết quả SQL là null, không phải cosine bằng 0 hoặc 1. Sơ đồ dưới tách hai nhánh; xem [API](api.md) để hiểu mode, warnings và retrieval_score.

```text
Câu hỏi
└── app/rag/retriever.py        ← Điều phối trước khi quyết định embedding
    ├── search_query.py        ← Nhận tên/cấp/infusion
    ├── Có cấp/infusion        ← Chỉ SQL: lấy đúng chunk/facts, không embedding (mode=structured)
    ├── Tên ngắn trùng nhiều   ← Chỉ SQL: tối đa 3 đối tượng, NPC trước (mode=structured)
    └── Câu khác: kết hợp SQL/vector
        ├── embeddings.py      ← Embedding câu hỏi khi cần tìm vector
        ├── Qdrant             ← Tìm vector tương đồng
        └── PostgreSQL         ← Lấy văn bản gốc theo chunk_id
            └── API trả items  ← Bằng chứng, nguồn, mode, warnings và điểm số
```

| Loại câu hỏi | Ví dụ | Cách tìm | `mode` |
| --- | --- | --- | --- |
| Có cấp/infusion hoặc hỏi thông số vũ khí | `Lothric Knight Sword Heavy +10 sát thương?` | Chỉ SQL, khớp đúng biến thể | structured |
| Tên ngắn trùng nhiều đối tượng | `Rosaria`, `Andre` | Chỉ SQL, tối đa 3 đối tượng | structured |
| Có tên rõ ràng | `Wolf Ring có tác dụng gì?` | SQL + vector, gộp thứ hạng RRF | hybrid |
| Không nêu tên, chỉ mô tả | `Nhẫn nào tăng poise?` | Chủ yếu vector | semantic hoặc hybrid |

Vector tìm theo nghĩa gần giống nên hợp với câu mô tả, nhưng với con số thì nguy hiểm: hỏi `+10` có thể nhận `+9` vì văn bản trông giống nhau. Vì vậy câu có cấp/infusion luôn đi SQL và từ chối nếu không có đúng biến thể.

**Hai lỗi của nhánh SQL và cách sửa (A2, A3 trong [roadmap](roadmap.md)):**

| Lỗi | Ví dụ | Vì sao sai | Cách sửa |
| --- | --- | --- | --- |
| Từ thường bị hiểu là infusion | `Karla dark sorceries` | Chữ "dark" trùng infusion Dark → tìm bản Dark của Karla, không có → rỗng | Đối tượng không có biến thể nâng cấp nào (NPC, phép) thì bỏ infusion |
| Gõ sai tên trong câu biến thể | `Claymor Heavy +10` | Không khớp tên đúng nên chỉ nhận ra "Heavy" → rỗng | Khớp mờ bằng pg_trgm → Claymore, rồi tra đúng biến thể |

Khớp mờ (fuzzy matching) so hai chuỗi theo các **bộ ba ký tự** (trigram): "claymor" và "claymore" chung gần hết các bộ ba nên điểm cao. `strict_word_similarity(tên, câu)` đo tên giống đoạn nào trong câu nhất, từ 0 đến 1. Khớp mờ chỉ chạy cho câu hỏi biến thể hoặc hỏi chỉ số (`Claymor sát thương bao nhiêu?`), vì chỉ số nằm ở dòng nâng cấp mà vector không tìm; câu thường đã có vector chịu lỗi chính tả, còn khớp mờ ở đó dễ kéo nhầm tên gần giống (`soul of Oceiros` → `Soul of Consumed Oceiros`). Giới hạn: trigram yếu với lỗi **đảo chữ** — "sheild" và "shield" khác gần hết bộ ba, nên `Sunset Sheild` chỉ được 0,54 cho `Sunset Shield` nhưng 0,88 cho `Sunset Set`. Bài học: một cải tiến có thể làm hỏng nhóm câu khác, nên mỗi bước phải chạy lại toàn bộ bộ đánh giá.

**Chẩn đoán trước khi thêm thành phần (A4).** Câu `Which halberd is associated with Velka?` trả `Halberd` thay vì `Red Hilted Halberd`. Kế hoạch ban đầu là thêm BM25 (tìm theo từ khóa). Lần theo từng nhánh thì thấy vector **đã xếp đúng đáp án hạng 1**, nhưng 191/200 kết quả vector là dòng nâng cấp của Halberd (+0…+10 × mỗi infusion, chữ gần như trùng nhau). Code bỏ dòng nâng cấp **sau khi** lấy top 15, nên đáp án đúng không bao giờ lọt vào. Sửa: loại bảng nâng cấp **ngay trong truy vấn Qdrant** (`must_not`), không cần index lại.

```text
Trước: Qdrant top 15 ──► 15 dòng Halberd +N ──► bỏ dòng có level ──► còn 0
Sau:   Qdrant (loại bảng nâng cấp) top 15 ──► Red Hilted Halberd, Halberd, ... ──► giữ
```

Bài học: "lọc sau khi lấy top K" có thể làm mất hết kết quả tốt; lọc nên đặt **trong** truy vấn. Và đo từng nhánh rẻ hơn nhiều so với thêm một hệ thống tìm kiếm mới.

Payload là thông tin đi cùng vector để nhận diện/lọc kết quả; không phải bản thân vector. Retriever hiện lấy văn bản trả về từ PostgreSQL và bỏ kết quả vector nếu hash văn bản không còn khớp.

- `limit=5` là số kết quả tối đa yêu cầu, không chứng minh chỉ có 5 chunk trong database.
- score là cosine khi có kết quả vector, null với kết quả chỉ từ SQL. retrieval_score là điểm RRF khi hợp nhất thứ hạng; cả hai không phải phần trăm chắc chắn câu trả lời đúng.
- Trả đủ số item không chứng minh đã có đủ bằng chứng; cần xem nội dung có đúng thực thể, cấp nâng cấp, infusion và yêu cầu câu hỏi không.
- Dữ liệu số chính xác thường cần tra cứu có cấu trúc; chỉ tìm vector có thể trả nhiều biến thể gần nghĩa nhưng sai thông số cần hỏi.
- `/api/search` trả bằng chứng có nguồn; `/api/chat` dùng nhà cung cấp cũ tổng hợp câu trả lời từ bằng chứng đó.

LLM có thể chạy local hoặc được gọi qua dịch vụ API; không bắt buộc phải mua một API bên ngoài để có LLM. Model embedding và model sinh câu trả lời là hai vai trò khác nhau.

Không phải mọi model/dịch vụ đều miễn phí. Model có thể cho tải theo giấy phép, nhưng máy chạy vẫn tốn tài nguyên; dịch vụ API có chính sách tính phí/hạn mức riêng. Dự án dùng nhà cung cấp cũ 3.5 lightweight-model qua API; lời gọi tiêu thụ hạn mức của project Google, cần đối chiếu gói dịch vụ khi sử dụng.

### Hỏi đáp nhà cung cấp cũ đi qua đâu?

```text
Swagger: POST /api/chat, nhập query
└── routes/chat.py                   ← Kiểm tra request
    └── services/chat_service.py     ← Giao câu hỏi cho agent, dựng response
        ├── rag/agent/loop.py        ← Vòng lặp: mỗi lượt 1 request nhà cung cấp cũ, tối đa 3 lượt
        │   ├── rag/generator.py     ← Gửi câu hỏi + khai báo công cụ; nhà cung cấp cũ chọn công cụ
        │   ├── prompts/agent.md     ← Dặn agent cách tra, cách trả lời và trích dẫn
        │   └── rag/agent/tools.py   ← Server chạy đúng công cụ agent gọi (SQL, full-text, vector)
        └── rag/agent/answer.py      ← Đối chiếu đoạn trích với bằng chứng, dựng bảng chỉ số
```

Trong `.env`, API key dùng để xác thực, `LEGACY_LLM_MODEL` chọn model, `AGENT_MAX_ROUNDS` đặt trần số request mỗi câu. Compose truyền biến vào container, `settings` đọc môi trường. Key không được ghi trong prompt. Qwen chạy CPU/GPU local để embedding khi agent gọi tìm theo nghĩa; nhà cung cấp cũ chạy trên hạ tầng Google.

Agent kết thúc bằng công cụ `final_answer`: câu trả lời có `[1]`, `[2]` và danh sách trích dẫn, mỗi trích dẫn gồm `chunk_id` và một đoạn trích nguyên văn. Backend bỏ trích dẫn có đoạn trích không khớp bằng chứng, lấy URL từ PostgreSQL. Như vậy nguồn chắc chắn có thật, nhưng câu chữ của model vẫn cần đánh giá thêm (`make evaluate-chat JUDGE=1`). Chưa lưu lịch sử chat (chỉ dùng 2 lượt trước do web gửi kèm), chưa có streaming. Sơ đồ trong [code-guide.md — mục 5](code-guide.md#chat).

### Tên ngắn, gõ sai và câu chưa rõ

Agent tự xử lý: tên ngắn như "Rosaria" hay "Cornyx" thì gọi `find_entity`, nhận danh sách tên thật (Rosaria, Mother of Rebirth; Cornyx of the Great Swamp…) rồi tự chọn đối tượng hợp câu hỏi. Tên gõ sai ("Claymor") cũng qua `find_entity`, dùng pg_trgm. Khi hai tên cùng điểm, đối tượng có nhiều đoạn văn hơn (thường là NPC chính) đứng trước; đây là thứ tự kết quả tìm kiếm, không phải quy tắc chọn thay agent.

Chỉ khi câu không nêu gì ("cái đó dùng ở đâu?") và lịch sử không cho biết "cái đó" là gì, agent mới hỏi lại (`status=clarify`, response `needs_clarification=true`).

### Một câu tốn bao nhiêu request?

Hạn mức nhà cung cấp cũ tính theo **số request** (RPM/RPD), không theo độ dài câu trả lời (TPM). Mỗi lượt của agent là 1 request: câu chào hỏi 1, câu tra một lượt 2, câu nhiều bước 3 (trần `AGENT_MAX_ROUNDS`). Đo trên 12 câu chọn lọc: trung bình 2,5–2,7 request/câu. Lịch sử: trước đây dự án từng giữ đúng 1 request/câu bằng cách để code (router + planner) chọn bằng chứng (Phần B); Phần C đổi lấy agent thật, chấp nhận nhiều request hơn nhưng có trần cứng trong code.

Cách giảm chi phí đang dùng: gọi nhiều công cụ song song trong một lượt; kết quả công cụ rút gọn (400 ký tự mỗi đoạn) vì lượt sau phải gửi lại toàn bộ; prompt dặn gọi thẳng công cụ khi tên đã rõ, không tốn một lượt cho `find_entity`.

### Không biết tên NPC thì hỏi như thế nào?

Câu “tôi muốn học phép thuật hỏa thì học ở ai” yêu cầu tìm người dạy, không phải tên một phép. Với agent, nhà cung cấp cũ tự dịch ý câu hỏi thành chuỗi tìm kiếm tiếng Anh (ví dụ "pyromancy teacher train") cho công cụ `search`, đọc kết quả rồi tra tiếp NPC tìm được. Server không còn quy tắc "hỏa thuật → Pyromancy" cho chat; quy tắc đó ([query_intent.py](../backend/app/rag/query_intent.py)) chỉ còn phục vụ `GET /api/search`. Tên NPC và nội dung trả lời vẫn lấy từ dữ liệu.

## 12. Bộ 40 câu hỏi JSON dùng để làm gì?

Bộ câu hỏi nằm trong [backend/tests/fixtures/retrieval_queries.json](../backend/tests/fixtures/retrieval_queries.json). Mỗi phần tử là một **ca đánh giá**: câu hỏi đầu vào đi kèm điều kiện mà kết quả tra cứu phải đáp ứng.

Mục đích là kiểm tra sau khi sửa code, hệ thống còn tìm đúng dữ liệu hay không. Bộ này không dùng để huấn luyện model, không phải dữ liệu đưa vào PostgreSQL/Qdrant và không giới hạn người dùng chỉ được hỏi 40 câu đó. Bộ này đánh giá **bằng chứng tìm được**, chưa chấm chất lượng câu trả lời nhà cung cấp cũ ở `/api/chat`.

Bộ 40 câu đã đạt 40/40 nên giữ cố định làm **bộ hồi quy** (mọi thay đổi phải giữ 40/40). Để đo cải tiến, có thêm [bộ mở rộng](../backend/tests/fixtures/retrieval_queries_extended.json) 46 câu chia 5 nhóm: chat_regression (câu từng lỗi khi chat), typo (gõ sai tên), rare_keyword (từ khóa hiếm trong nội dung), infusion_word (từ trùng tên infusion) và multi_hop (so sánh/nhiều đối tượng, chấm bằng `expect_all_entities`: phải có bằng chứng cho **mọi** đối tượng). Chạy `make evaluate RETRIEVAL_CASES=retrieval_queries_extended.json`; kết quả từng bước nằm trong [roadmap](roadmap.md).

### Bao quát cả 40 câu theo bốn nhóm

| `group` | Số câu | Kiểm tra điều gì? | Ví dụ và điều kiện đạt |
| --- | ---: | --- | --- |
| `semantic` | 20 | Hiểu ý nghĩa câu hỏi tiếng Anh/Việt | Hỏi Fire Keeper giúp Ashen One như thế nào: trong tối đa 5 kết quả phải có thực thể mong đợi và nguồn. |
| `variant` | 12 | Đúng vũ khí, cấp nâng cấp, infusion và thông số | Hỏi Lothric Knight Sword Heavy +10: có kết quả và mọi kết quả đều đúng biến thể, sát thương vật lý `190` theo CSV và có nguồn. |
| `empty` | 4 | Trả rỗng khi biến thể không có hoặc yêu cầu chưa được hỗ trợ rõ ràng | `Heavy +99`, `Heavy +100`, hai cấp `+9 and +10`, hoặc hai infusion `Heavy Sharp`: phải trả `items: []`. |
| `name` | 4 | Nhận đúng tên thực thể | Fire Keeper, Blacksmith Andre, Wolf Ring +3, Lothric Knight Sword: tìm được đúng tên và có nguồn. |

Nhóm `semantic` gồm 10 nội dung, mỗi nội dung có một câu tiếng Anh và một câu tiếng Việt. Các thực thể kỳ vọng liên quan đến Fire Keeper, Estus Shard, Undead Bone Shard, High Lord Wolnir, các phiên bản Wolf Ring, Leather Set, Fallen Knight/Set, Hawkwood và khiên của nhân vật này, Seeker of the Spurned, Blacksmith Andre. Xem câu hỏi và danh sách tên được chấp nhận chính xác trong JSON.

Nhóm `variant` gồm 6 biến thể, cũng có hai ngôn ngữ:

| Vũ khí | Infusion | Cấp | `physical_damage` kỳ vọng theo CSV |
| --- | --- | --- | ---: |
| Lothric Knight Sword | Heavy | +0 | 100 |
| Lothric Knight Sword | Heavy | +10 | 190 |
| Lothric Knight Sword | Sharp | +10 | 190 |
| Lothric Knight Sword | Chaos | +5 | 97 |
| Claymore | Heavy | +10 | 255 |
| Claymore | Sharp | +9 | 242 |

Hai câu `empty` có nhiều cấp/infusion kiểm tra việc hệ thống không tự đoán khi parser chưa hỗ trợ yêu cầu đó. Chúng không chứng minh rằng game không có những biến thể được nhắc tới. Trường hợp Wolf Ring +3 kiểm tra `+3` là một phần của tên nhẫn, tránh hiểu nhầm thành yêu cầu nâng cấp vũ khí.

### Đọc một ca JSON như thế nào?

Ví dụ một ca thuộc nhóm biến thể:

```json
{
  "query": "Lothric Knight Sword Heavy +10 có sát thương vật lý bao nhiêu?",
  "group": "variant",
  "expected_entities": ["Lothric Knight Sword"],
  "expected_fields": {
    "table_name": "weapons_upgrades",
    "level": "+10",
    "infusion": "Heavy"
  },
  "expected_facts": {"physical_damage": "190"},
  "require_source": true
}
```

| Trường | Ý nghĩa khi chạy đánh giá |
| --- | --- |
| `query` | Câu hỏi được truyền vào hàm tra cứu. |
| `group` | Nhóm dùng để tổng hợp số ca đạt; riêng tên nhóm không quyết định cách chấm. |
| `expected_entities` | Danh sách tên được chấp nhận; `entity_name` phải khớp một tên trong danh sách. |
| `expected_fields` | Các trường kết quả phải khớp chính xác, như bảng, cấp và infusion. Khi có điều kiện này, mọi item trả về phải đạt và danh sách không được rỗng. |
| `expected_facts` | Thông số cần kiểm tra. Đọc từ `facts`; nếu thiếu giá trị đó, kiểm tra cặp tên/giá trị trong `text`. |
| `require_source` | Khi là `true`, item được chấm phải có `source_url` không rỗng. Chưa kiểm tra trang nguồn có truy cập được hoặc nội dung trang có đúng hay không. |
| `expect_empty` | Khi là `true`, chỉ đạt nếu danh sách kết quả rỗng; điều kiện này được xét trước các điều kiện khác. |

Với các ca `semantic` và `name` hiện có, chỉ cần **ít nhất một item** đạt trong tối đa 5 kết quả. Với các ca `variant`, **tất cả item** phải đạt: không chấp nhận trả một biến thể đúng kèm những biến thể sai.

File dùng JSON để Python đọc và chấm tự động. Các giá trị như `"+10"`, `"Heavy"`, `"190"` là chuỗi; `true` là giá trị đúng của JSON. Khi bổ sung ca mới, cần kiểm tra kết quả kỳ vọng từ dữ liệu và giữ đúng cấu trúc này.

### Luồng đọc file và gọi hàm

```text
make evaluate
└── Makefile: evaluate                    ← Bật hạ tầng, chạy container tác vụ CPU
    └── backend/scripts/evaluate.py
        └── main()                       ← Nhận đường dẫn file JSON từ lệnh Make
            └── evaluate(cases_path)     ← Đọc các ca, nạp model, mở kết nối chỉ đọc
                ├── retrieval_queries.json
                │                        ← Cung cấp query và điều kiện kỳ vọng
                ├── app/rag/retriever.py: retrieve(..., query, limit=5)
                │   ├── search_query.py  ← Nhận diện tên, cấp và infusion
                │   ├── PostgreSQL       ← Tra cứu văn bản/thông số
                │   └── Embedding/Qdrant ← Tìm theo ý nghĩa khi cần
                └── check_case(case, items)
                    └── hit + tổng hợp  ← main() in kết quả JSON ra terminal
```

Đọc theo thứ tự: [file câu hỏi](../backend/tests/fixtures/retrieval_queries.json) → [main/evaluate/check_case](../backend/scripts/evaluate.py) → [retrieve](../backend/app/rag/retriever.py). Các ca kiểm thử riêng cho bộ chấm nằm trong [test_evaluate.py](../backend/tests/unit/test_evaluate.py); kiểm thử tra cứu với PostgreSQL nằm trong [test_retrieval.py](../backend/tests/integration/test_retrieval.py).

### Chạy và đọc kết quả

Sau khi đã nhập PostgreSQL và tạo vector theo README, chạy ở gốc dự án:

```sh
make evaluate
```

Lệnh cần Docker đang chạy, image CPU có code hiện tại, model cache và dữ liệu/vector đã chuẩn bị. Nếu vừa sửa code Python, chạy `make build` trước để cập nhật image. Không cần index lại chỉ để đánh giá. Tác vụ đọc PostgreSQL/Qdrant và in kết quả ra terminal, không tự nạp lại CSV hay tạo lại vector; không cần bật riêng API để bộ chấm gọi được `retrieve()`.

| Trường kết quả | Cách đọc |
| --- | --- |
| `cases` | Tổng số ca đã chạy, hiện là 40. |
| `hits_at_5` | Số ca đạt điều kiện; tên trường này bao gồm cả ca biến thể và ca phải trả rỗng. |
| `hit_rate_at_5` | Số ca đạt chia tổng số ca; `1.0` là 100% trong bộ đang chạy. |
| `groups` | Số ca và số ca đạt của từng nhóm. |
| `results[].hit` | `true` là ca đạt, `false` là ca chưa đạt. |
| `results[].top_entities` | Các tên thực thể thực tế đã trả về. |
| `results[].top_variants` | Bảng, cấp và infusion thực tế để đối chiếu ca sai. |
| `model_load_seconds` | Thời gian nạp model trong lần chạy đó. |
| `median_query_seconds` | Trung vị thời gian tra cứu các câu, tách khỏi bước nạp model. |

Ví dụ ca yêu cầu Heavy +10 nhưng `top_variants` chứa Sharp +10 thì cần xem lại nhận diện câu hỏi hoặc bộ lọc biến thể. Ca trả rỗng mà có item sẽ bị chấm sai, dù item đó có điểm vector cao.

Bản ghi [retrieval-evaluation.json](retrieval-evaluation.json) ngày 28/11/2026 ghi nhận tra cứu kết hợp đạt **40/40**, còn tìm vector đơn thuần đạt **24/40**, với cùng bộ điều kiện chấm. Đây là kết quả đã ghi lại, không tự cập nhật mỗi khi chạy `make evaluate` và không bảo đảm đúng mọi câu hỏi ngoài bộ thử. Thông số kỳ vọng dựa trên CSV hiện tại, chưa được kiểm chứng độc lập với game.

`make evaluate` chạy 40 ca dữ liệu này; nó không chạy toàn bộ các bài kiểm thử Python trong `tests/unit/` và `tests/integration/`.

## 13. Dependency, môi trường local, Git và lộ trình

### .venv và node_modules

`.venv` là môi trường Python local; node_modules chứa dependency JavaScript. Khi chạy hoàn toàn bằng Docker, các dependency tương ứng nằm trong image/container, không bắt buộc phải tạo các thư mục đó trên host. Nếu chạy công cụ Python/Node trực tiếp trên host thì cần chuẩn bị môi trường local thích hợp.

requirements.txt liệt kê dependency Python; cài ở host không tự cập nhật image đã build. File cấu hình package.json/pyproject.toml cũng không tự cài thư viện chỉ vì đã tồn tại.

### .gitignore và dữ liệu đã lên GitHub

`.gitignore` giúp bỏ qua file chưa được Git theo dõi. Thêm data/categories_vs1/ vào ignore không tự xóa những file đã commit trên GitHub. Muốn ngừng theo dõi cần gỡ khỏi index Git rồi commit/push thay đổi; việc đó khác xóa file trên máy. Lịch sử commit cũ vẫn có thể chứa dữ liệu.

Không đưa secret thật, .env, model cache, database volume hoặc thư viện cài sẵn vào Git. Docker volume không tự nằm trong repository để được push.

### Khi Docker Desktop lỗi WSL

Không kết nối được dockerDesktopLinuxEngine có thể do Docker Engine chưa chạy hoặc WSL khởi động lỗi, không tự chứng minh code dự án sai. Xem trạng thái Docker và log trước khi sửa.

Dự án từng gặp VHDX bị giữ/gắn khi WSL cần gắn lại, gây ERROR_SHARING_VIOLATION. Lần sửa đó giữ nguyên dữ liệu; không phải cứ lỗi WSL là xóa VHDX hoặc factory reset. Chi tiết sự cố đã ghi trong [operations.md](operations.md).

### Công việc đã làm và bước tiếp theo

```text
Đã có
├── Bộ khung backend/web/bot
├── Docker + Make + lưu trữ PostgreSQL/Qdrant/Redis
├── FastAPI, đọc cấu hình, kiểm tra kết nối
├── Pandas nhập CSV vào PostgreSQL và kiểm tra dữ liệu
├── API tìm thực thể và xem chi tiết
├── Embedding + Qdrant tìm kiếm vector
├── Tra cứu SQL đúng cấp/infusion, kết hợp thứ hạng SQL/vector và đánh giá 40 câu
├── API hỏi đáp một lượt bằng nhà cung cấp cũ, có nguồn và xử lý lỗi
├── Nhận tên ngắn NPC, ưu tiên dịch vụ và trả lời từng đối tượng khi tên còn mơ hồ
├── Tìm người dạy phép theo ý học/dạy và thuật ngữ nhóm phép, dù chưa biết tên NPC
├── CPU mặc định, GPU riêng cho máy của author và hướng dẫn vận hành
├── Phần A roadmap: bộ đánh giá mở rộng, bỏ infusion giả, khớp tên gõ sai (pg_trgm), lọc dòng nâng cấp khỏi vector
├── Phần B: router, planner bằng code, bảng chỉ số từ facts, validator — 1 request (đã thay)
└── Phần C: agent nhà cung cấp cũ tự chọn công cụ (search full-text + vector + RRF, find_entity, get_variant…),
    tối đa 3 request, kiểm trích dẫn bằng đoạn trích nguyên văn

Cần làm tiếp (chi tiết trong roadmap.md)
├── Chạy make evaluate-chat cả bộ 42 câu với agent (khoảng 110 request), thêm JUDGE=1 khi cần
├── Mở rộng đánh giá câu trả lời nhà cung cấp cũ, độ đúng và mức hỗ trợ của nguồn
├── Lịch sử hội thoại và streaming khi cần cho sản phẩm
├── Cache câu trả lời bằng Redis để câu lặp lại không tốn request nhà cung cấp cũ
├── BM25 và reranker chỉ khi đánh giá cho thấy cần (reranker.py đang trống)
└── Web và Discord bot cùng gọi backend
```

Những ghi chép này giải thích kiến thức; trạng thái container và số lượng dữ liệu thực tế phải kiểm tra lại khi cần. Hướng dẫn chạy theo thứ tự nằm trong [README](../README.md), còn quan hệ import/hàm nằm trong [code-guide.md](code-guide.md).

## 14. Agent và tool là gì?

Pipeline hiện tại đi **một đường cố định**: rule chọn bằng chứng → nhà cung cấp cũ viết đáp án một lần. Câu "Karla và Cornyx dạy phép gì?" cần tra **hai** đối tượng; "Linh hồn boss nào tạo Moonlight Greatsword, boss đó ở đâu?" cần tra **nối tiếp** (tìm ra boss rồi mới tra vị trí). Đường cố định không làm được.

**Agent** là vòng lặp trong đó LLM tự chọn bước tiếp theo: gọi một **tool** (hàm code có tên, mô tả và tham số), đọc kết quả, rồi gọi tool khác hoặc trả lời. nhà cung cấp cũ hỗ trợ việc này qua *function calling*: model không tự chạy code, nó chỉ trả về "gọi tool X với tham số Y"; code của mình chạy tool rồi gửi kết quả lại.

```text
Câu hỏi ──► nhà cung cấp cũ: "gọi resolve_entity(name='Cornyx')"
             └─ code chạy tool ──► {"matches": [Cornyx of the Great Swamp]}
        ──► nhà cung cấp cũ: "gọi get_entity_info(name='Cornyx of the Great Swamp', aspect='service')"
             └─ code chạy tool ──► bằng chứng có chunk_id
        ──► nhà cung cấp cũ: viết đáp án, trích dẫn chunk_id
```

Sơ đồ trên là agent **kiểu phổ biến**: mỗi mũi tên tới nhà cung cấp cũ là một request. Từ Phần C, dự án dùng đúng kiểu này, có trần 3 lượt và lượt cuối buộc trả lời (`final_answer`). Phần B trước đó dùng biến thể 1 request (code chọn tool, nhà cung cấp cũ chỉ viết) — xem các mục "Phần B" bên dưới, giữ làm nhật ký.

Ba nguyên tắc của lớp tool trong dự án ([tools.py](../backend/app/rag/agent/tools.py)):

| Nguyên tắc | Vì sao |
| --- | --- |
| Tham số có cấu trúc (tên, cấp, infusion); chuỗi tự do chỉ ở `search` | Planner nhà cung cấp cũ cũ viết lại câu và làm sai tên (Rosaria); tham số rõ ràng dễ kiểm tra. Tham số khai báo bằng Pydantic, tham số thừa/sai trả lỗi cho agent |
| Quy tắc an toàn nằm trong code tool | Prompt có thể bị model bỏ qua; code thì không. Ví dụ +99 không tồn tại → tool trả rỗng, không thay +10 |
| Bằng chứng lưu theo `chunk_id` ở server | Câu trả lời chỉ được trích chunk có trong kho; số liệu không có trong kho là bịa |

Lỗi tham số (tên tool sai, cấp "ten") được trả về dạng `{"error": ...}` thay vì làm hỏng cả câu trả lời.

### Ngân sách và kiểm trích dẫn (Phần C)

Agent cần giới hạn vì mỗi lượt tốn hạn mức. Giới hạn nằm trong **code**, không trong prompt: vòng lặp ([loop.py](../backend/app/rag/agent/loop.py)) chạy tối đa `AGENT_MAX_ROUNDS` lượt; ở lượt cuối nhà cung cấp cũ chỉ được phép gọi `final_answer` (`tool_choice` của API), nên dù agent "muốn" tra thêm vẫn phải trả lời. Mỗi lượt nhà cung cấp cũ bắt buộc gọi ít nhất một công cụ (`mode: any`), không có lượt nào bị phí vì model trả chữ tự do.

Kiểm câu trả lời không quyết định thay agent: agent tự kê đoạn trích cho từng nguồn, code ([answer.py](../backend/app/rag/agent/answer.py)) chỉ đối chiếu đoạn trích có thật trong chunk được trích. Ví dụ agent viết "Claymore Heavy +10 có 999" và trích `physical_damage: 999` từ chunk Claymore — chunk ghi 255 nên trích dẫn bị bỏ; không còn nguồn nào thì trả "chưa đủ bằng chứng".

### Router và validator (Phần B, đã thay)

Router (router.py (đã xóa), đã xóa) từng quyết định bằng rule câu nào đi planner: câu có hai đối tượng nối bằng "và/and", câu so sánh ("hơn", "better"), nhiều bước ("rồi", "người đó") hoặc xếp hạng ("mạnh nhất"). Bẫy khi viết rule tiếng Việt: bỏ dấu cho dễ so khớp thì "hơn" thành "hon" — trùng "hồn" trong "linh hồn"; "rồi" thành "roi" — trùng "rơi". Đây cũng là một lý do Phần C bỏ rule: mỗi rule mới lại có bẫy ngôn ngữ mới, còn agent hiểu câu như người đọc.

Validator (đã xóa) từng bỏ câu có số/tên không nằm trong chunk đã trích. Phần C thay bằng đoạn trích do agent tự kê.

## 15. Kiến trúc tầng và vì sao phải giữ chiều phụ thuộc

Backend chia tầng **API → service → RAG → storage**: tầng trên gọi tầng dưới, không ngược lại. Ví dụ đã sửa (K1 trong [roadmap](roadmap.md)): `repositories.py` (storage, chỉ nên chạy SQL) từng import hàm của tầng RAG để tự đoán câu hỏi là hỏi lore hay hỏi chỉ số. Hậu quả:

- Phải giấu import trong thân hàm để tránh **import vòng** (RAG import storage, storage import RAG).
- Muốn đổi cách hiểu câu hỏi phải sửa file SQL; muốn test SQL phải kéo theo logic ngôn ngữ.

Cách sửa: tầng RAG quyết định (`section_priority(query)` trả thứ tự section), tầng storage chỉ nhận kết quả và chạy SQL. Hàm chữ dùng chung chuyển sang `app/text.py` — module không phụ thuộc gì.

Để lỗi không quay lại, [test_architecture.py](../backend/tests/unit/test_architecture.py) đọc câu lệnh import của từng file bằng `ast` (không chạy code) và báo đỏ khi tầng dưới import tầng trên. Nợ còn lại được ghi tên trong test, nên vừa không chặn công việc, vừa không bị quên.

### Vì sao chỉ 1 request mà vẫn đủ số liệu (Phần B, đã thay)

Yêu cầu của dự án: mỗi câu hỏi tốn **đúng 1 request** nhà cung cấp cũ, nhưng câu trả lời phải đủ chỉ số và có nguồn. Agent kiểu function calling không đáp ứng được, vì nó cần ít nhất 2 request (model chọn tool, rồi đọc kết quả và viết). Cách giải:

| Phần việc | Ai làm | Request |
| --- | --- | --- |
| Chọn câu nào phức, tra những gì | Router + planner bằng code | 0 |
| Bảng chỉ số (sát thương, scaling, phòng thủ…) | Code đọc thẳng bảng `facts` ([stats.py](../backend/app/rag/stats.py)) | 0 |
| Giải thích, so sánh, gợi ý | nhà cung cấp cũ | 1 |
| Kiểm số liệu/tên trong phần chữ | Validator | 0 |

Nguyên tắc rút ra: **thứ gì code làm được chính xác thì đừng nhờ LLM làm.** Chép 20 con số từ bằng chứng sang câu trả lời là việc LLM dễ làm sai (thiếu, làm tròn, nhầm dòng), còn code đọc JSON thì không sai. LLM dành cho phần cần ngôn ngữ.

### Planner: code làm phần "agent" mà không tốn request (Phần B, đã thay)

Planner (planner.py (đã xóa)) thay cho "LLM chọn tool". Mỗi lý do của router có một kế hoạch viết sẵn: so sánh thì tra từng đối tượng; xếp hạng thì đọc chỉ số/cấp/infusion trong câu rồi chạy SQL xếp hạng; nhiều bước thì đi theo quan hệ trong database. Ví dụ "Linh hồn boss nào tạo Moonlight Greatsword và boss đó ở đâu?":

```text
Moonlight Greatsword ──requires_input──► Soul of Consumed Oceiros                    (bảng relations)
Soul of Consumed Oceiros ◄── nhắc trong item_drops ── Oceiros, The Consumed King     (tìm chunk nhắc tên)
Oceiros, The Consumed King → đọc phần location                                       (câu hỏi có "ở đâu")
```

Hai bài học từ bước này:

- **Bổ sung, đừng thay thế.** Lúc đầu câu đi planner chỉ dùng bằng chứng của planner, và một câu pipeline cũ trả lời đúng bị sai. Gộp bằng chứng planner với bằng chứng pipeline thì kết quả không bao giờ tệ hơn pipeline.
- **Bẫy bỏ dấu lặp lại.** Lần này là "tối" (hệ Dark) trùng "tôi": câu "Tôi muốn khiên tốt nhất" suýt bị xếp theo sát thương Dark. Quy tắc chung cho dự án: từ khóa tiếng Việt luôn khớp trên chữ còn dấu.

### Nối vào chat: thứ tự bằng chứng cũng là "prompt" (Phần B)

Khi nối planner vào `/api/chat` (evidence.py (đã xóa)), bộ đánh giá tra cứu vẫn đạt, nhưng thử thật thì một câu so sánh bị nhà cung cấp cũ báo "thiếu bằng chứng" — dù cả hai số 255 và 190 đều có trong bằng chứng. Nguyên nhân: hai đoạn biến thể nằm ở vị trí 6 và 12, giữa 10 đoạn mô tả chung; model nhỏ đọc lướt và bỏ sót. Sửa bằng cách đặt đoạn quan trọng lên đầu và bớt đoạn phụ.

Ba bài học:

- **Đánh giá tra cứu chưa đủ.** `make evaluate` chỉ hỏi "bằng chứng có đúng không", không hỏi "model có dùng được không". Sau khi đổi luồng, luôn thử vài câu thật.
- **Thứ tự và độ dài bằng chứng ảnh hưởng câu trả lời** như chính prompt: ít đoạn, đúng đoạn, đặt trước.
- **Validator sau 1 request: bỏ câu, không hỏi lại.** `drop_unsupported()` tách câu; câu nào có số/tên không nằm trong nguồn đã trích thì bỏ và ghi chú. Bảng chỉ số do code dựng nên không cần kiểm: số trong bảng luôn đúng.

## 16. Chuyển sang agent thật (Phần C) — bài học

Yêu cầu: agent quyết định, server không xử lý hộ, vẫn tiết kiệm free tier. Những gì học được khi làm:

- **Bỏ rule thì nhánh "từ khóa" phải là tìm kiếm thật.** Trước đây "hybrid" là regex tên + SQL; agent không dùng regex nên cần full-text PostgreSQL (`to_tsvector` + index GIN). Thứ tự xếp: chunk có đúng cụm từ liền nhau → chunk có đủ mọi từ → điểm `ts_rank_cd`. Không có bước này, "halberd Velka" trả về toàn chunk lặp chữ "halberd".
- **Mô tả công cụ là chỗ dạy agent.** Lượt đo đầu, agent tự đổi +99 thành +9 và lấy +0, +1, +2 khi câu thiếu cấp. Sửa bằng công cụ (thiếu cấp thì trả cấp thấp nhất và cao nhất; biến thể không có thì kèm lời nhắc "không thay") và prompt, không thêm quy tắc ở server.
- **Đoạn trích phải chịu được cách model ghép chữ.** Model ghép `physical_damage: 255 ; strength_scaling: A` từ hai chỗ; kiểm tra liền mạch thì loại oan. Kiểm từng phần (tách theo `;`, `,`) vẫn bắt được số bịa mà không loại câu đúng.
- **Model nhỏ không ổn định ở câu khó.** Cùng câu Coiled Sword, lightweight-model lúc trả lời, lúc báo thiếu bằng chứng, có lúc thêm kiến thức ngoài dữ liệu. Vì vậy đánh giá phải chạy nhiều câu, và đo độ trung thực bằng bộ chấm (`JUDGE=1`) chứ không chỉ nhìn một lần thử.
- **Đếm request là một chỉ số đánh giá.** Báo cáo `evaluate-chat` ghi số request từng câu; agent tốn một lượt `find_entity` thừa cho tên đã đúng là lỗi chi phí, sửa bằng prompt.

# Ghi chép kiến thức đã học qua dự án Ashen-Wan

Tổng hợp các câu hỏi từ lúc tạo bộ khung đến chạy Docker, nhập dữ liệu, tạo vector và tra cứu API. Đối chiếu với dự án ngày 28/11/2026. Các đường dẫn và số lượng dưới đây là của máy/dataset hiện tại, có thể thay đổi về sau.

Đọc lần lượt từ mục 1 đến 12. Muốn chạy ngay, đọc [README](../README.md); muốn tra từng lệnh, đọc [Makefile](makefile.md).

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

Bộ khung file rỗng chỉ giúp tổ chức dự án. Muốn chạy được cần có code, dependency và cấu hình. Hiện backend đã có API, nhập dữ liệu và tìm kiếm; LLM viết câu trả lời, web và bot chưa triển khai.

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
- Chỉ sửa Markdown: không cần build backend.
- Đổi cấu hình Compose: có thể cần tạo lại container; không phải mọi đổi cấu hình đều cần build image.
- Tạo lại container từ image cũ vẫn nhận code cũ nếu code mới chưa được build vào image.

Backend hiện COPY code vào image; bind mount models/ không làm code Python tự cập nhật. Chạy lại `make backend` sau khi sửa code backend.

Image dùng để tạo container mới; nút Start của container dùng để bật lại container đã tồn tại. Xóa container không làm mất image. Nếu image vẫn được container của dự án khác sử dụng, Docker có thể từ chối xóa image; không nên ép xóa tài nguyên của dự án khác.

## 7. Healthcheck, API và terminal

Healthcheck là một phép kiểm tra định kỳ, không phải yêu cầu người dùng phải gọi API liên tục. `healthy` chỉ chứng minh điều kiện được kiểm tra đã đạt, không bảo đảm mọi chức năng đều đúng.

Healthcheck backend hiện thử mở TCP port 18000 để tránh sinh access log HTTP liên tục. `/api/health` xác nhận API phản hồi; `/api/health/connections` kiểm tra PostgreSQL, Qdrant và Redis.

Log `GET ... 200 OK` cho biết đã có HTTP request thành công. Request có thể đến từ người dùng hoặc công cụ kiểm tra. Trước đây healthcheck HTTP gây nhiều dòng log; hiện kiểm tra TCP nên không tạo loại access log đó.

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

```text
Câu hỏi
└── app/rag/embeddings.py        ← Embedding câu hỏi
    └── app/rag/retriever.py
        ├── Qdrant              ← Tìm vector tương đồng
        └── PostgreSQL          ← Lấy văn bản gốc theo chunk_id
            └── API trả items   ← Đoạn văn, score và source_url
```

Payload là thông tin đi cùng vector để nhận diện/lọc kết quả; không phải bản thân vector. Retriever hiện lấy văn bản trả về từ PostgreSQL và bỏ kết quả vector nếu hash văn bản không còn khớp.

- `limit=5` là số kết quả tối đa yêu cầu, không chứng minh chỉ có 5 chunk trong database.
- Score là độ tương đồng cosine, không phải phần trăm chắc chắn câu trả lời đúng.
- Trả đủ số item không chứng minh đã có đủ bằng chứng; cần xem nội dung có đúng thực thể, cấp nâng cấp, infusion và yêu cầu câu hỏi không.
- Dữ liệu số chính xác thường cần tra cứu có cấu trúc; chỉ tìm vector có thể trả nhiều biến thể gần nghĩa nhưng sai thông số cần hỏi.
- API hiện trả bằng chứng có nguồn, chưa có LLM tổng hợp thành câu trả lời.

LLM có thể chạy local hoặc được gọi qua dịch vụ API; không bắt buộc phải mua một API bên ngoài để có LLM. Model embedding và model sinh câu trả lời là hai vai trò khác nhau.

Không phải mọi model/dịch vụ đều miễn phí. Model có thể cho tải theo giấy phép, nhưng máy chạy vẫn tốn tài nguyên; dịch vụ API có chính sách tính phí/hạn mức riêng. Muốn dùng Gemini Flash hoặc dịch vụ khác cần kiểm tra model, điều khoản và giá hiện hành trước khi tích hợp. Dự án chưa tích hợp Gemini.

## 12. Dependency, môi trường local, Git và lộ trình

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
└── CPU mặc định, GPU riêng cho máy của author và hướng dẫn vận hành

Cần làm tiếp
├── Đánh giá và cải thiện tra cứu tên, thông số, quan hệ và vector
├── LLM trả lời dựa trên bằng chứng, trích nguồn và đánh giá câu trả lời
└── Web và Discord bot cùng gọi backend
```

Những ghi chép này giải thích kiến thức; trạng thái container và số lượng dữ liệu thực tế phải kiểm tra lại khi cần. Hướng dẫn chạy theo thứ tự nằm trong [README](../README.md), còn quan hệ import/hàm nằm trong [code-guide.md](code-guide.md).

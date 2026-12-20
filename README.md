# Ashen Wan

Ashen Wan trả lời câu hỏi về **Dark Souls III** bằng tiếng Việt trên web và Discord. Câu trả lời có thể kèm trích dẫn, bảng chỉ số và ảnh đã duyệt.

[Hướng dẫn cài đặt](docs/getting-started/installation.md) · [Mục lục tài liệu](docs/README.md) · [Bot Discord](docs/discord/bot.md) · [Trạng thái dự án](docs/roadmap.md)

| Bạn muốn làm gì? | Bắt đầu ở đâu? |
| --- | --- |
| Mở web và API | [`make dev`](#daily-use) |
| Khởi chạy bot Discord local với backend | [`make bot`](#discord) |
| Cài trên máy khác | [Cài từ CSV hoặc khôi phục backup](#fresh-clone) |
| Chỉ chạy API | `make backend` sau khi đã migrate và tạo vector |
| Kiểm tra máy đã sẵn sàng chưa | [Kiểm tra kết nối](#run-api) |
| Cấu hình bot hoặc đổi cách hỏi | [Điều khiển Discord](#discord) |

<a id="daily-use"></a>

## Chạy hằng ngày

Tại thư mục chứa `Makefile`, bật Docker rồi chạy lệnh sau nếu máy đã có database, vector và cache model.

```sh
make dev
```

Mở [web local](http://localhost:25173) hoặc [Swagger](http://localhost:28000/docs).

`make dev` build, chạy migration và bật PostgreSQL, Qdrant, Redis, API và web. Lệnh này không khởi động hay dừng bot, kể cả khi có token.

Terminal tiếp tục hiển thị log API. Nhấn Ctrl+C để thoát xem log, các container vẫn chạy. Mở terminal khác để chạy các lệnh sau.

| Lệnh | Tác dụng |
| --- | --- |
| `make ps` | Xem trạng thái container |
| `make urls` | Xem địa chỉ các dịch vụ |
| `make logs-api` | Xem log API |
| `make bot-logs` | Xem log bot |
| `make stop-bot` | Dừng riêng bot |
| `make stop` | Dừng toàn bộ, giữ dữ liệu |

<a id="fresh-clone"></a>
<a id="first-run"></a>
<a id="docker-cpu"></a>

## Cài lần đầu

1. Cài Docker có Compose, GNU Make, Python 3.10+ và shell tương thích. Xem [hướng dẫn Windows và Linux](docs/getting-started/installation.md).
2. Sao chép [.env.example](.env.example) thành `.env` nếu máy chưa có file này. Để dùng chat web, cấu hình `OPENAI_API_KEY` và [đăng nhập](docs/authentication/google.md) hoặc [chế độ khách](docs/authentication/guest-quota.md).
3. Chọn một trong hai cách dưới đây. Chép riêng `data/media/` nếu cần ảnh. Xem [hướng dẫn chuyển file, video và cache model](docs/getting-started/installation.md#fresh-clone).

**Giữ riêng** `.env`, dữ liệu, kho ảnh, cache model, bản sao lưu và file nén vector. GitHub chỉ cung cấp mã nguồn, cấu hình mẫu và tài liệu cùng các tài nguyên được theo dõi.

<a id="ingest"></a>
<a id="vectors"></a>

**A. Cài mới từ CSV** khi cần database sạch. Đặt trọn bộ v2 vào `data/categories_vs2/`. Chạy từng lệnh theo thứ tự, dừng nếu gặp lỗi.

```sh
make setup-check
make build
make migrate
make validate-data
make ingest
make index
make dev
```

`make ingest` nhập cả danh mục ảnh khi có manifest v2. Lần index đầu cần mạng nếu chưa có model Qwen.

**B. Khôi phục từ backup** khi đã có đủ vector và muốn giữ cả tài khoản, phiên và cấu hình bot. Trên máy nguồn chạy `make backup` khi dữ liệu không thay đổi. Chép nguyên thư mục backup sang máy đích trống rồi thay tên ví dụ dưới đây. **Restore ghi đè dữ liệu đích.** Đọc [quy trình khôi phục](docs/getting-started/installation.md#restore) trước khi chạy.

```sh
make setup-check BACKUP=backups/20261220-120000
make build
make model
make up
make restore BACKUP=backups/20261220-120000
make migrate
make dev
```

Các lần mở sau chỉ cần `make dev`. Sau khi thay dữ liệu hoặc vector, tăng `CHAT_CACHE_VERSION` trước khi tạo lại backend.

<a id="docker-gpu"></a>
<a id="gpu-data-cpu-query"></a>

Mặc định dùng CPU. Xem [cấu hình GPU NVIDIA](docs/getting-started/installation.md#docker-gpu) nếu muốn dùng GPU để tạo vector.

<a id="run-api"></a>

## Kiểm tra kết nối

- [Health](http://localhost:28000/api/health) trả `{"status":"ok"}` khi API phản hồi.
- [Kết nối](http://localhost:28000/api/health/connections) kiểm tra PostgreSQL, Qdrant và Redis.
- Trong [Swagger](http://localhost:28000/docs), thử `GET /api/search` với `Lothric Knight Sword Heavy +10` để kiểm tra tra cứu mà không gọi OpenAI.

<a id="discord"></a>

## Điều khiển Discord

Để chạy bot local khi dữ liệu đã sẵn sàng, dùng lệnh sau. Nếu web đang chạy, mở terminal thứ hai.

```sh
make bot
```

Lệnh tự chuẩn bị backend, đăng ký lệnh Discord và bật bot ở nền. Bạn có thể chạy trực tiếp mà không cần mở web trước. Bot chính đang chạy trên VPS, nên hãy dùng ứng dụng Discord riêng khi thử local hoặc dừng bot trên VPS trước khi dùng lại cùng token.

Cấu hình ứng dụng, server, ID quản trị viên và khóa nội bộ theo [hướng dẫn bot](docs/discord/bot.md). Bot có thể online trong khi hỏi đáp đang tắt. Dùng `/bot-control` với `status` để xem trạng thái đã lưu.

| Lệnh quản trị | `on` | `off` |
| --- | --- | --- |
| `/bot-control` | Bật hỏi đáp theo cách đã lưu | Dừng nhận câu hỏi mới |
| `/ask-control` | Dùng `/ask` | Hỏi trực tiếp trong kênh đang chọn |

Chế độ chat thường cần **Message Content Intent**. Hạn mức câu hỏi Discord mặc định bằng 0, tức không giới hạn. Câu hỏi gửi tới OpenAI vẫn có thể phát sinh chi phí.

<a id="architecture"></a>
<a id="openai-chat"></a>

## Cách hệ thống trả lời

Web React và bot Discord dùng chung FastAPI. Agent tra cứu PostgreSQL và Qdrant, sau đó backend kiểm tra trích dẫn trước khi trả lời. Xem [sơ đồ kiến trúc](docs/architecture/overview.md) và [hợp đồng API](docs/architecture/api.md).

Mỗi lần chạy tối đa **3 lượt agent**. Lượt 3 chỉ được gọi `final_answer`. Khi thiếu bằng chứng, service [bắt đầu lại đúng một lần](docs/agent/restart.md), tổng tối đa 6 lượt cho một câu. Log `requests` đếm lượt agent, `http_requests` đếm các lần thử HTTP tới OpenAI.

<a id="make"></a>
<a id="reset"></a>
<a id="versions-and-ports"></a>

## Kiểm thử và vận hành

| Lệnh | Phạm vi |
| --- | --- |
| `make docs-check` | Kiểm tra tài liệu bằng Python và Git trên máy, không cần Docker |
| `make evaluate` | Kiểm tra tra cứu local, không gọi OpenAI |
| `make evaluate-chat` | Gọi model thật, tốn token. Đọc [hướng dẫn đánh giá](docs/agent/evaluation.md) trước khi chạy |

**Cẩn thận với `make reset`** vì lệnh này xóa cả volume database và vector. Xem [vòng đời container](docs/getting-started/makefile.md#lifecycle) và [sao lưu, khôi phục](docs/deployment/deploy.md) trước khi thao tác.

Tra cứu thêm trong [mục lục tài liệu](docs/README.md), [quyết định kỹ thuật](docs/decisions.md) và [việc còn mở](docs/roadmap.md#việc-còn-mở).

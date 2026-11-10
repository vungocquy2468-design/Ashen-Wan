# Ashen Wan

Backend dùng chung cho web và Discord bot, với bộ dữ liệu Dark Souls III trong `data/categories_vs1/`.

Hiện dự án chỉ có hạ tầng Docker và cấu hình dependency. Code chức năng, HTML, prompt, migration và tests vẫn rỗng. Chưa có API, giao diện chat, Discord bot hoạt động hoặc dữ liệu đã nạp vào database.

Compose mặc định chỉ bật PostgreSQL, Qdrant và Redis. Các service ứng dụng được khai báo sẵn trong profile để dùng sau khi viết code.

## Phiên bản đã chọn

| Thành phần | Phiên bản |
| --- | --- |
| Python | 3.13.5, Debian Bookworm slim |
| Node.js cho web và bot | 24.22.2 LTS, Debian Bookworm slim |
| PostgreSQL | 18.6, Debian Bookworm |
| Qdrant / Python client | 1.20.0 / 1.20.0 |
| Redis server / Python client | 8.2.11 / 8.1.0 |
| FastAPI / Uvicorn | 0.162.2 / 0.54.0 |
| SQLAlchemy / Psycopg / Alembic | 2.1.8 / 3.3.8 / 1.20.1 |
| React / Vite / TypeScript | 19.3.1 / 8.3.7 / 6.0.3 |
| discord.js | 14.28.1 |

Đối chiếu phiên bản ngày 10/11/2026. Image có tag phiên bản cụ thể; dependency trực tiếp được ghim chính xác trong manifest. Chưa có lockfile hoặc digest pinning nên dependency gián tiếp và các lần cập nhật image cùng tag chưa được khóa hoàn toàn.

Xem lý do chọn phiên bản, cách chạy trên PowerShell và giới hạn tại [docs/operations.md](docs/operations.md).

## Chạy hạ tầng cục bộ

Cần Docker Desktop đang chạy Linux containers và Docker Compose v2 trở lên. Không cần cài Python hoặc Node.js trên máy để chạy container.

Tại thư mục gốc, chạy các lệnh PowerShell sau. Compose đã đặt mật khẩu PostgreSQL cục bộ là `123456` và các cổng bên dưới:

```powershell
docker compose config --quiet
docker compose up -d --wait
docker compose ps
```

Database và user mặc định đều là `ashen_wan`, mật khẩu là `123456`. `.env.example` mô tả các giá trị mặc định và không được Compose tự động nạp. Biến môi trường trong shell có thể ghi đè mật khẩu hoặc cổng host. Không tạo `.env` hoặc cung cấp token Discord trong bước cấu hình này.

Các cổng mặc định chỉ lắng nghe trên máy cục bộ:

| Dịch vụ | Cổng host | Cổng container | Địa chỉ trên máy |
| --- | --- | --- | --- |
| PostgreSQL | 25432 | 15433 | `127.0.0.1:25432` |
| Qdrant HTTP / dashboard | 26333 | 16333 | `http://127.0.0.1:26333/dashboard` |
| Qdrant gRPC | 26334 | 16334 | `127.0.0.1:26334` |
| Redis | 26379 | 16379 | `127.0.0.1:26379` |
| Backend, khi có code và bật profile | 28000 | 18000 | `http://127.0.0.1:28000` |
| Web, khi có code và bật profile | 25173 | 15173 | `http://127.0.0.1:25173` |

Các lệnh trên chỉ tạo/chạy dịch vụ hạ tầng. Không tự nạp CSV, tạo collection, tải model, tạo embedding, chạy migration hoặc đăng ký lệnh Discord.

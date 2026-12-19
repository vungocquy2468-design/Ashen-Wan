# Bot Ashen Wan trên Discord

Bot dùng Discord.js và kết nối Gateway từ container riêng. Backend RAG hiện có phục vụ câu hỏi, dùng dữ liệu PostgreSQL/Qdrant và model đã cấu hình. Mỗi câu hỏi giữ tối đa ba lượt agent/lần chạy, tối đa một lần bắt đầu lại.

## Cấu hình Discord

1. Mở [Developer Portal](https://discord.com/developers/applications), chọn ứng dụng Ashen Wan và lấy Application ID ở General Information.
2. Tại Bot, tạo Bot Token và lưu bí mật trong `.env`. Không dùng OAuth Client Secret làm Bot Token.
3. Tại Installation, bật Guild Install, chọn `applications.commands` và `bot`; cấp View Channels, Send Messages, Embed Links và Attach Files nếu cần. Lưu và dùng Install Link để mời bot vào server kiểm thử. [Hướng dẫn Discord](https://docs.discord.com/developers/quick-start/getting-started).
4. Bật Developer Mode trong Discord, sao chép Server ID và điền `DISCORD_GUILD_ID`.

File `.env` ở gốc dự án giữ các giá trị thật, không commit lên GitHub. Với ứng dụng Ashen Wan đang dùng cho OAuth website, có thể dùng cùng Application ID.

```dotenv
DISCORD_TOKEN=
DISCORD_CLIENT_ID=
DISCORD_GUILD_ID=
DISCORD_BOT_API_KEY=
DISCORD_BOT_ADMIN_ONLY=true
DISCORD_BOT_PER_MINUTE=3
DISCORD_BOT_DAILY_LIMIT=10
DISCORD_BOT_DAILY_TOTAL=100
DISCORD_BOT_PUBLIC_URL=https://ashenwan.io.vn
```

Tạo khóa nội bộ ngẫu nhiên (32–256 ký tự URL-safe, ví dụ 32 byte hex), đặt cùng giá trị cho backend và bot qua Compose. `DISCORD_BOT_ADMIN_ONLY=true` chỉ cho các Discord User ID trong `ADMIN_DISCORD_IDS` dùng /ask. Các lệnh kiểm tra khác dùng được trong server đã cấu hình. Khi muốn mở cho thành viên server, đổi thành false và tạo lại backend. Hạn mức bot theo Discord ID và tổng server/ngày riêng với hạn mức khách website; Redis lỗi thì từ chối câu hỏi.

## Chạy local

Sau khi database và vector đã sẵn sàng:

```bash
make bot-register
make bot
make bot-logs
```

Lệnh register khởi động backend, tạo/cập nhật bốn slash command luôn khả dụng trong server `DISCORD_GUILD_ID` và đồng bộ /ask theo trạng thái đã lưu, giữ các command khác. [Discord application commands](https://docs.discord.com/developers/interactions/application-commands).

| Lệnh | Công dụng |
| --- | --- |
| /ping | Kiểm tra Gateway |
| /help | Hướng dẫn |
| /about | Thông tin dự án |
| /ask question | Gọi API có xác thực, trả câu trả lời, chỉ số, nguồn, cảnh báo và ảnh đã duyệt |
| /ask-control action | Quản trị viên chọn Bật (on) để hiện /ask, Tắt (off) để ẩn /ask, hoặc Trạng thái (status) để kiểm tra và đồng bộ |

/ask gửi defer trước khi gọi backend để đáp ứng thời hạn phản hồi ban đầu của Discord. Sau đó cập nhật câu trả lời và chia văn bản dài thành các tin nhắn nhỏ. [Giới hạn interaction](https://docs.discord.com/developers/interactions/receiving-and-responding). Bot dùng Guilds intent, không cần bật Message Content intent cho slash command.

`/ask-control` chỉ dành cho Discord ID trong `ADMIN_DISCORD_IDS`, kể cả khi đã mở /ask cho mọi thành viên. Trạng thái lưu theo server trong PostgreSQL, mặc định bật nếu chưa có bản ghi. Khi tắt, bot gỡ đăng ký slash command /ask khỏi server; khi bật, bot đăng ký lại /ask question. Backend chặn câu mới trước quota/model ngay khi tắt, kể cả khi Discord còn hiển thị lệnh trong cache; câu đã bắt đầu vẫn có thể hoàn thành. Khởi động bot và chạy register đều đọc trạng thái đã lưu. Nếu Discord chưa đồng bộ, dùng /ask-control action:status để thử lại. Bật/tắt không làm bot offline và không ảnh hưởng chat website. Discord cấp ID mới khi đăng ký lại lệnh đã gỡ, nên cấu hình quyền riêng của lệnh cũ sẽ mất.

`make stop-bot` dừng riêng bot. Khi sửa mã bot, chạy lại `make bot`; khi đổi command, chạy `make bot-register` trước. Bot chạy bằng Node đã build, không cần Python hoặc model riêng.

## Backend

`POST /api/chat/discord` nhận Bearer key, `guild_id`, `discord_user_id` và `query` theo hợp đồng [API](api.md). Chỉ nhận đúng server, kiểm quyền admin nếu đang bật, giữ trạng thái khóa chat của tài khoản Discord đã có trong database. Mọi câu hỏi được phép đều đếm quota riêng trước khi gọi agent; tài khoản tồn tại còn được tính số lượt hỏi như web. Bot không tạo tài khoản website cho thành viên mới và không lưu lịch sử Discord.

`POST /api/chat/discord/control` nhận cùng Bearer key, server, Discord ID và action, trả `ask_enabled`; chỉ admin dùng lệnh điều khiển. `GET /api/chat/discord/control?guild_id=...` dùng khóa bot và kiểm server để đọc trạng thái khi đăng ký lệnh hoặc khởi động. Migration tạo bảng `discord_bot_settings` nên cần `make migrate` khi cập nhật phiên bản có công tắc.

Ảnh dùng URL HTTPS từ `DISCORD_BOT_PUBLIC_URL` và ID approved do backend trả. Bot không tự tạo ảnh hoặc URL từ nội dung model. Trình bày nguồn và cảnh báo để người chơi có thể đối chiếu.

## VPS (khi đã được kiểm thử và duyệt triển khai)

Cập nhật mã trên nhánh main và cấu hình riêng `.env` VPS, giữ bot token/khóa nội bộ ngoài Git. Chạy `make prod-up` để cập nhật backend, sau đó:

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml --profile discord run --rm -T --no-deps bot npm run register
docker compose -f docker-compose.yml -f docker-compose.prod.yml --profile discord up -d --build --no-deps bot
docker compose -f docker-compose.yml -f docker-compose.prod.yml --profile discord logs -f bot
```

Gateway mở kết nối HTTPS/WebSocket ra Discord, bot không cần publish thêm cổng. Các lệnh kiểm bot và unit test không gọi OpenAI; /ask với model thật sử dụng hạn mức API hiện có.

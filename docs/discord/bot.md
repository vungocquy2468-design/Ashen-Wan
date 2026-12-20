# Bot Ashen Wan trên Discord

Bot dùng Discord.js và kết nối Gateway từ container riêng. Backend RAG hiện có phục vụ câu hỏi, dùng dữ liệu PostgreSQL/Qdrant và model đã cấu hình. Mỗi câu hỏi giữ tối đa ba lượt agent/lần chạy, tối đa một lần bắt đầu lại.

## Cấu hình Discord

1. Mở [Developer Portal](https://discord.com/developers/applications), chọn ứng dụng Ashen Wan và lấy Application ID ở General Information.
2. Tại Bot, tạo Bot Token và lưu bí mật trong `.env`. Không dùng OAuth Client Secret làm Bot Token.
3. Tại Installation, bật Guild Install, chọn `applications.commands` và `bot`; cấp View Channels, Send Messages, Embed Links và Attach Files nếu cần. Lưu và dùng Install Link để mời bot vào server kiểm thử. [Hướng dẫn Discord](https://docs.discord.com/developers/quick-start/getting-started).
4. Bật Developer Mode trong Discord, sao chép Server ID và điền `DISCORD_GUILD_ID`.
5. Để hỏi bằng tin nhắn thường, bật **Message Content Intent** tại Developer Portal → Bot → Privileged Gateway Intents và lưu. Chọn một kênh văn bản dành riêng cho hỏi đáp. Bot cần quyền View Channel và Send Messages, thêm Embed Links để gửi ảnh và Read Message History để trả lời dưới tin nhắn. [Discord Gateway intents](https://docs.discord.com/developers/events/gateway#message-content-intent).

File `.env` ở gốc dự án giữ các giá trị thật, không commit lên GitHub. Với ứng dụng Ashen Wan đang dùng cho OAuth website, có thể dùng cùng Application ID.

```dotenv
DISCORD_TOKEN=
DISCORD_CLIENT_ID=
DISCORD_GUILD_ID=
DISCORD_BOT_API_KEY=
DISCORD_BOT_ADMIN_ONLY=true
DISCORD_BOT_PER_MINUTE=0
DISCORD_BOT_DAILY_LIMIT=0
DISCORD_BOT_DAILY_TOTAL=0
DISCORD_BOT_PUBLIC_URL=https://ashenwan.io.vn
```

Tạo khóa nội bộ ngẫu nhiên (32–256 ký tự URL-safe, ví dụ 32 byte hex), đặt cùng giá trị cho backend và bot qua Compose. `DISCORD_BOT_ADMIN_ONLY=true` chỉ cho các Discord User ID trong `ADMIN_DISCORD_IDS` hỏi qua /ask và chat thường. Các lệnh kiểm tra khác dùng được trong server đã cấu hình. Khi muốn mở cho thành viên server, đổi thành false và tạo lại backend và bot bằng `make bot`. Mặc định cả ba giới hạn số câu hỏi đều bằng 0, cho phép hỏi không giới hạn và bỏ qua bộ đếm Redis của Discord. Các giá trị dương kích hoạt giới hạn tương ứng cho cả hai cách hỏi.

## Chạy local

`make dev` bật web, API và hạ tầng. `make bot` chạy độc lập và dùng chung backend. Nếu cần cả hai, chạy `make bot` trong terminal thứ hai. Hai lệnh đều giữ nguyên dữ liệu đã nhập, vector và các công tắc hỏi đáp đã lưu.

Bot chính chạy trên VPS. Dùng token và ứng dụng Discord riêng khi thử trên máy phát triển. Nếu chuyển cùng một bot về máy, hãy dừng bản VPS trước.

```bash
make bot
make bot-logs
```

`make bot` kiểm tra `DISCORD_TOKEN`, `DISCORD_CLIENT_ID`, `DISCORD_GUILD_ID` và `DISCORD_BOT_API_KEY` trước khi build. Thiếu biến nào, lệnh chỉ in tên biến đó rồi dừng. Khi có đủ cấu hình, lệnh build backend và bot, bật hạ tầng, chạy migration, chờ backend sẵn sàng, đăng ký lệnh rồi khởi động bot ở nền. Chạy `make bot-register` nếu chỉ cần đồng bộ lệnh.

Bước đăng ký tạo hoặc cập nhật năm lệnh thường trực trong server `DISCORD_GUILD_ID` và đồng bộ /ask theo trạng thái đã lưu. [Discord application commands](https://docs.discord.com/developers/interactions/application-commands).

| Lệnh | Công dụng |
| --- | --- |
| /ping | Kiểm tra Gateway |
| /help | Hướng dẫn |
| /about | Thông tin dự án |
| /ask question | Gọi API có xác thực, trả câu trả lời, chỉ số, nguồn, cảnh báo và ảnh đã duyệt |
| Chat thường | Gửi câu hỏi trực tiếp trong kênh text đã cấu hình, không cần tag hoặc slash command |
| /bot-control action | `on` bật hỏi đáp theo cách đã lưu, `off` tắt mọi câu hỏi mới, `status` xem trạng thái |
| /ask-control action | `on` yêu cầu dùng /ask, `off` chọn chat thường tại kênh văn bản đang chạy lệnh, `status` xem trạng thái |

Chạy `/ask-control` và chọn **Tắt /ask** ngay trong kênh dành cho hỏi đáp. Bot kiểm tra quyền, kết nối Gateway rồi lưu ID kênh vào PostgreSQL và ẩn `/ask`. Mỗi tin nhắn văn bản mới của người có quyền trong kênh này là một câu hỏi. Chạy lại ở kênh khác để chuyển kênh. Chọn **Bật /ask** để quay về chế độ dùng lệnh. Bot bỏ qua DM, tin hệ thống, bot, webhook và tin chỉ có tệp đính kèm.

Chỉ các ID trong `ADMIN_DISCORD_IDS` được dùng hai lệnh điều khiển. `/bot-control off` tạm dừng cả hai cách hỏi và ẩn `/ask`. Bot vẫn online để nhận lệnh quản trị. Khi bật lại, bot dùng cách hỏi đã lưu. Mặc định máy mới bật hỏi đáp bằng `/ask`. Bot đồng bộ danh sách lệnh khi khởi động, đăng ký hoặc kiểm tra trạng thái. Discord có thể cấp ID mới sau khi gỡ và đăng ký lại `/ask`, nên quyền tùy chỉnh của lệnh cũ có thể mất.

Bot xác nhận sớm yêu cầu `/ask` qua defer và hiển thị trạng thái đang nhập khi chat thường. Hai chế độ dùng chung nguồn và ảnh. Câu trả lời Discord bỏ dòng số lượt hỏi còn lại. Backend kiểm tra trạng thái và kênh trước khi gọi model. Câu đã bắt đầu có thể hoàn thành sau khi tắt.

`make stop-bot` dừng riêng bot. Khi sửa mã bot hoặc đổi command, chạy lại `make bot` để build và đồng bộ. Bot chạy bằng Node đã build, không cần Python hoặc model riêng.

## Backend

`POST /api/chat/discord` nhận Bearer key, `guild_id`, `discord_user_id` và `query` theo hợp đồng [API](../architecture/api.md). Chỉ nhận đúng server, kiểm quyền admin nếu đang bật, giữ trạng thái khóa chat của tài khoản Discord đã có trong database. Câu hỏi của tài khoản đã đăng ký được ghi vào thống kê sử dụng như web. Bot không tạo tài khoản website cho thành viên mới và không lưu lịch sử Discord.

`POST /api/chat/discord/control` nhận khóa bot, server, Discord ID, `target`, `action` và `channel_id` khi chọn chat thường. `GET /api/chat/discord/control?guild_id=...` dùng khóa bot và kiểm server. Hai API trả trạng thái hỏi đáp, khả năng dùng `/ask` và ID kênh chat thường đã lưu.

Ảnh dùng URL HTTPS từ `DISCORD_BOT_PUBLIC_URL` và ID approved do backend trả. Bot không tự tạo ảnh hoặc URL từ nội dung model. Trình bày nguồn và cảnh báo để người chơi có thể đối chiếu.

## Vận hành trên VPS

Bot chính chạy trên VPS. Chỉ một máy được kết nối Gateway với cùng token tại một thời điểm. Giữ `DISCORD_TOKEN` trống trên máy phát triển để tránh vô tình kết nối cùng bot bằng `make bot`. Các thiết lập đăng nhập Discord của web vẫn hoạt động độc lập.

`make prod-up` cập nhật web và backend. Bot dùng profile `discord` riêng và tự khởi động lại cùng Docker trừ khi đã được dừng thủ công. Khi cập nhật mã bot, chạy các lệnh dưới đây tại gốc dự án trên VPS. Nếu đổi cấu hình dùng chung giữa backend và bot, cập nhật cả hai container.

### Cập nhật bot

Cấu hình riêng `.env` trên VPS và giữ token cùng khóa nội bộ ngoài Git. Dừng bot local trước khi dùng cùng token trên VPS để tránh hai tiến trình xử lý cùng tin nhắn. Sau khi cập nhật `main`, chạy `make prod-up` để cập nhật backend và web. Build bot trước khi đăng ký để Discord nhận đúng lệnh của phiên bản mới.

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml --profile discord build bot
docker compose -f docker-compose.yml -f docker-compose.prod.yml --profile discord run --rm -T --no-deps bot npm run register
docker compose -f docker-compose.yml -f docker-compose.prod.yml --profile discord up -d --no-deps bot
docker compose -f docker-compose.yml -f docker-compose.prod.yml --profile discord logs -f bot
```

Gateway mở kết nối HTTPS/WebSocket ra Discord, bot không cần publish thêm cổng. Các lệnh kiểm bot và unit test không gọi OpenAI; /ask với model thật sử dụng hạn mức API hiện có.

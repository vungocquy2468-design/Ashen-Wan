# Tài khoản và quyền chat

Chat cần đăng nhập (trừ [chế độ khách](#chế-độ-khách)); chỉ admin xem danh sách tài khoản, khóa/mở quyền chat và xem log thao tác. Lịch sử triển khai: `git show 96a7556:docs/admin-account-access.md`.

## Hợp đồng

- `POST /api/chat` cần phiên còn hiệu lực: 401 khách/hết hạn (khi chế độ khách tắt), 403 `chat_blocked` trước retrieval/cache/model. Tài khoản bị khóa vẫn login, đọc `/me` và logout được; admin bị khóa từ trước vẫn vào quản lý để tự mở. Request đã được cấp phép trước khi khóa có thể hoàn tất.
- `users.chat_blocked` boolean NOT NULL DEFAULT false. Upsert login không ghi đè; server đọc lại từ DB mỗi request. `/me` có `chat_blocked`; role admin tính từ `ADMIN_DISCORD_IDS` (bảng users không có cột role).
- `GET /api/admin/accounts`, `PUT /api/admin/accounts/{user_id}/chat-access`, `GET /api/admin/actions`: tham số, mã lỗi và trường trả về ở [api.md](../architecture/api.md#tài-khoản-và-quyền-chat). Không trả email/provider_user_id/cookie/token/hội thoại; phản hồi no-store.
- Không khóa được tài khoản có role hiệu lực admin: backend đọc hàng `FOR UPDATE` và trả **409** (không dùng 403 vì web coi 401/403 là mất quyền quản trị và đọc lại phiên). Mở chat cho admin vẫn được.
- `admin_actions`: action_id, admin_user_id, target_user_id (FK users ON DELETE SET NULL để log còn khi xóa tài khoản), action `block_chat|unblock_chat`, reason (NULL hoặc 1–200 ký tự), created_at. Chỉ ghi khi trạng thái thật sự đổi, cùng transaction với update.
- `chat_usage`: khóa (user_id, day), questions > 0, FK users ON DELETE CASCADE, ngày theo giờ Asia/Ho_Chi_Minh. `POST /api/chat` cộng 1 sau kiểm quyền và body hợp lệ, trước tra cứu: tính cả cache hit và lỗi model, không tính 401/403/422. Chỉ đếm, không lưu câu hỏi; lỗi ghi đếm chỉ log warning. Danh sách tài khoản trả `questions_today` và `questions_7d` (hôm nay + 6 ngày trước).

## Giao diện

Mục Quản lý tài khoản chỉ hiện cho admin trong bảng tài khoản (bánh răng ở chân thanh bên). Hai tab Tài khoản / Lịch sử thao tác. Tab Tài khoản có form lọc (tên, Đăng nhập bằng, Quyền chat; Lọc/Bỏ lọc), mỗi hàng có tên/provider/vai trò/ngày tham gia/đăng nhập/"Câu hỏi: Hôm nay x · 7 ngày y"/trạng thái; phân trang 20, loading/lỗi/thử lại/rỗng. Hàng admin chưa bị khóa không có nút, chỉ ghi "Quản trị viên luôn được chat". Khóa chat mở form ngang hàng với ô lý do tùy chọn (tự focus) → Xác nhận khóa/Hủy; đổi trang hoặc lưu thì bỏ trạng thái chờ. Mở chat làm ngay. Màn hẹp xếp hai nút dọc. Tab Lịch sử ghi "Admin khóa/mở chat Người dùng", lý do, thời gian; tài khoản đã xóa hiện "Tài khoản đã xóa". Quay lại chat giữ hội thoại. Người bị khóa thấy ô nhập/gợi ý/thử lại bị khóa; server vẫn là nơi quyết định quyền.

Test: unit `tests/unit` (route/service admin, đếm câu hỏi), integration PostgreSQL (`TEST_POSTGRES=1`: thứ tự log, cửa sổ 7 ngày, lọc `%`/`_` như ký tự thường, xóa tài khoản giữ log, migration lên/xuống), web `npm test`.

## Sử dụng và giới hạn

Đăng nhập bằng Discord có ID trong ADMIN_DISCORD_IDS → bánh răng ở chân thanh bên → Quản lý tài khoản → Khóa chat → (lý do tùy chọn) → Xác nhận khóa, hoặc Mở chat. Tài khoản admin không khóa được. Tab Lịch sử thao tác xem ai đã khóa/mở; bộ lọc phía trên danh sách. Người dùng thường không thấy mục này và cũng bị API từ chối nếu tự gọi. Tài khoản bị khóa vẫn login/logout được; nếu vừa được mở chat ở tab khác, tải lại hoặc quay lại tab để cập nhật ô nhập. Server kiểm lại quyền mỗi lần gửi.

Không tự giới hạn số câu hỏi sau đăng nhập. Khóa áp dụng theo từng tài khoản provider; Google và Discord chưa liên kết nên là hai tài khoản riêng. Request đã được cấp phép trước thao tác khóa có thể hoàn tất.

Khi quay về bản cũ, sao lưu database và kiểm tra lịch sử Alembic trước. Migration cấu hình bot nằm sau các migration tài khoản. Dừng ứng dụng trước khi hạ phiên bản vì việc này có thể xóa cấu hình, log và số đếm.

## Chế độ khách

Máy vào bằng IP Wi-Fi/Radmin không đăng nhập Google/Discord được: cả hai chỉ nhận redirect về `localhost` hoặc tên miền HTTPS (Discord Portal từ chối `http://IP`; đã thử, đã bỏ). Vì vậy chat có thêm chế độ khách, bật bằng cờ.

- **Cấu hình:** `GUEST_CHAT_ENABLED` (mặc định false, Compose truyền vào backend).
- **API:** `GET /api/auth/config` có thêm `guest_enabled`. `POST /api/chat` dùng `require_chat_user`: có phiên hợp lệ thì kiểm `chat_blocked` như cũ (403); không có phiên thì khách được chat nếu cờ bật, ngược lại 401. API admin vẫn cần tài khoản admin; khách nhận 401.
- **Đếm câu hỏi:** khách không có tài khoản nên không ghi `chat_usage`; số câu hỏi ở trang admin chỉ tính tài khoản.
- **Giao diện:** màn đăng nhập hiện nút "Vào với tư cách khách" khi server bật cờ. Lựa chọn nhớ trong `sessionStorage` của tab. Sidebar hiện "Người lữ hành · Chế độ khách"; nút Đăng nhập trong menu tài khoản đưa về màn đăng nhập. Tắt cờ thì lần kiểm tra phiên sau (tải lại, quay lại tab, hoặc chat trả 401) đưa khách về màn đăng nhập.
- **Giới hạn:** admin không khóa riêng từng khách được; người bị khóa chat có thể đăng xuất rồi vào như khách. Mọi khách tiêu token OpenAI chung, giới hạn bằng hạn mức khách. Muốn chặn toàn bộ khách thì đặt `GUEST_CHAT_ENABLED=false` rồi `make dev`. Log truy cập vẫn ghi mã khách theo trình duyệt (`X-Visitor-Id`). Hạn mức cho khách (3/phút, 10/ngày mỗi khách, 100/ngày tổng; 429 trước khi gọi model): [hạn mức khách](guest-quota.md).

## Quyền admin bằng Discord User ID

### Phạm vi và cấu hình

Backend cấp vai trò hiệu lực `admin` cho tài khoản có `provider=discord` và `provider_user_id` nằm trong `ADMIN_DISCORD_IDS` của `.env`. Quyền này bảo vệ trang quản lý tài khoản (khóa/mở chat, log thao tác, số câu hỏi).

```dotenv
ADMIN_DISCORD_IDS=123456789012345678,987654321098765432
```

Ví dụ là ID giả. Dùng User ID của tài khoản, lấy bằng Developer Mode → Copy User ID; không dùng Client ID, Bot ID hoặc Server ID. `.env.example` giữ giá trị rỗng. ID không phải mật khẩu hoặc bằng chứng đăng nhập; danh tính đến từ luồng Discord OAuth đã xác thực và tài khoản trong PostgreSQL.

- Mặc định rỗng: không có admin. Cho phép nhiều ID phân cách bằng dấu phẩy, bỏ khoảng trắng hai đầu từng ID.
- ID giữ dạng chuỗi ASCII nguyên dương, tối đa uint64; cấu hình sai hoặc dấu phẩy tạo phần tử rỗng làm backend từ chối khởi động, lỗi công khai không in giá trị.
- Settings được nạp khi tiến trình khởi động. Đổi `.env` rồi chạy `make backend` để build/tạo lại backend; chỉ tải lại web không nạp lại environment.

### Quyết định quyền trên mỗi request

Kho phiên đọc thêm provider/ID từ DB; `auth_service.current_user` tính lại role và loại hai trường này trước khi trả kết quả. Mọi tài khoản Google và Discord ngoài danh sách là user. Bảng users không có cột role (đã bỏ ở migration d4f8a1c6e295 vì chưa từng cấp quyền). Sau khi cấu hình mới được nạp, phiên đang mở nhận quyền mới ngay ở request kế tiếp, không cần đăng nhập lại.

API dùng `get_current_user` và `require_admin` trong `backend/app/api/dependencies.py`: thiếu/giả/hết hạn/thu hồi phiên trả 401, user trả 403, DB lỗi trả 503; phản hồi không cache. `/api/auth/me` trả user_id/display_name/avatar_url/role/chat_blocked + CSRF; chat_blocked không thay quyền đăng nhập hoặc quản trị. Header, query, cookie tự khai role/Discord ID không quyết định quyền; cấu hình công khai không trả danh sách admin.

API quản trị mới phải gắn `Depends(require_admin)`. API thay đổi dữ liệu còn cần kiểm Origin/CSRF và ghi nhận thao tác phù hợp; helper phân quyền không thay các kiểm tra này. Không tạo endpoint quản trị giả chỉ để hiển thị quyền. Web dùng role từ `/me` để hiện Quản trị viên và mục Quản lý tài khoản; backend vẫn kiểm quyền cho từng API.

### Kiểm thử

Test bao gồm: validator cấu hình, allowlist rỗng, cùng ID ở provider khác không thành admin, bỏ ID khỏi allowlist thu hồi quyền của phiên đang mở.

Lệnh kiểm: từ `backend`, `.venv/Scripts/python -m pytest tests/unit -q`; bật `TEST_POSTGRES=1`, `TEST_REDIS=1` và chạy `tests/integration/test_auth.py tests/integration/test_users_storage.py -q`. Script host cần nạp cấu hình DB/Redis từ `.env` vào environment mà không in credentials. Không cần migration hoặc dependency mới.

# Tài khoản và quyền chat

Chat cần đăng nhập (trừ [chế độ khách](#chế-độ-khách)); chỉ admin xem danh sách tài khoản, khóa/mở quyền chat và xem log thao tác. Lịch sử triển khai: `git show 96a7556:docs/admin-account-access.md`.

## Hợp đồng

- `POST /api/chat` cần phiên còn hiệu lực: 401 khách/hết hạn (khi chế độ khách tắt), 403 `chat_blocked` trước retrieval/cache/model. Tài khoản bị khóa vẫn login, đọc `/me` và logout được; admin bị khóa từ trước vẫn vào quản lý để tự mở. Request đã được cấp phép trước khi khóa có thể hoàn tất.
- `users.chat_blocked` boolean NOT NULL DEFAULT false. Upsert login không ghi đè; server đọc lại từ DB mỗi request. `/me` có `chat_blocked`; role admin tính từ `ADMIN_DISCORD_IDS` (bảng users không có cột role).
- `GET /api/admin/accounts`, `PUT /api/admin/accounts/{user_id}/chat-access`, `GET /api/admin/actions`: tham số, mã lỗi và trường trả về ở [api.md](api.md#tài-khoản-và-quyền-chat). Không trả email/provider_user_id/cookie/token/hội thoại; phản hồi no-store.
- Không khóa được tài khoản có role hiệu lực admin: backend đọc hàng `FOR UPDATE` và trả **409** (không dùng 403 vì web coi 401/403 là mất quyền quản trị và đọc lại phiên). Mở chat cho admin vẫn được.
- `admin_actions`: action_id, admin_user_id, target_user_id (FK users ON DELETE SET NULL để log còn khi xóa tài khoản), action `block_chat|unblock_chat`, reason (NULL hoặc 1–200 ký tự), created_at. Chỉ ghi khi trạng thái thật sự đổi, cùng transaction với update.
- `chat_usage`: khóa (user_id, day), questions > 0, FK users ON DELETE CASCADE, ngày theo giờ Asia/Ho_Chi_Minh. `POST /api/chat` cộng 1 sau kiểm quyền và body hợp lệ, trước tra cứu: tính cả cache hit và lỗi model, không tính 401/403/422. Chỉ đếm, không lưu câu hỏi; lỗi ghi đếm chỉ log warning. Danh sách tài khoản trả `questions_today` và `questions_7d` (hôm nay + 6 ngày trước).

## Giao diện

Mục Quản lý tài khoản chỉ hiện cho admin trong bảng tài khoản (bánh răng ở chân thanh bên). Hai tab Tài khoản / Lịch sử thao tác. Tab Tài khoản có form lọc (tên, Đăng nhập bằng, Quyền chat; Lọc/Bỏ lọc), mỗi hàng có tên/provider/vai trò/ngày tham gia/đăng nhập/"Câu hỏi: Hôm nay x · 7 ngày y"/trạng thái; phân trang 20, loading/lỗi/thử lại/rỗng. Hàng admin chưa bị khóa không có nút, chỉ ghi "Quản trị viên luôn được chat". Khóa chat mở form ngang hàng với ô lý do tùy chọn (tự focus) → Xác nhận khóa/Hủy; đổi trang hoặc lưu thì bỏ trạng thái chờ. Mở chat làm ngay. Màn hẹp xếp hai nút dọc. Tab Lịch sử ghi "Admin khóa/mở chat Người dùng", lý do, thời gian; tài khoản đã xóa hiện "Tài khoản đã xóa". Quay lại chat giữ hội thoại. Người bị khóa thấy ô nhập/gợi ý/thử lại bị khóa; server vẫn là nơi quyết định quyền.

Test: unit `tests/unit` (route/service admin, đếm câu hỏi), integration PostgreSQL (`TEST_POSTGRES=1`: thứ tự log, cửa sổ 7 ngày, lọc `%`/`_` như ký tự thường, xóa tài khoản giữ log, migration lên/xuống), web `npm test`.

## Sử dụng và giới hạn

Đăng nhập bằng Discord có ID trong ADMIN_DISCORD_IDS → bánh răng ở chân thanh bên → Quản lý tài khoản → Khóa chat → (lý do tùy chọn) → Xác nhận khóa, hoặc Mở chat. Tài khoản admin không khóa được. Tab Lịch sử thao tác xem ai đã khóa/mở; bộ lọc phía trên danh sách. Người dùng thường không thấy mục này và cũng bị API từ chối nếu tự gọi. Tài khoản bị khóa vẫn login/logout được; nếu vừa được mở chat ở tab khác, tải lại hoặc quay lại tab để cập nhật ô nhập. Server kiểm lại quyền mỗi lần gửi.

Không tự giới hạn số câu hỏi sau đăng nhập. Khóa áp dụng theo từng tài khoản provider; Google và Discord chưa liên kết nên là hai tài khoản riêng. Request đã được cấp phép trước thao tác khóa có thể hoàn tất.

Rollback chỉ khi chủ động quay về bản trước: dừng backend/web, chọn source cũ rồi downgrade (head d4f8a1c6e295 → b6d9a2f83104 bỏ log/số đếm; → e3a7d5c2f108 bỏ trạng thái khóa); không xóa users/sessions. Không downgrade trong khi code mới còn chạy.

## Chế độ khách

Máy vào bằng IP Wi-Fi/Radmin không đăng nhập Google/Discord được: cả hai chỉ nhận redirect về `localhost` hoặc tên miền HTTPS (Discord Portal từ chối `http://IP`; đã thử, đã bỏ). Vì vậy chat có thêm chế độ khách, bật bằng cờ.

- **Cấu hình:** `GUEST_CHAT_ENABLED` (mặc định false, Compose truyền vào backend). `.env` local đặt true.
- **API:** `GET /api/auth/config` có thêm `guest_enabled`. `POST /api/chat` dùng `require_chat_user`: có phiên hợp lệ thì kiểm `chat_blocked` như cũ (403); không có phiên thì khách được chat nếu cờ bật, ngược lại 401. API admin vẫn cần tài khoản admin; khách nhận 401.
- **Đếm câu hỏi:** khách không có tài khoản nên không ghi `chat_usage`; số câu hỏi ở trang admin chỉ tính tài khoản.
- **Giao diện:** màn đăng nhập hiện nút "Vào với tư cách khách" khi server bật cờ. Lựa chọn nhớ trong `sessionStorage` của tab. Sidebar hiện "Người lữ hành · Chế độ khách"; nút Đăng nhập trong menu tài khoản đưa về màn đăng nhập. Tắt cờ thì lần kiểm tra phiên sau (tải lại, quay lại tab, hoặc chat trả 401) đưa khách về màn đăng nhập.
- **Giới hạn:** admin không khóa riêng từng khách được; người bị khóa chat có thể đăng xuất rồi vào như khách. Mọi khách tiêu token OpenAI chung, giới hạn bằng hạn mức khách. Muốn chặn toàn bộ khách thì đặt `GUEST_CHAT_ENABLED=false` rồi `make dev`. Log truy cập vẫn ghi mã khách theo trình duyệt (`X-Visitor-Id`). Hạn mức cho khách (3/phút, 10/ngày mỗi khách, 100/ngày tổng; 429 trước khi gọi model): [hạn mức khách](guest-quota.md).

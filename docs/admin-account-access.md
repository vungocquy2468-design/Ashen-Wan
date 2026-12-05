# Tài khoản và quyền chat — 05/12/2026

Yêu cầu mới: làm trên codex/admin-account-access, giữ nguyên ref develop; bỏ dùng thử, chỉ admin xem danh sách tài khoản và khóa/mở quyền chat. Người dùng đã yêu cầu triển khai cả hai chức năng này. Không phục hồi trial 3 lượt hoặc thống kê/chi phí/quota/log quản trị cũ.

## Hợp đồng

- Bỏ nút Dùng thử và đường vào bằng sessionStorage; chỉ tài khoản đăng nhập mới mở chat. POST /api/chat cần phiên còn hiệu lực: 401 khách/hết hạn, 403 chat_blocked trước retrieval/cache/model. Tài khoản bị khóa vẫn được login, đọc /me và logout; admin bị khóa chat vẫn vào quản lý để mở lại. Request đã được cấp phép trước khi khóa có thể hoàn tất.
- Thêm users.chat_blocked boolean NOT NULL DEFAULT false bằng migration mới, không sửa migration cũ. Upsert login không ghi đè trạng thái; kiểm mới từ DB trên mỗi request, giữ nguyên khi reload/đổi trình duyệt/login lại. /me thêm chat_blocked, role admin vẫn tính từ ADMIN_DISCORD_IDS hiện có.
- GET /api/admin/accounts?page=1: require_admin, trang 20 hàng, sắp xếp created_at/user_id mới nhất trước; items gồm user_id chuỗi, display_name, provider, role hiệu lực, chat_blocked, created_at, last_login_at. Không email/provider_user_id/cookie/token/hội thoại. User thường 403, khách 401, DB lỗi 503, no-store.
- PUT /api/admin/accounts/{user_id}/chat-access với body strict {chat_blocked:boolean}: require_admin, Origin và CSRF từ phiên hiện tại; 404 ID không tồn tại, 409 khóa tài khoản admin, 422 ID/body sai, 403 thiếu/sai quyền/CSRF/Origin; cập nhật idempotent trong transaction riêng. Không thêm chức năng thu hồi phiên hoặc đổi role.
- Giao diện giữ DS3/type/palette, mục Quản lý tài khoản chỉ có cho admin trong bảng tài khoản. Trang danh sách có tên/provider/vai trò/ngày tham gia/đăng nhập/trạng thái/nút Khóa hoặc Mở chat, pagination/loading/error/retry/empty và trạng thái đang lưu. Quay lại chat giữ hội thoại. Khóa ô nhập/gợi ý/retry của người bị khóa; server vẫn là nơi quyết định quyền.

## Kiểm chứng

- 615 unit backend đạt; 19 integration PostgreSQL/Redis auth/users/admin đạt, không skip. Ca chặn chat đỏ trước triển khai; API admin/web đỏ trước module mới. Bao phủ 401/403, CSRF/Origin (cả non-ASCII), body strict/ID/page, 404/503 an toàn, idempotency, role hiệu lực, phân trang và khóa phiên đang mở. Upsert login giữ trạng thái khóa.
- Mutation đảo điều kiện chat_blocked bị test khóa bắt; khôi phục source nguyên byte và 19 test guard/admin đạt lại.
- 25 test web và TypeScript/Vite build đạt. Browser CUA dùng API/DB thật trong schema riêng, model giả; login không Dùng thử, menu admin/user, khóa/mở, admin tự khóa vẫn quản lý được, reload giữ khóa, 21 hàng phân trang 20+1, rỗng/lỗi, logout và trở lại chat giữ hội thoại. Desktop 1280px, mobile 320/390px không tràn; console không lỗi/cảnh báo trước ca lỗi chủ động.
- Giữ palette/type DS3, kiểu danh sách phẳng dựa trên app-screen true-black-flat (điều chỉnh theo nhận diện sẵn có), không thêm dashboard thống kê hoặc dependency. Một lần selector nhầm summary thành button và AX cũ khi sidebar thu gọn được sửa thao tác dựa DOM mới, không sửa app để né kiểm thử.
- Migration e3a7d5c2f108 → b6d9a2f83104, downgrade về e3 rồi upgrade head ở schema tạm giữ account/session. Sau đó nạp migration thật và build/recreate backend/web; 5 service healthy.
- Runtime HTTP thật: admin list 200, khách chat/list 401, user list 403, tài khoản kiểm bị khóa chat 403, mở lại 200; /api/fixture/ 404. Tài khoản/phiên kiểm tạm đã dọn, không thay quyền chat tài khoản thật.
- Không gọi OpenAI hoặc OAuth thật, không merge/push. develop giữ 1b5fdc360be547070ac51773425b7a0bf67833e0; main/.env/prompt/tool/ba lượt/run và một restart giữ nguyên.

## Chặn khóa admin và xác nhận khóa — 05/12/2026

Nhánh codex/admin-block-guard từ develop 2a463c9. Trước đây admin khóa được chính mình hoặc admin khác; giờ backend đọc hàng (FOR UPDATE) và trả 409 nếu tài khoản đích có role hiệu lực admin theo ADMIN_DISCORD_IDS. Mở chat cho admin vẫn được, để gỡ khóa cũ. Dùng 409 thay 403 vì web coi 401/403 là mất quyền quản trị và đọc lại phiên.

Web: hàng admin chưa bị khóa không có nút, chỉ ghi "Quản trị viên luôn được chat". Khóa người dùng cần hai bước: Khóa chat → Xác nhận/Hủy (tự focus Xác nhận; đổi trang hoặc lưu thì bỏ trạng thái chờ). Mở chat làm ngay. Màn hẹp xếp hai nút dọc.

Kiểm chứng: 621 unit backend (thêm 409 route, service chặn chỉ khi khóa admin hiệu lực, không ghi DB khi bị chặn, 404) và 3 integration PostgreSQL admin đạt; integration cũ "admin tự khóa" đổi thành 409 + chat vẫn 200, cộng ca admin bị khóa sẵn trong DB vẫn tự mở được. 26 web test (thêm 409 không coi là mất quyền) và build đạt. Browser bản Docker đã build lại với phiên tạm của admin và một tài khoản thử tạm: hàng admin không nút, Hủy trả về nút cũ, Xác nhận khóa rồi Mở chat ngay; PUT trực tiếp khóa admin trả 409 và /me vẫn chat_blocked=false; 1280px và 390px không tràn. Phiên/tài khoản thử đã xóa, 2 tài khoản thật không bị khóa. Không gọi OpenAI.

## Log thao tác, số câu hỏi, lọc và bỏ cột role — 05/12/2026

Nhánh codex/admin-audit-usage từ develop 31a8c21. Migration d4f8a1c6e295 (down b6d9a2f83104):

- `admin_actions`: action_id, admin_user_id, target_user_id (FK users, ON DELETE SET NULL để log còn khi xóa tài khoản), action block_chat|unblock_chat, reason (NULL hoặc 1–200 ký tự), created_at; index created_at/action_id. Chỉ ghi khi trạng thái thật sự đổi, cùng transaction với update (hàng đích khóa FOR UPDATE).
- `chat_usage`: (user_id, day) khóa chính, questions > 0, FK users ON DELETE CASCADE. Ngày theo giờ Asia/Ho_Chi_Minh. `POST /api/chat` cộng 1 sau kiểm quyền và body hợp lệ, trước tra cứu: tính cả cache hit và lỗi model/tra cứu, không tính 401/403/422. Chỉ đếm, không lưu câu hỏi. Lỗi ghi đếm chỉ log warning, không chặn chat. Danh sách tài khoản trả questions_today và questions_7d (hôm nay + 6 ngày trước).
- Bỏ `users.role` và ck_users_role: cột chưa từng cấp quyền; quyền admin chỉ từ ADMIN_DISCORD_IDS. Trước khi chạy, DB local có 2 tài khoản đều role=user, nên không mất thông tin. Downgrade thêm lại cột với mặc định user.

API: lọc `q`/`provider`/`status` cho danh sách, `reason` cho PUT khóa, `GET /api/admin/actions` phân trang 20 ([api.md](api.md)). Web: tab Tài khoản / Lịch sử thao tác; form lọc (tên, Đăng nhập bằng, Quyền chat; Lọc/Bỏ lọc); mỗi hàng có "Câu hỏi: Hôm nay x · 7 ngày y"; khóa mở form ngang hàng với ô lý do tùy chọn (tự focus), Xác nhận khóa/Hủy. Lịch sử ghi "Admin khóa/mở chat Người dùng", lý do, thời gian; tài khoản đã xóa hiện "Tài khoản đã xóa".

Kiểm chứng: 626 unit backend (lọc/strip/422, reason strip/giới hạn, không log khi không đổi, actions 403/422/503, đếm câu chỉ khi body hợp lệ và đã qua quyền, lỗi đếm không chặn); 97 integration PostgreSQL/Redis đạt, 1 skip cần Qdrant: log đúng thứ tự/lý do, cửa sổ 7 ngày (ngày thứ 8 không tính), lọc `%`/`_` như ký tự thường, xóa tài khoản giữ log (tên null) và xóa số đếm, migration lên/xuống b6d9a2f83104/lên giữ users/sessions và trả lại cột role. 29 web test và tsc/Vite build đạt. Docker: build image, `alembic upgrade head` trên DB local, recreate backend/web; 5 service healthy. Browser với phiên admin tạm và tài khoản thử tạm có số đếm giả: số câu 3/7 đúng, lọc tên và tên+Đã khóa, khóa có lý do, tab lịch sử, mở lại, Bỏ lọc, 390px không tràn. Đã xóa phiên, tài khoản thử, số đếm và 2 dòng log thử; còn 2 tài khoản thật, không ai bị khóa, admin_actions/chat_usage rỗng. Không gọi OpenAI.

## Sử dụng và giới hạn

Đăng nhập bằng Discord có ID trong ADMIN_DISCORD_IDS → bánh răng ở chân thanh bên → Quản lý tài khoản → Khóa chat → (lý do tùy chọn) → Xác nhận khóa, hoặc Mở chat. Tài khoản admin không khóa được. Tab Lịch sử thao tác xem ai đã khóa/mở; bộ lọc phía trên danh sách. Người dùng thường không thấy mục này và cũng bị API từ chối nếu tự gọi. Tài khoản bị khóa vẫn login/logout được; nếu vừa được mở chat ở tab khác, tải lại hoặc quay lại tab để cập nhật ô nhập. Server kiểm lại quyền mỗi lần gửi.

Không tự giới hạn số câu hỏi sau đăng nhập. Khóa áp dụng theo từng tài khoản provider; Google và Discord chưa liên kết nên là hai tài khoản riêng. Request đã được cấp phép trước thao tác khóa có thể hoàn tất. Chưa kiểm tải/production HTTPS hay đăng nhập OAuth thật lại trong đợt này; bản local đã dùng cấu hình provider hiện có, không sửa .env.

Rollback chỉ khi chủ động quay về bản trước: dừng backend/web, chọn source cũ rồi downgrade về e3a7d5c2f108. Downgrade xóa trạng thái khóa; không xóa users/sessions. Không downgrade trong khi code mới còn chạy.

## Chế độ khách

05/12/2026, nhánh `codex/guest-chat`. Máy vào bằng IP Wi-Fi/Radmin không đăng nhập Google/Discord được: cả hai chỉ nhận redirect về `localhost` hoặc tên miền HTTPS (Discord Portal từ chối `http://IP`; đã thử, đã bỏ). Vì vậy chat có thêm chế độ khách, bật bằng cờ.

- **Cấu hình:** `GUEST_CHAT_ENABLED` (mặc định false, Compose truyền vào backend). `.env` local đặt true.
- **API:** `GET /api/auth/config` có thêm `guest_enabled`. `POST /api/chat` dùng `require_chat_user`: có phiên hợp lệ thì kiểm `chat_blocked` như cũ (403); không có phiên thì khách được chat nếu cờ bật, ngược lại 401. API admin vẫn cần tài khoản admin; khách nhận 401.
- **Đếm câu hỏi:** khách không có tài khoản nên không ghi `chat_usage`; số câu hỏi ở trang admin chỉ tính tài khoản.
- **Giao diện:** màn đăng nhập hiện nút "Vào với tư cách khách" khi server bật cờ. Lựa chọn nhớ trong `sessionStorage` của tab. Sidebar hiện "Người lữ hành · Chế độ khách"; nút Đăng nhập trong menu tài khoản đưa về màn đăng nhập. Tắt cờ thì lần kiểm tra phiên sau (tải lại, quay lại tab, hoặc chat trả 401) đưa khách về màn đăng nhập.
- **Giới hạn:** admin không khóa riêng từng khách được; người bị khóa chat có thể đăng xuất rồi vào như khách. Mọi khách tiêu token OpenAI chung, giới hạn bằng hạn mức khách. Muốn chặn toàn bộ khách thì đặt `GUEST_CHAT_ENABLED=false` rồi `make dev`. Log truy cập vẫn ghi mã khách theo trình duyệt (`X-Visitor-Id`). Hạn mức cho khách (3/phút, 10/ngày mỗi khách, 100/ngày tổng; 429 trước khi gọi model): [hạn mức khách](guest-quota.md).

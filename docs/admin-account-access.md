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

## Sử dụng và giới hạn

Đăng nhập bằng Discord có ID trong ADMIN_DISCORD_IDS → bánh răng ở chân thanh bên → Quản lý tài khoản → Khóa chat → Xác nhận, hoặc Mở chat. Tài khoản admin không khóa được. Người dùng thường không thấy mục này và cũng bị API từ chối nếu tự gọi. Tài khoản bị khóa vẫn login/logout được; nếu vừa được mở chat ở tab khác, tải lại hoặc quay lại tab để cập nhật ô nhập. Server kiểm lại quyền mỗi lần gửi.

Không tự giới hạn số câu hỏi sau đăng nhập. Khóa áp dụng theo từng tài khoản provider; Google và Discord chưa liên kết nên là hai tài khoản riêng. Request đã được cấp phép trước thao tác khóa có thể hoàn tất. Chưa kiểm tải/production HTTPS hay đăng nhập OAuth thật lại trong đợt này; bản local đã dùng cấu hình provider hiện có, không sửa .env.

Rollback chỉ khi chủ động quay về bản trước: dừng backend/web, chọn source cũ rồi downgrade về e3a7d5c2f108. Downgrade xóa trạng thái khóa; không xóa users/sessions. Không downgrade trong khi code mới còn chạy.

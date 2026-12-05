# Quyền admin bằng Discord User ID — 05/12/2026

**Log thao tác, số câu hỏi, lọc tài khoản, bỏ cột role — 05/12/2026, nhánh `codex/admin-audit-usage`:** admin xem lịch sử khóa/mở chat (ai, lúc nào, lý do), số câu hỏi hôm nay/7 ngày của từng tài khoản (chỉ đếm, không lưu nội dung), lọc theo tên/nhà cung cấp/quyền chat; bỏ cột users.role không dùng, quyền admin chỉ từ ADMIN_DISCORD_IDS. [Chi tiết](admin-account-access.md#log-thao-tác-số-câu-hỏi-lọc-và-bỏ-cột-role--05122026).

## Phạm vi và cấu hình

Backend cấp vai trò hiệu lực `admin` cho tài khoản có `provider=discord` và `provider_user_id` nằm trong `ADMIN_DISCORD_IDS` của `.env`. Người dùng đã chọn cách này sau khi xác nhận thêm ID local. Trên nhánh `codex/admin-account-access`, nền này bảo vệ danh sách tài khoản và khóa/mở chat. Chỉ hai chức năng này được triển khai, không quota/usage/log quản trị. [Hợp đồng và kiểm chứng mới](admin-account-access.md).

```dotenv
ADMIN_DISCORD_IDS=123456789012345678,987654321098765432
```

Ví dụ là ID giả. Dùng User ID của tài khoản, lấy bằng Developer Mode → Copy User ID; không dùng Client ID, Bot ID hoặc Server ID. `.env.example` giữ giá trị rỗng. ID không phải mật khẩu hoặc bằng chứng đăng nhập; danh tính đến từ luồng Discord OAuth đã xác thực và tài khoản trong PostgreSQL.

- Mặc định rỗng: không có admin. Cho phép nhiều ID phân cách bằng dấu phẩy, bỏ khoảng trắng hai đầu từng ID.
- ID giữ dạng chuỗi ASCII nguyên dương, tối đa uint64; cấu hình sai hoặc dấu phẩy tạo phần tử rỗng làm backend từ chối khởi động, lỗi công khai không in giá trị.
- Settings được nạp khi tiến trình khởi động. Đổi `.env` rồi chạy `make backend` để build/tạo lại backend; chỉ tải lại web không nạp lại environment.

## Quyết định quyền trên mỗi request

Kho phiên đọc thêm provider/ID từ DB; `auth_service.current_user` tính lại role và loại hai trường này trước khi trả kết quả. Mọi tài khoản Google và Discord ngoài danh sách là user, Bảng users không có cột role (đã bỏ ở migration d4f8a1c6e295 vì chưa từng cấp quyền). Sau khi cấu hình mới được nạp, phiên đang mở nhận quyền mới ngay ở request kế tiếp, không cần đăng nhập lại.

API dùng `get_current_user` và `require_admin` trong `backend/app/api/dependencies.py`: thiếu/giả/hết hạn/thu hồi phiên trả 401, user trả 403, DB lỗi trả 503; phản hồi không cache. `/api/auth/me` trả user_id/display_name/avatar_url/role/chat_blocked + CSRF; chat_blocked không thay quyền đăng nhập hoặc quản trị. Header, query, cookie tự khai role/Discord ID không quyết định quyền; cấu hình công khai không trả danh sách admin.

API quản trị mới phải gắn `Depends(require_admin)`. API thay đổi dữ liệu còn cần kiểm Origin/CSRF và ghi nhận thao tác phù hợp; helper phân quyền không thay các kiểm tra này. Không tạo endpoint quản trị giả chỉ để hiển thị quyền. Web dùng role từ `/me` để hiện Quản trị viên và mục Quản lý tài khoản; backend vẫn kiểm quyền cho từng API.

## Kiểm chứng nền phân quyền trước thay đổi quản lý tài khoản

- TDD: kiểm thử cấu hình đỏ trước validator (13 ca) và allowlist rỗng đỏ trước sửa; sau triển khai, 596 unit backend đạt.
- PostgreSQL/Redis thật: 16 integration auth/users đạt, gồm cùng ID ở provider khác, role DB cũ không cấp quyền, bỏ allowlist thu hồi phiên đang mở và schema/phiên cũ vẫn hoạt động.
- Mutation bỏ ranh giới provider bị test Google bắt; khôi phục nguyên byte và sáu test admin lúc đó đạt. Sau bổ sung hai ca allowlist rỗng/khớp toàn bộ ID, chạy chung 596 unit + 16 integration đạt (612 tổng).
- Docker backend build/recreate; HTTP `/me` thật của tài khoản khớp cấu hình trả admin. Guard với DB thật trả 200 → 403 khi bỏ ID trong tiến trình kiểm, khách 401; phiên tạm đã xóa. Không thay `.env`, gọi OpenAI hoặc thử lại OAuth thật.
- Web không đổi; không chạy lại browser/web test/build trong đợt admin. Kiểm chứng 19 web test/build thuộc bước gộp nhánh cùng phiên.

Lệnh kiểm: từ `backend`, `.venv/Scripts/python -m pytest tests/unit -q`; bật `TEST_POSTGRES=1`, `TEST_REDIS=1` và chạy `tests/integration/test_auth.py tests/integration/test_users_storage.py -q`. Script host cần nạp cấu hình DB/Redis từ `.env` vào environment mà không in credentials. Không cần migration hoặc dependency mới.

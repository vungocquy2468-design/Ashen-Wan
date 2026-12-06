# Quyền admin bằng Discord User ID

## Phạm vi và cấu hình

Backend cấp vai trò hiệu lực `admin` cho tài khoản có `provider=discord` và `provider_user_id` nằm trong `ADMIN_DISCORD_IDS` của `.env`. Quyền này bảo vệ trang quản lý tài khoản (khóa/mở chat, log thao tác, số câu hỏi): [admin-account-access.md](admin-account-access.md).

```dotenv
ADMIN_DISCORD_IDS=123456789012345678,987654321098765432
```

Ví dụ là ID giả. Dùng User ID của tài khoản, lấy bằng Developer Mode → Copy User ID; không dùng Client ID, Bot ID hoặc Server ID. `.env.example` giữ giá trị rỗng. ID không phải mật khẩu hoặc bằng chứng đăng nhập; danh tính đến từ luồng Discord OAuth đã xác thực và tài khoản trong PostgreSQL.

- Mặc định rỗng: không có admin. Cho phép nhiều ID phân cách bằng dấu phẩy, bỏ khoảng trắng hai đầu từng ID.
- ID giữ dạng chuỗi ASCII nguyên dương, tối đa uint64; cấu hình sai hoặc dấu phẩy tạo phần tử rỗng làm backend từ chối khởi động, lỗi công khai không in giá trị.
- Settings được nạp khi tiến trình khởi động. Đổi `.env` rồi chạy `make backend` để build/tạo lại backend; chỉ tải lại web không nạp lại environment.

## Quyết định quyền trên mỗi request

Kho phiên đọc thêm provider/ID từ DB; `auth_service.current_user` tính lại role và loại hai trường này trước khi trả kết quả. Mọi tài khoản Google và Discord ngoài danh sách là user. Bảng users không có cột role (đã bỏ ở migration d4f8a1c6e295 vì chưa từng cấp quyền). Sau khi cấu hình mới được nạp, phiên đang mở nhận quyền mới ngay ở request kế tiếp, không cần đăng nhập lại.

API dùng `get_current_user` và `require_admin` trong `backend/app/api/dependencies.py`: thiếu/giả/hết hạn/thu hồi phiên trả 401, user trả 403, DB lỗi trả 503; phản hồi không cache. `/api/auth/me` trả user_id/display_name/avatar_url/role/chat_blocked + CSRF; chat_blocked không thay quyền đăng nhập hoặc quản trị. Header, query, cookie tự khai role/Discord ID không quyết định quyền; cấu hình công khai không trả danh sách admin.

API quản trị mới phải gắn `Depends(require_admin)`. API thay đổi dữ liệu còn cần kiểm Origin/CSRF và ghi nhận thao tác phù hợp; helper phân quyền không thay các kiểm tra này. Không tạo endpoint quản trị giả chỉ để hiển thị quyền. Web dùng role từ `/me` để hiện Quản trị viên và mục Quản lý tài khoản; backend vẫn kiểm quyền cho từng API.

## Kiểm thử

Test bao gồm: validator cấu hình, allowlist rỗng, cùng ID ở provider khác không thành admin, bỏ ID khỏi allowlist thu hồi quyền của phiên đang mở.

Lệnh kiểm: từ `backend`, `.venv/Scripts/python -m pytest tests/unit -q`; bật `TEST_POSTGRES=1`, `TEST_REDIS=1` và chạy `tests/integration/test_auth.py tests/integration/test_users_storage.py -q`. Script host cần nạp cấu hình DB/Redis từ `.env` vào environment mà không in credentials. Không cần migration hoặc dependency mới.

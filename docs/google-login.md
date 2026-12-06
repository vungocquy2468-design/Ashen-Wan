# Đăng nhập Google

Google là provider đầu tiên; [Discord](discord-login.md) dùng chung bảng users/sessions và cơ chế phiên. Mọi tài khoản Google là user; admin chỉ từ `ADMIN_DISCORD_IDS` ([discord-admin.md](discord-admin.md)). Lịch sử triển khai: `git show 96a7556:docs/google-login.md`.

## Thiết kế

1. **Cấu hình:** Settings/Compose đọc Google ID/Secret, origin, chế độ, cookie và TTL. `.env.example` chỉ có placeholder. Callback cố định `http://localhost:25173/api/auth/google/callback`; không lấy từ Host/forwarded headers. Thiếu credentials thì Google bị khóa và API login trả 503. Sai origin/callback hoặc HTTP production bị từ chối khi khởi động.
2. **Google OAuth/OIDC:** Authlib 1.9.11 làm Authorization Code + PKCE S256; joserfc 1.8.0 kiểm chữ ký RS256/JWKS cố định, issuer, audience, exp/iat, sub, nonce và azp. Scope `openid profile`, không yêu cầu email. Redis giữ giao dịch 300 giây, state gắn cookie trình duyệt và chỉ consume một lần bằng Lua nguyên tử. Không giữ connection DB khi chờ Google HTTP.
3. **Tài khoản và phiên:** dùng nguyên users/sessions và migration đã có, không sửa `models.py`. Upsert bằng `(provider, provider_user_id)` với Google `sub`; chỉ lấy tên/ảnh đã lọc, không tin role trong hồ sơ Google. Tài khoản mới luôn user, upsert giữ quyền cũ. Token ngẫu nhiên 32 byte ở cookie HttpOnly; PostgreSQL chỉ giữ SHA-256(token). Transaction commit thành công mới phát cookie; đăng nhập lại thu hồi phiên cũ của trình duyệt đó. TTL cố định mặc định 7 ngày; server kiểm hết hạn, dọn các phiên hết hạn khi tạo phiên mới.
4. **API phiên:** `/me` đọc user/role hiện tại từ DB, không trả provider ID, cookie, email hoặc Google token. Logout POST kiểm Origin chính xác và CSRF riêng trong header, xóa phiên DB + cookie; gọi lại hợp lệ trả 204. Lỗi dịch vụ được trả chung, callback lỗi chỉ phản chiếu mã cố định. Auth response `no-store`, `no-referrer`; log middleware chỉ ghi path. Uvicorn trong Docker tiếp tục tắt access log mặc định.
5. **Giao diện:** nút Google bật theo `/api/auth/config`; tải lại đọc `/me`, tài khoản ở thanh bên có nút đăng xuất. Không lưu thông tin phiên vào localStorage/sessionStorage. Đổi tài khoản/đăng xuất unmount trang chat và hủy request cũ. Lịch sử chat chỉ ở bộ nhớ trang.

## Cấu hình và chạy

Điền `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` trong `.env` local bị Git ignore. Không đưa giá trị thật vào `.env.example`, `VITE_*`, tài liệu hoặc chat. Không cần viết lại toàn bộ `.env`. Các biến mới đều có mặc định cho Compose localhost:

| Biến | Localhost | Khi triển khai HTTPS sau này |
| --- | --- | --- |
| AUTH_PUBLIC_ORIGIN | http://localhost:25173 | https://tên-miền-thật |
| GOOGLE_REDIRECT_URI | để trống để suy từ origin, hoặc đúng callback đã đăng ký | trùng tuyệt đối callback Google đã đăng ký |
| AUTH_MODE | development | production |
| AUTH_COOKIE_SECURE | false | true |
| AUTH_SESSION_TTL_SECONDS | 604800 | 3600–2592000 |

HTTP auth chỉ dùng loopback trong development. Web có thể bind 0.0.0.0 để xem trong LAN, nhưng kiểm đăng nhập này phải mở **localhost:25173**, không đổi sang IP LAN/127.0.0.1 hoặc cổng khác giữa chừng. Production HTTPS dùng cookie `__Host-ashen_session`/`__Host-ashen_oauth`, Secure, HttpOnly, SameSite=Lax, Path=/, không Domain. Localhost dùng `ashen_session`/`ashen_oauth`, Secure=false.

Chạy `make dev` như trước (hoặc build/up profile app và `alembic upgrade head`). Đổi Python/dependency cần build image; đổi `.env` cần recreate backend, chỉ restart không nạp lại environment. Google Console dùng Web application, callback trên, không cần JavaScript origins cho luồng server này. Khi app còn Testing, thêm tài khoản thử trong Audience → Test users nếu Google yêu cầu.

## Hợp đồng API

| Endpoint | Kết quả |
| --- | --- |
| GET /api/auth/config | 200 `{google_enabled, discord_enabled, guest_enabled}`, không credentials |
| GET /api/auth/google/login | 303 Google + cookie flow; 503 nếu chưa cấu hình/Redis lỗi |
| GET /api/auth/google/callback | 303 về origin cố định, tạo cookie khi thành công; lỗi về `/?auth_error=invalid`, `cancelled` hoặc `unavailable` |
| GET /api/auth/me | 200 `{user: {user_id, display_name, avatar_url, role, chat_blocked}, csrf_token}`; 401 khách/hết hạn; 503 DB lỗi |
| POST /api/auth/logout | Header Origin và X-CSRF-Token từ `/me`; 204; 403 nếu Origin/CSRF sai; 503 DB lỗi |

`user_id` là chuỗi để tránh mất chính xác bigint ở JavaScript. CSRF token được suy ra với tiền tố riêng từ token ngẫu nhiên; không phải token cookie hoặc bản băm dùng tra DB. API quản trị kiểm quyền ở server ([admin-account-access.md](admin-account-access.md)).

## Kiểm thử và giới hạn

- Unit: `test_auth_config.py`, `test_auth_routes.py`, `test_google_oauth.py` (cấu hình/callback/claim/chữ ký JWT/CSRF/rotation; log callback không chứa code/state/cookie/secret). Integration (`TEST_POSTGRES=1 TEST_REDIS=1`): `tests/integration/test_auth.py` — upsert đồng thời chỉ tạo một user, state consume đồng thời chỉ một lần. Web: `web/tests/auth.test.ts`. Test dùng Google HTTP giả, không gọi Google hay OpenAI thật.
- Chưa có rate limit route auth hay xóa tài khoản. Đăng nhập không tốn phí OpenAI; Google OAuth trực tiếp không cần Identity Platform có biểu phí.

## Nguồn kỹ thuật

[Google OIDC](https://developers.google.com/identity/openid-connect/openid-connect), [server OAuth](https://developers.google.com/identity/protocols/oauth2/web-server), [joserfc JWT](https://jose.authlib.org/en/guide/jwt/). Đã đối chiếu source Authlib cài thực tế: adapter dùng HTTPX2, PKCE và token_endpoint_auth_method được truyền vào OAuth2Client; không tự viết thuật toán JWT.

## File chính

`backend/app/config.py`, `api/routes/auth.py`, `services/auth_service.py`, `services/google_oauth.py`, `storage/postgres/accounts.py`, `storage/redis/oauth_state.py`; web `src/api/auth.ts`, `src/App.tsx`, `src/pages/LoginPage.tsx`.

# Đăng nhập Google — triển khai localhost 05/12/2026

**Quyền chat và quản lý tài khoản — 05/12/2026, nhánh `codex/admin-account-access`:** bỏ Dùng thử, chat yêu cầu đăng nhập; chỉ admin xem danh sách tài khoản và khóa/mở quyền chat. Trạng thái lưu trong `users.chat_blocked`, kiểm lại mỗi request, không mất khi login lại. [Hợp đồng, API và kiểm chứng](admin-account-access.md). Các đợt mô tả trước thay đổi này bên dưới là lịch sử; không tiếp tục trial/quota/thống kê hoặc mở rộng quyền quản trị cũ.

**Cập nhật quyền admin cùng ngày:** đăng nhập đã commit/gộp develop; role hiệu lực hiện tính từ provider/ID đã xác thực và `ADMIN_DISCORD_IDS`, mọi tài khoản Google là user kể cả role DB cũ là admin. [Thiết kế và kiểm chứng](discord-admin.md). Các bước/số đo bên dưới là lịch sử đợt Google ban đầu.

Đã triển khai trên nhánh `codex/google-login`, build và nạp lại backend/web Docker. Chưa commit hoặc push. Ngày 05/12 người dùng tự kiểm trên Edge và xác nhận Google thật → tải lại → đăng xuất đều hoạt động. **Cập nhật tiếp theo:** [Discord đã được bổ sung](discord-login.md); các số đo và chi tiết dưới đây ghi lại đợt Google đầu tiên. API config hiện thêm discord_enabled, Sidebar dùng nhãn Tài khoản chung. Kiểm thử tự động dùng Google giả được ghi riêng với xác nhận thủ công này. Người dùng xác nhận đã thay Client Secret bằng bản mới chưa gửi chat; không đọc/in lại giá trị secret.

## Năm bước đã thực hiện

1. **Cấu hình:** Settings/Compose đọc Google ID/Secret, origin, chế độ, cookie và TTL. `.env.example` chỉ có placeholder. Callback cố định `http://localhost:25173/api/auth/google/callback`; không lấy từ Host/forwarded headers. Thiếu credentials thì Google bị khóa và API login trả 503. Sai origin/callback hoặc HTTP production bị từ chối khi khởi động.
2. **Google OAuth/OIDC:** Authlib 1.9.11 làm Authorization Code + PKCE S256; joserfc 1.8.0 kiểm chữ ký RS256/JWKS cố định, issuer, audience, exp/iat, sub, nonce và azp. Scope `openid profile`, không yêu cầu email. Redis giữ giao dịch 300 giây, state gắn cookie trình duyệt và chỉ consume một lần bằng Lua nguyên tử. Không giữ connection DB khi chờ Google HTTP.
3. **Tài khoản và phiên:** dùng nguyên users/sessions và migration đã có, không sửa `models.py`. Upsert bằng `(provider, provider_user_id)` với Google `sub`; chỉ lấy tên/ảnh đã lọc, không tin role trong hồ sơ Google. Tài khoản mới luôn user, upsert giữ quyền cũ. Token ngẫu nhiên 32 byte ở cookie HttpOnly; PostgreSQL chỉ giữ SHA-256(token). Transaction commit thành công mới phát cookie; đăng nhập lại thu hồi phiên cũ của trình duyệt đó. TTL cố định mặc định 7 ngày; server kiểm hết hạn, dọn các phiên hết hạn khi tạo phiên mới.
4. **API phiên:** `/me` đọc user/role hiện tại từ DB, không trả provider ID, cookie, email hoặc Google token. Logout POST kiểm Origin chính xác và CSRF riêng trong header, xóa phiên DB + cookie; gọi lại hợp lệ trả 204. Lỗi dịch vụ được trả chung, callback lỗi chỉ phản chiếu mã cố định. Auth response `no-store`, `no-referrer`; log middleware chỉ ghi path. Uvicorn trong Docker tiếp tục tắt access log mặc định.
5. **Giao diện:** mở nút Google, giữ Discord khóa; tải lại đọc `/me`, tài khoản ở thanh bên có nút đăng xuất. Không lưu thông tin phiên vào localStorage/sessionStorage; khóa sessionStorage cũ chỉ nhớ lựa chọn Dùng thử. Đổi tài khoản/đăng xuất unmount trang chat và hủy request cũ. Lịch sử chat vẫn chỉ ở bộ nhớ trang, chưa lưu theo tài khoản. Kiểm phiên lại khi quay về tab; lỗi kết nối có nút thử lại, vẫn cho chủ động dùng thử. Phản hồi kiểm phiên cũ không được phục hồi UI sau logout.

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
| GET /api/auth/config | 200 `{google_enabled: boolean, discord_enabled: boolean}`, không credentials |
| GET /api/auth/google/login | 303 Google + cookie flow; 503 nếu chưa cấu hình/Redis lỗi |
| GET /api/auth/google/callback | 303 về origin cố định, tạo cookie khi thành công; lỗi về `/?auth_error=invalid`, `cancelled` hoặc `unavailable` |
| GET /api/auth/me | 200 `{user: {user_id, display_name, avatar_url, role}, csrf_token}`; 401 khách/hết hạn; 503 DB lỗi |
| POST /api/auth/logout | Header Origin và X-CSRF-Token từ `/me`; 204; 403 nếu Origin/CSRF sai; 503 DB lỗi |

`user_id` là chuỗi để tránh mất chính xác bigint ở JavaScript. CSRF token được suy ra với tiền tố riêng từ token ngẫu nhiên; không phải token cookie hoặc bản băm dùng tra DB. Mọi chức năng quản trị tương lai phải kiểm quyền server; chưa có API admin trong đợt đăng nhập.

## Kiểm chứng và giới hạn

- Backend tổng: **546 unit + 9 integration = 555 đạt** trong 17,29 giây. Gồm 48 ca auth unit về cấu hình/callback/claim/ký JWT/CSRF/rotation/lỗi; thêm regression log callback không có code/state/cookie/secret. PostgreSQL/Redis thật: 9 ca auth và ràng buộc schema, gồm tám upsert đồng thời chỉ có một user, consume state đồng thời chỉ một lần, hết hạn, logout và rollback cả user/session khi INSERT thất bại.
- Web: 18 test đạt; TypeScript/Vite build đạt; `npm audit --omit=dev` báo 0 vulnerability. `pip check` host/container đạt. Cảnh báo pytest_asyncio loop scope đã có trước chưa đổi.
- Browser thật qua CUA: Google HTTP giả, thư viện OAuth/JWT và DB/Redis thật trong schema riêng; login → tài khoản → reload → logout → reload thành khách đạt. Kiểm 390px, menu khách/quay lại login và không có lỗi console; kiểm lại vòng đời trên source cuối. Browser Docker localhost hiển thị Google mở/Discord khóa. Không có Chrome DevTools MCP nên dùng trình duyệt CUA có sẵn. Menu desktop vốn mở nên bước tìm nút Mở thanh bên không khớp trong một lần kiểm lại; đọc AX và tiếp tục đúng nút Đăng xuất, không đổi app.
- Docker: build backend/web, migration head, config public 200, me khách 401, login 303 tới accounts.google.com với đúng callback/scope/PKCE. Phép kiểm redirect tự động chưa chứng minh token exchange thật; sau đó người dùng thử Edge và xác nhận đăng nhập Google, reload, logout đều thành công. Bộ kiểm giả không gọi Google hay OpenAI thật.
- Harness browser nằm ngoài repo, chỉ bind loopback; schema fixture được dọn, không sửa dữ liệu game hoặc tài khoản thật. Sau lần người dùng thử Google thật, log runtime có callback303, me200 hai lần và logout204; DB có 1 tài khoản/0 phiên hoạt động, không cột email. Scan secret trong file thay đổi, bundle JS và log runtime đạt, chỉ xuất trạng thái kiểm. Không bật công tắc mock trong app/image production.
- Chưa đo tải, chưa kiểm production HTTPS trên tên miền, chưa mở Internet. Hạn mức, hàng chờ, usage theo user, khóa chat, quản trị và nâng admin có chủ đích vẫn làm sau. Guest và `/api/chat` hiện vẫn hoạt động như trước: đăng nhập chưa bảo vệ ngân sách API.

## Chi phí

Đợt triển khai/kiểm thử này **không gọi OpenAI/model/judge/evaluate-chat**, không mua VPS/tên miền, không bật Google billing hoặc Identity Platform. Google OAuth trực tiếp không cần dùng Identity Platform có biểu phí. Tài nguyên Docker/DB/Redis chạy local, vẫn dùng điện/dung lượng/lưu lượng máy. Khi bấm gửi câu hỏi thật, OpenAI có thể tính tiền theo token; cần báo trước và được đồng ý khi thực hiện kiểm thử trả phí. Hosting/tên miền/dịch vụ cloud là chi phí riêng nếu chọn dùng sau này. Không cam kết chính sách miễn phí của bên thứ ba sẽ giữ nguyên suốt đời.

## Nguồn kỹ thuật

[Google OIDC](https://developers.google.com/identity/openid-connect/openid-connect), [server OAuth](https://developers.google.com/identity/protocols/oauth2/web-server), [joserfc JWT](https://jose.authlib.org/en/guide/jwt/). Đã đối chiếu source Authlib cài thực tế: adapter dùng HTTPX2, PKCE và token_endpoint_auth_method được truyền vào OAuth2Client; không tự viết thuật toán JWT.

## File đã sửa/thêm

**Code/cấu hình:** `.env.example`, `docker-compose.yml`, `backend/requirements.txt`, `backend/app/config.py`, `backend/app/api/router.py`; thêm `backend/app/api/routes/auth.py`, `backend/app/services/auth_service.py`, `backend/app/services/google_oauth.py`, `backend/app/storage/postgres/accounts.py`, `backend/app/storage/redis/oauth_state.py`; sửa `web/src/App.tsx`, `web/src/pages/LoginPage.tsx`, `web/src/pages/ChatPage.tsx`, `web/src/components/Sidebar.tsx`, `web/src/styles/index.css`; thêm `web/src/api/auth.ts`.

**Kiểm thử:** thêm `backend/tests/unit/test_auth_config.py`, `test_auth_routes.py`, `test_google_oauth.py`, `backend/tests/integration/test_auth.py`, `web/tests/auth.test.ts`; bổ sung `backend/tests/unit/test_middleware.py` (fixture chạy riêng không nhân đôi log handler, giữ assertion).

**Tài liệu:** README.md; docs/api.md, architecture.md, code-guide.md, frontend.md, makefile.md, oauth-login-plan.md, google-login.md, roadmap.md, decisions.md; tasks/plan.md, tasks/todo.md; docs/history-session/README.md và bản ghi cùng chat `2026-12-04-05-ke-hoach-google-oauth.md`. `.env` không do agent sửa trong đợt này; giá trị do người dùng tự thay, không đưa vào Git.

# Đăng nhập Discord

Discord là provider thứ hai cạnh [Google](google.md), dùng chung bảng users/sessions. Role admin theo `ADMIN_DISCORD_IDS`: [admin.md](admin.md#quyền-admin-bằng-discord-user-id). Lịch sử triển khai: `git show 96a7556:docs/discord-login.md`.

## Các bước và hợp đồng

1. **Cấu hình:** backend/Compose đọc `DISCORD_CLIENT_ID`, `DISCORD_CLIENT_SECRET`, `DISCORD_REDIRECT_URI`. Secret dùng `SecretStr`, chỉ ở backend; `.env.example` giữ placeholder. ID có thể dùng chung với bot thuộc cùng ứng dụng, nhưng website không cần Bot Token, Guild ID, Nitro hoặc VPS. `.env` thật do người dùng tự điền secret.
2. **OAuth phía server:** `GET /api/auth/discord/login` chuyển tới Discord Authorization Code với scope duy nhất `identify`, state và PKCE S256. Callback là `http://localhost:25173/api/auth/discord/callback`, phải khớp cấu hình Portal. Thiếu credential trả 503; config công khai chỉ chứa cờ `google_enabled`, `discord_enabled`, `guest_enabled`.
3. **Kiểm callback:** state 300 giây gắn cookie browser và provider, consume nguyên tử trên Redis. Callback thiếu/sai `iss=https://discord.com`, tham số state/code/error/iss trùng, state sai/hết hạn/lặp hoặc browser khác đều bị từ chối. Kiểm issuer trước trao đổi code theo tài liệu Discord hiện tại; không bỏ kiểm nếu Portal/API trả lỗi, cần chẩn đoán trường hợp thực tế.
4. **Xác minh danh tính:** Authlib trao đổi code với client_secret_basic + code_verifier, rồi gọi `https://discord.com/api/v10/users/@me` qua Bearer token. HTTPS endpoint cố định, timeout 10 giây/request, không theo redirect/proxy môi trường; không retry tự động. Chỉ chấp nhận token Bearer/scope identify hợp lệ và Discord ID dạng snowflake chuỗi; từ chối bot/system. Tên ưu tiên global_name rồi username, lọc ký tự/độ dài; avatar tự dựng từ ID/hash hợp lệ trên CDN Discord. Không lưu email, access/refresh token, raw profile hoặc tin role từ Discord.
5. **Tài khoản và phiên:** dùng chung users/sessions, cookie HttpOnly/SameSite Lax/Secure theo môi trường và PostgreSQL SHA-256. Upsert theo `(provider, provider_user_id)` giữ quyền cũ; user mới mặc định user. Google và Discord là hai tài khoản riêng, dù ID/tên giống nhau; chưa có chức năng liên kết. HTTP provider xong mới mở transaction, commit xong mới phát cookie. Đăng nhập lại rotate phiên cũ, `/me`/POST logout + Origin/CSRF như Google.
6. **Giao diện:** hai nút bật riêng theo config, đi đúng route provider; lỗi hủy đăng nhập dùng lời chung, Sidebar hiển thị Tài khoản/Quản trị viên. Giữ nguyên asset/bố cục DS3, guest chat và cơ chế hủy chat khi đổi phiên. Frontend mới nhận config server Google cũ (thiếu discord_enabled thì false) để không khóa Google khi cập nhật lệch thời điểm.

## Ranh giới bảo mật và giới hạn

Browser/query/provider response đều là dữ liệu không tin cậy. State namespace theo provider và issuer Discord chặn dùng nhầm giao dịch; PKCE và browser binding bảo vệ code/callback. Không dùng email/tên để liên kết hay cấp admin. Lỗi public chỉ là invalid/cancelled/unavailable, không phản chiếu mô tả provider. Giữ no-store/no-referrer và access log chỉ path. Một cookie flow dùng chung: bắt đầu hai đăng nhập đồng thời trên hai tab có thể khiến tab cũ thất bại an toàn; thử lại một tab.

Chưa có rate limit cho route auth, xóa tài khoản hay liên kết Google–Discord (hai provider là hai tài khoản riêng). Logout thu hồi phiên ứng dụng; không hủy quyền ứng dụng trong tài khoản Discord. Không lưu provider token để refresh hoặc dùng API Discord sau đăng nhập.

## Cách chạy và chi phí

Lưu credential mới trực tiếp vào `.env`; không gửi secret/cookie/code trong chat hoặc Git. Nếu secret đã chia sẻ, Reset Secret trong Discord Portal trước thử thật. Redirect đăng ký trong OAuth2/Redirects phải trùng callback ở trên; không dùng lẫn localhost/127.0.0.1/cổng.

`make dev` build → migration head → chạy lại backend/web và nạp environment mới. Đăng nhập web hoạt động độc lập với bot. Dùng `make bot` khi muốn khởi động bot local. Nếu thiếu một trong ID/Secret OAuth thì nút đăng nhập tương ứng bị khóa. Production dùng origin HTTPS, `AUTH_MODE=production`, `AUTH_COOKIE_SECURE=true` và cookie `__Host-` như Google.

Đăng nhập không tốn phí OpenAI; chat thật vẫn tính phí theo token (khách bị [hạn mức](guest-quota.md), tài khoản thì không).

## Kiểm thử

- Unit: `tests/unit/test_discord_oauth.py`, `test_auth_config.py`, `test_auth_routes.py` (issuer/PKCE/scope/token/profile sai bị chặn, không email, không lưu token provider).
- Integration (`TEST_POSTGRES=1 TEST_REDIS=1`): `tests/integration/test_auth.py` — không gộp hai provider, cookie chỉ phát sau commit, state một lần/TTL/gắn browser và provider, một consumer thắng khi chạy đồng thời. Code exchange/profile dùng HTTP giả.
- Web: `web/tests/auth.test.ts`.

File chính: `backend/app/services/discord_oauth.py`, `oauth.py`, `auth_service.py`, `api/routes/auth.py`, `storage/postgres/accounts.py`, `storage/redis/oauth_state.py`; web `api/auth.ts`, `App.tsx`, `pages/LoginPage.tsx`.

## Nguồn

[Discord OAuth2](https://docs.discord.com/developers/topics/oauth2), [authorization server metadata: issuer, S256 và client authentication](https://discord.com/.well-known/oauth-authorization-server), [User Resource: identify/ID/global_name/avatar và email scope riêng](https://docs.discord.com/developers/resources/user). Dùng Authlib 1.9.11/HTTPX2 2.16.0.

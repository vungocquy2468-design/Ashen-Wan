# Đăng nhập Discord — 05/12/2026

**Quyền chat và quản lý tài khoản — 05/12/2026, nhánh `codex/admin-account-access`:** bỏ Dùng thử, chat yêu cầu đăng nhập; chỉ admin xem danh sách tài khoản và khóa/mở quyền chat. Trạng thái lưu trong `users.chat_blocked`, kiểm lại mỗi request, không mất khi login lại. [Hợp đồng, API và kiểm chứng](admin-account-access.md). Các đợt mô tả trước thay đổi này bên dưới là lịch sử; không tiếp tục trial/quota/thống kê hoặc mở rộng quyền quản trị cũ.

Đã bổ sung Discord vào đăng nhập Google hiện có, nạp lại backend/web Docker. Người dùng xác nhận Discord thật → tải lại → đăng xuất đều hoạt động. Đã commit trong 3db602d và gộp develop ngày 05/12, chưa push. Không cần sửa schema hoặc cài dependency mới.

**Cập nhật admin cùng ngày:** backend đã cấp role theo `ADMIN_DISCORD_IDS` trên mỗi request, có helper bảo vệ API; [cấu hình, thu hồi quyền và kiểm chứng](discord-admin.md). Role DB cũ không còn là nguồn cấp quyền. Phần dưới ghi lại đợt OAuth; trang quản trị/quota vẫn chưa làm.

## Các bước và hợp đồng

1. **Cấu hình:** backend/Compose đọc `DISCORD_CLIENT_ID`, `DISCORD_CLIENT_SECRET`, `DISCORD_REDIRECT_URI`. Secret dùng `SecretStr`, chỉ ở backend; `.env.example` giữ placeholder. ID có thể dùng chung với bot thuộc cùng ứng dụng, nhưng website không cần Bot Token, Guild ID, Nitro hoặc VPS. `.env` thật do người dùng tự thay secret mới, không sửa trong đợt triển khai này.
2. **OAuth phía server:** `GET /api/auth/discord/login` chuyển tới Discord Authorization Code với scope duy nhất `identify`, state và PKCE S256. Callback là `http://localhost:25173/api/auth/discord/callback`, phải khớp cấu hình Portal. Thiếu credential trả 503; config công khai chỉ chứa hai cờ `google_enabled`, `discord_enabled`.
3. **Kiểm callback:** state 300 giây gắn cookie browser và provider, consume nguyên tử trên Redis. Callback thiếu/sai `iss=https://discord.com`, tham số state/code/error/iss trùng, state sai/hết hạn/lặp hoặc browser khác đều bị từ chối. Kiểm issuer trước trao đổi code theo tài liệu Discord hiện tại; không bỏ kiểm nếu Portal/API trả lỗi, cần chẩn đoán trường hợp thực tế.
4. **Xác minh danh tính:** Authlib trao đổi code với client_secret_basic + code_verifier, rồi gọi `https://discord.com/api/v10/users/@me` qua Bearer token. HTTPS endpoint cố định, timeout 10 giây/request, không theo redirect/proxy môi trường; không retry tự động. Chỉ chấp nhận token Bearer/scope identify hợp lệ và Discord ID dạng snowflake chuỗi; từ chối bot/system. Tên ưu tiên global_name rồi username, lọc ký tự/độ dài; avatar tự dựng từ ID/hash hợp lệ trên CDN Discord. Không lưu email, access/refresh token, raw profile hoặc tin role từ Discord.
5. **Tài khoản và phiên:** dùng chung users/sessions, cookie HttpOnly/SameSite Lax/Secure theo môi trường và PostgreSQL SHA-256. Upsert theo `(provider, provider_user_id)` giữ quyền cũ; user mới mặc định user. Google và Discord là hai tài khoản riêng, dù ID/tên giống nhau; chưa có chức năng liên kết. HTTP provider xong mới mở transaction, commit xong mới phát cookie. Đăng nhập lại rotate phiên cũ, `/me`/POST logout + Origin/CSRF như Google.
6. **Giao diện:** hai nút bật riêng theo config, đi đúng route provider; lỗi hủy đăng nhập dùng lời chung, Sidebar hiển thị Tài khoản/Quản trị viên. Giữ nguyên asset/bố cục DS3, guest chat và cơ chế hủy chat khi đổi phiên. Frontend mới nhận config server Google cũ (thiếu discord_enabled thì false) để không khóa Google khi cập nhật lệch thời điểm.

## Ranh giới bảo mật và giới hạn

Browser/query/provider response đều là dữ liệu không tin cậy. State namespace theo provider và issuer Discord chặn dùng nhầm giao dịch; PKCE và browser binding bảo vệ code/callback. Không dùng email/tên để liên kết hay cấp admin. Lỗi public chỉ là invalid/cancelled/unavailable, không phản chiếu mô tả provider. Giữ no-store/no-referrer và access log chỉ path. Một cookie flow dùng chung: bắt đầu hai đăng nhập đồng thời trên hai tab có thể khiến tab cũ thất bại an toàn; thử lại một tab.

Đây vẫn là bản localhost. Quota, admin, usage, giới hạn chat khách, rate limit auth/hàng chờ, xóa tài khoản và production HTTPS/triển khai Internet là việc riêng, chưa được bổ sung. Logout thu hồi phiên ứng dụng; không hủy quyền ứng dụng trong tài khoản Discord. Không lưu provider token để refresh hoặc dùng API Discord sau đăng nhập.

## Cách chạy và chi phí

Lưu credential mới trực tiếp vào `.env`; không gửi secret/cookie/code trong chat hoặc Git. Nếu secret đã chia sẻ, Reset Secret trong Discord Portal trước thử thật. Redirect đăng ký trong OAuth2/Redirects phải trùng callback ở trên; không dùng lẫn localhost/127.0.0.1/cổng.

`make dev` build → migration head → chạy lại backend/web và nạp environment mới. Không cần profile `discord` (profile đó dành cho bot). Nếu thiếu một trong ID/Secret thì chỉ nút tương ứng bị khóa. Production dùng origin HTTPS, `AUTH_MODE=production`, `AUTH_COOKIE_SECURE=true` và cookie `__Host-` như Google.

Triển khai và các bài kiểm tra giả lập không gọi OpenAI/model/judge/evaluate-chat. Không bật billing, mua VPS/tên miền hoặc dùng dịch vụ đăng nhập trả phí. Chat thật vẫn có thể tính phí OpenAI theo token; đăng nhập chưa giới hạn ngân sách. Không cam kết chính sách bên thứ ba miễn phí vĩnh viễn.

## Kiểm chứng

- TDD: test provider đỏ vì chưa có module; test Discord route đỏ 404/config thiếu cờ; hai web test đỏ vì config cũ chỉ trả boolean. Sau triển khai các bộ kiểm đạt; giữ các assertion Google, cập nhật boundary fixture để biết provider và tên thực tế.
- Backend cuối: **575 unit + 13 integration = 588**. PostgreSQL/Redis thật trong schema test riêng; code exchange/profile HTTP giả. Bao gồm không gộp hai provider, giữ admin, cookie chỉ phát sau commit/rollback khi lỗi ghi, rotation/replay, TTL/browser/provider binding và một consumer thắng khi chạy đồng thời; no-email/no-provider-token; issuer/PKCE/scope/token/profile sai bị chặn.
- Mutation đảo điều kiện issuer Discord làm test thất bại đúng dự kiến; khôi phục source nguyên byte trước bộ kiểm cuối.
- Web: **19 test đạt**, TypeScript/Vite build đạt; npm audit production **0 vulnerability**. Không thêm dependency.
- Browser CUA với Authlib + PostgreSQL/Redis thật và Discord HTTP giả: login → reload giữ phiên → logout → reload thành khách đạt ở desktop và 390px, không console error. Phát hiện nhãn Tài khoản Google từ đợt trước, sửa thành Tài khoản và kiểm lại. Chrome DevTools MCP không có sẵn; dùng trình duyệt CUA. Harness chỉ loopback/TEMP/schema riêng, đã dừng và dọn đúng dữ liệu fixture, không để mock trong image app.
- Docker backend/web đã build/recreate. Config bật cả hai provider; redirect Google/Discord 303 đúng host/callback/S256/scope không email. Người dùng tự thử Discord thật và xác nhận đủ ba bước. Không coi kiểm giả là bằng chứng trao đổi code thật.
- Chưa benchmark model/tải/production HTTPS hoặc chạy toàn bộ integration RAG/Qdrant vì không đổi luồng chat. Cảnh báo pytest_asyncio loop scope có sẵn còn giữ.

## File mới/sửa trong đợt Discord

**Backend/cấu hình (10):** `.env.example`, `docker-compose.yml`, `backend/app/config.py`, `backend/app/api/routes/auth.py`, `backend/app/services/auth_service.py`, `backend/app/services/google_oauth.py`, `backend/app/storage/postgres/accounts.py`, `backend/app/storage/redis/oauth_state.py`; thêm `backend/app/services/discord_oauth.py`, `backend/app/services/oauth.py`.

**Frontend (4):** `web/src/api/auth.ts`, `web/src/App.tsx`, `web/src/pages/LoginPage.tsx`, `web/src/components/Sidebar.tsx`.

**Test (5):** thêm `backend/tests/unit/test_discord_oauth.py`; sửa `backend/tests/unit/test_auth_config.py`, `backend/tests/unit/test_auth_routes.py`, `backend/tests/integration/test_auth.py`, `web/tests/auth.test.ts`.

**Tài liệu (15):** README.md; docs/api.md, architecture.md, code-guide.md, frontend.md, makefile.md, oauth-login-plan.md, google-login.md, roadmap.md, decisions.md; tasks/plan.md, tasks/todo.md; docs/history-session/README.md và bản ghi session hiện tại; thêm báo cáo này. Tổng **34 file** cho đợt Discord; gồm file đã sửa từ đợt Google, không coi tất cả là file mới. Không sửa `.env` thật trong đợt code này.

## Nguồn

[Discord OAuth2](https://docs.discord.com/developers/topics/oauth2), [authorization server metadata: issuer, S256 và client authentication](https://discord.com/.well-known/oauth-authorization-server), [User Resource: identify/ID/global_name/avatar và email scope riêng](https://docs.discord.com/developers/resources/user). Dùng Authlib 1.9.11/HTTPX2 2.16.0 đã cài từ đợt Google, kiểm source adapter và thử qua MockTransport thực tế.

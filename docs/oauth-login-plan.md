# Kế hoạch đăng nhập Google phía server — V1

**Log thao tác, số câu hỏi, lọc tài khoản, bỏ cột role — 05/12/2026, nhánh `codex/admin-audit-usage`:** admin xem lịch sử khóa/mở chat (ai, lúc nào, lý do), số câu hỏi hôm nay/7 ngày của từng tài khoản (chỉ đếm, không lưu nội dung), lọc theo tên/nhà cung cấp/quyền chat; bỏ cột users.role không dùng, quyền admin chỉ từ ADMIN_DISCORD_IDS. [Chi tiết](admin-account-access.md#log-thao-tác-số-câu-hỏi-lọc-và-bỏ-cột-role--05122026).

**Quyền chat và quản lý tài khoản — 05/12/2026, nhánh `codex/admin-account-access`:** bỏ Dùng thử, chat yêu cầu đăng nhập; chỉ admin xem danh sách tài khoản và khóa/mở quyền chat. Trạng thái lưu trong `users.chat_blocked`, kiểm lại mỗi request, không mất khi login lại. [Hợp đồng, API và kiểm chứng](admin-account-access.md). Các đợt mô tả trước thay đổi này bên dưới là lịch sử; không tiếp tục trial/quota/thống kê hoặc mở rộng quyền quản trị cũ.

Ngày lập: 04/12/2026. Trạng thái 05/12: đã triển khai đăng nhập Google localhost, người dùng xác nhận login thật/reload/logout đạt. [Code, cấu hình, kiểm chứng và file thay đổi](google-login.md). Quản trị/hạn mức vẫn làm sau.
Quyết định bổ sung 05/12: đã triển khai nền phân quyền bằng `ADMIN_DISCORD_IDS` theo yêu cầu mới, thay lựa chọn nâng role DB thủ công ban đầu. [Thiết kế/kiểm chứng admin](discord-admin.md); các chức năng quản trị trong bảng dưới vẫn làm sau.
Phạm vi ban đầu: Google trước; Discord hoãn. Ngày 05/12 người dùng yêu cầu tiếp tục Discord; đã triển khai và xác nhận thật, xem [báo cáo Discord](discord-login.md). Chạy localhost, chưa cần VPS/tên miền.

Cập nhật 05/12: người dùng xác nhận tự thay secret mới trong .env chưa từng gửi chat. Settings/Compose/auth và giao diện đã tích hợp; không đọc/in lại secret hoặc sửa .env trong đợt triển khai. Các đề xuất bên dưới giữ thiết kế gốc; trạng thái hoàn tất/hoãn xem báo cáo triển khai.

## Hiện trạng đã đối chiếu

- `backend/app/storage/postgres/models.py` đã có users và sessions; migration `e3a7d5c2f108_users_and_sessions.py` đã tồn tại. Không tạo lại hai bảng hoặc sửa migration đã áp dụng.
- users có user_id, provider, provider_user_id, display_name, avatar_url, role, created_at, last_login_at; unique(provider, provider_user_id); role chỉ user/admin, mặc định user. Không có email.
- sessions có token_hash, user_id, created_at, expires_at; token_hash là 64 ký tự hex; FK CASCADE. Schema cho phép google/discord; đợt Google đầu mở Google, bổ sung 05/12 mở cả Discord, không cần migration mới.
- Dependency API hiện dùng transaction READ ONLY. Luồng auth cần transaction ghi riêng, ngắn; không giữ connection khi đợi HTTP Google, không mở quyền ghi cho toàn bộ luồng tra cứu.
- Web đã proxy /api. Ưu tiên callback cùng origin web để giảm cấu hình cookie/CORS. Log ứng dụng hiện ghi path; cần kiểm thêm access log Uvicorn/proxy để loại code/state khỏi log.
- Các test/schema có sẵn là bằng chứng mã nguồn; phiên lập kế hoạch này chưa chạy migration hoặc xác minh database runtime.

## Thiết kế đề xuất

Google dùng OpenID Connect trên OAuth Authorization Code phía server. Client Secret chỉ ở server, không trong VITE_*, localStorage hoặc Git. Dùng thư viện OAuth/OIDC có kiểm chữ ký, không tự viết bộ xác thực JWT.

Luồng: web → GET /api/auth/google/login → Google → GET /api/auth/google/callback → server đổi code, xác thực danh tính → upsert user, tạo session → Set-Cookie → redirect về URL web cố định.

- Scope `openid profile`, không yêu cầu email. Nhận diện bằng Google sub, lưu provider_user_id dạng chuỗi. Chỉ lấy trường được phép; không lưu email trong DB, cache, log, telemetry hoặc raw payload. Không gửi hồ sơ đăng nhập sang LLM.
- Xác thực chữ ký ID token, issuer, audience, expiry, nonce. State ngẫu nhiên gắn với trình duyệt, TTL khoảng 5 phút và chỉ dùng một lần; kiểm cả callback bị lặp, từ chối hoặc timeout. PKCE S256 dùng qua thư viện khi đã xác minh hỗ trợ trong tích hợp được chọn.
- Dùng Redis hiện có cho giao dịch OAuth ngắn hạn, key riêng và consume nguyên tử; cookie tạm HttpOnly gắn browser. Không ghi toàn bộ hồ sơ vào cookie tạm; không cần bảng tài khoản thứ ba. Redis lỗi thì từ chối đăng nhập an toàn; phiên PostgreSQL đang có vẫn được xác thực độc lập.
- Tạo token phiên mới bằng CSPRNG tối thiểu 32 byte sau đăng nhập thành công. Cookie giữ token gốc; database chỉ giữ SHA-256(token). Nếu đặt chính bản băm vào cookie và dùng trực tiếp làm khóa xác thực, bản băm trở thành bearer token nên không còn lợi ích bảo vệ khi lộ DB. SHA-256 phù hợp token ngẫu nhiên entropy cao này, không dùng cho mật khẩu.
- Thời hạn đề xuất: cố định 7 ngày, kiểm expires_at ở server; đăng xuất xóa session ở DB và cookie. Đăng nhập lại tạo token mới, không tái sử dụng token do client cung cấp. Dọn phiên hết hạn theo lịch; cân nhắc index expires_at khi cần dựa trên tải.
- Production: cookie `__Host-ashen_session`, HttpOnly, Secure, SameSite=Lax, Path=/, không Domain; chỉ HTTPS. Localhost HTTP dùng cấu hình phát triển riêng với cookie không có tiền tố __Host- và Secure=false; production thiếu HTTPS/cấu hình cookie an toàn phải từ chối khởi động. Không dùng cấu hình này cho LAN/IP công khai.
- Các thao tác thay đổi dữ liệu dùng POST, kiểm Origin và CSRF token. SameSite/HttpOnly không thay thế kiểm CSRF hoặc phân quyền. Origin/callback lấy từ cấu hình cố định, không suy ra từ Host/X-Forwarded-Host do client gửi.
- GET /api/auth/me trả allowlist user_id, display_name, avatar_url, role; chưa có phiên/hết hạn trả 401. POST /api/auth/logout trả 204 và idempotent. Phản hồi auth không cache; lỗi công khai không kèm code/token/hồ sơ/secret.
- Mọi tài khoản mới giữ role DB mặc định user. Quyền hiệu lực được backend tính trên mỗi request từ provider/ID đã xác thực trong DB và danh sách `ADMIN_DISCORD_IDS`; chỉ tài khoản Discord khớp được admin, role DB cũ không cấp quyền. Không tin frontend/cookie/provider profile tự khai role. Đổi danh sách rồi tạo lại backend áp dụng cả với phiên đang mở; không tự nâng người đăng ký đầu tiên.
- Tên hiển thị/ảnh là dữ liệu bên ngoài: kiểm độ dài, fallback tên, render text an toàn, URL HTTPS/host ảnh cho phép; không fetch URL tùy ý từ server. Không lưu email không đồng nghĩa không giữ dữ liệu nhận diện: vẫn có Google ID/tên/ảnh; cần đường xóa tài khoản/dữ liệu khi mở công khai.

## Quyền user/admin đã chốt ngày 04/12/2026

Người dùng chốt bảy quyền dưới đây, đã bổ sung quyền chat trong hạn mức và điều chỉnh hạn mức; bảng này thay thế lựa chọn năm quyền trước đó. Phần đăng nhập Google vẫn làm trước; chức năng quản trị được triển khai sau, không coi bảng role có sẵn là các quyền đã hoạt động.

| Chức năng | user | admin |
| --- | --- | --- |
| Chat trong hạn mức được cấp | Có | Có |
| Xem thông tin tài khoản của mình | Có | Có |
| Xem danh sách tài khoản | Không | Có |
| Xem thống kê số câu hỏi, token, chi phí | Của mình nếu có | Toàn hệ thống |
| Điều chỉnh hạn mức sử dụng | Không | Có |
| Khóa quyền chat, thu hồi phiên đăng nhập | Không | Có |
| Xem lỗi vận hành đã lọc thông tin nhạy cảm | Không | Có |

- Admin được điều chỉnh hạn mức sử dụng của tài khoản qua chức năng quản trị; user chỉ sử dụng hạn mức được cấp. Backend kiểm quyền, giá trị hạn mức và CSRF, lưu thay đổi cùng sự kiện quản trị. Quyền chỉnh hạn mức không tự bao gồm quyền tăng ngân sách tiền toàn hệ thống; giới hạn ngân sách chung do server kiểm soát. Cả user và admin đều phải chịu hạn mức khi chat; không mặc định miễn giới hạn cho admin.
- Khóa chat là trạng thái lâu dài ở tài khoản, cần trường/cơ chế bổ sung trong migration mới và kiểm ở API chat; đăng nhập lại không bỏ khóa. Thu hồi phiên là xóa các phiên được chọn hoặc toàn bộ phiên tài khoản; tự nó không ngăn tài khoản đăng nhập lại. Hai thao tác cần tách rõ, kiểm quyền server và CSRF, ghi sự kiện quản trị không chứa secret.
- User vẫn được đăng xuất phiên của chính mình; dòng thu hồi phiên ở bảng nói về quyền quản trị phiên của tài khoản khác.
- User chỉ xem thông tin/thống kê của mình; admin được xem danh sách và thống kê toàn hệ thống nhưng không tự có quyền đọc nội dung hội thoại riêng hoặc thông tin xác thực. Dữ liệu lỗi phải loại token, cookie, email, OAuth code/state và secret.
- Thống kê cần bổ sung ghi nhận usage theo user_id; số token dựa trên usage thực, chi phí tính theo biểu giá áp dụng và ghi rõ ước tính khi chưa đối soát hóa đơn. Các phép đếm phải có định nghĩa, không coi số câu hỏi là số HTTP hoặc lượt agent. Chưa có tầng thống kê này trong V1 đăng nhập.

## Thứ tự triển khai và nghiệm thu

1. Cấu hình Google, callback localhost cố định, thư viện OIDC và biến môi trường placeholder. Kiểm thiếu secret, callback sai host, không lộ secret trên web.
2. Kho phiên và transaction ghi riêng, dùng schema hiện có. Test DB không có token gốc; token giả/hết hạn/logout không dùng lại được, lỗi ghi không phát cookie.
3. Luồng Google với state/nonce/OIDC và upsert nguyên tử. HTTP giả kiểm ID token sai chữ ký/audience/issuer/expiry/nonce, state sai/hết hạn/lặp/browser khác, callback bị từ chối, hai callback cùng tài khoản không nhân đôi user, dữ liệu role cũ không bị upsert đổi thành user/admin tùy payload.
4. /me, logout, dependency user/admin và CSRF. Test 401/403, role được kiểm server, logout lặp, request giả Origin/CSRF bị chặn.
5. Mở nút Google, hiển thị tên/ảnh, tải lại giữ phiên, đăng xuất; Discord tiếp tục khóa. Test/build web và browser localhost; một lần đăng nhập Google thật sau khi credentials được cấu hình local. Kiểm cookie, raw logs và DB, không gọi OpenAI trong ca xác thực.
6. Trước công khai: khóa hoặc giới hạn đường chat ẩn danh, quota theo user_id và chặn ngân sách toàn web; giới hạn theo IP bổ sung. Đăng nhập không tự chống tạo nhiều tài khoản hoặc tự giới hạn tiền. Quota/hàng chờ là bước riêng sau auth, phải có trước mở chat trả phí cho nhiều người.

Các task chi tiết được bổ sung vào tasks/todo.md, không thay lịch sử công việc trước.

## Chi phí

- OAuth/OIDC trực tiếp Google: không cần mua gói đăng nhập riêng; không chọn thêm Identity Platform/Firebase trả phí cho thiết kế này. Tạo OAuth client và thử localhost không yêu cầu thuê VPS/tên miền. Tài liệu setup không phải cam kết mọi sản phẩm Google Cloud đều miễn phí.
- SHA-256, cookie, mã nguồn và test mock: không có phí API riêng; chạy máy cá nhân vẫn dùng điện/tài nguyên/Internet.
- PostgreSQL/Redis đang chạy local: không mua dịch vụ cloud bổ sung. Nếu thuê DB/Redis/backup/hosting thì chi phí theo nhà cung cấp.
- Google login và test auth không gọi OpenAI. Thử chat thật/evaluate-chat/judge vẫn tính phí theo usage, cần báo trước khi chạy.
- VPS, tên miền, lưu trữ/backup/băng thông: có thể trả phí khi triển khai, chưa chọn nhà cung cấp nên chưa đưa giá giả định. Chứng chỉ HTTPS Let's Encrypt miễn phí.
- Identity Platform là sản phẩm có biểu phí MAU riêng, không phải điều kiện bắt buộc để dùng Google OIDC trực tiếp.

## Thông tin cần từ người dùng

Hiện đã chốt Google trước và localhost; chưa cần VPS. Khi thử đăng nhập thật, người dùng tạo OAuth Client loại Web application và đặt Client ID/Client Secret vào .env local bị ignore, không gửi Secret trong chat. Cần tên app và email liên hệ của chủ app để điền cấu hình Google; đây là thông tin quản trị phía Google, không phải email người dùng lưu trong database ứng dụng. Chốt origin theo lệnh chạy thực tế trước khi đăng ký callback: Compose mặc định web http://localhost:25173; Vite chạy trực tiếp mặc định cổng 15173. Ví dụ callback Compose: http://localhost:25173/api/auth/google/callback. Không dùng lẫn localhost và 127.0.0.1.

## Ngoài phạm vi V1

Discord, gộp hai nhà cung cấp vào một tài khoản, mật khẩu, email/SMS, mua hosting, triển khai production và giao diện admin đầy đủ. Chưa sửa code, tạo credentials, bật billing hoặc chạy test trả phí trong phiên lập kế hoạch.

## Nguồn chính thức đã đọc ngày 04/12/2026

- Google OIDC, sub, scopes và token validation: https://developers.google.com/identity/openid-connect/openid-connect
- Authorization Code server và localhost callback: https://developers.google.com/identity/protocols/oauth2/web-server
- Tạo OAuth client: https://developers.google.com/identity/gsi/web/guides/get-google-api-clientid
- Cookie/phiên: https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html
- Sản phẩm tùy chọn có biểu phí: https://cloud.google.com/identity-platform/pricing
- HTTPS miễn phí: https://letsencrypt.org/about/

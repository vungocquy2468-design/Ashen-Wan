# Lộ trình cải tiến tra cứu và Agentic RAG

| Hiện tại: souls/chỉ số boss trong get_entity — 07/12 | Trạng thái | Kết quả |
| --- | --- | --- |
| Nhánh riêng | ☑ | codex/entity-stats từ develop 369ea2a |
| Lỗi | ☑ | "Pontiff Sulyvahn rơi ra bao nhiêu souls" → thông báo cần làm rõ sau 2 lần chạy (4 request): `get_entity` không section trả 5 chunk `bosses`, không có `bosses_stats` |
| Sửa | ☑ | `find_entity_chunks` xoay vòng theo bảng khi không/một section; dòng chỉ số xếp theo NG/variant; mô tả `sections` nêu nhóm `stats` cho souls/HP |
| Kiểm chứng | ☑ | Unit 648 passed; integration 92 passed, 10 skip (Qdrant), 2 test mới trượt trên code cũ; hỏi lại một lần: "Ở NG … 28.000 souls", 3 request, không bắt đầu lại (một lần chạy, chưa kết luận về số lượt). Chưa chạy `make evaluate-chat` (tốn phí) |

| Trước đó: cấu hình triển khai VPS — 05/12 | Trạng thái | Kết quả |
| --- | --- | --- |
| Nhánh riêng | ☑ | codex/deploy từ develop be458f4 |
| Production | ☑ | `docker-compose.prod.yml`: web thành Caddy (build tĩnh, HTTPS Let's Encrypt, /api → backend), chỉ mở 80/443, restart + giới hạn RAM; `.env.production.example` (production auth, `GUEST_CLIENT_KEY=ip`, `TRUSTED_PROXY_HOPS=1`) |
| Dữ liệu | ☑ | `make backup`/`make restore` (pg_dump + snapshot Qdrant, giữ 7 bản); `make prod-model` tải model. 07/12: máy cài lại Windows, `make restore` từ PowerShell gọi nhầm bash WSL → Makefile dùng `/usr/bin/bash` trên Windows; khôi phục backups/20261206-103453 vào Docker mới: 34.676 chunk/vector, `make dev` web 200, `/api/search` có kết quả |
| Kiểm chứng | ☑ | Stack production trên máy 8443: header bảo mật, SPA, 308 sang HTTPS, OAuth redirect https + cookie `__Host-`, XFF giả bị bỏ, 429 theo IP; RAM backend đỉnh ~3,5 GB → giới hạn 4 GB, cần VPS 8 GB; khôi phục vào project tạm khớp 34.676 chunk/vector; không gọi OpenAI |
| iPhone cũ | ☑ | 06/12, codex/safari-abort: chat lỗi `AbortSignal.any is not a function` trong trình duyệt Messenger iPhone; thay bằng `timeoutSignal()` (AbortController + setTimeout) ở `web/src/api/abort.ts`, dùng cho chat/auth/admin; 36 web test, typecheck, build |
| Về Ashen Wan | ☑ | 06/12, codex/about-story: thêm lý do làm dự án và nguồn gốc Index-Beast (nhóm 4 Hollows) vào hộp thoại; 32 test web, build, browser 15173 |
| Màn đăng nhập | ☑ | 06/12, codex/remove-login-note: bỏ dòng ghi chú dưới nút đăng nhập; 32 test web, build, browser 15173 không còn dòng chữ |
| Caddy trong compose | ☑ | 06/12, codex/caddy-in-compose: Caddyfile chuyển vào `configs.caddyfile` của `docker-compose.prod.yml` theo yêu cầu (bỏ `deploy/Caddyfile`); Compose không tạo lại container khi chỉ configs đổi nên `make prod-up` luôn tạo lại web. Kiểm lại stack 8443: header, SPA, 308, /api, OAuth https giống trước; sửa header trong yml + `make prod-up` thì có hiệu lực |
| Caddyfile file riêng | ☑ | 06/12, codex/caddyfile-file: quay lại `deploy/Caddyfile` chép vào image (cách phổ biến, có tô màu cú pháp, không cần `$$`) như IndexBeast; bỏ `configs` và bước tạo lại web trong `make prod-up`. Kiểm stack 8443 bên dưới |
| VPS | ☑ | 06/12: https://ashenwan.io.vn chạy (Tenten, hết hạn 06/12/2027; Let's Encrypt đến 06/03/2027). vpssieutoc PLAT RAM 2 (KVM, 2 vCPU, 7,8 GB, 40 GB, Ubuntu 24.04.1), SSH key, ufw 22/80/443, swap 4 GB, Docker 29.10.1 / Compose v5.8.1. Thử index CPU trên VPS: ~0,6 vector/giây (~15–18 giờ cho 34.676) → dừng, dùng `make backup` ở máy + `make restore` (34.676 chunk/vector). `make prod-up`: 5 container healthy, HTTPS 200 + HSTS, HTTP 308, `/api/health` ok, Google/Discord login chuyển đúng callback https. Video nền chép riêng lên VPS (ngoài Git). Người dùng báo chạy tốt; log có đăng nhập Google thật (callback 303) và cột ip hiện IP công cộng đã che (`42.115.x.x`); bot quét `/api/graphql` nhận 404 |

[Triển khai VPS](deploy.md) · [nhật ký từng bước](vps-walkthrough.md).

| Hiện tại: hạn mức khách — 05/12 | Trạng thái | Kết quả |
| --- | --- | --- |
| Nhánh riêng | ☑ | codex/guest-quota từ develop 227b29b |
| Thiết kế | ☑ | Nhận diện khách bằng X-Forwarded-For tính từ cuối (TRUSTED_PROXY_HOPS), CF-Connecting-IP khi sau Cloudflare, IPv6 /64, dự phòng X-Visitor-Id; giới hạn phút/ngày/tổng bằng Lua Redis, 429 trước khi gọi model, Redis lỗi → 503 chỉ cho khách |
| Bước 0: IP local | ☑ | Docker Desktop chỉ cho thấy gateway 172.20.0.1 (localhost/Wi-Fi/Radmin) → `.env` local `GUEST_CLIENT_KEY=visitor`; VPS dùng `ip` |
| Code | ☑ | client_ip.py, guest_quota.py, rate_limit.py (Lua), route chat 429/503, `guest_remaining`, cột ip trong log; web báo lý do 429 và số lượt còn lại |
| Kiểm chứng | ☑ | 648 unit, 99 integration (1 skip Qdrant), 32 web/build; Docker 429 qua cả ba địa chỉ không gọi agent; browser Wi-Fi hiện thông báo hết lượt; không gọi OpenAI |

[Hạn mức khách](guest-quota.md).

| Chế độ khách — 05/12 | Trạng thái | Kết quả |
| --- | --- | --- |
| Bối cảnh | ☑ | Máy vào bằng IP Wi-Fi/Radmin không đăng nhập được: Google/Discord chỉ nhận redirect localhost/HTTPS (Portal từ chối http://IP). Đã thử Cloudflare Tunnel (chưa có tên miền) và Discord qua IP; cả hai đã bỏ, commit tunnel b8a1042 bị xóa khỏi develop |
| Nhánh riêng | ☑ | codex/guest-chat từ develop 6477425; đã gộp develop (227b29b, fast-forward), xóa nhánh, chưa push |
| Chế độ khách | ☑ | GUEST_CHAT_ENABLED (mặc định false, .env local true); /api/auth/config có guest_enabled; chat nhận khách khi bật, tài khoản bị khóa vẫn 403, khách không vào admin và không ghi chat_usage; nút "Vào với tư cách khách" |
| Kiểm chứng | ☑ | 628 unit, 97 integration (Postgres+Redis), 30 web/build; Docker: localhost/Wi-Fi/Radmin config guest_enabled=true, chat qua auth (422 với câu rỗng, không gọi model); browser Wi-Fi: vào khách → ô hỏi bật → Đăng nhập về màn đăng nhập; không gọi OpenAI |

[Chế độ khách](admin-account-access.md#chế-độ-khách).

| Log, số câu hỏi, lọc — 05/12 | Trạng thái | Kết quả |
| --- | --- | --- |
| Nhánh riêng | ☑ | codex/admin-audit-usage từ develop 31a8c21; develop giữ nguyên, chưa merge/push |
| Log thao tác | ☑ | admin_actions ghi khóa/mở thật sự đổi, kèm lý do tùy chọn; tab Lịch sử thao tác |
| Số câu hỏi | ☑ | chat_usage đếm theo ngày giờ Việt Nam; danh sách hiện hôm nay/7 ngày; không lưu nội dung |
| Tìm/lọc | ☑ | Tên, Google/Discord, được phép/đã khóa |
| Bỏ cột role | ☑ | Migration d4f8a1c6e295 bỏ users.role; quyền chỉ từ ADMIN_DISCORD_IDS |
| Kiểm chứng | ☑ | 626 unit + 97 integration, 29 web/build, migration lên/xuống, browser Docker 1280/390px; dữ liệu thử đã dọn; không gọi OpenAI |

| Chặn khóa admin — 05/12 | Trạng thái | Kết quả |
| --- | --- | --- |
| Nhánh riêng | ☑ | codex/admin-block-guard từ develop 2a463c9; chưa merge/push |
| Không khóa admin | ☑ | PUT khóa tài khoản admin hiệu lực trả 409, kể cả chính mình; mở chat admin bị khóa cũ vẫn được; web ẩn nút ở hàng admin |
| Xác nhận khóa | ☑ | Khóa chat → Xác nhận/Hủy; mở chat làm ngay |
| Kiểm chứng | ☑ | 621 unit + 3 integration admin, 26 web/build, browser Docker 1280/390px với phiên/tài khoản thử tạm đã dọn; không gọi OpenAI |

| Quản lý tài khoản — 05/12 | Trạng thái | Kết quả |
| --- | --- | --- |
| Nhánh riêng | ☑ | codex/admin-account-access từ develop 1b5fdc3; develop/main/.env giữ nguyên, chưa merge/push |
| Bỏ dùng thử | ☑ | Bỏ nút/bypass sessionStorage; chat cần phiên hợp lệ, 401 khách và 403 tài khoản khóa trước retrieval/model |
| Hai chức năng admin | ☑ | Danh sách 20 hàng/trang và khóa/mở chat; role từ allowlist Discord, Origin/CSRF, giữ khóa sau login lại; không trial/quota/thống kê/log quản trị/thu hồi phiên |
| Kiểm chứng và local | ☑ | 615 unit + 19 integration, 25 web/build, CUA desktop/320/390px; migration lên/xuống/lên schema tạm, runtime nạp head và 5 service healthy; không gọi OpenAI |

[Hợp đồng, hướng dẫn sử dụng và giới hạn](admin-account-access.md). Những bảng dưới ghi lịch sử trước yêu cầu mới, không mở lại kế hoạch admin cũ.


| Hủy nhánh thử nghiệm — 05/12 | Trạng thái | Kết quả |
| --- | --- | --- |
| Xóa nhánh theo yêu cầu | ☑ | Đã xóa codex/admin-console-guest-trial (4492312), bỏ dùng thử 3 lượt và sáu file thống kê đang làm dở; trở về develop cfe78c2, giữ quyền admin Discord |
| Database và runtime | ☑ | Hai bảng guest đều rỗng trước gỡ; downgrade f4b8e6d3a209 → e3a7d5c2f108, giữ users/sessions; build/recreate backend/web, 5 service healthy |
| Kiểm tra | ☑ | Source runtime khớp develop; /api/trial và /api/admin/usage trả 404, auth/config hoạt động, màn vào Dùng thử nguyên bản; .env/main giữ nguyên, chưa push |

| Admin Discord — 05/12 | Trạng thái | Kết quả |
| --- | --- | --- |
| Cấp/thu hồi theo cấu hình | ☑ | ADMIN_DISCORD_IDS trong .env → Compose/Settings; chỉ provider Discord + ID khớp toàn bộ được admin; role DB cũ không cấp quyền, nạp cấu hình mới áp dụng cả phiên đang mở |
| API và kiểm chứng | ☑ | get_current_user/require_admin, 401/403/503/no-store; 596 unit + 16 integration = 612 đạt, mutation ranh giới provider bị bắt; HTTP /me thật nhận admin, guard/thu hồi/khách kiểm bằng DB thật |
| Phạm vi còn lại | ☐ | Chưa có trang/API quản trị, quota/usage/khóa chat/hàng chờ; không sửa frontend/schema, không gọi OpenAI; .env giữ nguyên, chưa push |

[Cấu hình, thay đổi và kiểm chứng admin](discord-admin.md). Các bảng phía dưới ghi lại từng đợt trước triển khai nền phân quyền này.

| Gộp nhánh — 05/12 | Trạng thái | Kết quả |
| --- | --- | --- |
| Gom về develop, trừ main | ☑ | Fetch origin; chỉ codex/google-login cần gộp, fast-forward d2e8ad0 → ca2d486; mọi nhánh local/remote trừ main đã nằm trong develop, không xung đột |
| Kiểm tra trước gộp | ☑ | 575 unit backend, 19 test web và TypeScript/Vite build đạt; mutation issuer bị ba test bắt, khôi phục nguyên byte và 77 test auth đạt |
| Trạng thái Git | ☑ | Đang ở develop; giữ nhánh nguồn và main 651475f; .env và thay đổi có sẵn trong .env.example nguyên hash, .env.example vẫn chưa commit; chưa push |

[Lịch sử gộp nhánh](history-session/2026-12-05-02-gop-cac-nhanh-vao-develop.md). Các bảng dưới ghi kiểm chứng của từng đợt tính năng; không chạy lại integration, trình duyệt hoặc OpenAI trong lần gộp này.

| Bảng tài khoản — 05/12 | Trạng thái | Kết quả |
| --- | --- | --- |
| Nút cài đặt và bảng nhỏ | ☑ | Bánh răng ở chân sidebar; bảng tên/trạng thái/role + đăng nhập/đăng xuất, click ngoài/Escape/Tab/mobile |
| Kiểm chứng và runtime | ☑ | 19 web test/typecheck/build; CUA Docker + fixture user/admin/tên dài/busy/error, 390/320px; web Docker cập nhật, không gọi OpenAI |

[Thiết kế và file thay đổi](frontend.md#bảng-tài-khoản-từ-nút-cài-đặt--05122026). Quota/admin vẫn chưa triển khai; đã commit trong 3db602d và gộp develop ngày 05/12, chưa push.

**Hiện tại (05/12/2026):** chat vẫn theo **Phần C**, đã chuyển từ nhà cung cấp cũ sang OpenAI Responses (`gpt-6-luna`, reasoning low); từ 05/12 dùng SDK Python chính thức OpenAI. Prompt/mô tả công cụ giữ nguyên; tối đa ba lượt/lần chạy, lượt cuối chỉ final_answer. Theo yêu cầu tiếp theo, thiếu thông tin/nguồn được bắt đầu lại một lần, tổng tối đa sáu lượt/câu; [hợp đồng](chat-restart.md). Phần A vẫn phục vụ GET /api/search; Phần B chỉ còn là nhật ký. [Cấu hình và kiểm chứng OpenAI](openai-migration.md).

| Discord login — bổ sung 05/12 | Trạng thái | Kết quả |
| --- | --- | --- |
| OAuth/config/API | ☑ | identify, Authorization Code/PKCE S256, issuer callback bắt buộc; state browser/provider-bound một lần; không email |
| Phiên và UI | ☑ | Dùng chung SHA-256/HttpOnly/me/logout; không gộp Google/Discord; hai nút mở riêng theo config, nhãn Tài khoản chung |
| Kiểm chứng | ☑ | 575 unit + 13 integration = 588; 19 web/build; browser giả/DB thật desktop và 390px; user xác nhận Discord thật/reload/logout |
| Sau đăng nhập | ☐ | Quota/admin/usage/hàng chờ/production chưa làm; OAuth đã commit trong 3db602d và gộp develop ngày 05/12, chưa push |

[Báo cáo Discord: bước thực hiện, bảo mật, chi phí và 34 file](discord-login.md). Bảng Google dưới đây ghi kết quả đợt đầu; Discord đã mở theo bổ sung này. Không gọi OpenAI thật trong đợt auth.

| Google login — 05/12 | Trạng thái | Kết quả |
| --- | --- | --- |
| Settings/Compose/OIDC | ☑ | Google server Authorization Code, PKCE S256, state browser-bound một lần/300 giây, nonce/chữ ký/claims; không email |
| Tài khoản/phiên/API | ☑ | Dùng schema cũ, upsert giữ role, token cookie HttpOnly/DB SHA-256, TTL 7 ngày; me/logout + Origin/CSRF, transaction ghi riêng |
| UI và Google thật | ☑ | Google mở, Discord khóa; user xác nhận Edge login/reload/logout; browser giả lập/DB thật đạt cả 390px; không lưu token trong localStorage |
| Kiểm thử/runtime | ☑ | 546 unit + 9 integration = 555 đạt; 18 web/build; pip check host/container, npm audit production 0 vulnerability, 5 service healthy; DB thật 1 user/0 phiên hoạt động sau logout, không cột email |
| Sau đăng nhập | ☐ | Quota/admin/usage/khóa chat/hàng chờ chưa làm, guest chat vẫn mở; chưa production HTTPS/tải thật. OAuth đã commit và gộp develop ngày 05/12, chưa push |

[Báo cáo từng bước, chi phí và file thay đổi](google-login.md). Người dùng tự thay secret trong .env, không in/đưa vào Git. Không gọi OpenAI thật trong đợt auth.

| SDK OpenAI — 05/12 | Trạng thái | Kết quả |
| --- | --- | --- |
| Transport SDK chính thức | ☑ | openai 3.63.0/HTTPX2 2.16.0, `OpenAI` và Responses raw response; giữ Luna/low/token/prompt/tool/schema và cache/restart |
| Retry/kiểm thử | ☑ | SDK max_retries=0; baseline 493, bốn ca SDK đỏ trước sửa, 497 unit đạt; bật retry SDK bị ba test bắt, đã khôi phục; pip check đạt |
| Runtime Docker | ☑ | 12 ca SDK thật/HTTP giả đạt, 24 HTTP giả và 0 OpenAI thật; nguồn/dịch/ảnh, lỗi/retry, sáu lượt và cache hit 0 HTTP. Pin OpenTelemetry API 1.45.2 tương thích FastAPI 0.162.2 sau khi build mới phát hiện lỗi chữ ký get_logger ở 1.46.0 |
| Gộp SDK vào develop | ☑ | Commit SDK 8eb10bd, tài liệu a5166af; fast-forward từ 5ac4439, xóa codex/openai-sdk bằng -d, local chỉ develop/main; giữ .env/prompt/tool/main, chưa push |

[Báo cáo SDK](openai-sdk-evaluation.json), [thiết kế/cấu hình](openai-migration.md#sdk-python-chính-thức--05122026). Tại thời điểm kết thúc SDK, OAuth/quota/admin vẫn theo kế hoạch riêng; cập nhật Google login đã triển khai ở bảng đầu trang. Không đánh giá chất lượng/chi phí model thật trong đợt SDK.

| Chuyển OpenAI — 04/12 | Trạng thái | Kết quả |
| --- | --- | --- |
| Transport/config/key | ☑ | Responses/Bearer, strict schema, model Luna/low, 16.384 output/lượt; key chỉ trong .env bị ignore, Compose không còn LEGACY_LLM_* |
| Giữ hợp đồng và prompt | ☑ | Hai prompt nguyên SHA-256, 27 Field descriptions/bảy tool descriptions giữ nguyên; kiểm nguồn/dịch/ảnh/cache và API response giữ |
| Kiểm thử và runtime | ☑ | 474 unit, 29 integration, chín ca Docker giả HTTP (15 HTTP giả/0 thật), build/recreate và năm service healthy; một câu OpenAI thật 200/hai lượt/hai HTTP có nguồn/dịch/ảnh |
| Dọn dấu vết provider trước đây | ☑ | Code/test/comment, tên file, cấu hình, hướng dẫn và nhãn báo cáo dùng OpenAI hoặc tên trung tính; prompt và số liệu lịch sử giữ nguyên. 474 unit/13 web/build đạt; backend/web đã nạp lại |
| Bắt đầu lại khi thiếu bằng chứng | ☑ | Một lần chạy lại từ lượt 1 với context mới; tổng tối đa sáu lượt, lần hai vẫn thiếu thì hỏi rõ hơn và chặn đáp án model. 493 unit/13 web/build đạt; prompt giữ nguyên |
| Lưu develop và dọn nhánh — 04/12 | ☑ | Code afdb41c, tài liệu 65d6af2; fast-forward develop không xung đột, xóa hai nhánh tính năng bằng -d. Local chỉ develop/main, main và 54 file được bảo vệ nguyên hash; chưa push |
| Đo chất lượng/tải rộng | ☐ | Chưa chạy 44 ca trả phí/judge hoặc benchmark 50 người; không suy chất lượng/chi phí chung từ một câu |

Đọc độc lập đã kiểm code; bổ sung Retry-After trong deadline, bảo vệ lỗi provider sai kiểu và usage riêng cho judge. Mutation bỏ chặn tra cứu ở lượt cuối làm test thất bại đúng dự kiến; khôi phục và test đạt. Chi phí 0,625/1,25/2,50 USD/ngày trong tư vấn là giả định token, không phải biểu phí theo lượt. OAuth/quota/admin và xử lý đầu ra 502 thực tế còn theo dõi riêng, không mở rộng trong migration.

**Frontend (02/12/2026):** đã bổ sung 3 câu gợi ý vị trí/cách lấy cho mỗi nhóm trong 8 ô Khám phá, giữ câu cũ (50 câu tổng cộng). Ô Vật phẩm có vị trí bốn Coal, toàn bộ Estus Shard và Undead Bone Shard; chi tiết ở [frontend.md](frontend.md). Gallery đã ẩn dòng ghi công giữa caption và link nguồn theo yêu cầu; metadata giữ nguyên. 13 test web/build và browser production preview/Docker bốn bề rộng đạt. [Kiểm chứng UI mới](image-credit-display-evaluation.json).

**Màn vào (04/12/2026):** đã commit và gộp `feature/login-bonfire` vào `develop` bằng fast-forward đến `c711167`, không xung đột; chưa push. Màn vào hai cột theo Index-Beast (menu trái, video phải, đủ khung 16:9 không cắt); Google/Discord khóa “sắp có”, chỉ “Dùng thử” vào chat. Hiệu ứng “ĐÃ THẮP LỬA” đã bỏ theo yêu cầu. Video nền là trailer DS3 đoạn 00:07–02:40, mặc định có tiếng, có nút loa tắt/bật (trình duyệt chặn thì mở ở thao tác đầu tiên); ảnh Firelink Shrine làm poster/dự phòng. Nền cả trang là ảnh tĩnh Fire Keeper trao lửa + canvas; trailer giữa thân Ashen One, rộng 44vw, mép mờ. Chi tiết [frontend.md](frontend.md#màn-vào--03122026).

| Bước màn vào | Trạng thái | Kết quả |
| --- | --- | --- |
| Màn vào + nút khóa | ☑ | Build/13 test web đạt; browser 1280×720 và 375px không lỗi console |
| Hiệu ứng thắp lửa | ✕ | Đã làm (nhịp theo cảnh game) rồi bỏ theo yêu cầu người dùng; Dùng thử vào chat ngay |
| Video nền | ☑ | Trailer 00:07–02:40 giữ tiếng, 720p WebM 17 MB + MP4 19 MB trong `web/public/videos/`; mặc định có tiếng, nút loa tắt/bật, phụ đề tiếng Anh lời Fire Keeper (`login.en.vtt`); browser phát WebM có tiếng |
| Nền động cả trang | ☑ | Wallpaper Engine “Fire Keeper's Blessing” (Fire Keeper trao lửa): ảnh tĩnh `images/login-bg.jpg` 1080p + canvas `LoginBackdrop.tsx` vẽ tàn lửa bay đều, đốm li ti nhấp nháy, nến, ánh sáng tay thở 4 giây (theo tần số màn hình, đo 144 fps; thay video 30 fps có đốm lửa lóe/tắt); lớp tối chỉ sau cột menu, đốm sáng nhấp nháy ghép bằng ffmpeg, menu trên áo choàng Fire Keeper ngang hàng bàn tay sáng (`calc(34vw - 4cm)`, `calc(57% - 2cm)`: vị trí người dùng chọn rồi lùi trái 4cm, nâng 2cm) (quầng tối sau menu), trailer video đặc, mép mờ rộng 20–22% trộn vào nền (đã thử blend screen, opacity 75/90%, khung cạnh rõ, mép hẹp 8%), đặt giữa thân Ashen One, cỡ `clamp(360px, 44vw, 900px)` (đã thử to thêm 40% che bàn tay sáng, trả về) (dưới menu ở màn hẹp); browser 864px và 1600px phát WebM, không lỗi console |
| 1a — Bảng users/sessions | ☑ | Migration `e3a7d5c2f108` (lên/xuống/lên lại đạt), `role` user/admin, phiên chỉ lưu mã băm; 4 integration + 455 unit đạt |
| 1b — OAuth Google/Discord + cookie phiên | ☐ | Cần người dùng tạo Client ID/Secret của Google và Discord |
| 1c — Màn vào dùng đăng nhập thật | ☐ | Mở khóa nút, hiện tên/ảnh ở thanh bên, đăng xuất |
| 2 — Giới hạn số câu theo tài khoản | ☐ | Bảo vệ ngân sách OpenAI và hạn mức request/token của project; chưa triển khai quota hoặc hàng chờ |
| 3 — Trang admin (log, hạn mức) | ☐ | Làm khi đã có người dùng thật |

Kiểm tra trước gộp 04/12: 455 unit backend, 4 integration users/sessions trên PostgreSQL tạm, 13 test web và build đạt. Migration upgrade/downgrade/upgrade đạt; browser bản build xác nhận Dùng thử vào chat và tải lại giữ màn chat, không lỗi/cảnh báo console. `alembic check` chỉ báo lệch `ix_chunks_text_fts` đã có trên develop (migration tạo index nhưng metadata không khai báo), không có lệch mới từ users/sessions. [Lịch sử gộp](history-session/2026-12-04-02-gop-login-bonfire-vao-develop.md).

**Ảnh và lời Fire Keeper (03/12/2026):** nhánh `codex/answer-images`, đã khảo sát thêm toàn bộ 371 đích ngoài tám ô trong 15 bảng; thu/duyệt 391 ánh xạ cho 246 đích, 125 đích mới thiếu ảnh được báo rõ. Tổng 1.450/1.582 đích có ảnh, 1.729 approved/một rejected; giữ nguyên bảy ngoại lệ cũ. Quy ước Fire Keeper tự xưng tôi/của tôi, gọi người chơi người/của người trong answer/text_vi mới; giữ nguồn gốc. 455 unit/11 integration, 24 ca runtime giả HTTP, browser Docker 1440/390px đạt; 0 Google HTTP, chưa chấm lại model thật. Đã import hai lần/đổi cache version/nạp backend, giữ trần ba lượt. Ảnh vị trí nhặt chưa có nguồn xác minh. **Đã commit và fast-forward vào develop ngày 03/12; chưa push remote.** [Checklist](../tasks/todo.md), [danh mục](image-catalog.md), [báo cáo mới](extra-image-catalog-evaluation.json).

| Bước ảnh | Trạng thái | Kết quả |
| --- | --- | --- |
| 1 — Hợp đồng | ☑ | Cấu trúc manifest/API và 14 ca nghiệm thu đã chốt |
| 2 — Thu/duyệt Estus Shard | ☑ | Collector offline và một ảnh approved, kiểm hash/nguồn/tải lại đạt |
| 3 — Database và API media | ☑ | Migration/import idempotent, một ảnh approved, endpoint và mount ro đã chạy |
| 4 — Images trong chat/cache | ☑ | Nguồn đã kiểm, gộp ảnh/source_ids, metadata an toàn, cache hit giữ ảnh |
| 5 — Gallery Estus Shard | ☑ | Parser tương thích response cũ, ảnh/nguồn/credit, native dialog, xem thêm và ảnh hỏng; web Docker đã nạp lại |
| 6 — Bộ sáu vật phẩm | ☑ | Sáu approved/166.336 byte; import lại không trùng, đúng nguồn/alias/khử lặp/cache, browser 4→6→4 đạt |
| 7 — Mở rộng danh mục/khảo sát vị trí | ☑ | Toàn bộ tám nhóm: 1.204/1.211 đích có ảnh approved, bảy ngoại lệ; batch/resume/review/report, import/cache/runtime/browser đạt. Đã khảo sát vị trí; chưa triển khai ảnh vị trí vì nguồn chưa xác minh |
| Bổ sung — Toàn bộ nhóm ngoài tám ô | ☑ | Khảo sát 371/371 đích của 15 bảng; 246 có ảnh/391 ánh xạ, 125 thiếu báo rõ; import/cache/runtime/browser đạt, 49 CSV và 1.339 ánh xạ cũ nguyên vẹn |
| Bổ sung — Fire Keeper tự xưng tôi | ☑ | Prompt/SourceTranslation áp dụng cho answer/text_vi; payload runtime và nguồn Anh nguyên vẹn đã kiểm, chưa đánh giá nhà cung cấp cũ thật |
| Hiện toàn bộ ảnh — 03/12 | ☑ | Bỏ Xem thêm/Thu gọn, render mọi ảnh của response; 13 web test/build và browser hai môi trường/năm bề rộng đạt; web Docker đã cập nhật; đã commit/gộp develop, nhánh tính năng đã xóa. [Bằng chứng](all-answer-images-evaluation.json) |
| Commit và gộp develop — 03/12 | ☑ | Bảy commit mới theo nội dung; fast-forward 22811ac→1f0d5c7, không xung đột; 455 unit/11 integration/13 web/build đạt, bản ghi kết quả ở [báo cáo Git](commit-merge-evaluation.json); chưa push |

**Chẩn đoán 502 (02/12/2026):** bước 1 đã có agent_output_error phân biệt thiếu tool/sai FinalAnswer, log trace/lượt/model thực tế và field/type an toàn. 423 unit/56 tập trung, bốn ca API Docker giả lập HTTP đạt; build/nạp lại backend, 0 HTTP Google. Chưa xác định trường sai của lỗi Hollow Soldier cũ; chờ bước 2 theo log mới. [Báo cáo](agent-output-diagnostics-evaluation.json). Không commit.

| Bước xử lý 502 | Trạng thái | Kết quả |
| --- | --- | --- |
| 1 — Log chẩn đoán | ☑ | Hai reason, model fallback đúng, field/type che dữ liệu; unit/Docker đạt |
| 2 — Sửa đầu ra theo lỗi thực tế | ☐ | Chờ người dùng đồng ý và bằng chứng log mới; giữ kiểm nguồn/trần ba lượt |
| 3 — Thông báo UI và hồi quy lỗi thực tế | ☐ | Chưa triển khai |

**Hộp nguồn (03/12/2026):** bấm [n] mở đúng nguồn trong hộp riêng, bấm ngoài/Escape đóng; đã bỏ × và mục Nguồn tham khảo thu gọn bên dưới; có vòng Tab và trả focus. Dùng dữ liệu đã nhận, 0 Google HTTP, web Docker đã cập nhật. [Báo cáo mới](citation-outside-evaluation.json).

| Hạng mục nguồn trên UI | Trạng thái | Kiểm chứng |
| --- | --- | --- |
| Bấm số mở hộp nguồn | ☑ | Bấm ngoài/Escape đóng, không ×/không danh sách nguồn lặp; 13 test/build, browser hai môi trường/bốn bề rộng, nguồn dài/id/bàn phím/focus đạt |

Lập ngày 30/11/2026. Nguyên tắc chung:

- **Đo trước, sửa sau.** Mỗi bước chỉ một thay đổi, chạy lại toàn bộ bộ đánh giá để biết cải thiện hay hỏng đến từ đâu.
- **Rẻ trước, phức tạp sau.** Bước có điều kiện chỉ làm khi số liệu cho thấy cần; bỏ qua cũng là kết quả tốt.
- **Không làm hỏng nhánh `structured`.** Câu biến thể chính xác (cấp/infusion) phải giữ nguyên kết quả.
- Đo bằng `make evaluate` (không gọi nhà cung cấp cũ) là chính; `make evaluate-chat` tốn hạn mức, chỉ chạy khi chốt kết quả.

Trạng thái: ☐ chưa làm · ◐ đang làm · ☑ xong · ⊘ bỏ qua theo số liệu.

---

## Phần C — Agent điều phối (model tự chọn công cụ)

**Yêu cầu (01/12/2026, làm trên nhánh `feature/agent-orchestrator`, đã gộp vào `develop`):** chatbot là agentic RAG **một agent** (không multi-agent). Agent quyết định làm gì; **server không xử lý hộ**: không router, không planner, không regex đoán ý câu hỏi, không nhúng nguyên câu hỏi người dùng để tìm vector. Agent tự viết chuỗi tìm kiếm; có công cụ search/hybrid search/RRF. Luôn có một lượt cuối buộc trả lời khi hết ngân sách. Tiết kiệm vì dùng free tier nhà cung cấp cũ lightweight-model (15 request/phút, 500 request/ngày).

### Thiết kế

```
Câu hỏi + 2 lượt trước
└── Vòng lặp agent (agent/loop.py), tối đa AGENT_MAX_ROUNDS = 3 request
    ├── Lượt 1, 2: nhà cung cấp cũ bắt buộc gọi ≥ 1 công cụ (tool_choice "any"), tối đa 4 công cụ/lượt, gọi song song được
    │   ├── final_answer → kết thúc sớm (chào hỏi: 1 request; tra một lượt: 2 request)
    │   └── công cụ khác → server chạy đúng công cụ đó, gửi kết quả gọn + turns_left
    └── Lượt 3: chỉ cho phép final_answer → luôn có câu trả lời
Kiểm trích dẫn (agent/answer.py, 0 request): đoạn trích phải có thật trong chunk được trích
```

| Quyết định | Chọn | Lý do |
|---|---|---|
| Ngân sách | 3 request/câu (2 lượt công cụ + 1 lượt trả lời) | Đủ cho câu nhiều bước; 500 request/ngày ≈ 160–250 câu |
| Chuỗi tìm kiếm | Agent tự viết (tiếng Anh) | Dữ liệu tiếng Anh, câu hỏi thường tiếng Việt |
| Câu linh tinh | Agent nhận ra ở lượt 1, `final_answer(status=direct)` | 1 request, không cần regex |
| Kiểm câu trả lời | Agent kê `chunk_id` + đoạn trích cho từng nguồn; code chỉ đối chiếu | 0 request thêm; agent vẫn là bên chọn nguồn |
| Đánh giá chất lượng câu trả lời | LLM-as-judge **offline** (`make evaluate-chat JUDGE=1`) | Chấm trong API sẽ vượt ngân sách và model tự chấm mình kém tin cậy |
| Lỗi 429/503 | Model dự phòng cho từng request; vẫn lỗi thì báo người dùng | Không quay về pipeline quy tắc (server không xử lý hộ) |

### Trạng thái Phần C

| # | Trạng thái | Việc |
|---|---|---|
| C1 | ☑ | Storage: index full-text `ix_chunks_text_fts` (migration `9a4c1e7b2d60`), `search_chunks_text`, `search_entity_names` (pg_trgm), `find_entity_chunks`, `find_variant_chunks`, danh mục bảng/section từ DB |
| C2 | ☑ | Công cụ [tools.py](../backend/app/rag/agent/tools.py): `search` (keyword/semantic/hybrid + RRF), `find_entity`, `get_entity`, `get_variant`, `rank`, `related`, `final_answer`; schema sinh từ Pydantic |
| C3 | ☑ | Gọi nhà cung cấp cũ có công cụ: `call_agent()` trong [generator.py](../backend/app/rag/generator.py) (Interactions API, `tool_choice.allowed_tools`, `store=false`, gửi lại nguyên văn các step) |
| C4 | ☑ | Vòng lặp [loop.py](../backend/app/rag/agent/loop.py) + prompt [agent.md](../backend/app/rag/prompts/agent.md) |
| C5 | ☑ | Kiểm trích dẫn [answer.py](../backend/app/rag/agent/answer.py); nối [chat_service.py](../backend/app/services/chat_service.py); response thêm `requests`, `steps` |
| C6 | ☑ | Xóa router, planner, validator, evidence, citations, prompt answer.md cùng test của chúng |
| C7 | ◐ | Đánh giá: `make evaluate SEARCH_TOOL=1`, `make evaluate-chat` (đếm request, `JUDGE=1`). Chưa chạy đủ 42 câu chat |
| C8 | ◐ | Tách lỗi trích dẫn khỏi "chưa đủ bằng chứng": prompt/mô tả `quote` chép đúng tên trường; response `unverified`, web hiện "Không xác minh được nguồn". Q01/Q02 đã đạt trong bộ đo C9; còn cần đo toàn bộ và kiểm tra định dạng trích dẫn |
| C9 | ◐ | Ưu tiên trả lời ở lượt 2, giữ trần cứng 3: công cụ trả bằng chứng/chỉ số ngay khi tìm tên, đọc thêm section theo yêu cầu, xử lý tên gần đúng, nhắc dùng lại bằng chứng ở lượt 2. Đã đo trước/sau 8 câu; cần mở rộng bộ đo và xử lý A03. Chi tiết bên dưới |
| C10 | ☑ | Terminal `make dev`/`make logs-api` hiện `requests=N` trên từng dòng câu hỏi, lấy từ kết quả agent; lỗi chưa có số đếm hiện `requests=?`. 243 unit test và kiểm tra dòng log trong image Docker đạt, không gọi nhà cung cấp cũ |
| C11 | ☑ | Chuẩn hóa ký hiệu chứa mã chunk dài thành `[1]`, `[2]` sau khi kiểm trích dẫn; bỏ mã không có nguồn hợp lệ, giữ metadata và phần Nguồn tham khảo. 251 unit test đạt; kiểm tra API với dữ liệu Abyss Watchers thật qua vòng lặp giả lập đạt, không tốn quota |
| C12 | ☑ | Web thêm khung Nội dung sau Nguồn tham khảo, gộp nguyên văn text các nguồn; câu trả lời AI vẫn ở đầu, Thông số giữ nguyên nếu có. 9 test web, TypeScript/build và kiểm tra trình duyệt desktop/390px/768px đạt; không gọi thêm nhà cung cấp cũ |
| C13 | ☑ | Đổi thành Trích nội dung, gộp bản dịch tiếng Việt toàn bộ nguồn hiển thị; nhà cung cấp cũ dịch trong cùng final_answer, giữ trần 3 lượt và bản gốc ở Nguồn tham khảo. 256 unit backend, 10 test web và build đạt; 2 câu thật cuối cùng có đủ bản dịch, cùng kết thúc lượt 2. Chi tiết [bộ đo](chat-source-translation-evaluation.json) |
| C14 | ☑ | Nguồn tham khảo và Trích nội dung đóng/mở độc lập, mặc định thu gọn; bấm số citation mở cả danh sách và nguồn con. Kiểm tra chuột, Enter/Space, desktop/390px, câu không nguồn đạt; 10 test web và TypeScript/Vite build đạt; không gọi thêm nhà cung cấp cũ |
| C15 | ☑ | Retry lỗi tạm thời trong lượt đang lỗi, tối đa một lần dùng chung cho hai model; chờ 1 giây, giữ trần 3 lượt. Có deadline chung và log retry; không tự gửi lại toàn câu. 269 unit backend, 10 test web/build đạt; API Docker giả lập lỗi phục hồi với 2 lượt/3 HTTP và công cụ chạy một lần, không gọi Google |
| C16 | ☑ | Nhãn người hỏi Ashen One; prompt phân biệt người chơi với trợ lý Ashen Wan và giải thích nhân vật chính “chính là bạn”. 4 ca nhà cung cấp cũ thật đạt: hai câu nhân vật chính và tên trợ lý cùng 1 lượt, Uchigatana giữ 2 lượt/nguồn; 269 unit, 10 test web/build đạt. [Bộ đo](chat-ashen-one-evaluation.json) |
| C17 | ☑ | Dịch lời Fire Keeper gọi người chơi là “người”, không dùng “ngươi”, áp dụng answer/text_vi, giữ bản gốc. 40 test liên quan và Docker build đạt; lời chào gặp lần đầu đã kiểm nhà cung cấp cũ thật, đúng cả hai phần trong 2 lượt. [Bằng chứng](chat-fire-keeper-address-evaluation.json) |
| C18 | ☑ | Đo thời gian từng lượt nhà cung cấp cũ/công cụ/cache và HTTP transport gồm retry/fallback theo trace_id; API thêm http_requests. 298 unit, 15 integration Redis/PostgreSQL đạt; smoke Docker dùng 2 lượt/3 HTTP giả khi có retry. [Chi tiết](chat-performance.md) |
| C19 | ☑ | Cache đáp án đã kiểm nguồn, TTL 10 phút, xét history/cấu hình/code/CHAT_CACHE_VERSION; hit có requests=0/http_requests=0/cache_hit=true. Bypass khi đánh giá, fallback Redis lỗi, gộp miss trong tiến trình. Kiểm cache hit/đổi history/bypass/TTL đạt; backend/Redis đã nạp lại. [Bằng chứng](chat-cache-performance-evaluation.json) |
| C20 | ☑ | Cân bằng chunk giữa các section trong cùng limit; prompt ưu tiên general_information cho dịch vụ/giảng dạy/điều kiện NPC. 298 unit, 19 integration đạt; phát lại cùng công cụ phủ 1→2 nhóm với 5 chunk, chat chọn lọc 4/6→5/6 câu kết thúc lượt 2. Hai bộ search 40+46 câu giữ nguyên từng kết quả; không suy rộng độ ổn định hoặc độ trung thực toàn đáp án. [Bằng chứng](chat-section-coverage-evaluation.json) |

### 01/12/2026 — Đồng bộ nền tin nhắn Ashen One

**Chữ loading:** đổi thành `Đang nhen lửa....` đúng yêu cầu (bốn dấu chấm). TypeScript/Vite và Docker web build/nạp lại đạt; chỉ đổi chữ, giữ lửa và hiệu ứng khung.

**Đang thử theo yêu cầu:** nền khung trả lời/ô nhập/loading mờ dần cả trái, phải, trên và dưới; chỉ mask lớp nền, chữ và hoa văn giữ rõ. Có bản lưu ba file trước thay đổi để hoàn tác. TypeScript/Vite, Chrome 1440/768/390/320px (loading → đáp án, mở Trích nội dung) đạt, không tràn ngang/lỗi JavaScript. Inspector 1440/768/390px: 0 FAIL, 0 WARN. Chờ người dùng đánh giá hình thức.

**Khung loading:** đã đồng bộ hai lớp viền trên/dưới với ô nhập để tránh chồng hoa văn khi hộp thấp. Giữ icon lửa/dòng trạng thái; khi có câu trả lời trở về khung hiện có. TypeScript/Vite và Docker web build/nạp lại đạt; Chrome 1440/768/390/320px kiểm loading → response và reduced-motion đạt, không tràn ngang/lỗi JavaScript. Không gọi nhà cung cấp cũ.

**Đã chốt:** người dùng chấp nhận khung Ashen One kiểu băng nhận vật phẩm DS3 ngày 01/12/2026 (hai nét ngang mờ, nền trong suốt, bỏ viền dọc). Có bản lưu CSS trước thay đổi. TypeScript/Vite build, Chrome 1440/768/390/320px (câu hỏi thường/dài/xuống dòng/chuỗi liền) đạt; không tràn ngang/lỗi JavaScript. Inspector 1440/768/390px trên bản build: 0 FAIL, 0 WARN. Các dòng dưới ghi các bước trước đó.

| Trạng thái | Đồng bộ hiệu ứng tiêu đề nguồn |
|---|---|
| ☑ | Trích nội dung và Nguồn tham khảo cùng ánh vàng DS3 khi hover/focus; chế độ giảm chuyển động dùng ánh tĩnh. TypeScript/Vite và Docker web build/nạp lại đạt; Chrome 1440/390px kiểm hover, bàn phím, Enter/Space và giảm chuyển động đạt, không tràn ngang/lỗi JavaScript. Không gọi nhà cung cấp cũ. |

Thử nghiệm viền hoa văn nối liền bốn cạnh đã được dừng và hoàn tác theo yêu cầu người dùng. CSS hiện khớp nguyên file với bản web Docker trước thử nghiệm (SHA-256 đã đối chiếu), giữ các thay đổi trong bảng dưới; TypeScript/Vite build sau hoàn tác đạt.

| Trạng thái | Việc |
|---|---|
| ☑ | Nền khung Ashen One dùng cùng màu và biến `--panel-alpha` (60%) với khung trả lời. TypeScript/Vite build và Docker web build đạt; Chrome trên bản build ở 1440/768/390/320px xác nhận nền hai khung giống nhau, chữ giữ opacity 1 và không tràn ngang. Không gọi nhà cung cấp cũ. |
| ☑ | Đồng bộ viền hộp nhập với khung trả lời: tách góc trên/dưới thành hai lớp cao 50%, mờ về giữa, tránh chồng ảnh trong hộp thấp và giữ cỡ hoa văn. TypeScript/Vite và Docker build đạt; Chrome 1440/768/390/320px xác nhận nền đồng nhất, lớp trang trí không chồng nhau hoặc bắt chuột; không tràn ngang/lỗi JavaScript. |

### 01/12/2026 — C9: ưu tiên kết thúc ở lượt 2

Trần 3 lượt được chặn ở cấu hình và vòng lặp, vẫn cho phép kết thúc sớm. `find_entity` kèm bằng chứng/chỉ số của tối đa 3 ứng viên (ưu tiên tên khớp chính xác); `get_entity` đọc chỉ số gốc và tìm tên gần đúng khi cần. `search(read_sections=[...])` đọc một chunk mỗi nhóm cho tối đa 3 đối tượng. Agent lựa chọn ứng viên và quyết định khi nào đủ bằng chứng; server không đoán ý câu hỏi. Mỗi bảng chỉ số chỉ gửi một lần mỗi đối tượng trong từng kết quả đọc.

Đo trên cùng 8 câu C02, C11, A01, A03, A04, A06, Q01, Q02, mỗi câu một lần ở mỗi phiên bản, model và dữ liệu giữ nguyên:

| Chỉ số | Trước | Bản hiện tại |
| --- | --- | --- |
| Kết thúc trong 2 lượt | 1/8 | 7/8 |
| Cần lượt 3 | 7/8 | 1/8 |
| Tổng lượt agent | 23 | 17 |
| Trung bình lượt/câu | 2,875 | 2,125 |
| Đạt bộ kiểm tra hiện có | 6/8 | 8/8 |

Q01/Q02 đã qua phép đo này, lấy yêu cầu STR/DEX từ chỉ số gốc trong 2 lượt. A03 đã lấy đủ nguồn và dùng lượt 3; A06 kết thúc ở lượt 2. Khi section không tồn tại, `get_entity` trả overview của đúng đối tượng và báo `requested_sections_missing`, tránh nhầm section thiếu với tên sai. Tìm ngữ cảnh dùng pool rộng hơn và chỉ tính đối tượng có nhóm section đầu vào giới hạn 3. Model thay đổi lựa chọn giữa các lần chạy; A03 từng lỗi ở baseline và nhiều vòng trung gian. Không xem kết quả chọn lọc này là cam kết cho mọi câu hỏi.

239 unit test và 14 test công cụ với PostgreSQL thật đạt; Docker backend build thành công. Kiểm tra đột biến tăng trần cấu hình lên 6 làm 2 test thất bại như dự kiến, sau đó khôi phục nguyên file. Chưa chạy đủ 42 câu hoặc LLM-as-judge; bộ kiểm tra hiện tại chưa bắt lỗi ký hiệu trích dẫn chứa chunk ID và chưa chứng minh toàn bộ câu chữ được nguồn hỗ trợ. Báo cáo giữ cả các vòng trung gian: [chat-two-turn-evaluation.json](chat-two-turn-evaluation.json). Tổng đo 114 lượt agent; C02 ở vòng cuối có một lần 503 chuyển sang model dự phòng, nên HTTP request thực tế nhiều hơn số lượt và không so trực tiếp độ trễ giữa hai vòng.

### Kết quả đo (01/12/2026)

| Đo | Kết quả |
|---|---|
| Công cụ `search` dùng nguyên câu hỏi (mức sàn, không gọi nhà cung cấp cũ) | Bộ cũ: semantic 20/20, name 4/4 (variant/empty không thuộc `search`). Bộ mở rộng: rare_keyword 9/9, infusion_word 7/7, tổng 37/46 |
| `evaluate-chat`, 12 câu chọn lọc, lượt 1 | 8/12; trung bình 2,67 request/câu |
| Sau khi sửa công cụ/prompt, chạy lại 4 câu sai + 2 câu đạt | 5/6; trung bình 2,5 request/câu, tối đa 3 |
| Thử tay | "Bạn là ai?" 1 request; so sánh Claymore/Lothric Knight Sword Heavy +10 → 255 và 190, 2 request; Moonlight Greatsword → Oceiros 3 request; "Rosaria ở đâu?" trả lời đúng (trước đây báo thiếu bằng chứng) |

Sửa sau lượt đo đầu (không thêm quy tắc ở server): nhánh từ khóa ưu tiên cụm từ liền nhau rồi đủ mọi từ; `get_variant` không ghi cấp thì trả cấp thấp nhất và cao nhất; prompt dặn gọi thẳng công cụ khi tên đã đúng, không thay cấp/infusion, thiếu đúng điều được hỏi thì `status=insufficient`.

**Còn lại:**
- C26 (Coiled Sword, không có bản ghi riêng): agent tìm ra đoạn nhắc tên nhưng lightweight-model trả lời không ổn định.
- lightweight-model đôi khi thêm nhận xét ngoài dữ liệu vào phần chữ (ví dụ "Greatsword uy lực hơn"). Đoạn trích vẫn đúng nhưng câu chữ không có nguồn. Đo bằng `JUDGE=1`.
- Chưa chạy đủ 42 câu (khoảng 110 request).

---

## Kiến trúc — sửa dần

Nguyên tắc: **API → service → RAG → storage**, tầng trên chỉ gọi tầng dưới. [test_architecture.py](../backend/tests/unit/test_architecture.py) kiểm tra bằng cách đọc import, nên vi phạm mới làm test đỏ; nợ còn lại được ghi tên trong test.

| # | Trạng thái | Việc |
|---|---|---|
| K1 | ☑ | Storage PostgreSQL không import RAG: hàm chữ chuyển sang [app/text.py](../backend/app/text.py); `find_alias_candidates` nhận token, `find_named_chunks` nhận thứ tự section từ `query_intent.section_priority()`. Kết quả 86 câu đánh giá không đổi. |
| K2 | ☐ | Qdrant (`collections.py`, `vector_store.py`) import `embedding_id`/`embedding_config` từ `rag/embeddings.py`: tách cấu hình embedding ra module không phụ thuộc model. |
| K3 | ☐ | `services/chat_service.py` import schema của tầng API (`Source`, `ChatResponse`): chuyển kiểu dữ liệu dùng chung xuống tầng dưới hoặc để service tự đổi kiểu. (`rag/citations.py` đã xóa ở Phần C.) |
| K4 | ☐ | File rỗng `rag/pipeline.py`, `rag/reranker.py`: xóa, hoặc giữ đến khi có code. |
| K5 | ⊘ | Thu thập tên cho router (Phần B). Không còn áp dụng: Phần C bỏ router/planner, agent dùng `find_entity`. |

---

## Phần A — Tối ưu tra cứu

| # | Trạng thái | Việc | Cụ thể | Điều kiện hoàn thành |
|---|---|---|---|---|
| A1 | ☑ | Mở rộng bộ đánh giá | Thêm câu lỗi từ [chat-evaluation.md](chat-evaluation.md), sai chính tả/viết tắt, từ khóa hiếm, từ trùng infusion, câu nhiều bước/so sánh. Gắn nhóm từng câu, chạy baseline. | Có baseline theo nhóm |
| A2 | ☑ | Sửa nhận nhầm infusion | Chỉ coi "Dark/Fire…" là infusion khi đi kèm tên vũ khí có biến thể đó (`get_upgrade_variants`). | Ca `Karla dark sorceries` đạt; nhóm cũ không giảm |
| A3 | ☑ | Khớp tên mờ `pg_trgm` | Migration bật extension (không cần index GIN: chiều so khớp này index không hỗ trợ); chỉ dùng cho câu hỏi biến thể khi khớp chính xác thất bại; hòa điểm thì không đoán. | Nhóm sai chính tả cải thiện, nhóm khác không giảm |
| A4 | ☑ | Lọc dòng nâng cấp khỏi vector (thay cho BM25) | Chẩn đoán cho thấy lỗi từ khóa hiếm không do thiếu BM25: vector đã xếp đúng đáp án, nhưng ~22.000 dòng nâng cấp chiếm hết top rồi bị bỏ. Loại `weapons_upgrades`/`shields_upgrades` ngay trong truy vấn Qdrant (`must_not`); không index lại. | Nhóm từ khóa hiếm cải thiện, nhóm khác không giảm |
| A4b | ⊘ | BM25 (Postgres FTS) — *hoãn* | Sau A4, rare_keyword 9/9 nên chưa cần. Làm lại khi bộ đánh giá có lỗi tìm theo từ khóa mà vector không xếp đúng. Cột `tsvector` cho `chunks`, thêm làm danh sách thứ ba của RRF. | Có ca lỗi cần đến nó |
| A5 | ⊘ | Reranker — *bỏ qua theo số liệu* | Chỉ làm khi còn lỗi xếp hạng. Sau A3b, 4 câu còn lỗi đều là thiếu bằng chứng (tên đảo chữ, câu nhiều đối tượng), không phải xếp sai thứ tự — reranker chỉ sắp lại cái đã tìm được. Làm lại nếu đánh giá chat cho thấy nhà cung cấp cũ dùng nhầm bằng chứng do thứ tự. | Có ca lỗi xếp hạng |

### Kết quả theo bước

Chạy `make evaluate RETRIEVAL_CASES=retrieval_queries_extended.json`; bộ cũ (`make evaluate`) phải luôn 40/40.

| Bước | chat_regression | typo | rare_keyword | infusion_word | multi_hop | Tổng mở rộng | Bộ cũ |
|---|---|---|---|---|---|---|---|
| Baseline (A1, 30/11) | 13/13 | 5/7 | 4/5 | 4/7 | 5/8 | **31/40** | 40/40 |
| A2 — bỏ infusion giả (30/11) | 13/13 | 5/7 | 4/5 | **7/7** | 5/8 | **34/40** | 40/40 |
| A3 — khớp tên mờ (30/11) | 13/13 | **7/7** | 4/5 | 7/7 | 5/8 | **36/40** | 40/40 |
| Thêm 4 câu rare_keyword, trước A4 | 13/13 | 7/7 | 8/9 | 7/7 | 5/8 | 40/44 | 40/40 |
| A4 — lọc vector (30/11) | 13/13 | 7/7 | **9/9** | 7/7 | 5/8 | **41/44** | 40/40 |
| Thêm 2 câu typo hỏi chỉ số, trước A3b | 13/13 | 7/9 | 9/9 | 7/7 | 5/8 | 41/46 | 40/40 |
| A3b — khớp mờ cho câu hỏi chỉ số (30/11) | 13/13 | **8/9** | 9/9 | 7/7 | 5/8 | **42/46** | 40/40 |

Chi tiết: [decisions.md — A1](decisions.md#30112026--a1-bộ-đánh-giá-tra-cứu-mở-rộng-và-baseline), [A2](decisions.md#30112026--a2-không-hiểu-nhầm-từ-thường-là-infusion), [A3](decisions.md#30112026--a3-khớp-tên-gõ-sai-bằng-pg_trgm), [A4](decisions.md#30112026--a4-lọc-dòng-nâng-cấp-khỏi-vector-thay-cho-bm25), [A3b](decisions.md#30112026--a3b-khớp-tên-gõ-sai-cho-câu-hỏi-chỉ-số).

**Còn lại sau A3b (4 câu):** 1 typo đã biết, chưa sửa — `Sunset Sheild defense stats` (lỗi đảo chữ, trigram chấm `Sunset Set` cao hơn `Sunset Shield`); 3 multi_hop: hai vũ khí có cấp bị coi là mơ hồ và trả rỗng; Karla + Cornyx chỉ ra Karla; Moonlight Greatsword không kèm Oceiros. Câu multi_hop là câu nhiều đối tượng/nhiều bước — thuộc cổng sang Phần B. A5 (reranker) chưa có ca lỗi xếp hạng nào để giải quyết. File [retrieval-evaluation-extended.json](retrieval-evaluation-extended.json) luôn giữ kết quả của bước mới nhất.

**Cổng sang Phần B:** chạy lại toàn bộ bộ đánh giá. Nhóm câu nhiều bước/so sánh vẫn kém thì làm Phần B; nếu đã ổn thì dừng.

**Kết luận cổng (30/11/2026): sang Phần B.** Phần A đưa bộ mở rộng từ 31/40 lên 42/46, bộ cũ giữ 40/40. multi_hop vẫn 5/8 và cả 3 câu lỗi cần tra nhiều đối tượng hoặc nhiều bước — đúng loại agent xử lý. Ngoài ra câu xếp hạng trên toàn bộ vũ khí ("Heavy +10 nào mạnh nhất") cần tool SQL tổng hợp `rank_variants`.

---

## Phần B — Agentic RAG, đúng 1 request LLM mỗi câu (đã thay bằng Phần C)

**Ràng buộc (30/11/2026):** mỗi câu hỏi tốn **đúng 1 request nhà cung cấp cũ**, câu trả lời phải đủ chi tiết, có số khi hỏi chỉ số, có thuộc tính và có nguồn. Vì vậy **code lên kế hoạch và chạy tool, nhà cung cấp cũ chỉ viết phần giải thích**: function calling cần ít nhất 2 request (chọn tool, rồi viết đáp án) nên không dùng. Số liệu không đi qua LLM: code dựng **bảng chỉ số** thẳng từ bảng `facts`, mỗi dòng có nguồn.

### Kiến trúc

```
Câu hỏi
├── Router (rule, 0 request)            ← simple / comparison / multiple_entities / ranking / multi_step
├── Planner bằng code (0 request)       ← chạy tool B1 cho từng đối tượng/biến thể theo lý do của router
│   └── simple: pipeline tra cứu hiện tại
├── Bảng chỉ số từ facts (0 request)    ← đủ thuộc tính theo loại (vũ khí, khiên, giáp, phép, nhẫn), mỗi dòng có nguồn
├── nhà cung cấp cũ (1 request)                  ← nhận bằng chứng + bảng chỉ số, viết giải thích/so sánh có [n]
└── Validator (code, 0 request)         ← câu có số/tên không nằm trong bằng chứng thì bỏ, kèm ghi chú
```

Sơ đồ chữ chi tiết của luồng đang chạy (đã nối B5, có đánh dấu `[AGENT]`): [architecture.md — mục 0](architecture.md#0-luồng-một-câu-hỏi--đọc-nhanh).

Không làm multi-agent hay vòng lặp agent: tốn nhiều request, dữ liệu chỉ một nguồn, và mỗi lần chuyển tay dễ sai tên/biến thể. Đánh đổi: planner chỉ hiểu các dạng câu đã có rule; dạng lạ rơi về pipeline hiện tại (vẫn trả lời, kém chi tiết hơn), chi phí vẫn 1 request.

### Trạng thái Phần B

| # | Trạng thái | Việc |
|---|---|---|
| B1 | ☑ | Lớp tool — [tools.py](../backend/app/rag/agent/tools.py) |
| B2 | ☑ | Router — router.py (đã xóa) |
| B3a | ☑ | Bảng chỉ số từ facts — [stats.py](../backend/app/rag/stats.py), `get_facts()` |
| B3b | ☑ | Planner bằng code — planner.py (đã xóa); tool `related_entities`, `find_mentions` |
| B4 | ☑ | Validator — validator.py (đã xóa); B4b ☑: `drop_unsupported` bỏ câu không có nguồn thay vì thử lại |
| B5 | ☑ | Nối vào chat_service qua evidence.py (đã xóa), prompt nhận bảng chỉ số, fallback (savepoint) và trace; cờ `AGENTIC_CHAT` |
| B6 | ☑ | API thêm trường `stats` và `mode="agentic"`; frontend [StatTable.tsx](../web/src/components/StatTable.tsx) |
| B7 | ☑ | Đánh giá: `make evaluate AGENTIC=1` + thử `/api/chat` thật; bật `AGENTIC_CHAT=true` |

### B1. Lớp tool (☑ 30/11/2026)

Bọc hàm sẵn có; tham số có cấu trúc, luôn trả `chunk_id` để trích dẫn. Quy tắc an toàn nằm trong code tool, không dựa vào prompt. Chưa gọi LLM nào; chưa nối vào API.

```python
resolve_entity(name, table=None)                     # khớp đúng → tên ngắn (resolve_entities) → gần đúng (pg_trgm)
get_entity_info(name, aspect="general", table, limit) # find_named_chunks; aspect: general|lore|stats|service
list_variants(name)                                  # get_upgrade_variants, nhóm cấp theo infusion
get_variant_stats(name, level, infusion)             # không tồn tại → rỗng + cảnh báo, không thay biến thể khác
find_teachers(topic, limit)                          # find_teaching_chunks; topic: pyromancy|sorcery|miracles
search_text(query, table=None, limit)                # semantic_items (vector, đã bỏ dòng nâng cấp)
rank_variants(stat, level, infusion, table, limit)   # rank_upgrade_facts: top biến thể theo chỉ số trong danh sách cho phép
```

Kết quả tool lưu trong `EvidenceStore` phía server; bản rút gọn (tối đa 600 ký tự) kèm `chunk_id` là phần đưa vào prompt. `run_tool(ctx, name, arguments)` gọi tool theo tên; sai tên tool, thiếu/thừa tham số hoặc giá trị không hợp lệ trả `{"error": ...}`. Từ khi chọn thiết kế 1 request, planner bằng code (B3b) là bên gọi tool, không phải model. Tên nhận cả khác hoa thường (`claymore` → `Claymore`), cấp nhận `10` hoặc `+10`.

### B2. Router (rule) (☑ 30/11/2026)

`route(query, entity_names)` trả `Route(use_agent, reason)`. Câu **phức** khi có ít nhất một dấu hiệu:
- `multiple_entities`: từ 2 tên thực thể trở lên **và** có từ nối (và/and/or/hay/với/vs). Thiếu từ nối thì tên thứ hai thường chỉ là ngữ cảnh ("đưa gì cho Andre để tăng Estus Flask?").
- `comparison`: so sánh, hơn, khác nhau, nên chọn, compare, better, stronger…
- `multi_step`: rồi, sau đó, người đó, boss đó, and then, and where…
- `ranking`: mạnh nhất, cao nhất, tất cả, những vũ khí…, highest, best, top N…

Tiếng Việt khớp trên chữ **còn dấu** vì bỏ dấu thì "hơn" trùng "hồn", "rồi" trùng "rơi". `escalate(retrieval)` nâng lên agent sau pipeline cũ khi không có bằng chứng hoặc bị từ chối vì nhiều biến thể; câu biến thể không tồn tại (+99) giữ câu trả lời rỗng có cảnh báo.

Đo trên 86 câu của hai bộ đánh giá: 7/8 câu multi_hop đi agent; chỉ 1/78 câu còn lại đi agent ("Pharis's Hat **and** leather armor" — thật sự hỏi hai thứ). Bỏ sót "Karla và Cornyx…" vì tên ngắn Cornyx không được nhận khi câu đã có tên đầy đủ Karla — sửa ở phần thu thập tên khi nối router (B3).

### B3. Planner bằng code và bảng chỉ số

**B3a — bảng chỉ số (☑ 30/11/2026).** Khai báo thuộc tính hiển thị theo bảng dữ liệu (vũ khí: loại, sát thương 5 hệ, yêu cầu và scaling STR/DEX/INT/FAI, critical, weight, durability, skill…; biến thể nâng cấp: sát thương, hiệu ứng, scaling kèm %, souls; khiên thêm stability và giảm sát thương; giáp: phòng thủ, poise, kháng; phép: FP, attunement, yêu cầu). Hàm thuần `stat_rows()` dựng các dòng `{entity, table, level, infusion, attributes, source_url}` từ dòng `facts`; `get_facts(connection, keys)` (storage) lấy facts theo `(table_name, entity_id)` của bằng chứng. Scaling kèm phần trăm khi dữ liệu có (`D (40.00%)`); giá trị rỗng bị bỏ, `-` được giữ vì là dữ liệu (không scale). Khai báo cho weapons, shields, hai bảng nâng cấp, armor, rings, 4 bảng phép và bosses. Không gọi LLM.

**B3b — planner (☑ 30/11/2026).** `make_plan(ctx, query)` trả `Plan(reason, names, steps, evidence)` hoặc None (câu đơn/không tìm được gì). Theo lý do router:

| Lý do | Tool chạy (0 request) |
|---|---|
| comparison / multiple_entities | `resolve_entity` từng tên → `get_variant_stats` nếu có cấp/infusion, không thì `get_entity_info` |
| ranking | `rank_variants` (chỉ số, cấp, infusion đọc từ câu hỏi) |
| multi_step | `get_entity_info` đối tượng đầu → `related_entities` (bảng `relations`, bỏ upgrade_of/stats_of/view_of) → `find_mentions` (chunk của thực thể khác nhắc tên, ví dụ item_drops của boss) → `get_entity_info` (aspect `location` khi hỏi "ở đâu"); không có tên mà hỏi người dạy → `find_teachers` → từng người |
| simple | pipeline tra cứu hiện tại |

**Planner bổ sung, không thay pipeline.** Bằng chứng gửi nhà cung cấp cũ = bằng chứng planner + bằng chứng pipeline (`combined_evidence`, bỏ trùng). Lý do: câu "bộ giáp nào có Pharis's Hat **and** leather armor" đi planner (hai tên có từ nối) nhưng đáp án là bộ giáp mà pipeline đã tìm đúng; chỉ dùng planner thì câu này sai.

Đo bằng `check_case` trên 86 câu (pipeline một mình → pipeline + planner): bộ cũ 40/40 → 40/40; bộ mở rộng **42/46 → 45/46**, multi_hop 5/8 → **8/8**. Câu còn sai: `Sunset Sheild defense stats` (đảo chữ, đã biết). Planner chỉ chạy cho 9/86 câu, câu còn lại không thêm truy vấn nào.

### B4. Validator (code) (☑ 30/11/2026)

`validate_answer(answer, cited_ids, evidence, question, known_names)` trả `Validation(ok, problems)`:
- Phải trích dẫn ít nhất một chunk; mọi `chunk_id` trích dẫn phải có trong `EvidenceStore`.
- Mọi con số phải có trong **chunk đã trích** (không phải bất kỳ chunk nào trong kho) hoặc trong câu hỏi. Đọc được `9,5` và `10.000`/`10,000`; bỏ qua ký hiệu nguồn `[1]`.
- Tên thực thể (từ danh sách tên database, ≥ 4 ký tự) nhắc trong câu trả lời phải có trong chunk đã trích.

`problems` là lỗi cụ thể (`number_not_in_evidence: 320`). Với ràng buộc 1 request, không cho viết lại: **B4b** bỏ câu chứa số/tên không có nguồn và thêm ghi chú "một phần thông tin bị lược vì không có nguồn". Bảng chỉ số do code dựng nên không cần kiểm.

### B5. Nối vào chat và fallback (☑ 30/11/2026)

`chat_service` gọi router → planner → bảng chỉ số → `generate()` (vẫn 1 request) → validator. Prompt nhận thêm bảng chỉ số, được nhắc không chép lại toàn bộ bảng mà dẫn số quan trọng kèm [n]. Lỗi planner/tool thì dùng pipeline hiện tại; 429 → model dự phòng như hiện nay. Ghi trace (lý do router, tool đã chạy, số bằng chứng, thời gian). Cờ `agentic_chat=False` cho đến khi B7 đạt.

**Đã làm.** evidence.py (đã xóa) (tầng RAG): `gather_evidence()` chạy planner trong savepoint (lỗi SQL/tool → ghi log, dùng pipeline; transaction của request vẫn dùng được), gộp bằng chứng (tối đa 12), dựng bảng chỉ số theo `(table_name, entity_id)` (tối đa 10 dòng; câu chỉ tìm theo nghĩa thì không dựng). `build_sources()` gắn `stats` vào bằng chứng gửi nhà cung cấp cũ; prompt dặn dẫn đúng số cần thiết, không chép cả bảng. Sau request duy nhất, câu agentic đi qua `check_answer()` → `drop_unsupported()` (B4b): bỏ câu có số không nằm trong bằng chứng đã trích (gồm `stats` của nó) hoặc tên nhiều chữ không có trong đó, ghi chú vào `warnings`; bỏ hết thì trả insufficient_evidence. Chỉ kiểm tên nhiều chữ vì 131 tên một chữ trong database phần lớn là từ thường (Fire, Heavy, Souls, Strength…). `citations` tối đa 5 → 10 cho câu nhiều đối tượng. Trace planner ghi bằng `logger.info`.

**Sửa sau khi thử thật.** Câu "Claymore Heavy +10 và Lothric Knight Sword Heavy +10 cái nào mạnh hơn?" có đủ hai biến thể trong bằng chứng nhưng nhà cung cấp cũ lightweight-model báo thiếu số Claymore: hai đoạn biến thể nằm ở vị trí 6 và 12, giữa 10 đoạn thông tin chung. Planner đổi thứ tự: biến thể của mọi đối tượng trước, thông tin chung sau và chỉ 2 đoạn mỗi đối tượng khi câu nêu cấp/infusion → trả lời đúng 255 so với 190. Khi planner chạy, cảnh báo "tra từng đối tượng" của pipeline bị bỏ vì không còn đúng.

### B6. API/Frontend (☑ 30/11/2026)

Response thêm trường `stats`: `[{entity, table, level, infusion, attributes, source_url}]`; các trường cũ giữ nguyên. `mode` thêm `"agentic"` khi đi planner. Frontend hiện `stats` thành bảng dưới câu trả lời. Câu đơn cũng có bảng (hỏi "Claymore Heavy +10" nhận đủ thuộc tính, không chỉ phần nhà cung cấp cũ tóm tắt).

### B7. Đánh giá (☑ 30/11/2026)

| Chỉ số | Mục tiêu |
|---|---|
| Độ chính xác nhóm câu phức | Tăng rõ |
| Nhóm câu đơn/biến thể | Không giảm |
| Request nhà cung cấp cũ mỗi câu | **Đúng 1** cho mọi loại câu |
| Độ trễ p50/p95 | Chấp nhận được |
| Tỉ lệ fallback | Thấp |
| Câu hỏi chỉ số có bảng chỉ số kèm nguồn | 100% khi dữ liệu có facts |

Đạt hết mới bật `AGENTIC_CHAT=true`.

**Kết quả (30/11/2026).** `make evaluate AGENTIC=1` chấm đúng bằng chứng `/api/chat` gửi nhà cung cấp cũ (pipeline + planner, cắt 12):

| Đo | Pipeline một mình | Pipeline + planner |
|---|---|---|
| Bộ cũ (40 câu) | 40/40 | **40/40** (planner chạy 1 câu) |
| Bộ mở rộng (46 câu) | 42/46 | **45/46** (planner chạy 8 câu) |
| multi_hop | 5/8 | **8/8** |
| Nhóm khác của bộ mở rộng | chat_regression 13/13, typo 8/9, rare_keyword 9/9, infusion_word 7/7 | không đổi |
| Câu hỏi chỉ số có bảng chỉ số kèm nguồn | — | **16/16** câu có expected_facts/expected_fields |
| Thời gian tra cứu (CPU, chưa gồm nhà cung cấp cũ) | median 0,17–0,20 s | median 0,14–0,25 s, p95 ≤ 0,33 s |
| Request nhà cung cấp cũ mỗi câu | 1 | **1** (planner, bảng chỉ số, validator đều là code) |

Thử `/api/chat` thật (Docker, nhà cung cấp cũ thật): so sánh Claymore/Lothric Knight Sword Heavy +10 → 255 so với 190, bảng 4 dòng; "Vũ khí Heavy +10 nào mạnh nhất?" → top 5, đầu là Great Mace 320; chuỗi Moonlight Greatsword → Soul of Consumed Oceiros → Consumed King's Garden; câu đơn "Claymore sát thương bao nhiêu?" → +0 và +10 kèm bảng. Giao diện web hiện bảng dưới câu trả lời, không lỗi console. Câu còn sai: `Sunset Sheild defense stats` (đảo chữ, đã biết). Chưa chạy `make evaluate-chat` cả bộ (tốn hạn mức): nên chạy khi có hạn mức để đo phần chữ nhà cung cấp cũ và tỉ lệ câu bị validator lược. Bộ chat đã có thêm 6 câu nhóm `agentic` (A01–A06: so sánh, xếp hạng, nhiều bước, người dạy → vị trí); kiểm ở bước tra cứu (không gọi nhà cung cấp cũ) cả 6 đều có đủ đối tượng, đủ số và bảng chỉ số khi cần.

### File dự kiến

```
backend/app/rag/agent/{tools,router,validator}.py   # đã có
backend/app/rag/stats.py                            # B3a: thuộc tính theo loại, dựng bảng chỉ số
backend/app/rag/agent/planner.py                    # B3b
backend/app/rag/evidence.py                         # B5: gather_evidence, check_answer
backend/app/services/chat_service.py                # B5: nối router, planner, bảng chỉ số
backend/app/rag/prompts/answer.md                   # B5: nhận bảng chỉ số
backend/app/api/schemas/chat.py                     # B6: trường stats, mode "agentic"
backend/scripts/evaluate.py --agentic               # B7
web/src/components/StatTable.tsx                    # B6
```

Thứ tự: B1, B2, B4 → B3a → B3b → B4b → B5 → B6 → B7 — **đã xong toàn bộ Phần B (30/11/2026)**.

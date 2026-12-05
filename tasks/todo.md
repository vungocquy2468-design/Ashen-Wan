# Công việc: Ảnh có nguồn trong câu trả lời

**Git mới nhất — 05/12/2026:** SDK ở commit `8eb10bd`, kế hoạch/lịch sử ở `a5166af`; đã fast-forward vào `develop` từ `5ac4439` đến `a5166af`, không xung đột, xóa nhánh local `codex/openai-sdk` bằng `-d` sau khi kiểm đã gộp đủ. Local chỉ còn develop/main. Chưa push; các dòng chưa commit bên dưới là trạng thái lịch sử trước thao tác này.

## SDK OpenAI chính thức — 05/12/2026

- [x] Đọc docs/PyPI, xác nhận Python 3.13.5 tương thích SDK 3.63.0; baseline 493 unit, bốn ca SDK đỏ trước sửa.
- [x] Chuyển transport sang SDK, pin dependency, tắt retry SDK, giữ raw output; 497 unit và pip check đạt, mutation bật retry SDK bị ba test bắt.
- [x] Build/recreate image cuối, 12 ca API/SDK thật/HTTP giả đạt (24 HTTP giả/0 thật); health qua web ok, pin OpenTelemetry API 1.45.2 tương thích FastAPI.
- [x] Đồng bộ hướng dẫn/roadmap/decisions/lịch sử; 70 file source/prompt runtime khớp host, prompt/tool/.env giữ nguyên; chưa commit/push.


## Kế hoạch đề xuất — Google OAuth V1 (04/12/2026)

Theo [thiết kế](../docs/oauth-login-plan.md); Google trước, localhost trước, Discord hoãn. Đã triển khai 05/12 theo phạm vi người dùng chốt; [báo cáo](../docs/google-login.md). Các dòng dự kiến giữ làm lịch sử; trạng thái kiểm ở cập nhật dưới đây. Mỗi bước gồm test phù hợp, không gọi LLM để kiểm auth.

- [x] G1: Cấu hình Google và callback cố định. Nghiệm thu: secret chỉ server; scope không email; sai cấu hình bị chặn. Kiểm: unit config và xem bundle không có secret. Phụ thuộc: không. Dự kiến: config, requirements, .env.example, test config (4 file).
G1 hoàn tất 05/12: Settings/Compose + placeholder, config test đạt; người dùng xác nhận đã thay secret local chưa gửi chat. Không sửa .env trong đợt code auth.

- [x] G2: Kho users/sessions dùng transaction ghi ngắn. Nghiệm thu: schema hiện có được tái sử dụng; chỉ băm token; hết hạn/thu hồi hoạt động; role cũ được giữ. Kiểm: unit token và integration PostgreSQL bằng rollback. Phụ thuộc G1. Dự kiến: repository auth, transaction dependency, unit, integration (4 file).
- [x] G3: Google Authorization Code/OIDC. Nghiệm thu: state gắn browser dùng một lần; token được xác thực đầy đủ; không lưu email/payload/provider tokens. Kiểm: HTTP mock Google, callback sai/lặp/từ chối và upsert đồng thời. Phụ thuộc G2. Dự kiến: service auth, routes auth, router, unit auth, integration auth (5 file).
- [x] Mốc sau G1–G3: test backend đạt, thử API với Google giả, cookie/DB/log không lộ thông tin xác thực; chưa gọi OpenAI.
- [x] G4 (phạm vi đăng nhập): me/logout, 401/403, Origin/CSRF, revoke DB + cookie và đọc role DB đã có/đã kiểm. Helper cho API admin và lệnh nâng admin chuyển sang đợt quản trị sau theo yêu cầu; không coi chúng đã được triển khai.
- [x] G5: Nối nút Google trên web. Nghiệm thu: login/reload/logout hoạt động; Discord còn khóa; không có token trong localStorage. Kiểm: web test/build, browser localhost và một login Google thật khi có credentials. Phụ thuộc G4. Dự kiến: màn login, API client auth, sidebar, auth state, test web (5 file; tách nhỏ nếu cấu trúc thực tế cần thêm).
- [x] G6: Đồng bộ tài liệu và kiểm trước công khai. Nghiệm thu: tài liệu/cấu hình đúng với code, secret ngoài Git, test phù hợp đạt; ghi rõ quota/anonymous chat còn thiếu nếu chưa làm. Kiểm: backend unit/integration, web build/test, browser luồng đăng nhập; không gọi chat thật chỉ để test auth. Phụ thuộc G5. Dự kiến: architecture, code-guide, frontend, roadmap, decisions (5 file; bản ghi phiên cập nhật riêng).
- [x] Mốc Google V1: người dùng tự đặt credentials local, login/logout thật đạt; vẫn chưa triển khai Internet. Quota/hàng chờ và chặn ngân sách là công việc tiếp theo trước mở chat công khai, không được coi đăng nhập là đã bảo vệ chi phí.

## Phạm vi quản trị đã chốt — sau đăng nhập Google

Theo bảng bảy quyền trong [thiết kế](../docs/oauth-login-plan.md), đã bổ sung chat trong hạn mức cho cả hai vai trò và quyền chỉnh hạn mức cho admin. Chưa triển khai.

- [x] A0 (05/12): cấp/thu hồi admin theo `ADMIN_DISCORD_IDS`, helper get_current_user/require_admin, không tin role DB/client; 596 unit/16 integration và runtime tài khoản cấu hình đạt. [Chi tiết](../docs/discord-admin.md). Thay phương án nâng role DB thủ công của G4 ban đầu; A1–A6 vẫn chưa triển khai.

- [ ] A1: Thông tin của mình và danh sách tài khoản cho admin. Kiểm: user không đọc được danh sách hoặc hồ sơ người khác; admin chỉ nhận trường được phép.
- [ ] A2: Thống kê câu hỏi/token/chi phí theo user_id. Kiểm: user chỉ đọc số liệu của mình nếu có; admin xem toàn hệ thống; đối chiếu usage, cache/retry/restart và ghi rõ chi phí ước tính khi chưa đối soát.
- [ ] A3: Khóa chat và thu hồi phiên. Kiểm: khóa vẫn có hiệu lực sau đăng nhập lại; thu hồi làm phiên cũ mất hiệu lực; chỉ admin được thao tác với người khác, có CSRF và sự kiện quản trị; user vẫn tự logout. Cần migration mới cho trạng thái khóa.
- [ ] A4: Lỗi vận hành đã lọc. Kiểm: user bị chặn; admin không thấy email, token, cookie, OAuth code/state hoặc secret và không mặc nhiên có quyền xem nội dung hội thoại riêng.

- [ ] A5: Chat trong hạn mức được cấp. Kiểm: cả user/admin đều bị chặn khi hết hạn mức; kiểm server và cập nhật bộ đếm nguyên tử để request đồng thời không vượt hạn mức, không tin giá trị client gửi.
- [ ] A6: Admin điều chỉnh hạn mức tài khoản. Kiểm: user bị từ chối kể cả gọi API trực tiếp; admin thay đổi hợp lệ được lưu và áp dụng ở server, có CSRF và sự kiện quản trị; không tự vượt ngân sách chung toàn hệ thống.

Đây là phạm vi và ca nghiệm thu; chia task triển khai nhỏ sau khi Google V1 chạy được. Admin chỉnh hạn mức tài khoản qua API được kiểm quyền; ngân sách chung tiếp tục do cấu hình server kiểm soát.

**Trạng thái Git mới nhất (04/12):** theo yêu cầu người dùng, đã commit code afdb41c và tài liệu 65d6af2, fast-forward vào develop và xóa hai nhánh tính năng bằng -d; local chỉ còn develop/main. Các dòng chưa commit ở nhật ký bên dưới mô tả thời điểm trước yêu cầu gộp. Chưa push.

## Yêu cầu tiếp theo — Bắt đầu lại đúng một lần (04/12/2026)

- [x] Làm rõ với người dùng: thiếu thông tin/nguồn thì chạy lại từ lượt 1 một lần, thay ngân sách toàn câu thành tối đa sáu lượt; mỗi lần vẫn tối đa ba lượt.
- [x] Kiểm đỏ trước sửa; thêm context mới, kiểm nguồn/nội dung và thông báo cố định sau thất bại lần hai; direct/clarify/lỗi API không chạy lại.
- [x] Cộng requests/steps/agent_rounds/agent_attempts và token/HTTP đúng; chỉ cache đáp án cuối hợp lệ.
- [x] 493 unit backend, 13 web test/build; build/nạp lại backend/web. Giữ nguyên hai prompt và mô tả công cụ, cập nhật hướng dẫn/API/tiến độ.

[Hợp đồng](../docs/chat-restart.md), [kiểm chứng](../docs/chat-restart-evaluation.json). Không commit/push.

## Công việc hiện tại — OpenAI (04/12/2026)

- [x] Test đỏ cho Responses, strict schema, giữ nguyên prompt, replay reasoning/tool output, token usage và lỗi/retry an toàn.
- [x] Chuyển code/config/Compose và key `.env`; giữ trần ba lượt, API/nguồn/bản dịch/cache/ảnh.
- [x] Unit/integration/build/runtime và kiểm hash prompt; không lộ secret. 474 unit/29 integration, chín ca Docker mock và một câu thật đạt.
- [x] Tài liệu, roadmap/decisions và lịch sử phiên; không commit/push.
- [x] Theo yêu cầu tiếp theo, dọn dấu vết provider trước đây khỏi workspace và runtime hiện tại; tên file/hướng dẫn/báo cáo/cache dùng nhãn trung tính, giữ số liệu và prompt. 474 unit/13 web test/build đạt; backend/web đã nạp lại. Giữ lịch sử Git.

Các mục ảnh dưới đây là lịch sử công việc trước, không yêu cầu phê duyệt lại các bước đã được người dùng cho phép trong migration OpenAI.

Nhánh: `codex/answer-images`. Bước 1–7 hoàn tất phần ảnh nhận diện/khảo sát; ảnh vị trí chưa triển khai do nguồn chưa xác minh. [Plan](plan.md), [hợp đồng](../docs/answer-images.md), [kết quả bước 7](../docs/image-catalog.md). **Hỏi người dùng sau mỗi bước trước khi tiếp tục; không commit khi chưa được yêu cầu.**

## 1. Chốt hợp đồng ảnh

- [x] Định nghĩa manifest và trường images bổ sung tương thích response cũ; khóa nối dùng entity/canonical/parent.
- [x] Định nghĩa ca kiểm: đúng ảnh, thiếu ảnh, nguồn bị loại, hai nguồn cùng thực thể và hai thực thể khác nhau; đủ 14 ca trong hợp đồng.

Kiểm chứng: đối chiếu Source/ChatResponse, check_answer, cache và kiểu dữ liệu web; không chạy model.
Phụ thuộc: không. Phạm vi nhỏ, tài liệu hợp đồng và schema dự kiến (1–3 file).

Kết quả 02/12/2026: chốt tài liệu hợp đồng, kiểm sáu khóa thực thể chuẩn và view tương ứng với CSV; không đổi schema runtime. Chờ người dùng đồng ý bước 2.

## 2. Thu và duyệt ảnh Estus Shard

- [x] Công cụ thu ảnh chỉ dùng trang nguồn có trong dataset; lọc ảnh trang trí, kiểm URL/file và ghi kết quả có thể chạy lại.
- [x] Có một ảnh nhận diện đã duyệt, tên/nguồn/ghi công/hash đầy đủ; không sửa CSV nguồn.

Kiểm chứng: xem ảnh thật, mở trang nguồn và kiểm manifest/file/hash; HTTP giả cho lỗi tải/redirect/định dạng nếu triển khai downloader.
Phụ thuộc: 1. File dự kiến: script thu ảnh, manifest, ảnh và tài liệu nguồn (3–5 file).

Kết quả 02/12/2026: [ảnh và manifest](../data/media/README.md), collector list/download/approve; 34 test collector và toàn bộ 332 unit đạt, không skip ở bản cuối. Validate-only CSV nguồn đạt, không gọi nhà cung cấp cũ. Chờ người dùng đồng ý bước 3.

## Mốc: Dữ liệu thử nghiệm

- [x] Manifest nối đúng bản ghi Estus Shard, ảnh đúng và CSV cũ nguyên vẹn (validate-only khớp hash/quan hệ/số lượng).

## 3. Nạp và phục vụ ảnh local

- [x] Migration/import ảnh kiểm khóa ngoại, idempotency và ảnh chưa duyệt; truy được canonical/parent.
- [x] Endpoint media chỉ phục vụ file đã đăng ký, thiếu file trả kết quả phù hợp; kho ảnh có trong Docker runtime.

Kiểm chứng: test import/truy vấn với PostgreSQL và test endpoint file/ID không tồn tại/đường dẫn không hợp lệ; kiểm ảnh qua Docker.
Phụ thuộc: 2. File dự kiến: migration, module lưu ảnh, importer, route media và Compose (khoảng 5 file, tách tiếp nếu vượt).

Kết quả 02/12/2026: 366 unit/9 integration đạt; một dòng ảnh thật, import hai lần không trùng, FK/canonical/parent/chu kỳ đúng, migration round-trip test riêng. API qua backend/proxy đúng byte/hash/200/304/404/422; mount ro, source hash khớp. Tăng cache version và nạp lại riêng backend. [Báo cáo](../docs/media-storage-evaluation.json). Chờ đồng ý bước 4; chưa tick các phần chat/gallery.

## 4. Gắn ảnh vào response đã kiểm nguồn

- [x] images chỉ chứa ảnh đã duyệt của thực thể thuộc nguồn hợp lệ; không lặp ảnh theo chunk và không tự nhận URL model.
- [x] Câu không nguồn/thiếu ảnh vẫn hoạt động; response cũ và cache cũ có images rỗng hợp lệ.
- [x] Cache hit giữ ảnh, không gọi lại agent; tăng phiên bản khi dữ liệu ảnh đổi.

Kiểm chứng: unit service/schema/cache với dữ liệu giả; trường hợp hai thực thể, nguồn bị loại và biến thể; không tăng số lần gọi agent trong test.
Phụ thuộc: 3. File dự kiến: schema ảnh/chat, service ảnh/chat và test liên quan (tách thành các phần tối đa 5 file khi triển khai).

Kết quả 02/12/2026: 394 unit/10 integration đạt; smoke Docker model giả lập, DB/Redis thật có ảnh Estus Shard trong response, cache hit giữ ảnh và 0 lượt/0 HTTP. Không đổi ngân sách/công cụ hoặc gọi Google. Backend đã nạp lại; chưa làm gallery. [Báo cáo](../docs/chat-images-evaluation.json). Chờ đồng ý bước 5.

## 5. Hiển thị toàn luồng Estus Shard

- [x] Web đọc images tương thích response cũ, hiển thị đúng ảnh/chú thích/nguồn; thiếu/hỏng ảnh không phá câu trả lời.
- [x] Phóng to/đóng bằng chuột và bàn phím, focus hợp lý; không tràn ở 320/390/768/1440px.
- [x] Ảnh thật trong Docker khớp manifest và response; ghi kết quả end-to-end trước khi mở rộng.

Kiểm chứng: npm test, npm run build và browser trên bản production; phần ghép ảnh có thể kiểm bằng response đã lưu để không tốn nhà cung cấp cũ. Câu nhà cung cấp cũ thật có quota phải thông báo dự kiến trước khi chạy nhiều.
Phụ thuộc: 4. File dự kiến: kiểu API, parser, component ảnh mới, MessageList và style (khoảng 5 file).

Kết quả 02/12/2026: 13 test web/build đạt; browser production preview và Docker 4 bề rộng đạt, không lỗi console. Metadata Estus thật từ bước 4, media thật đúng hash/17.296 byte; response chat được giả lập, không gọi nhà cung cấp cũ. Kiểm thêm ảnh lỗi/response cũ và xem thêm bằng 6 ID giả. Web Docker đã nạp lại. [Báo cáo](../docs/chat-gallery-evaluation.json). Dừng trước bước 6.

## Mốc: Một đối tượng chạy hoàn chỉnh

- [x] Estus Shard có đúng ảnh sau câu trả lời, nguồn và cache đúng; không thêm lượt nhà cung cấp cũ do gắn ảnh (backend/cache đã kiểm bước 4, UI fixture + media thật đã kiểm bước 5; chưa đo model thật).

## 6. Mở rộng sáu đối tượng và kiểm hồi quy

- [x] Đủ Farron Coal, Sage's Coal, Giant's Coal, Profaned Coal, Estus Shard và Undead Bone Shard; duyệt từng ảnh và nguồn.
- [x] Câu nhiều đối tượng có đúng các ảnh, khử lặp và xem thêm; câu không liên quan không kèm ảnh thử nghiệm.
- [x] Đo kích thước/tốc độ tải, kiểm cache phiên bản mới; cập nhật tài liệu và lịch sử với bằng chứng thực tế.

Kiểm chứng: bộ ca backend/web liên quan, browser mobile/desktop, Docker; tách kiểm ánh xạ xác định khỏi kiểm model thật. Nếu gọi nhà cung cấp cũ thật, lưu riêng agent_rounds/http_requests, không suy ra quota từ số lượt.
Phụ thuộc: 5. Phạm vi theo lô dữ liệu nhỏ; tài liệu dự kiến data/README, API/frontend/architecture, roadmap/decisions và lịch sử, cập nhật theo từng phần.

Kết quả 02/12/2026: thêm năm file JPEG, sáu approved/166.336 byte; nhập hai lần không trùng, CSV nguồn và số dòng game giữ nguyên. 400 unit/11 integration PostgreSQL+Redis, web 13 test/build đạt. Runtime API/DB/Redis/file thật với model giả lập kiểm 14 ca và 6 alias: từng ảnh đúng nguồn, bốn Coal 2 lượt, sáu đối tượng 3 lượt, khử lặp/loại citation/Claymore/cache miss-hit-bypass đạt. Cache version đã tăng, backend tạo lại. Browser production preview/Docker ở bốn bề rộng kiểm 4→6→4, chỉ tải bốn ảnh trước xem thêm, phóng to/focus và không lỗi console. 0 HTTP Google, không đổi logic ứng dụng hoặc commit. [Báo cáo](../docs/answer-images-six-evaluation.json). Dừng trước bước 7.

## Mốc: Bộ thử nghiệm hoàn tất

- [x] Đúng ảnh/nguồn cho sáu đối tượng, không lỗi khi thiếu ảnh, trần 3 lượt giữ nguyên (đường xác định/fixture model đã kiểm; chưa đo model thật).

## 7. Mở rộng danh mục và ảnh vị trí

- [x] Mở rộng ảnh nhận diện đến toàn bộ tám nhóm theo lựa chọn người dùng, có báo cáo đủ/thiếu/lỗi và khả năng chạy lại.
- [x] Khảo sát điều kiện nguồn ảnh vị trí/bản đồ; chưa có nguồn xác minh nên chưa triển khai. Khi có nguồn, cần hợp đồng chunk/section/địa điểm và kiểm chú thích riêng.

Kiểm chứng: lấy mẫu thủ công từng nhóm, kiểm liên kết thực thể và ảnh vị trí thật; đo hồi quy trước/sau từng đợt.
Phụ thuộc: 6. Ước lượng sau khi khảo sát nguồn ảnh, không cào toàn kho trong lượt lập kế hoạch.

Kết quả 02/12/2026: khảo sát đủ 1.211 đích, 1.204 có ảnh approved; 1.339 ánh xạ (1.338 approved, một rejected), 1.280 file approved/130.916.662 byte. Đã xem 1.333 ảnh mới qua 28 bảng ảnh, giữ nguyên sáu ảnh cũ; bảy ngoại lệ ghi trong [coverage](../docs/image-catalog.md). Nhập hai lần không trùng, 49 CSV và số dòng game giữ nguyên; cache version mới/backend đã nạp lại. 415 unit/11 integration, web 13 test/build; runtime 16 ca/10 alias, tám nhóm chín ảnh tối đa ba lượt, cache hit 0/0; browser hai môi trường/bốn bề rộng kiểm 4→9→4. Không gọi Google hoặc commit. Khảo sát chín trang nguồn chưa xác minh được ảnh vị trí nhặt, bản đồ ngoài host còn chưa kiểm; không gắn ảnh phong cảnh làm vị trí. [Báo cáo](../docs/image-catalog-evaluation.json).

## Bổ sung: Toàn bộ nhóm ngoài tám ô và Fire Keeper — 03/12/2026

- [x] Khảo sát toàn bộ 371 đích/15 bảng ngoài tám ô theo xác nhận người dùng.
- [x] Bổ sung parser có phạm vi và kiểm ranh giới; xem tám sheet, duyệt 391 ánh xạ cho 246 đích; ghi rõ 125 đích thiếu ảnh.
- [x] Import PostgreSQL hai lần không trùng; giữ nguyên 1.339 ánh xạ cũ, 49 CSV và bốn bảng kiến thức.
- [x] Đổi cache version, build/tạo lại backend; kiểm API/media/cache và browser với dữ liệu mới.
- [x] Đổi quy ước Fire Keeper tự xưng tôi/của tôi, gọi người chơi người/của người cho answer/text_vi, giữ text/quote Anh; kiểm payload runtime bằng HTTP giả lập.

Kết quả: tổng 1.450/1.582 đích có ảnh; 1.729 approved/một rejected/không pending, 1.612 file riêng/297.412.112 byte. 455 unit/11 integration, 24 ca runtime model HTTP giả lập/0 Google HTTP, browser Docker 1440/390px 4→10→4 đạt. Không sửa frontend hoặc chạy lại web unit/build. [Coverage/đích thiếu](../docs/image-catalog.md), [báo cáo](../docs/extra-image-catalog-evaluation.json). Chưa đo chất lượng dịch bằng nhà cung cấp cũ thật; ảnh vị trí nhặt/bản đồ và bước 2 xử lý đầu ra 502 chưa triển khai. Không stage/commit/push.

## UI: hiện toàn bộ ảnh — 03/12/2026

- [x] Bỏ state/nút Xem thêm/Thu gọn, map toàn bộ ảnh của response; xóa CSS nút không còn dùng.
- [x] Kiểm red trước sửa 4≠10, sau sửa 13 web test/build và browser production preview/Docker ở 320/390/768/1024/1440px; nguồn/phóng to/focus/không tràn/console đạt.
- [x] Nạp lại web Docker, giữ backend/data/cache/model và trần ba lượt.

Đã commit UI 6cf04a7 và lịch sử c9d5c6e, fast-forward vào develop; đã xóa nhánh codex/show-all-answer-images, chỉ giữ main/develop local. Chưa push; không gọi nhà cung cấp cũ. [Bằng chứng](../docs/all-answer-images-evaluation.json).

## Kết quả Google V1 — 05/12/2026

Đã build/recreate backend/web Docker, dùng nguyên users/sessions, migration head, me khách 401 và login 303 đúng Google/callback/PKCE/scope không email. Browser giả lập với DB/Redis thật kiểm login/reload/logout và 390px; user xác nhận luồng Google thật trên Edge đạt. Web 18 test/build, dependency check đạt; [số kiểm backend, giới hạn và toàn bộ file](../docs/google-login.md). Không gọi OpenAI thật, không bật billing, không commit/push. Admin/quota/usage/khóa chat vẫn chưa làm; guest chat còn mở và có thể tốn OpenAI khi gửi câu hỏi thật.


## Bổ sung Discord — 05/12/2026

- [x] Settings/Compose/placeholder Discord, callback localhost cố định.
- [x] Authorization Code/PKCE S256 identify, issuer/state/browser/provider kiểm server.
- [x] Upsert provider+ID, cùng session SHA-256/HttpOnly/me/logout; không email hoặc tự liên kết Google.
- [x] Mở nút Discord theo config; nhãn tài khoản chung, giữ Google/guest/DS3 UI.
- [x] 575 unit + 13 integration, 19 web/build, browser desktop/390px và user xác nhận Discord thật/reload/logout.
- [ ] Quota/admin/usage/hàng chờ, production, commit/gộp/push theo yêu cầu tiếp theo.

[Báo cáo, giới hạn và toàn bộ file thay đổi](../docs/discord-login.md). Không gọi OpenAI thật hoặc mua tài nguyên trong triển khai auth.

## Bảng tài khoản từ bánh răng — 05/12/2026

- [x] Chân thanh bên có nút Cài đặt tài khoản mở bảng phía trên; khách/user/admin, tên dài, busy/error đúng trạng thái.
- [x] Click ngoài/blur/Escape đóng, Enter/Space mở, focus và vòng Tab điện thoại đúng; đăng nhập/đăng xuất dùng callback hiện có.
- [x] 19 web test + typecheck/build, browser Docker/fixture desktop/390/320px đạt; web Docker đã nạp lại, không gọi model trả phí.
- [x] Ghi file thay đổi/kiểm chứng vào [tài liệu frontend](../docs/frontend.md#bảng-tài-khoản-từ-nút-cài-đặt--05122026) và lịch sử cùng cuộc trò chuyện; chưa commit/push.

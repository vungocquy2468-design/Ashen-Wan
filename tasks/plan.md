# Kế hoạch: Ảnh có nguồn trong câu trả lời

**Cập nhật admin — 05/12/2026:** triển khai một luồng cấp quyền theo `ADMIN_DISCORD_IDS`: kiểm cấu hình → đọc provider/ID từ kho phiên → role hiệu lực → helper 401/403/503 → `/me`/UI hiện có. Không đổi schema hoặc xây trang quản trị. TDD, 596 unit/16 integration và runtime Docker đạt; [thiết kế và kiểm chứng](../docs/discord-admin.md). Các kế hoạch bên dưới là lịch sử.

**Git mới nhất — 05/12/2026:** SDK ở commit `8eb10bd`, kế hoạch/lịch sử ở `a5166af`; đã fast-forward vào `develop` từ `5ac4439` đến `a5166af`, không xung đột, xóa nhánh local `codex/openai-sdk` bằng `-d` sau khi kiểm đã gộp đủ. Local chỉ còn develop/main. Chưa push; các dòng chưa commit bên dưới là trạng thái lịch sử trước thao tác này.

## Yêu cầu hiện tại — SDK OpenAI chính thức (05/12/2026)

Hoàn tất: 497 unit/pip check đạt; image cuối đã build/recreate, 12 ca runtime với 24 HTTP giả/0 thật đạt; 70 file source/prompt khớp host, .env/prompt/tool nguyên hash. Pin OpenTelemetry API 1.45.2 để tránh lỗi signature 1.46.0 khi build mới. [Báo cáo](../docs/openai-sdk-evaluation.json). Chưa commit/push.

Người dùng yêu cầu triển khai `from openai import OpenAI`. Nhánh `codex/openai-sdk`; giữ mọi thay đổi OAuth/tài liệu có sẵn. Chỉ thay transport/dependency, không triển khai OAuth/quota/admin trong yêu cầu này. Giữ model Luna/low, token, prompt/schema/công cụ, ba lượt/run và một restart khi thiếu bằng chứng. Tắt retry SDK để giữ retry/deadline/telemetry của dự án.

1. Kiểm phiên bản PyPI/docs và viết test SDK với HTTP giả trước sửa; baseline 493 unit.
2. Pin openai 3.63.0/HTTPX2 2.16.0; gọi Responses SDK và giữ raw JSON cho replay/kiểm nguồn; chuyển các fixture HTTP sang HTTPX2, giữ nguyên assertion nghiệp vụ.
3. Kiểm unit, mutation retry, dependency; build/recreate backend rồi kiểm API/runtime với SDK thật và HTTP model giả, không gọi OpenAI trả phí.
4. Đồng bộ tài liệu, roadmap/decisions/lịch sử và giữ credentials/prompt/tool nguyên hash. Không tự commit/push.


## Kế hoạch mới — Google OAuth trên localhost (04/12/2026)

Chuẩn bị 05/12: đã điền hai biến credentials vào .env local theo yêu cầu và thêm placeholder rỗng trong .env.example. Chưa nối Settings/Compose hoặc triển khai auth; secret đã chia sẻ cần thay trước khi dùng thật. Không gọi API.

Quyền quản trị đã chốt: thông tin của mình; admin xem danh sách tài khoản, thống kê toàn hệ thống, khóa chat/thu hồi phiên và lỗi đã lọc. User chỉ xem thống kê của mình nếu có. Cả user/admin được chat trong hạn mức; admin được điều chỉnh hạn mức sử dụng của tài khoản, backend vẫn chặn ngân sách chung. Chi tiết ở bảng quyền trong thiết kế; triển khai sau đăng nhập Google.

Người dùng yêu cầu lập kế hoạch/lời khuyên, sau đó chốt Google trước, Discord để sau; chưa có VPS. [Thiết kế và chi phí](../docs/oauth-login-plan.md). Hai bảng users/sessions đã tồn tại; tiếp tục OAuth/cookie, không tạo lại bảng. Cookie giữ token ngẫu nhiên, PostgreSQL giữ SHA-256; không lưu email, role chỉ user/admin. Đây là kế hoạch đề xuất, chưa triển khai; giữ nguyên lịch sử công việc bên dưới.

**Trạng thái Git mới nhất (04/12):** theo yêu cầu người dùng, đã commit code afdb41c và tài liệu 65d6af2, fast-forward vào develop và xóa hai nhánh tính năng bằng -d; local chỉ còn develop/main. Các dòng chưa commit ở nhật ký bên dưới mô tả thời điểm trước yêu cầu gộp. Chưa push.

## Yêu cầu tiếp theo — Bắt đầu lại khi thiếu thông tin/nguồn (04/12/2026)

Người dùng đã làm rõ: bắt đầu lại từ lượt 1 đúng một lần. Mỗi lần chạy giữ ba lượt, tổng tối đa sáu lượt/câu; cập nhật quy tắc local theo yêu cầu mới, giữ nguyên prompt/mô tả công cụ. Làm theo test-driven-development: kiểm đỏ trước, thêm vòng tối đa hai lần chạy ở service, chặn nội dung chưa xác minh và cộng số đo, kiểm unit/API/cache/runtime rồi cập nhật tài liệu. Chào hỏi/clarify và lỗi API không kích hoạt bắt đầu lại. [Hợp đồng](../docs/chat-restart.md), [kiểm chứng](../docs/chat-restart-evaluation.json).

## Công việc hiện tại — chuyển OpenAI (04/12/2026)

Yêu cầu mới: thay toàn bộ đường gọi nhà cung cấp cũ bằng OpenAI Responses (`gpt-6-luna`), lưu key trong `.env` bị ignore; giữ nguyên byte của prompt và nội dung các mô tả công cụ. Không mở rộng sang OAuth/quota/hàng chờ. Bảng chi phí người dùng dẫn là ước tính, không phải số đo/cam kết.

1. Viết test transport/schema OpenAI và kiểm đỏ; giữ các kiểm nguồn, bản dịch, cache, giới hạn ba lượt và lỗi an toàn.
2. Chuyển transport/config/Compose/loop sang Responses native, strict schema; tối đa một retry HTTP trong cùng lượt, không model dự phòng nhà cung cấp cũ hoặc lượt sửa sau final_answer. Giữ API response tương thích.
3. Chạy unit và integration phù hợp; build/tạo lại backend, kiểm runtime với HTTP giả và một số câu thật có giới hạn. Đối chiếu hash prompt, giữ key ngoài diff/log.
4. Cập nhật tài liệu hiện hành, roadmap/decisions/lịch sử; báo kết quả và giới hạn kiểm chứng. Không commit/push hoặc gộp nhánh trong yêu cầu này.

Nhánh `codex/openai-provider`; giữ các thay đổi lịch sử có sẵn. Các mục ảnh bên dưới là công việc cũ, không bị thay bởi kế hoạch chuyển provider.

Kết quả: hoàn tất bốn bước, 474 unit/29 integration/chín ca Docker mock và một câu thật đạt; key Git ignore, hai prompt cùng mọi mô tả công cụ giữ nguyên. Backend đã nạp lại, chưa commit/push. [Chi tiết](../docs/openai-migration.md).

Yêu cầu tiếp theo 04/12: dọn tên provider trước đây trong code/test/comment, hướng dẫn, tên file và nhãn tài liệu/báo cáo/cache local. Giữ số liệu lịch sử, prompt, CSV game và lịch sử commit; không biến phép đo trước đây thành kết quả OpenAI. 474 unit/13 web test/build đạt, build/nạp lại backend và web; [kiểm chứng dọn workspace](../docs/provider-cleanup-evaluation.json).

Lập ngày 02/12, cập nhật 03/12/2026. Nhánh: `codex/answer-images`. Bước 1–7 và đợt bổ sung ngoài tám ô đã xong phần thu/duyệt/báo cáo: khảo sát 1.582 đích trong 24 bảng gốc, 1.450 có ảnh đã duyệt. Riêng đợt mới 246/371 đích có ảnh, 125 thiếu cùng bảy ngoại lệ cũ được ghi rõ. Có thu/duyệt theo lô, báo cáo và chạy tiếp; ảnh vị trí nhặt chưa có nguồn xác minh. [Hợp đồng](../docs/answer-images.md), [danh mục](../docs/image-catalog.md), [kiểm chứng mới](../docs/extra-image-catalog-evaluation.json). Chỉ commit khi được yêu cầu rõ ràng.

## Mục tiêu và phạm vi

Người dùng hỏi về một đối tượng thì có thể xem ảnh đúng đối tượng cùng câu trả lời và liên kết nguồn. Bắt đầu bằng một luồng hoàn chỉnh cho Estus Shard, sau đó mở rộng đủ bốn Coal, Estus Shard và Undead Bone Shard. Ảnh vị trí/bản đồ là giai đoạn sau, chỉ dùng khi xác nhận được địa điểm tương ứng.

## Quyết định đề xuất

- Giữ một agent, tối đa 3 lượt nhà cung cấp cũ; lượt cuối chỉ final_answer. Backend bổ sung ảnh dựa trên các nguồn đã qua check_answer, không tự phân loại câu hỏi hoặc thêm lượt model.
- Cào ảnh trước khi phục vụ chat, dùng source_url trong dữ liệu hiện có. Lấy URL ảnh thực tế trên trang; không đoán tên file hoặc lấy tất cả img trong trang.
- Bản đầu chỉ dùng ảnh nhận diện đã duyệt. Thu ảnh bản đồ/vị trí cần ánh xạ section/chunk và chú thích được kiểm riêng; ảnh vật phẩm không được ghi là ảnh vị trí.
- Đề xuất manifest `data/media/entity_images.csv` và file ảnh dưới `data/media/images/`, tách khỏi CSV nguồn categories_vs1. Manifest giữ image_id, table_name/entity_id, source_page_url, original_image_url, local_path, kind, caption, credit, rights_note, content_hash và review_status. Không tự gán giấy phép chung cho mọi ảnh.
- Nối ảnh bằng khóa thực thể và canonical/parent của dữ liệu; không chỉ so tên. Lưu ánh xạ trong bảng entity_images có khóa ngoại tới entities. Nhiều thực thể có thể dùng chung file ảnh theo hash.
- Ảnh lấy từ nguồn bên ngoài được giới hạn host/scheme, timeout, kích thước và định dạng; kiểm redirect trước khi theo và kiểm file thực tế. V1 phục vụ ảnh raster đã kiểm qua kho local, không tải URL do model/người dùng đưa trong lúc chat.
- API thêm `images` mặc định rỗng. Mỗi phần tử có image_id, entity_name, media_url, caption, kind, source_ids, source_page_url, credit, width và height. source_ids tham chiếu nguồn đã kiểm trong response. Backend chỉ xuất ảnh được duyệt, không lặp ảnh theo từng chunk. Hợp đồng chi tiết là [answer-images.md](../docs/answer-images.md).
- Phục vụ file local qua đường dẫn media do server quản lý; không cho truyền đường dẫn tùy ý. Docker cần mount/copy kho ảnh đã duyệt vào runtime và áp dụng cache trình duyệt theo phiên bản/hash.
- Frontend có khối ảnh riêng dưới câu trả lời, trước Thông số/Nguồn tham khảo; giữ các khối cũ. Hiện tối đa 4 ảnh ban đầu, mở xem thêm khi cần; có chú thích, nguồn, phóng to bằng bàn phím, tải lười và xử lý ảnh hỏng.
- Giữ chặn HTML/URL ảnh tùy ý trong Markdown. Câu trực tiếp/thiếu nguồn không kèm gallery; thiếu ảnh vẫn trả lời chữ bình thường.
- Khi cập nhật manifest/ảnh đã nạp phải tăng CHAT_CACHE_VERSION và tạo lại backend để tránh response cache cũ thiếu/sai ảnh; kiểm cả cache hit và bypass.

## Trình tự

1. Chốt hợp đồng dữ liệu ảnh và bộ ca kiểm chứng.
2. Thu và duyệt ảnh Estus Shard.
3. Nạp ánh xạ, phục vụ ảnh local.
4. Bổ sung ảnh vào API theo nguồn được kiểm.
5. Hiển thị và kiểm chứng toàn luồng trên Estus Shard.
6. Mở rộng đủ sáu đối tượng thử nghiệm và đo hồi quy.
7. Mở rộng danh mục; xây ảnh vị trí như một bước riêng khi có nguồn phù hợp.

Chi tiết tiêu chí, phụ thuộc và kiểm tra nằm trong [todo.md](todo.md).

## Các mốc kiểm tra

- Sau bước 1–2: đúng ảnh Estus Shard, truy được trang nguồn, dữ liệu nguồn cũ nguyên vẹn.
- Sau bước 3–5: hỏi → nguồn hợp lệ → đúng ảnh → mở nguồn/phóng to, chạy được trong Docker và màn hình nhỏ.
- Sau bước 6: cả sáu đối tượng không nhầm ảnh, không lặp, cache ổn định, không thêm lượt nhà cung cấp cũ do bước gắn ảnh.

## Rủi ro và giới hạn

- Trang Wikidot có thể có nhiều ảnh trang trí hoặc ảnh dùng chung: cần duyệt và lưu bằng chứng ánh xạ, không tự chốt chỉ bằng alt/name.
- Ảnh nhận diện không thay thế hướng dẫn vị trí; chưa xác nhận Wikidot có ảnh/bản đồ cho từng vị trí nhặt vật phẩm.
- Nguồn stats/upgrade có ID riêng: cần kiểm ánh xạ canonical/parent để ảnh không mất hoặc gắn sai.
- Có ảnh đúng không chứng minh mọi nội dung đáp án đúng. Giữ các kiểm nguồn/chất lượng hiện có.
- Lưu trữ/phục vụ ảnh tăng dung lượng và lưu lượng; đo kích thước ảnh và tải trang trước khi mở rộng.

## Những việc chưa làm

Đã hoàn tất collector/import/media, ChatResponse/cache/gallery và danh mục tám nhóm. 415 unit/11 integration PostgreSQL+Redis, web 13 test/build, browser production preview/Docker bốn bề rộng đạt; model giả lập, API/DB/Redis/file thật, 0 Google HTTP. [Báo cáo bước 7](../docs/image-catalog-evaluation.json). Chưa triển khai ảnh vị trí/bản đồ: cần xác minh nguồn và hợp đồng chunk/section/địa điểm trước; chưa đo chất lượng model thật. Chưa stage/commit/push bước 6–7.

## Bổ sung đã thực hiện 03/12/2026

Người dùng chọn toàn bộ nhóm còn lại. Khảo sát 371 canonical gốc trong 15 bảng ngoài tám ô, bổ sung scoped parser và 391 ánh xạ đã xem/duyệt cho 246 đích. 125 đích thiếu ảnh được liệt kê, không gán ảnh suy đoán; tổng 1.450/1.582 đích có ảnh. Fire Keeper tự xưng tôi/của tôi, gọi người chơi người/của người trong answer/text_vi mới, giữ nguồn gốc. [Danh mục](../docs/image-catalog.md), [kiểm chứng](../docs/extra-image-catalog-evaluation.json).

455 unit/11 integration, import hai lần, cache version mới/backend build và 24 ca runtime giả HTTP đạt. Browser Docker 1440/390px đạt 4→10→4; không đổi UI, không chạy lại web unit/build và không gọi Google. Giữ nguyên dữ liệu game, các ánh xạ cũ và trần ba lượt; chưa commit. Còn thiếu nguồn ảnh phù hợp cho 125 đích mới/bảy ngoại lệ cũ và ảnh vị trí nhặt. Chưa đánh giá lại chất lượng dịch/model thật; xử lý đầu ra 502 bước 2 vẫn chưa bắt đầu.

## UI bổ sung: toàn bộ ảnh — 03/12/2026

Đã bỏ Xem thêm/Thu gọn và giới hạn bốn thẻ trong gallery; mọi ảnh có trong response hiện ngay, API tối đa 10 giữ nguyên. Native lazy loading/nguồn/phóng to/focus vẫn hoạt động. 13 web test/build và browser hai môi trường/năm bề rộng đạt; web Docker đã cập nhật. Đã commit UI 6cf04a7 và lịch sử c9d5c6e, gộp fast-forward vào develop và xóa nhánh codex/show-all-answer-images theo yêu cầu; chỉ còn main/develop local, chưa push. [Kiểm chứng](../docs/all-answer-images-evaluation.json).

## Triển khai Google localhost — 05/12/2026

Người dùng đã yêu cầu thực hiện năm bước và báo file theo bước, admin/quota làm sau. Nhánh codex/google-login từ develop d2e8ad0; không commit/push. Đã nối config/Compose, Google server OAuth/OIDC, phiên SHA-256, me/logout/CSRF và UI; dùng schema cũ. User xác nhận thay secret local rồi login Google thật → reload → logout đạt. Kiểm giả không gọi OpenAI; không mua tài nguyên. [Báo cáo từng bước và file thay đổi](../docs/google-login.md). Kế hoạch 04/12 phía trên là lịch sử; trạng thái mới ở mục này và checklist todo.


## Bổ sung Discord — 05/12/2026

- [x] Settings/Compose/placeholder Discord, callback localhost cố định.
- [x] Authorization Code/PKCE S256 identify, issuer/state/browser/provider kiểm server.
- [x] Upsert provider+ID, cùng session SHA-256/HttpOnly/me/logout; không email hoặc tự liên kết Google.
- [x] Mở nút Discord theo config; nhãn tài khoản chung, giữ Google/guest/DS3 UI.
- [x] 575 unit + 13 integration, 19 web/build, browser desktop/390px và user xác nhận Discord thật/reload/logout.
- [ ] Quota/admin/usage/hàng chờ, production, commit/gộp/push theo yêu cầu tiếp theo.

[Báo cáo, giới hạn và toàn bộ file thay đổi](../docs/discord-login.md). Không gọi OpenAI thật hoặc mua tài nguyên trong triển khai auth.

## Hoàn tất bảng tài khoản — 05/12/2026

Đã bổ sung bánh răng ở chân sidebar theo yêu cầu. AccountMenu hiển thị bảng danh tính/role và hành động đăng nhập/đăng xuất, hỗ trợ chuột/bàn phím/mobile; không thêm quyền admin/quota. Web test/build và kiểm browser đạt; web Docker cập nhật. [Chi tiết và danh sách file](../docs/frontend.md#bảng-tài-khoản-từ-nút-cài-đặt--05122026). Chưa commit/push; không gọi OpenAI.

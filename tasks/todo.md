# Công việc: Ảnh có nguồn trong câu trả lời

Nhánh: `codex/answer-images`. Bước 1–4 hoàn tất; bước 5–7 chưa bắt đầu. Xem [plan.md](plan.md), [hợp đồng](../docs/answer-images.md). **Hỏi người dùng sau mỗi bước trước khi tiếp tục.**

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

Kết quả 02/12/2026: [ảnh và manifest](../data/media/README.md), collector list/download/approve; 34 test collector và toàn bộ 332 unit đạt, không skip ở bản cuối. Validate-only CSV nguồn đạt, không gọi Gemini. Chờ người dùng đồng ý bước 3.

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

Kiểm chứng: npm test, npm run build và browser trên bản production; phần ghép ảnh có thể kiểm bằng response đã lưu để không tốn Gemini. Câu Gemini thật có quota phải thông báo dự kiến trước khi chạy nhiều.
Phụ thuộc: 4. File dự kiến: kiểu API, parser, component ảnh mới, MessageList và style (khoảng 5 file).

Kết quả 02/12/2026: 13 test web/build đạt; browser production preview và Docker 4 bề rộng đạt, không lỗi console. Metadata Estus thật từ bước 4, media thật đúng hash/17.296 byte; response chat được giả lập, không gọi Gemini. Kiểm thêm ảnh lỗi/response cũ và xem thêm bằng 6 ID giả. Web Docker đã nạp lại. [Báo cáo](../docs/chat-gallery-evaluation.json). Dừng trước bước 6.

## Mốc: Một đối tượng chạy hoàn chỉnh

- [x] Estus Shard có đúng ảnh sau câu trả lời, nguồn và cache đúng; không thêm lượt Gemini do gắn ảnh (backend/cache đã kiểm bước 4, UI fixture + media thật đã kiểm bước 5; chưa đo model thật).

## 6. Mở rộng sáu đối tượng và kiểm hồi quy

- [ ] Đủ Farron Coal, Sage's Coal, Giant's Coal, Profaned Coal, Estus Shard và Undead Bone Shard; duyệt từng ảnh và nguồn.
- [ ] Câu nhiều đối tượng có đúng các ảnh, khử lặp và xem thêm; câu không liên quan không kèm ảnh thử nghiệm.
- [ ] Đo kích thước/tốc độ tải, kiểm cache phiên bản mới; cập nhật tài liệu và lịch sử với bằng chứng thực tế.

Kiểm chứng: bộ ca backend/web liên quan, browser mobile/desktop, Docker; tách kiểm ánh xạ xác định khỏi kiểm model thật. Nếu gọi Gemini thật, lưu riêng agent_rounds/http_requests, không suy ra quota từ số lượt.
Phụ thuộc: 5. Phạm vi theo lô dữ liệu nhỏ; tài liệu dự kiến data/README, API/frontend/architecture, roadmap/decisions và lịch sử, cập nhật theo từng phần.

## Mốc: Bộ thử nghiệm hoàn tất

- [ ] Đúng ảnh/nguồn cho sáu đối tượng, không lỗi khi thiếu ảnh, trần 3 lượt giữ nguyên.

## 7. Mở rộng danh mục và ảnh vị trí

- [ ] Mở rộng ảnh nhận diện theo từng nhóm, có báo cáo đủ/thiếu/lỗi và khả năng chạy lại.
- [ ] Chỉ triển khai ảnh vị trí/bản đồ sau khi xác nhận nguồn; nối đến chunk/section/địa điểm cụ thể và kiểm chú thích.

Kiểm chứng: lấy mẫu thủ công từng nhóm, kiểm liên kết thực thể và ảnh vị trí thật; đo hồi quy trước/sau từng đợt.
Phụ thuộc: 6. Ước lượng sau khi khảo sát nguồn ảnh, không cào toàn kho trong lượt lập kế hoạch.

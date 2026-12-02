# Kế hoạch: Ảnh có nguồn trong câu trả lời

Ngày: 02/12/2026. Nhánh: `codex/answer-images`. Bước 1–5 đã xong: [hợp đồng](../docs/answer-images.md), [dữ liệu và API](../data/media/README.md), [gallery](../docs/chat-gallery-evaluation.json). Bước 6–7 chưa triển khai. Theo yêu cầu người dùng, hỏi sau mỗi bước trước khi chuyển tiếp.

## Mục tiêu và phạm vi

Người dùng hỏi về một đối tượng thì có thể xem ảnh đúng đối tượng cùng câu trả lời và liên kết nguồn. Bắt đầu bằng một luồng hoàn chỉnh cho Estus Shard, sau đó mở rộng đủ bốn Coal, Estus Shard và Undead Bone Shard. Ảnh vị trí/bản đồ là giai đoạn sau, chỉ dùng khi xác nhận được địa điểm tương ứng.

## Quyết định đề xuất

- Giữ một agent, tối đa 3 lượt Gemini; lượt cuối chỉ final_answer. Backend bổ sung ảnh dựa trên các nguồn đã qua check_answer, không tự phân loại câu hỏi hoặc thêm lượt model.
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
- Sau bước 6: cả sáu đối tượng không nhầm ảnh, không lặp, cache ổn định, không thêm lượt Gemini do bước gắn ảnh.

## Rủi ro và giới hạn

- Trang Wikidot có thể có nhiều ảnh trang trí hoặc ảnh dùng chung: cần duyệt và lưu bằng chứng ánh xạ, không tự chốt chỉ bằng alt/name.
- Ảnh nhận diện không thay thế hướng dẫn vị trí; chưa xác nhận Wikidot có ảnh/bản đồ cho từng vị trí nhặt vật phẩm.
- Nguồn stats/upgrade có ID riêng: cần kiểm ánh xạ canonical/parent để ảnh không mất hoặc gắn sai.
- Có ảnh đúng không chứng minh mọi nội dung đáp án đúng. Giữ các kiểm nguồn/chất lượng hiện có.
- Lưu trữ/phục vụ ảnh tăng dung lượng và lưu lượng; đo kích thước ảnh và tải trang trước khi mở rộng.

## Những việc chưa làm

Đã hoàn tất collector/import/media, images trong ChatResponse/cache và gallery. Bước 4 có 394 unit/10 integration; bước 5 có 13 test web/build, browser production preview và Docker ở 4 bề rộng. Media Estus thật, response chat giả lập, không gọi Google. Chờ người dùng đồng ý bước 6 mở rộng bốn Coal và Undead Bone Shard, kiểm câu nhiều đối tượng/cache/tải trang; chưa làm ảnh vị trí.

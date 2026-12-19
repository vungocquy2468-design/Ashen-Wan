# Hợp đồng ảnh trong câu trả lời

Ảnh nhận diện thực thể đi kèm câu trả lời chat. Hiện có 1.729 ánh xạ approved và một rejected; 1.450/1.588 đích (24 bảng gốc không parent) có ảnh. Chưa có ảnh vị trí nhặt/bản đồ. Phạm vi, ngoại lệ và lệnh thu ảnh: [image-catalog.md](image-catalog.md), [data/media/README.md](../data/media/README.md). Nhật ký từng bước thu/duyệt: `git show 96a7556:docs/answer-images.md`.

## 1. Phạm vi

Ảnh nhận diện được thu offline, duyệt và nối với thực thể. Backend bổ sung ảnh sau check_answer, chỉ theo nguồn còn hợp lệ. Không thêm router, công cụ, lượt dịch/kiểm ảnh hoặc gọi model thị giác. Ảnh nhận diện không được chú thích là vị trí nhặt.

## 2. Danh tính thực thể

Khóa là cặp table_name/entity_id từ rag_entities.csv, không nối bằng tên gần đúng. Ví dụ sáu đối tượng đầu tiên (đều ở bảng items):

| Đối tượng | entity_id | Trang nguồn trong CSV |
| --- | --- | --- |
| Estus Shard | `f047433b6ac37068d4750bcea71e51c12fefd7a0c6896b6aaf3468cf86143e97` | https://darksouls3.wikidot.com/tool:estus-shard |
| Farron Coal | `e07dc18f3af082d338d7ff4d415fba62118e76ecd8cbc9cf16af7c94a328a475` | https://darksouls3.wikidot.com/key-item:farron-coal |
| Sage's Coal | `7eab56beef36c544954b6f29fb8ff763bd70cbd4a7f242c0c4e3e32482e31577` | https://darksouls3.wikidot.com/key-item:sage-s-coal |
| Giant's Coal | `5b08ecea675150c0cddf1f6ad348009e632df491d0537ec9d8ed4dc1c6e5f8ee` | https://darksouls3.wikidot.com/key-item:giant-s-coal |
| Profaned Coal | `838f7d09f934e6f5065e7726208b96689199a5ee537a9b0b84d74a6059f01409` | https://darksouls3.wikidot.com/key-item:profaned-coal |
| Undead Bone Shard | `0f976630484bb86c4956c0aac229aa2bcf41be91f02e473f5126806da688f464` | https://darksouls3.wikidot.com/tool:undead-bone-shard |

Estus Shard/Undead Bone Shard có thêm view miscellaneous_items; Coal có view utility_items. View đã trỏ về items bằng canonical/parent, nên không thu thêm bộ ảnh cho view.

Quy tắc tra ảnh:

1. Bắt đầu bằng thực thể của từng nguồn **đã được kiểm** trong response.
2. Theo canonical khác chính nó nếu tồn tại. Với bản ghi detail có cha, như weapons_upgrades/bosses_stats, theo parent đã có để lấy ảnh nhận diện của gốc. Dừng ở gốc, chặn chu kỳ, tối đa 8 cạnh; liên kết hỏng/chu kỳ thì bỏ ảnh, không đoán bằng tên.
3. Lấy ảnh approved của thực thể chuẩn; không đi theo quan hệ vật phẩm rơi từ boss, bán bởi NPC hoặc đề cập trong văn bản.
4. Gộp ảnh trùng image_id, hợp nhất source_ids; xếp theo thứ tự nguồn rồi image_id để ổn định.

## 3. Manifest và file

Đường dẫn: data/media/entity_images.csv và data/media/images/. Đây là dữ liệu bổ sung, không sửa schema CSV categories_vs2.

CSV UTF-8 BOM, quote toàn bộ ô theo quy ước dataset; một dòng mỗi ánh xạ ảnh–thực thể. Header cố định:

```csv
"image_id","table_name","entity_id","source_page_url","original_image_url","local_path","kind","caption","credit","rights_note","content_hash","mime_type","byte_size","width","height","review_status"
```

| Trường | Quy tắc |
| --- | --- |
| table_name, entity_id | Khóa thực thể chuẩn tồn tại trong dataset/PostgreSQL. |
| source_page_url | Trang chi tiết Wikidot đã nối với thực thể; dùng URL dữ liệu, không đoán slug. |
| original_image_url | URL ảnh thực lấy từ trang, chỉ phục vụ truy vết/cào offline; không dùng làm URL ảnh trực tiếp trong chat. |
| content_hash | SHA-256 chữ thường, 64 hex, tính trên byte file phục vụ. |
| image_id | SHA-256 chữ thường của UTF-8 `table_name + "\n" + entity_id + "\n" + kind + "\n" + content_hash`. Byte ảnh thay đổi tạo ID mới. |
| local_path | `images/<content_hash>.<ext>` tương đối với data/media; ext jpg/png/webp khớp file thực. |
| kind | Chỉ entity trong V1. location/map cần hợp đồng nối địa điểm/chunk riêng trước khi nhận. |
| caption | Tiếng Việt, 1–300 ký tự sau trim, mô tả ảnh nhận diện, không thêm vị trí chưa kiểm. |
| credit, rights_note | Không rỗng khi approved; ghi nguồn/tác giả/chủ thể quyền nếu biết và điều kiện/giới hạn thực tế. Không tự gán giấy phép cả site cho từng ảnh. |
| mime_type | image/jpeg, image/png hoặc image/webp theo giải mã thực tế, không chỉ tin header HTTP/đuôi URL. |
| byte_size, width, height | Số nguyên dương khớp file; tối đa 5 MiB/file, 8.192 px/chiều và 25 triệu pixel tổng. |
| review_status | pending, approved, rejected. Chỉ approved được phục vụ/gắn vào đáp án. |

V1 giữ byte ảnh raster gốc đã kiểm, không chuyển định dạng để tránh cần hai loại hash. Nhiều ánh xạ có thể dùng chung file theo content_hash, nhưng mỗi ánh xạ có image_id riêng. Không tự duyệt chỉ vì alt/tên file khớp.

Thu trang HTTPS từ darksouls3.wikidot.com, thu ảnh HTTPS từ darksouls3.wdfiles.com. URL không có credentials, chỉ cổng 443/mặc định. Kiểm mỗi đích redirect, từ chối host ngoài danh sách và địa chỉ private/reserved; pin IP đã kiểm, giữ Host/SNI. Tải tuần tự, timeout I/O 20 giây (không phải deadline tổng tác vụ), tối đa 3 redirect; body ảnh tối đa 5 MiB, HTML tối đa 2 MiB. Lỗi tải ghi lại, không đổi host hoặc tải lại toàn kho.

## 4. Lưu và phục vụ

Bảng entity_images đã có ở migration c6f2b9a4d831: khóa chính image_id, khóa ngoại table_name/entity_id đến entities; các cột còn lại theo manifest (byte_size/width/height là integer). Import kiểm mọi file/khóa/nguồn/metadata/trạng thái trong một transaction; từ chối ID trùng khác thuộc tính bất biến, không tự duyệt pending hoặc xóa ảnh vắng trong manifest. Chỉ cập nhật caption/credit/rights_note/review_status. Chạy lại không nhân bản; mọi file manifest phải hợp lệ khi nhập. Với bản cài mới, chép cả `data/media/`, chạy `make ingest` để nhập ảnh cùng kiến thức v2. Pillow được cài trong image backend để kiểm ảnh khi ingest. Lệnh import riêng vẫn chạy được bằng venv extra media cho cập nhật danh mục ảnh; endpoint phục vụ ảnh đọc file đã kiểm một cách độc lập.

GET /api/media/{image_id} chỉ phục vụ file local đã đăng ký và approved. Chỉ nhận 64 hex, không nhận URL/đường dẫn file. Resolve trong root data/media/images, chặn traversal/symlink ra ngoài. ID không có, chưa duyệt hoặc mất file trả 404; kiểu ID sai trả 422. Không tải nguồn thay thế lúc request.

Ảnh có Content-Type đã kiểm, X-Content-Type-Options: nosniff, ETag theo content_hash; cache riêng trình duyệt tối đa 600 giây rồi revalidate để hạn chế ảnh đã thu hồi. Docker mount kho ảnh read-only. Không nhận SVG/GIF/HTML hoặc endpoint proxy URL tùy ý trong V1.

## 5. ChatResponse

AnswerImage kiểm entity_name tối đa 300 ký tự, caption 300, credit 2.000, URL HTTPS Wikidot tối đa 2.048; width/height là integer theo giới hạn file. ChatResponse kiểm image_id không trùng và source_ids tồn tại/đúng thứ tự. File/metadata ảnh hỏng bị bỏ mà vẫn giữ đáp án chữ; lỗi database không bị che. Cache hit không đọc lại DB/file ảnh, nên cần tăng phiên bản khi đổi dữ liệu; UI hiện “Không tải được ảnh” khi media trả 404.

Thêm images: list[AnswerImage] mặc định rỗng. Giữ các trường chat/cách kiểm quote hiện có. Web cũ bỏ qua trường mới; web mới coi response thiếu images là []. Nếu images có mặt mà sai kiểu, parser từ chối, không âm thầm ép kiểu.

| Trường AnswerImage | Kiểu và ý nghĩa |
| --- | --- |
| image_id | Chuỗi SHA-256 của ánh xạ. |
| entity_name | Tên thực thể chuẩn lấy từ database. |
| media_url | Đường dẫn cùng origin `/api/media/<image_id>`, server tạo, không nhận từ model. |
| caption | Chú thích đã duyệt, render text thuần. |
| kind | Literal entity trong V1. |
| source_ids | Danh sách không rỗng, không trùng; chỉ chứa id nguồn đã kiểm trong chính response, thứ tự theo sources. |
| source_page_url | Trang ghi nguồn của ảnh trong manifest, mở qua bộ kiểm URL. |
| credit | Ghi công đã duyệt, giữ trong metadata/API/cache; UI không hiển thị dòng này. |
| width, height | Kích thước thật, giữ chỗ trước khi tải ảnh. |

Ghép sau khi có checked.sources và số nguồn cuối cùng. Câu direct/clarify/insufficient/unverified có images rỗng. Citation bị bỏ không đóng góp ảnh. Một nguồn kể tên nhiều vật phẩm không tự đủ để gắn ảnh các vật phẩm đó: V1 chỉ theo danh tính nguồn, chưa nhận diện thực thể trong văn bản.

Tối đa 10 ảnh/response theo thứ tự ổn định; UI hiện toàn bộ ảnh ngay từ đầu, không có Xem thêm/Thu gọn; `loading=lazy` chỉ hoãn tải theo viewport. Giữ chặn HTML/ảnh tùy ý trong Markdown. Ảnh là khối riêng dưới câu trả lời, trước Thông số/Nguồn; có chú thích, nguồn, phóng to bằng bàn phím và xử lý ảnh hỏng. Dòng ghi công không hiện ở thẻ ảnh/dialog; metadata credit vẫn bắt buộc. Không gọi model thêm hoặc gửi file/base64 vào OpenAI/Redis.

Cache response giữ metadata ảnh; hit vẫn 0 lượt/0 HTTP. Khi thay dữ liệu/duyệt ảnh, tăng CHAT_CACHE_VERSION và tạo lại backend. Route media kiểm review_status ngay cả khi URL xuất phát từ response cache cũ.

## 6. Bộ ca nghiệm thu

Các ca phải giữ khi sửa phần ảnh (test unit/integration/web đã phủ):

| Mã | Tình huống | Kết quả bắt buộc |
| --- | --- | --- |
| I01 | Estus Shard có nguồn hợp lệ và ảnh approved | Đúng ảnh/chú thích/nguồn; metadata credit, media_url và source_ids đúng, UI không render dòng credit. |
| I02 | Thiếu ảnh, pending/rejected hoặc mất file | Chat chữ vẫn thành công; không thay ảnh khác. File mất trả 404, UI xử lý ảnh hỏng. |
| I03 | Citation bị loại | Không gắn ảnh từ citation đó; số nguồn còn lại đúng. |
| I04 | Hai chunk cùng thực thể | Một ảnh, source_ids gồm các nguồn hợp lệ liên quan. |
| I05 | Hai thực thể được trích | Mỗi ảnh đúng thực thể và source_ids. |
| I06 | View miscellaneous_items/utility_items | Dùng ảnh items đúng đối tượng, không nhân bản. |
| I07 | Stats/upgrade canonical tự trỏ chính nó | Theo parent dữ liệu; không nhầm biến thể hoặc đi theo quan hệ rơi vật phẩm. |
| I08 | Canonical/parent hỏng hoặc chu kỳ | Bỏ ảnh, dừng hữu hạn, vẫn trả chữ. |
| I09 | Model đưa URL ảnh/HTML hoặc nguồn ngoài kho | Không tạo ảnh/tải URL tùy ý. |
| I10 | Response cũ thiếu images, response mới sai kiểu | Cũ vẫn hiển thị; sai kiểu bị parser chặn. |
| I11 | Cache miss → hit → đổi phiên bản ảnh | Hit giữ metadata, 0 lượt/0 HTTP; phiên bản mới không dùng payload cũ. |
| I12 | MIME/hash sai, quá lớn, path nguy hiểm, redirect ngoài danh sách | Downloader/import/route từ chối tại đúng ranh giới, không đọc/ghi ngoài kho. |
| I13 | 320/390/768/1440px, chuột/bàn phím | Không tràn, nguồn/chú thích rõ, phóng to/đóng và trả focus; ảnh hỏng không phá bố cục. |
| I14 | Một nguồn tổng hợp nhắc nhiều vật phẩm | Không tự gắn ảnh thực thể chưa có nguồn định danh riêng. |

Test ghép ảnh dùng nguồn/transport giả để không tốn phí OpenAI. Chỉ gọi model thật khi cần đánh giá toàn luồng, báo chi phí dự kiến trước khi chạy nhiều.

## 7. Thu và duyệt ảnh

Collector theo lô có checkpoint/resume/report, quét 24 bảng canonical không parent; parser riêng cho ảnh bộ giáp (`table.armorset-image-table`), khu vực/infobox/icon và hàng endings. Alias first-party `local--files` chuyển sang HTTPS CDN giữ đường dẫn, không mở host mới. Nhiều URL cùng byte giữ một image_id và nguồn đầu tiên. Helper duyệt chỉ nhận ID tường minh, không tự duyệt theo marker/tên; đích thiếu ảnh được báo rõ, không suy ảnh theo tên hay mượn ảnh bản ghi khác. Covenant ranks dùng huy hiệu covenant, ending là biểu tượng minh hoạ, ảnh khu vực không phải vị trí nhặt.

Sau mỗi lần import ảnh: tăng `CHAT_CACHE_VERSION` và tạo lại backend.

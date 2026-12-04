# Hợp đồng ảnh trong câu trả lời

**Cập nhật provider 04/12/2026:** luồng chat hiện dùng OpenAI Responses (gpt-6-luna/low), prompt giữ nguyên và tối đa ba lượt; không còn model dự phòng nhà cung cấp cũ hoặc retry toàn câu. Xem [hợp đồng/cấu hình/log mới và kiểm chứng](openai-migration.md). Các mô tả, ảnh chụp và số đo nhà cung cấp cũ phía dưới thuộc triển khai trước lần chuyển này; không dùng làm benchmark OpenAI. Luồng dữ liệu/ảnh/kiểm nguồn không đổi.

- Ngày: 02/12/2026. Nhánh: `codex/answer-images`.
- Trạng thái 03/12/2026: **bước 1–7 và đợt mở rộng toàn bộ nhóm ngoài tám ô đã hoàn tất phần thu/duyệt/báo cáo**. 1.450/1.582 đích có ảnh; riêng đợt mới 246/371 đích, 391 ánh xạ. Manifest/DB có 1.729 approved và một rejected. Có danh sách 125 đích mới thiếu ảnh và bảy ngoại lệ cũ, không khẳng định đã lấy mọi ảnh trên Wikidot. API/cache/gallery đã kiểm lại; ảnh vị trí nhặt chưa triển khai. Chỉ commit khi người dùng yêu cầu rõ ràng. [Danh mục](image-catalog.md), [kiểm chứng mới](extra-image-catalog-evaluation.json), [dữ liệu/lệnh](../data/media/README.md).
- Kế hoạch: [plan](../tasks/plan.md), [checklist](../tasks/todo.md).

## 1. Phạm vi

Ảnh nhận diện được thu offline, duyệt và nối với thực thể. Backend bổ sung ảnh sau check_answer, chỉ theo nguồn còn hợp lệ. Không thêm router, công cụ, lượt dịch/kiểm ảnh hoặc gọi model thị giác. Giữ một agent, tối đa 3 lượt; lượt cuối chỉ final_answer.

Làm Estus Shard từ dữ liệu đến giao diện trước, sau đó mở rộng bốn Coal và Undead Bone Shard. Ảnh bản đồ/vị trí chưa thuộc bản đầu; ảnh nhận diện không được chú thích là vị trí nhặt.

## 2. Danh tính thực thể

Khóa là cặp table_name/entity_id từ rag_entities.csv, không nối bằng tên gần đúng. Thực thể chuẩn của sáu đối tượng thử nghiệm đều ở bảng items:

| Đối tượng | entity_id | Trang nguồn trong CSV |
| --- | --- | --- |
| Estus Shard | `f047433b6ac37068d4750bcea71e51c12fefd7a0c6896b6aaf3468cf86143e97` | https://darksouls3.wikidot.com/tool:estus-shard |
| Farron Coal | `e07dc18f3af082d338d7ff4d415fba62118e76ecd8cbc9cf16af7c94a328a475` | https://darksouls3.wikidot.com/key-item:farron-coal |
| Sage's Coal | `7eab56beef36c544954b6f29fb8ff763bd70cbd4a7f242c0c4e3e32482e31577` | https://darksouls3.wikidot.com/key-item:sage-s-coal |
| Giant's Coal | `5b08ecea675150c0cddf1f6ad348009e632df491d0537ec9d8ed4dc1c6e5f8ee` | https://darksouls3.wikidot.com/key-item:giant-s-coal |
| Profaned Coal | `838f7d09f934e6f5065e7726208b96689199a5ee537a9b0b84d74a6059f01409` | https://darksouls3.wikidot.com/key-item:profaned-coal |
| Undead Bone Shard | `0f976630484bb86c4956c0aac229aa2bcf41be91f02e473f5126806da688f464` | https://darksouls3.wikidot.com/tool:undead-bone-shard |

Estus Shard/Undead Bone Shard có thêm view miscellaneous_items; Coal có view utility_items. View đã trỏ về items bằng canonical/parent, nên không thu thêm bộ ảnh cho view.

Quy tắc tra ảnh ở bước 3–4:

1. Bắt đầu bằng thực thể của từng nguồn **đã được kiểm** trong response.
2. Theo canonical khác chính nó nếu tồn tại. Với bản ghi detail có cha, như weapons_upgrades/bosses_stats, theo parent đã có để lấy ảnh nhận diện của gốc. Dừng ở gốc, chặn chu kỳ, tối đa 8 cạnh; liên kết hỏng/chu kỳ thì bỏ ảnh, không đoán bằng tên.
3. Lấy ảnh approved của thực thể chuẩn; không đi theo quan hệ vật phẩm rơi từ boss, bán bởi NPC hoặc đề cập trong văn bản.
4. Gộp ảnh trùng image_id, hợp nhất source_ids; xếp theo thứ tự nguồn rồi image_id để ổn định.

## 3. Manifest và file

Đường dẫn dự kiến: data/media/entity_images.csv và data/media/images/. Đây là dữ liệu bổ sung, không sửa schema CSV categories_vs1.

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

## 4. Lưu và phục vụ ở bước 3

Bảng entity_images đã có ở migration c6f2b9a4d831: khóa chính image_id, khóa ngoại table_name/entity_id đến entities; các cột còn lại theo manifest (byte_size/width/height là integer). Import kiểm mọi file/khóa/nguồn/metadata/trạng thái trong một transaction; từ chối ID trùng khác thuộc tính bất biến, không tự duyệt pending hoặc xóa ảnh vắng trong manifest. Chỉ cập nhật caption/credit/rights_note/review_status. Chạy lại không nhân bản; mọi file manifest phải hợp lệ khi nhập. Lệnh import vẫn dùng venv extra media, endpoint runtime không cần Pillow.

GET /api/media/{image_id} chỉ phục vụ file local đã đăng ký và approved. Chỉ nhận 64 hex, không nhận URL/đường dẫn file. Resolve trong root data/media/images, chặn traversal/symlink ra ngoài. ID không có, chưa duyệt hoặc mất file trả 404; kiểu ID sai trả 422. Không tải nguồn thay thế lúc request.

Ảnh có Content-Type đã kiểm, X-Content-Type-Options: nosniff, ETag theo content_hash; cache riêng trình duyệt tối đa 600 giây rồi revalidate để hạn chế ảnh đã thu hồi. Docker mount kho ảnh read-only. Không nhận SVG/GIF/HTML hoặc endpoint proxy URL tùy ý trong V1.

## 5. ChatResponse đã triển khai ở bước 4

AnswerImage kiểm entity_name tối đa 300 ký tự, caption 300, credit 2.000, URL HTTPS Wikidot tối đa 2.048; width/height là integer theo giới hạn file. ChatResponse kiểm image_id không trùng và source_ids tồn tại/đúng thứ tự. File/metadata ảnh hỏng bị bỏ mà vẫn giữ đáp án chữ; lỗi database không bị che. Cache hit không đọc lại DB/file ảnh, nên cần tăng phiên bản khi đổi dữ liệu; UI xử lý ảnh 404 thuộc bước 5.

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
| credit | Ghi công đã duyệt, giữ trong metadata/API/cache; UI ẩn dòng này theo yêu cầu ngày 02/12/2026. |
| width, height | Kích thước thật, giữ chỗ trước khi tải ảnh. |

Ghép sau khi có checked.sources và số nguồn cuối cùng. Câu direct/clarify/insufficient/unverified có images rỗng. Citation bị bỏ không đóng góp ảnh. Một nguồn kể tên nhiều vật phẩm không tự đủ để gắn ảnh các vật phẩm đó: V1 chỉ theo danh tính nguồn, chưa nhận diện thực thể trong văn bản.

Tối đa 10 ảnh/response theo thứ tự ổn định; UI hiện toàn bộ ảnh ngay từ đầu, không có Xem thêm/Thu gọn (cập nhật 03/12). Giữ chặn HTML/ảnh tùy ý trong Markdown. Ảnh là khối riêng dưới câu trả lời, trước Thông số/Nguồn; có chú thích, nguồn, phóng to bằng bàn phím và xử lý ảnh hỏng. Dòng ghi công được ẩn ở thẻ ảnh/dialog theo yêu cầu; metadata credit vẫn bắt buộc và không bị xóa. Không gọi model thêm hoặc gửi file/base64 vào nhà cung cấp cũ/Redis.

Cache response giữ metadata ảnh; hit vẫn 0 lượt/0 HTTP. Khi thay dữ liệu/duyệt ảnh, tăng CHAT_CACHE_VERSION và tạo lại backend. Route media kiểm review_status ngay cả khi URL xuất phát từ response cache cũ.

## 6. Bộ ca nghiệm thu

Đây là bộ ca nghiệm thu; trạng thái kiểm theo từng bước nằm cuối mục. Gallery đã triển khai ở bước 5; ảnh vị trí vẫn chưa triển khai:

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

Test ghép ảnh dùng nguồn/transport giả để không tiêu nhà cung cấp cũ. Chỉ gọi model thật khi cần đánh giá toàn luồng, đếm riêng lượt agent/HTTP, báo dự kiến trước khi chạy nhiều. Bước 1 chỉ kiểm tính nhất quán tài liệu/khóa dataset và liên kết, không chạy các ca runtime này.

**Bước 2 đã kiểm:** 34 test collector/duyệt ảnh đạt, toàn bộ 332 unit Backend đạt; thu lại ảnh thật giữ manifest/hash/approved. Một phần kiểm downloader/file/redirect của I12 đã có; các ca API/cache/gallery chưa triển khai/chạy. Không gọi nhà cung cấp cũ hoặc nhập database ở bước 2.

**Bước 3 đã kiểm:** 366 unit/9 integration PostgreSQL đạt; import idempotent, pending/rejected, FK, canonical/parent/chu kỳ và migration round-trip trong schema test. API ảnh thật qua backend/proxy trả đúng hash, 200/304/404/422; mount read-only và mã nguồn local/runtime khớp. Tăng cache version sau import. Các ca images trong ChatResponse/gallery vẫn chưa triển khai. [Báo cáo](media-storage-evaluation.json).

**Bước 4 đã kiểm:** 394 unit/10 integration đạt; kiểm gộp ảnh/nguồn, nguồn bị bỏ, URL model, giới hạn, metadata/cache sai và tương thích payload cũ. Smoke Docker với DB/Redis thật, call_agent giả lập: miss 2 lượt/0 HTTP Google, hit 0 lượt/0 HTTP giữ ảnh, bypass tạo mới; URL ảnh thật 200. Không dùng smoke để đánh giá chất lượng model/bản dịch thật. Không đổi ngân sách/công cụ, gallery vẫn chờ bước 5. [Báo cáo](chat-images-evaluation.json).

**Bước 5 đã kiểm:** 13 test web đạt (bao gồm response cũ và 24 payload ảnh sai), TypeScript/build production đạt. Browser production preview và web Docker đã kiểm 320/390/768/1440px: đúng ảnh thật/chú thích/credit/nguồn, không tràn, mở/đóng bằng chuột/Enter/Space/Escape, Tab trong modal và trả focus. Ảnh hỏng giữ đáp án, thiếu images/[] không tạo gallery; 6 ID ảnh giả lập kiểm 4→6→4, không phải 6 ảnh dữ liệu thật. Ảnh qua proxy đúng 17.296 byte/SHA-256 của manifest. Response chat giả lập dùng metadata thật bước 4, không gọi Google hoặc đánh giá chất lượng model; không đổi backend/dữ liệu/trần lượt. [Báo cáo](chat-gallery-evaluation.json).

**Bước 6 đã kiểm:** đủ sáu ảnh thật approved (166.336 byte), đúng trang/ID, đã xem và duyệt; CSV nguồn và dòng/file Estus giữ nguyên. Collector/import chạy lại không đổi hoặc nhân dòng; dữ liệu game giữ số lượng. 400 unit/11 integration PostgreSQL+Redis, web 13 test/build đạt. Runtime API/agent/tools/quote-check/DB/Redis thật, model giả lập: từng vật phẩm đúng ảnh, bốn Coal 2 lượt, sáu đối tượng 3 lượt (lượt 3 chỉ final_answer), nhiều chunk/view không lặp ảnh, citation bị loại không góp ảnh, Claymore không ảnh. Cache version mới tách payload cũ; miss/hit/bypass giữ sáu ảnh, hit 0 lượt/0 HTTP. Browser production preview và Docker kiểm 4→6→4 và tải đúng ảnh qua proxy ở 320/390/768/1440px; không tự tải hai ảnh còn ẩn. Không gọi Google, không đo chất lượng model thật và chưa làm ảnh vị trí. [Báo cáo](answer-images-six-evaluation.json).

## 8. Mở rộng tám nhóm — bước 7

Người dùng chọn toàn bộ thực thể gốc của tám nhóm, gồm chín bảng vì Giáp có armor/armor_sets. Collector theo lô có checkpoint/resume/report; bộ giáp hỗ trợ ảnh gốc trong table.armorset-image-table/span.master-image. Alias first-party local--files chuyển sang HTTPS CDN giữ đường dẫn, không mở host/cổng/credentials mới. Nhiều URL cùng byte giữ một image_id và nguồn đầu tiên. Helper duyệt nhận ID tường minh, không tự duyệt bằng marker/tên.

Đã thu/duyệt và nhập 1.339 ánh xạ: 1.338 approved, một rejected; 1.204/1.211 đích có ảnh, 1.280 file approved/130.916.662 byte. Giữ nguyên sáu ảnh trước và CSV nguồn; hợp đồng kind=entity, tối đa 10 ảnh/response, source_ids và trần ba lượt không đổi. Runtime giả lập model kiểm tám nhóm có chín ảnh trong ba lượt, cache hit 0 lượt/0 HTTP; browser hai môi trường/bốn bề rộng kiểm 4→9→4. 415 unit/11 integration/13 web và build đạt, 0 Google HTTP. Đây là kiểm ánh xạ/hợp đồng, chưa đo lựa chọn/trả lời của nhà cung cấp cũ thật.

[Coverage, bảy ngoại lệ và công cụ](image-catalog.md), [báo cáo](image-catalog-evaluation.json). Khảo sát chín trang chưa xác minh được ảnh vị trí nhặt; link bản đồ ngoài host chưa truy cập/kiểm được nên chưa có kind=location/map hoặc thay đổi giao diện cho chúng.

## 9. Ẩn dòng ghi công trên giao diện

Yêu cầu ngày 02/12/2026: bỏ nội dung giữa caption “Ảnh nhận diện …” và “Nguồn ảnh”. AnswerImages bỏ credit khỏi thẻ và dialog, xóa CSS image-credit không còn dùng. Metadata/API/cache/manifest vẫn giữ credit và parser vẫn kiểm như trước. Không đổi backend/ảnh/model/cache version. Web 13 test, TypeScript/build và browser production preview/Docker bốn bề rộng đạt; 0 Google HTTP. [Kiểm chứng](image-credit-display-evaluation.json). Các mô tả credit hiển thị trong kết quả bước 5–7 phía trên là ghi nhận lịch sử trước yêu cầu này.

## 9. Ngoài tám ô và cách xưng Fire Keeper — 03/12/2026

Mở rộng default collector thành 24 bảng canonical không parent, thêm scoped parser cho ảnh khu vực/infobox/icon/đúng hàng endings. Khảo sát 371 đích ngoài tám ô, xem tám sheet và duyệt 391 ánh xạ cho 246 đích; 125 đích thiếu được báo rõ, không suy ảnh theo tên hoặc dùng ảnh của bản ghi khác. Tổng 1.450/1.582 đích có ảnh, 1.729 approved/một rejected; API/cache/kind=entity/giới hạn 10 ảnh và ba lượt agent giữ nguyên. Covenant ranks dùng huy hiệu covenant, ending là biểu tượng minh hoạ; ảnh khu vực không phải vị trí nhặt.

Fire Keeper tự xưng tôi/của tôi và gọi người chơi người/của người trong answer và SourceTranslation.text_vi mới. Sửa prompt/mô tả công cụ trong lượt trả lời hiện có, giữ text Anh/quote gốc, không thay từ toàn cục. 455 unit/11 integration, 24 ca runtime giả HTTP và browser Docker hai bề rộng đạt; import hai lần, đổi cache version/nạp backend. Không gọi Google; chất lượng dịch thật chưa được đánh giá lại. [Coverage/ngoại lệ](image-catalog.md), [kiểm chứng](extra-image-catalog-evaluation.json).

## 10. Hiện toàn bộ ảnh — 03/12/2026

Web hiển thị tất cả images có trong response ngay từ đầu, bỏ Xem thêm/Thu gọn và state mở rộng. Giới hạn API vẫn tối đa 10; không thay metadata/nguồn/cache/backend/model. Native lazy loading chỉ điều khiển thời điểm tải theo viewport, không giấu thẻ ảnh hoặc yêu cầu người dùng bấm mở thêm. [Kiểm chứng mới](all-answer-images-evaluation.json): 13 web test/build và browser hai môi trường/năm bề rộng đạt. Các phép đo 4→6→4/4→9→4/4→10→4 ở những mục trước là lịch sử.

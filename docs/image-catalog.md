# Danh mục ảnh thực thể

**Cập nhật provider 04/12/2026:** luồng chat hiện dùng OpenAI Responses (gpt-6-luna/low), prompt giữ nguyên và tối đa ba lượt; không còn model dự phòng nhà cung cấp cũ hoặc retry toàn câu. Xem [hợp đồng/cấu hình/log mới và kiểm chứng](openai-migration.md). Các mô tả, ảnh chụp và số đo nhà cung cấp cũ phía dưới thuộc triển khai trước lần chuyển này; không dùng làm benchmark OpenAI. Luồng dữ liệu/ảnh/kiểm nguồn không đổi.

**Hiện tại 03/12/2026:** đã khảo sát toàn bộ 1.582 thực thể gốc thuộc 24 bảng, có ảnh đã duyệt cho 1.450 thực thể. Đợt ngoài tám ô bổ sung 391 ánh xạ cho 246/371 đích; 125 đích mới chưa có ảnh phù hợp. [Kiểm chứng mới](extra-image-catalog-evaluation.json). Phần dưới ghi riêng kết quả tám nhóm ngày 02/12 và đợt mở rộng ngày 03/12; các số đo cũ là lịch sử.

Ngày 02/12/2026, nhánh codex/answer-images. Người dùng chọn **toàn bộ đối tượng trong cả tám nhóm**, không giới hạn ba mẫu/nhóm. Chỉ commit khi người dùng yêu cầu rõ ràng.

## Phạm vi và cách đếm

Lấy thực thể gốc trong rag_entities.csv: canonical trỏ chính nó và không có parent. Các view, dòng chỉ số/nâng cấp dùng chung ảnh qua canonical/parent, không tạo một ảnh cho mỗi dòng dữ liệu. Tám nhóm tương ứng chín bảng vì Giáp gồm từng mảnh và bộ giáp. Từ 03/12, CLI mặc định chọn đủ 24 bảng gốc; bảng dưới là phạm vi tám nhóm của đợt đầu.

| Nhóm | Bảng gốc | Số đích khảo sát | Có ảnh đã duyệt |
| --- | --- | ---: | ---: |
| Vũ khí | weapons | 193 | 192 |
| Khiên | shields | 45 | 45 |
| Giáp | armor + armor_sets | 359 + 91 | 355 + 91 |
| Nhẫn | rings | 116 | 116 |
| Phép | spells | 106 | 106 |
| Vật phẩm | items | 218 | 217 |
| NPC | npcs | 54 | 53 |
| Boss | bosses | 29 | 29 |
| Tổng | | 1.211 | 1.204 |

Số thực thể được khảo sát khác số file ảnh: nhiều thực thể/biến thể có thể dùng chung byte ảnh; một bộ giáp có thể có ảnh trước/sau. Không đồng nhất “đã tải” với “đã duyệt” hoặc tỷ lệ bao phủ.

## Thu theo lô và chạy tiếp

Từ backend, venv có extra media:

```powershell
.venv/Scripts/python -m scripts.collect_image_catalog
.venv/Scripts/python -m scripts.collect_image_catalog --tables weapons shields --limit 20
```

--data-dir, --media-dir và --report đổi nơi dữ liệu/manifest/báo cáo; --delay mặc định 0,1 giây giữa thực thể cần tải. Chỉ một collector được chạy tại một thời điểm. Thu tuần tự qua HTTP client và validator hiện có, không gọi nhà cung cấp cũ/database. Không chạy approve/import đồng thời collector vì manifest là file dùng chung.

CLI chọn đúng các bảng gốc, checkpoint report sau từng thực thể và ghi manifest atomically sau từng ảnh. Chạy lại kiểm file/hash/metadata của ánh xạ đã có rồi bỏ qua HTTP; ảnh hỏng hoặc nguồn thay đổi được báo lỗi. Chưa có ánh xạ thì khảo sát lại trang, nên có thể chạy lại các lỗi tạm thời sau khi nguồn hồi phục. Không retry toàn bộ câu hỏi chat hay tăng ngân sách model.

Báo cáo mặc định ở data/media/reports/catalog.json: tổng đích, số đã xử lý, trạng thái theo bảng và chi tiết thực thể/nguồn/candidate/image_id. total khác processed khi còn đang chạy. Trạng thái:

- approved: có ánh xạ đã duyệt và file hợp lệ;
- pending: ảnh đã thu nhưng cần xem/đối chiếu trước khi duyệt;
- rejected: ảnh đã bị loại, không phục vụ;
- missing: trang không có candidate trong bố cục được hỗ trợ;
- needs_review: quá tám candidate, cần chọn thủ công;
- error: lỗi mạng/file/metadata, có lý do đi kèm; không tự chuyển sang approved.

Ảnh main-image trong page-content là candidate. Với armor_sets, hỗ trợ thêm ảnh gốc trong table.armorset-image-table/span.master-image, chỉ đường dẫn image-set-armor-sets trên host đã cho phép; bỏ thumbnail/URL hỏng của các phần biến thể. Các ảnh menu/bình luận/footer không phải candidate. Marker/tên/alt không tự cấp quyền duyệt.

Sau khi xem ảnh, đối chiếu nguồn và metadata, dùng collect_images approve như quy trình hiện có; nhập manifest bằng import_images, tăng cache version và nạp lại backend. Ảnh trắng/placeholder hoặc không xác định được danh tính phải giữ ngoài chat, dù tải và giải mã thành công.

Duyệt nhiều ảnh bằng danh sách ID đã xem, không bằng tên gần đúng:

```powershell
.venv/Scripts/python -m scripts.review_image_catalog --review-file ../data/media/reports/review-decisions.json --credit 'Ghi công đã kiểm' --rights-note 'Giới hạn quyền dùng đã kiểm'
```

File quyết định JSON ánh xạ từng image_id sang approved hoặc rejected. Helper kiểm toàn bộ ID/nguồn/file trước khi ghi một lần; ID không biết hoặc metadata sai không để lại một nửa bộ duyệt. Lệnh này không tự khảo sát hoặc duyệt ảnh mới được tải trong tương lai. Không dùng chuỗi mẫu credit/rights-note ở trên thay cho thông tin nguồn thật.

Các URL file cũ dạng http://darksouls3.wikidot.com/local--files/... được chuẩn hóa sang HTTPS CDN với nguyên đường dẫn, theo alias first-party đã kiểm 302 trên nguồn. Không gửi HTTP thường, không mở host mới, không bỏ kiểm credentials/cổng/fragment. Hai URL candidate cùng byte ảnh giữ một image_id và URL xuất xứ đầu tiên, không sửa nguồn của ánh xạ đã có.

## Kết quả và ngoại lệ

Kết quả riêng ngày 02/12: xem 1.333 ảnh mới qua 28 bảng ảnh, duyệt 1.332, loại một ảnh trắng Fist; giữ nguyên sáu ảnh từ bước 6. PostgreSQL lúc đó có **1.339 ánh xạ: 1.338 approved, 1 rejected, 0 pending**, phủ 1.204 đích. 1.280 file approved riêng theo hash chiếm **130.916.662 byte** (khoảng 124,9 MiB); số ánh xạ khác số file vì biến thể/nhóm có thể dùng chung byte ảnh. File lớn nhất đợt này 2.594.139 byte, dưới giới hạn 5 MiB.

Không gắn ảnh thay thế cho bảy trường hợp:

| Đích | Tình trạng |
| --- | --- |
| Fist | File literally_nothing.png trắng, đã loại |
| Armor Page Template | Trang mẫu của dữ liệu, URL ảnh chứa placeholder, không phải vật phẩm thật |
| Fire Link Helm | Ảnh trên trang nguồn trả 404 |
| Sellsword Gauntlets | Ảnh trên trang nguồn trả 404 |
| Sunless Gauntlets | Ảnh trên trang nguồn trả 404 |
| Spears of the Church Sigil | Đường dẫn ảnh nguồn chứa None, trả 404 |
| Londor Pale Shade | HTML ảnh chính hỏng, không có candidate hợp lệ |

Đã thử lại lỗi 503 và lỗi lock file Windows bằng cơ chế chạy tiếp; các trường hợp tạm thời đã khôi phục. Không sửa categories_vs1 hoặc đoán URL cho các nguồn hỏng. [Coverage theo thực thể](../data/media/reports/catalog.json), [quyết định duyệt](../data/media/reports/review-decisions.json), [tóm tắt duyệt](../data/media/reports/visual-review.json), [báo cáo kiểm chứng](image-catalog-evaluation.json).

Kiểm cuối: 415 unit/11 integration PostgreSQL+Redis, web 13 test/build đạt. Runtime API/tools/DB/Redis/file thật với model giả lập kiểm từng nhóm, nhiều nhóm, canonical/parent, loại citation và cache; câu tám nhóm có chín ảnh trong ba lượt, hit 0 lượt/0 HTTP. Browser production preview/Docker ở 320/390/768/1440px kiểm 4→9→4, phóng to/focus, nguồn/chú thích và không tràn. Không gọi Google hoặc dùng fixture để đánh giá chất lượng model thật. Không stage/commit/push.

## Ảnh vị trí

Khảo sát riêng sáu trang Coal/Shard và các trang Firelink Shrine, High Wall of Lothric, Undead Settlement. Trang vật phẩm có ảnh nhận diện và hướng dẫn chữ/video; ảnh gallery của khu vực là phong cảnh, chưa chứng minh chỗ nhặt cụ thể. Một số trang khu vực dẫn bản đồ tiếng Nhật ở host ngoài Wikidot; các link này cần xác minh nội dung/quyền dùng và ánh xạ từng địa điểm trước khi được đưa vào hệ thống.

Giữ hợp đồng kind=entity hiện tại. Không biến ảnh vật phẩm/phong cảnh thành ảnh vị trí, không tải host ngoài danh sách chỉ vì được nhắc trong trang và không thêm router/embedding ảnh/lượt model. Kết quả khảo sát phải ghi rõ giới hạn mẫu, không kết luận toàn bộ Wikidot không có ảnh vị trí.

[Báo cáo chín trang nguồn](../data/media/reports/location-source-audit.json) ghi rõ hai link bản đồ bên ngoài chưa truy cập/xác minh được. Ảnh vị trí chưa triển khai; muốn làm tiếp cần nguồn ảnh đáng tin và hợp đồng gắn ảnh với chunk/section/địa điểm cụ thể.

Tham chiếu: [hợp đồng ảnh](answer-images.md), [quy trình dữ liệu](../data/media/README.md), [checklist](../tasks/todo.md).

## 03/12/2026 — Toàn bộ nhóm ngoài tám ô

Người dùng xác nhận toàn bộ nhóm còn lại, không chỉ năm ví dụ. Đích là tất cả 371 canonical gốc không parent thuộc 15 bảng dưới. Cả 371 đã khảo sát; có ảnh phù hợp không đồng nghĩa mọi đích đều có ảnh riêng trên trang nguồn.

| Bảng | Đích khảo sát | Có ảnh đã duyệt | Chưa có ảnh phù hợp |
| --- | ---: | ---: | ---: |
| character_stats | 39 | 39 | 0 |
| classes | 10 | 10 | 0 |
| covenant_ranks | 16 | 16 | 0 |
| covenants | 9 | 9 | 0 |
| endings | 4 | 4 | 0 |
| enemies | 134 | 127 | 7 |
| gifts | 9 | 9 | 0 |
| infusions | 16 | 0 | 16 |
| locations | 22 | 20 | 2 |
| objects | 12 | 12 | 0 |
| prologue | 1 | 0 | 1 |
| quests | 9 | 0 | 9 |
| reinforcement | 23 | 0 | 23 |
| soul_transposition | 49 | 0 | 49 |
| stat_modifiers | 18 | 0 | 18 |
| Tổng ngoài tám ô | 371 | 246 | 125 |

Thu thêm 391 ánh xạ, xem trực tiếp đủ tám bảng ảnh và duyệt từng image_id tường minh. Không dựa riêng vào tên/marker để cấp approved. Giữ nguyên toàn bộ metadata/file của 1.339 ánh xạ cũ, cả rejected Fist. Mới thêm 332 file riêng theo hash/166.495.450 byte: có file đã dùng ở nhóm cũ và nhiều ánh xạ dùng chung byte ảnh. Manifest/DB hiện có **1.730 ánh xạ, 1.729 approved, một rejected, không pending**, phủ **1.450/1.582** đích. Tổng file approved **1.612/297.412.112 byte** (khoảng 283,6 MiB); không sửa byte nguồn hoặc tự gán giấy phép sử dụng ảnh.

### Bố cục nguồn được hỗ trợ thêm

- locations: link ảnh gốc a.with-lb trong flex-left, chỉ namespace image-set:areas hoặc areas; không tải thumbnail/gallery ngoài phạm vi. The Dreg Heap dùng đường dẫn areas thực có trên trang.
- objects: master-image trong flex-infobox. covenants: master-image trong covenant-infobox; covenant_ranks: icon trong image-infobox có title khớp chính xác và namespace covenant-icons. Ảnh rank là huy hiệu covenant dùng chung, không phải hình riêng từng cấp.
- character_stats: icon menu trong bảng, title khớp tên. Trang Endurance có title ghi nhầm Attunement; chỉ chấp nhận fallback khi tên thực thể, slug trang và tên file endurance.png khớp nhau. Không dùng quy tắc này để gán icon stat cho stat_modifiers.
- endings: chỉ ảnh trophies trong đúng hàng có nhãn strong bằng tên kết thúc; caption **Biểu tượng minh hoạ …**. Bản The End of Fire (alternative) dùng chung biểu tượng minh hoạ của hàng nguồn, không khẳng định có trophy riêng hoặc là cảnh kết thúc.
- Redirect trang Wikidot đôi khi công bố URL HTTP; chỉ đúng host trang, không credentials/cổng lạ, được nâng thành request HTTPS. Giữ DNS pin/kiểm host từng hop, giới hạn ba redirect, HTML 2 MiB/ảnh 5 MiB, hash/giải mã/đường dẫn và duyệt thủ công.

### Những đích còn thiếu

Bảy enemies: Havel the Rock, Londor Pale Shade, Sword Master, Unkindled Apprentice, Unkindled Brigand, Unkindled Butcher, Unkindled Watchdog. Hai locations: Painted World of Ariandel, The Ringed City. Nguồn không có candidate hợp lệ trong bố cục đã kiểm; có trang enemygroup nhúng marker vào URL ảnh hỏng. Không dựng lại tên URL theo suy đoán.

116 đích còn lại thuộc infusions/prologue/quests/reinforcement/soul_transposition/stat_modifiers: trang quy tắc hoặc tổng hợp không có ảnh nhận diện riêng phù hợp trong phạm vi nguồn. Không lấy ảnh Coal của trang infusion, một cảnh Anri trên trang quests hoặc icon chỉ số để thay cho mọi bản ghi khác. Điều này không kết luận toàn bộ Wikidot không có ảnh liên quan ở nơi khác. [Báo cáo đầy đủ 371 đích](../data/media/reports/catalog-extra.json) giữ tên/ID/trang nguồn và trạng thái từng đích; [báo cáo toàn bộ 1.582 đích](../data/media/reports/catalog.json) gồm bảy ngoại lệ cũ.

### Kiểm chứng và triển khai

455 unit và 11 integration PostgreSQL/Redis đạt, không skip; acceptance yêu cầu báo cáo phủ chính xác mọi canonical gốc trong CSV. Bản rà soát trước merge bổ sung [snapshot 1.582 khóa gốc](../backend/tests/fixtures/image_catalog_roots.json) để test chạy được khi CSV local-only không có trong checkout: vẫn đối chiếu đủ tập khóa, đồng thời kiểm hash và tập khóa CSV khi dữ liệu hiện diện. Tái hiện trước sửa không có CSV: một test lỗi/sáu đạt; sau sửa bảy đạt. Đã chứng minh test đỏ trước thay đổi cho bảng mới/bố cục/redirect/đúng hàng ending/coverage. Import hai lần không trùng và giữ nguyên bốn bảng kiến thức, 49 CSV nguồn. Bộ runtime Docker 24 ca với HTTP model giả lập kiểm chín nhóm có ảnh, tám nhóm/10 ảnh trong ba lượt, khử lặp, citation bị loại, tám ca thiếu ảnh vẫn giữ chữ, Fire Keeper và cache miss/hit/bypass; media hash/ETag 304 đúng. Cache version answer-images-extra-v1-20261203, chỉ thay dòng cấu hình này, không xóa cache người dùng. Backend đã build/tạo lại, năm file source local/runtime khớp và năm service healthy.

Browser web Docker ở 1440/390px với response từ luồng API thật/model giả lập và file ảnh thật: 4→10→4, chỉ tải bốn ảnh ban đầu, nguồn/caption, phóng to/Escape/Enter/focus, không credit/tràn/lỗi console. Đã xem screenshot modal 390px. Không đổi frontend, không chạy lại web unit/build của đợt trước. **0 Google HTTP**; không dùng mock để kết luận chất lượng dịch/model thật hoặc latency sản phẩm. Ảnh khu vực vẫn kind=entity, chưa phải vị trí nhặt vật phẩm. [Bằng chứng](extra-image-catalog-evaluation.json).

## UI cập nhật sau danh mục — 03/12/2026

Theo yêu cầu mới, web hiện toàn bộ ảnh của response ngay từ đầu, bỏ Xem thêm/Thu gọn; API vẫn tối đa 10, metadata và phạm vi thu/duyệt giữ nguyên. Những kết quả 4→N→4 trong các đợt cũ là lịch sử. [Kiểm chứng UI mới](all-answer-images-evaluation.json).

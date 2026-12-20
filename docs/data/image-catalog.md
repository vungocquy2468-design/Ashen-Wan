# Danh mục ảnh thực thể

Hiện có ảnh đã duyệt cho **1.450/1.588** thực thể gốc thuộc 24 bảng: **1.730 ánh xạ, 1.729 approved, một rejected, không pending**; 1.612 file approved riêng theo hash (~283,6 MiB). Không tự gán giấy phép sử dụng ảnh. Nhật ký từng đợt thu: `git show 96a7556:docs/image-catalog.md`.

## Phạm vi và cách đếm

Lấy thực thể gốc trong rag_entities.csv: canonical trỏ chính nó và không có parent. Các view, dòng chỉ số/nâng cấp dùng chung ảnh qua canonical/parent, không tạo một ảnh cho mỗi dòng dữ liệu. Tám nhóm tương ứng chín bảng vì Giáp gồm từng mảnh và bộ giáp. CLI mặc định chọn đủ 24 bảng gốc. Tám nhóm hiển thị trong Khám phá:

| Nhóm | Bảng gốc | Số đích | Có ảnh đã duyệt |
| --- | --- | ---: | ---: |
| Vũ khí | weapons | 195 | 192 |
| Khiên | shields | 45 | 45 |
| Giáp | armor + armor_sets | 362 + 91 | 355 + 91 |
| Nhẫn | rings | 116 | 116 |
| Phép | spells | 106 | 106 |
| Vật phẩm | items | 219 | 217 |
| NPC | npcs | 54 | 53 |
| Boss | bosses | 29 | 29 |
| Tổng | | 1.217 | 1.204 |

Số thực thể được khảo sát khác số file ảnh: nhiều thực thể/biến thể có thể dùng chung byte ảnh; một bộ giáp có thể có ảnh trước/sau. Không đồng nhất “đã tải” với “đã duyệt” hoặc tỷ lệ bao phủ.

## Thu theo lô và chạy tiếp

Từ backend, venv có extra media:

```powershell
.venv/Scripts/python -m scripts.collect_image_catalog
.venv/Scripts/python -m scripts.collect_image_catalog --tables weapons shields --limit 20
```

--data-dir, --media-dir và --report đổi nơi dữ liệu/manifest/báo cáo; --delay mặc định 0,1 giây giữa thực thể cần tải. Chỉ một collector được chạy tại một thời điểm. Thu tuần tự qua HTTP client và validator hiện có, không gọi OpenAI/database. Không chạy approve/import đồng thời collector vì manifest là file dùng chung.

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

Trong tám nhóm chính còn 13 đích chưa có ảnh. Bảy đích mới của v2 có trạng thái `not_collected` trong báo cáo, gồm Coiled Sword, Saint-tree Bellvine, Witchtree Branch và bốn mảnh giáp Evangelist. Sáu trường hợp đã kiểm tra trước đó được liệt kê dưới đây.

| Đích | Tình trạng |
| --- | --- |
| Fist | File literally_nothing.png trắng, đã loại |
| Fire Link Helm | Ảnh trên trang nguồn trả 404 |
| Sellsword Gauntlets | Ảnh trên trang nguồn trả 404 |
| Sunless Gauntlets | Ảnh trên trang nguồn trả 404 |
| Spears of the Church Sigil | Đường dẫn ảnh nguồn chứa None, trả 404 |
| Londor Pale Shade | HTML ảnh chính hỏng, không có candidate hợp lệ |

Lỗi tạm thời (503, lock file Windows) xử lý bằng cách chạy tiếp collector. Không sửa categories_vs2 hoặc đoán URL cho các nguồn hỏng. Coverage theo thực thể (local, `data/media/reports/catalog.json`), quyết định duyệt (local, `data/media/reports/review-decisions.json`), tóm tắt duyệt (local, `data/media/reports/visual-review.json`).

## Ảnh vị trí

Khảo sát riêng sáu trang Coal/Shard và các trang Firelink Shrine, High Wall of Lothric, Undead Settlement. Trang vật phẩm có ảnh nhận diện và hướng dẫn chữ/video; ảnh gallery của khu vực là phong cảnh, chưa chứng minh chỗ nhặt cụ thể. Một số trang khu vực dẫn bản đồ tiếng Nhật ở host ngoài Wikidot; các link này cần xác minh nội dung/quyền dùng và ánh xạ từng địa điểm trước khi được đưa vào hệ thống.

Giữ hợp đồng kind=entity hiện tại. Không biến ảnh vật phẩm/phong cảnh thành ảnh vị trí, không tải host ngoài danh sách chỉ vì được nhắc trong trang và không thêm router/embedding ảnh/lượt model. Kết quả khảo sát phải ghi rõ giới hạn mẫu, không kết luận toàn bộ Wikidot không có ảnh vị trí.

Báo cáo chín trang nguồn (local, `data/media/reports/location-source-audit.json`) ghi rõ hai link bản đồ bên ngoài chưa truy cập/xác minh được. Ảnh vị trí chưa triển khai; muốn làm tiếp cần nguồn ảnh đáng tin và hợp đồng gắn ảnh với chunk/section/địa điểm cụ thể.

Tham chiếu: [hợp đồng ảnh](answer-images.md), [quy trình dữ liệu](format.md).

## Nhóm ngoài tám ô

Đích là tất cả 371 canonical gốc không parent thuộc 15 bảng dưới. Cả 371 đã khảo sát; có ảnh phù hợp không đồng nghĩa mọi đích đều có ảnh riêng trên trang nguồn.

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

Mỗi image_id được xem và duyệt tường minh, không dựa riêng vào tên/marker; nhiều ánh xạ dùng chung byte ảnh.

### Bố cục nguồn được hỗ trợ thêm

- locations: link ảnh gốc a.with-lb trong flex-left, chỉ namespace image-set:areas hoặc areas; không tải thumbnail/gallery ngoài phạm vi. The Dreg Heap dùng đường dẫn areas thực có trên trang.
- objects: master-image trong flex-infobox. covenants: master-image trong covenant-infobox; covenant_ranks: icon trong image-infobox có title khớp chính xác và namespace covenant-icons. Ảnh rank là huy hiệu covenant dùng chung, không phải hình riêng từng cấp.
- character_stats: icon menu trong bảng, title khớp tên. Trang Endurance có title ghi nhầm Attunement; chỉ chấp nhận fallback khi tên thực thể, slug trang và tên file endurance.png khớp nhau. Không dùng quy tắc này để gán icon stat cho stat_modifiers.
- endings: chỉ ảnh trophies trong đúng hàng có nhãn strong bằng tên kết thúc; caption **Biểu tượng minh hoạ …**. Bản The End of Fire (alternative) dùng chung biểu tượng minh hoạ của hàng nguồn, không khẳng định có trophy riêng hoặc là cảnh kết thúc.
- Redirect trang Wikidot đôi khi công bố URL HTTP; chỉ đúng host trang, không credentials/cổng lạ, được nâng thành request HTTPS. Giữ DNS pin/kiểm host từng hop, giới hạn ba redirect, HTML 2 MiB/ảnh 5 MiB, hash/giải mã/đường dẫn và duyệt thủ công.

### Những đích còn thiếu

Bảy enemies: Havel the Rock, Londor Pale Shade, Sword Master, Unkindled Apprentice, Unkindled Brigand, Unkindled Butcher, Unkindled Watchdog. Hai locations: Painted World of Ariandel, The Ringed City. Nguồn không có candidate hợp lệ trong bố cục đã kiểm; có trang enemygroup nhúng marker vào URL ảnh hỏng. Không dựng lại tên URL theo suy đoán.

116 đích còn lại thuộc infusions/prologue/quests/reinforcement/soul_transposition/stat_modifiers: trang quy tắc hoặc tổng hợp không có ảnh nhận diện riêng phù hợp trong phạm vi nguồn. Không lấy ảnh Coal của trang infusion, một cảnh Anri trên trang quests hoặc icon chỉ số để thay cho mọi bản ghi khác. Điều này không kết luận toàn bộ Wikidot không có ảnh liên quan ở nơi khác. Báo cáo đầy đủ 371 đích (local, `data/media/reports/catalog-extra.json`) giữ tên/ID/trang nguồn và trạng thái từng đích; báo cáo toàn bộ 1.588 đích (local, `data/media/reports/catalog.json`) gồm cả bảy đích mới chưa thu ảnh.

### Kiểm thử

[Snapshot 1.588 khóa gốc](../../backend/tests/fixtures/image_catalog_roots.json) cho phép test coverage chạy khi checkout không có CSV local-only; khi CSV có mặt, test kiểm thêm hash và tập khóa CSV. Dùng `data/media/reports/catalog.json` cùng phiên bản với CSV. Import chạy lại không nhân dòng và không đổi bốn bảng kiến thức. Test runtime dùng HTTP model giả, không tốn phí OpenAI.

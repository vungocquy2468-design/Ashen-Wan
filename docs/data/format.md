# Dữ liệu PostgreSQL

Máy local và VPS dùng `data/categories_vs2/` và collection `ashen_chunks_qwen3_v2`. Bản gốc `data/archive/categories_vs1.zip` dùng để dựng lại và kiểm chứng v2. Bốn bảng kiến thức nằm trong database `ashen_wan`. Alembic quản lý phiên bản bằng bảng `alembic_version`.

**Ảnh:** [data/media](image-catalog.md) có manifest 16 cột; migration `c6f2b9a4d831` tạo `entity_images`. Khóa chính image_id, FK table_name/entity_id đến entities; byte_size/width/height là integer, còn lại text theo [hợp đồng](answer-images.md). Có check hash/kind/review/MIME/kích thước/caption/credit và index ix_images_entity. Ảnh không được embedding; file ở mount chỉ đọc, chỉ metadata vào DB; ChatResponse/cache chỉ giữ metadata.

| Bảng | Khóa chính | Nội dung | Số dòng v1 / v2 |
| --- | --- | --- | ---: |
| entities | table_name, entity_id | Tên, cha/canonical, số chunk, metadata | 27.253 / 27.314 |
| chunks | chunk_id | Văn bản, section, nhóm ngữ cảnh, URL, token_count, metadata | 34.676 / 34.747 |
| relations | relation_id | Cạnh có hướng, đầu/đích, loại quan hệ, nhóm nguyên liệu, metadata | 26.197 / 26.258 |
| facts | table_name, entity_id | Toàn bộ hàng nguồn từ 39 CSV danh mục trong cột data JSONB | 27.253 / 27.314 |
| entity_images | image_id | Ánh xạ ảnh, hash, file, nguồn/ghi công và trạng thái duyệt; FK đến entities | 1.730 |
| users | user_id | Tài khoản Google/Discord: mã tài khoản phía provider (duy nhất theo provider), tên hiển thị, ảnh đại diện, `chat_blocked`. Không lưu email; quyền admin lấy từ `ADMIN_DISCORD_IDS`, không có cột role | theo người dùng |
| sessions | token_hash | Phiên đăng nhập: chỉ mã băm SHA-256 của cookie, hạn dùng; FK đến users, xóa tài khoản thì xóa phiên | theo người dùng |
| chat_usage | user_id, day | Số câu hỏi chat mỗi ngày (giờ Việt Nam), chỉ đếm, không lưu nội dung | theo người dùng |
| admin_actions | action_id | Log admin khóa/mở chat: ai, lúc nào, lý do | theo người dùng |

ID nguồn được giữ nguyên. Khóa thực thể luôn gồm cả tên bảng và ID. Foreign key kiểm tra cha/canonical, chủ sở hữu chunk/facts và hai đầu quan hệ. Các liên kết cha/canonical được kiểm tra cuối transaction để không phụ thuộc thứ tự CSV.

Mỗi cột `metadata` giữ nguyên toàn bộ hàng nguồn, gồm URL, giấy phép, trạng thái nguồn, NG/variant, level/infusion, branch và các phần tiếp nối. `facts.data` giữ các giá trị dưới dạng chuỗi đúng như CSV, kể cả ô trống, `None`, `N/A`, dấu %, chữ scaling và `+10`. Chưa ép kiểu số hàng loạt; khi làm tra cứu thông số cần xử lý kiểu và điều kiện riêng cho từng trường.

Tra cứu biến thể hiện lọc bằng chuỗi chính xác `chunks.metadata.level` và `chunks.metadata.infusion`, kết hợp tên trong entities. Facts được nối bằng cả table_name/entity_id để không lấy nhầm bản ghi có cùng tên. Ví dụ Heavy +10 của Lothric Knight Sword có physical_damage="190" theo snapshot này. Việc thêm nhánh tra cứu không đổi schema và không yêu cầu nạp lại dữ liệu/vector.

Giữ cả view và no_content trong entities/facts. Chỉ dùng text của chunks để tạo embedding. Chưa nạp README, báo cáo hoặc kế hoạch triển khai vào kho kiến thức.

Index PostgreSQL hỗ trợ tìm tên không phân biệt hoa/thường, chunk theo thực thể/section/nhóm ngữ cảnh và quan hệ hai chiều. Chưa có full-text search PostgreSQL. Vector được lưu riêng trong Qdrant, không thêm cột vector vào các bảng này.

Collection Qdrant mặc định `ashen_chunks_qwen3_v2` dùng Qwen 1.024 chiều/Cosine. Mỗi point có UUID5 ổn định từ chunk_id và payload gồm chunk_id, table_name, entity_id, section, source_url, content_hash, embedding_id. Metadata collection ghi cấu hình model để kiểm tra tương thích. Khi trả kết quả, backend lấy text hiện tại từ bảng chunks và bỏ vector nếu hash nguồn không còn khớp. Xem [quy trình index](../getting-started/installation.md#vectors).

Tra dữ liệu qua [API](../architecture/api.md); quy trình nạp PostgreSQL và tạo vector nằm trong [hướng dẫn cài đặt](../getting-started/installation.md#first-run).

Hỏi đáp `/api/chat` dùng lại những bảng và vector này, không thêm migration hoặc bảng chat. Backend cấp ID trích dẫn tạm từ 1 cho bằng chứng của từng request; ID đó không thay thế chunk_id/entity_id trong database. Model chỉ chọn ID; URL trong response lấy từ dữ liệu PostgreSQL. Không lưu câu hỏi/câu trả lời vào PostgreSQL; đáp án đã kiểm được cache ngắn hạn trong Redis ([performance.md](../agent/performance.md)).

Tên ngắn NPC được suy ra khi tra cứu từ entities.name; không thêm bảng alias hoặc ghi lại vector. Lấy ứng viên từ các bản ghi gốc, bỏ record_role=view/detail để các hàng stats/view không tạo lựa chọn trùng. Tên ngắn có nhiều ứng viên được xử lý bằng SQL trước bước embedding/sinh câu trả lời: lấy bằng chứng cho tối đa 3 đối tượng, không đổi entity_id hoặc tên lưu trong database.

## Kiểm tra khi nhập dữ liệu

### Dữ liệu v2 và kiểm tra lore

[Quy trình dựng v2](../getting-started/makefile.md#data-quality) đọc các bảng v1, bổ sung nội dung từ Wikidot rồi tạo lại các quan hệ và văn bản. V2 có [Coiled Sword](https://darksouls3.wikidot.com/key-item:coiled-sword) và [Coiled Sword Fragment](https://darksouls3.wikidot.com/tool:coiled-sword-fragment) với hai ID riêng. Các trang Evangelist Set, Cathedral Evangelist và Smouldering Ballista đã tải thành công. Bản mới có thêm bốn mảnh giáp Evangelist, Saint-tree Bellvine và Witchtree Branch.

Trong `categories_vs2/_reports`, `input_hashes.csv` ghi hash của bản gốc và HTML bổ sung, `lore_check.csv` so sánh từng trường lore cũ theo bảng và ID, `excluded_chunks.csv` ghi lý do lọc sau khi chia đoạn. Có 1.678 trường lore khớp SHA-256. Ba giá trị kỹ thuật gồm mẫu `armor:_template` bị loại và hai bản ghi Young Grass Dew chứa lệnh chuyển trang được thay bằng nội dung trang đích. Các ký hiệu liên kết trống chỉ được làm sạch trong `text`. Trường lore và `source_text` giữ văn bản gốc. Các phần tiếp nối được kiểm tra đủ và đúng thứ tự.

Ba trường `physical_damage` lấy từ số đầu của `raw_damage` khớp với bản xuất SoulsPlanner `base_stats.csv` cho Caestus Dark +10, Lothric Knight Sword Hollow +3 và Ringed Knight Paired Greatswords Unique +1. Các ô trống HP, Poise, Souls của NPC và enemy trùng với ô trống trong bảng NG của 50 trang nguồn đã lưu. Giữ nguyên trạng thái thiếu.
Bốn dòng Wikidot có bộ số thiếu hoặc sai định dạng. V2 đối chiếu [ds3-frame-dps cho App 1.15.2, Regulation 1.35](https://github.com/heyobi/ds3-frame-dps/tree/cfd6fc7c878bad86b5d1af40e21d5f6ef1ee693f) với bản xuất SoulsPlanner ngày 06/11/2026 (`new-weapons/entities.csv` nối `base_stats.csv` theo `weapon_id`). [Bộ xuất dữ liệu](https://github.com/heyobi/ds3-frame-dps/blob/cfd6fc7c878bad86b5d1af40e21d5f6ef1ee693f/tools/export_web.py) lấy chỉ số vũ khí từ DS3InventoryBuilder. Năm giá trị đầu của `lv[cấp]` là sát thương cơ bản trước cộng chỉ số, theo thứ tự vật lý, phép, lửa, sét, bóng tối. Chỉ cập nhật khi phần nguyên của cả năm số khớp SoulsPlanner.

V2 ghi bộ số đã đối chiếu vào năm cột và `raw_damage`. Bản gốc vẫn có trong v1 và `_reports/damage_check.csv`. URL gốc trên dòng nâng cấp giữ liên kết với vũ khí, `source_pages` lưu cả hai nguồn và URL trích dẫn của chunk dẫn tới [bảng thông số đã cố định phiên bản](https://raw.githubusercontent.com/heyobi/ds3-frame-dps/cfd6fc7c878bad86b5d1af40e21d5f6ef1ee693f/docs/data.json).

| Vũ khí | Wikidot gốc | SoulsPlanner |
| --- | --- | --- |
| Brigand Axe Lightning +9 | `01060/0/141/0` | `148/0/0/148/0` |
| Ricard's Rapier Deep +10 | `160/0/0/160` | `188/0/0/0/188` |
| Ricard's Rapier Fire +10 | `160/0/160/0` | `188/0/188/0/0` |
| Scimitar Raw +10 | `?/0/0/0/0` | `299/0/0/0/0` |

[Strength](https://darksouls3.wikidot.com/strength) là nguồn của hiệu ứng Two-handing ×1,5. Quan hệ `modifies_stat` đã trỏ tới Strength. Chỉ `modifier_source` thiếu đích vì v2 không có thực thể riêng cho thao tác cầm hai tay.

### Quy trình kiểm tra nguồn

Script kiểm tra manifest `_reports/source_manifest.csv`, schema, ID duy nhất, liên kết và hash nguồn trước khi nhập. Thứ tự ghi là entities → facts → chunks → relations, trong một transaction; lỗi thì rollback. Snapshot mới bỏ ID nhưng database còn hàng cũ sẽ bị từ chối; script chưa tự đồng bộ xóa.

Pandas đọc CSV theo nhóm 1.000 hàng, giữ các giá trị chuỗi và ô trống. SQLAlchemy/Psycopg upsert theo ID. Chạy lại cùng snapshot không nhân bản dữ liệu.

`token_count` trong CSV dùng cl100k_base, không phải số token Qwen. Bước embedding đếm lại bằng tokenizer của model và từ chối văn bản vượt giới hạn; không cắt âm thầm.

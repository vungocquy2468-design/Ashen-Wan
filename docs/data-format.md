# Dữ liệu PostgreSQL

Nguồn chỉ đọc: `data/categories_vs1/`. Bốn bảng kiến thức nằm trong database `ashen_wan`; Alembic quản lý phiên bản bằng bảng `alembic_version`.

**Ảnh:** [data/media](../data/media/README.md) có manifest 16 cột; migration `c6f2b9a4d831` tạo `entity_images`. Khóa chính image_id, FK table_name/entity_id đến entities; byte_size/width/height là integer, còn lại text theo [hợp đồng](answer-images.md). Có check hash/kind/review/MIME/kích thước/caption/credit và index ix_images_entity. Ảnh không được embedding; file ở mount chỉ đọc, chỉ metadata vào DB; ChatResponse/cache chỉ giữ metadata.

| Bảng | Khóa chính | Nội dung | Số dòng snapshot |
| --- | --- | --- | ---: |
| entities | table_name, entity_id | Tên, cha/canonical, số chunk, metadata | 27.253 |
| chunks | chunk_id | Văn bản, section, nhóm ngữ cảnh, URL, token_count, metadata | 34.676 |
| relations | relation_id | Cạnh có hướng, đầu/đích, loại quan hệ, nhóm nguyên liệu, metadata | 26.197 |
| facts | table_name, entity_id | Toàn bộ hàng nguồn từ 39 CSV danh mục trong cột data JSONB | 27.253 |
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

Collection Qdrant mặc định `ashen_chunks_qwen3_v1` dùng Qwen 1.024 chiều/Cosine. Mỗi point có UUID5 ổn định từ chunk_id và payload gồm chunk_id, table_name, entity_id, section, source_url, content_hash, embedding_id. Metadata collection ghi cấu hình model để kiểm tra tương thích. Khi trả kết quả, backend lấy text hiện tại từ bảng chunks và bỏ vector nếu hash nguồn không còn khớp. Xem [quy trình index](../README.md#vectors).

Tra dữ liệu qua [API](api.md); quy trình nạp PostgreSQL và tạo vector nằm trong [README](../README.md#first-run).

Hỏi đáp `/api/chat` dùng lại những bảng và vector này, không thêm migration hoặc bảng chat. Backend cấp ID trích dẫn tạm từ 1 cho bằng chứng của từng request; ID đó không thay thế chunk_id/entity_id trong database. Model chỉ chọn ID; URL trong response lấy từ dữ liệu PostgreSQL. Không lưu câu hỏi/câu trả lời vào PostgreSQL; đáp án đã kiểm được cache ngắn hạn trong Redis ([chat-performance.md](chat-performance.md)).

Tên ngắn NPC được suy ra khi tra cứu từ entities.name; không thêm bảng alias hoặc ghi lại vector. Lấy ứng viên từ các bản ghi gốc, bỏ record_role=view/detail để các hàng stats/view không tạo lựa chọn trùng. Tên ngắn có nhiều ứng viên được xử lý bằng SQL trước bước embedding/sinh câu trả lời: lấy bằng chứng cho tối đa 3 đối tượng, không đổi entity_id hoặc tên lưu trong database.

## Kiểm tra khi nhập dữ liệu

### Khoảng trống dữ liệu đã xác nhận

Kiểm tra trực tiếp CSV chính và PostgreSQL: chưa có thực thể tên chính xác `Coiled Sword`. Có `Coiled Sword Fragment` trong items với các đoạn effect, availability, lore…; hai tên không được tự coi là cùng một thực thể. Một số đoạn của địa điểm/vật phẩm khác có nhắc Coiled Sword nhưng chưa đủ bằng chứng trả lời đầy đủ câu hỏi về nơi sử dụng và công dụng.

Nguồn còn thiếu để bổ sung sau: [Coiled Sword — Key Item](https://darksouls3.wikidot.com/key-item:coiled-sword), khác với [Coiled Sword Fragment](https://darksouls3.wikidot.com/tool:coiled-sword-fragment). Chưa nhập nội dung mới vào dataset hoặc database. Khi bổ sung cần cập nhật đồng bộ các CSV liên quan và manifest/hash để bộ kiểm tra ingest vẫn hợp lệ, rồi cập nhật vector cho chunk mới. Không sửa câu trả lời trong code để bù cho dữ liệu chưa có.

### Quy trình kiểm tra nguồn

Script kiểm tra manifest `_reports/source_manifest.csv`, schema, ID duy nhất, liên kết và hash nguồn trước khi nhập. Thứ tự ghi là entities → facts → chunks → relations, trong một transaction; lỗi thì rollback. Snapshot mới bỏ ID nhưng database còn hàng cũ sẽ bị từ chối; script chưa tự đồng bộ xóa.

Pandas đọc CSV theo nhóm 1.000 hàng, giữ các giá trị chuỗi và ô trống. SQLAlchemy/Psycopg upsert theo ID. Chạy lại cùng snapshot không nhân bản dữ liệu.

`token_count` trong CSV dùng cl100k_base, không phải số token Qwen. Bước embedding đếm lại bằng tokenizer của model và từ chối văn bản vượt giới hạn; không cắt âm thầm.

# Dữ liệu PostgreSQL

Nguồn chỉ đọc: `data/categories_vs1/`. Bốn bảng kiến thức nằm trong database `ashen_wan`; Alembic quản lý phiên bản bằng bảng `alembic_version`.

| Bảng | Khóa chính | Nội dung | Số dòng snapshot |
| --- | --- | --- | ---: |
| entities | table_name, entity_id | Tên, cha/canonical, số chunk, metadata | 27.253 |
| chunks | chunk_id | Văn bản, section, nhóm ngữ cảnh, URL, token_count, metadata | 34.676 |
| relations | relation_id | Cạnh có hướng, đầu/đích, loại quan hệ, nhóm nguyên liệu, metadata | 26.197 |
| facts | table_name, entity_id | Toàn bộ hàng nguồn từ 39 CSV danh mục trong cột data JSONB | 27.253 |

ID nguồn được giữ nguyên. Khóa thực thể luôn gồm cả tên bảng và ID. Foreign key kiểm tra cha/canonical, chủ sở hữu chunk/facts và hai đầu quan hệ. Các liên kết cha/canonical được kiểm tra cuối transaction để không phụ thuộc thứ tự CSV.

Mỗi cột `metadata` giữ nguyên toàn bộ hàng nguồn, gồm URL, giấy phép, trạng thái nguồn, NG/variant, level/infusion, branch và các phần tiếp nối. `facts.data` giữ các giá trị dưới dạng chuỗi đúng như CSV, kể cả ô trống, `None`, `N/A`, dấu %, chữ scaling và `+10`. Chưa ép kiểu số hàng loạt; khi làm tra cứu thông số cần xử lý kiểu và điều kiện riêng cho từng trường.

Giữ cả view và no_content trong entities/facts. Chỉ dùng text của chunks để tạo embedding ở bước sau. Chưa nạp README, báo cáo hoặc kế hoạch triển khai vào kho kiến thức.

Index hỗ trợ tìm tên không phân biệt hoa/thường, chunk theo thực thể/section/nhóm ngữ cảnh và quan hệ hai chiều. Chưa thêm vector hoặc full-text search.

Ví dụ tra tên:

```sql
SELECT table_name, entity_id, name
FROM entities
WHERE lower(name) = lower('Fire Keeper');
```

Xem bảng và số lượng từ gốc dự án:

```powershell
docker compose exec postgres psql -U ashen_wan -d ashen_wan -p 15433
```

Trong psql, dùng `\dt`, `SELECT count(*) FROM entities;` và `\q` để thoát.

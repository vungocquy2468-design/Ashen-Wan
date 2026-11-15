# Nhập snapshot CSV

Chạy tại thư mục `backend`, với Python 3.13.5 và thư viện đã cài:

```powershell
.\.venv\Scripts\python.exe -B -m alembic upgrade head
.\.venv\Scripts\python.exe -B -m scripts.ingest --validate-only
.\.venv\Scripts\python.exe -B -m scripts.ingest
```

`--validate-only` chỉ đọc nguồn, không kết nối database. `--data-dir PATH` đổi thư mục nguồn; mặc định là `data/categories_vs1` của dự án. Danh sách CSV danh mục lấy từ `_reports/source_manifest.csv` và đối chiếu SHA-256 processed. Ba file rag được kiểm tra schema, ID duy nhất, liên kết, số chunk và hash nội dung.

Nhập entities trước, rồi facts, chunks, relations. `read_csv` dùng Pandas đọc mỗi nhóm 1.000 hàng thành DataFrame, chuyển thành các dict rồi yield từng hàng cho pipeline hiện có. `dtype=str` giữ ID và số dưới dạng chuỗi; `na_filter=False` giữ nguyên `N/A`, `NULL` và ô trống. `csv.reader` chỉ kiểm tra header/số cột trước khi Pandas đọc, tránh tự bù ô thiếu hoặc đổi tên cột trùng.

SQLAlchemy + Psycopg tiếp tục ghi theo batch 1.000 và quản lý một transaction cho toàn lần nhập. Không dùng `DataFrame.to_sql` để giữ cơ chế upsert và kiểm tra hiện có. Không tải toàn bộ nội dung CSV vào RAM; bước kiểm tra vẫn giữ các tập ID và số lượng. Upsert theo khóa chính giúp chạy lại không nhân bản và cập nhật các ID đã có. Lỗi ràng buộc, sai số lượng hoặc nguồn đổi trong lúc nhập sẽ rollback.

Database hiện dành cho một snapshot. Script không tự xóa hàng cũ nếu snapshot mới bỏ ID; kiểm tra số lượng sẽ từ chối trường hợp còn dữ liệu thừa và rollback. Đổi snapshot cần quy trình migration/đồng bộ rõ ràng sau này. Không chạy downgrade hoặc xóa volume để nhập lại.

Sau khi nhập, đối chiếu tổng từng bảng và số facts theo từng danh mục. Foreign key kiểm tra ID trên database. Đã kiểm tra thêm toàn bộ JSONB với CSV, chạy nhập hai lần và kiểm thử rollback/FK/giá trị trống.

Chạy kiểm thử tại backend:

```powershell
.\.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider
```

Để bật các kiểm thử tích hợp PostgreSQL, gồm kiểm tra kết nối với event loop mặc định (các thao tác ghi thử đều rollback):

```powershell
$env:TEST_POSTGRES = '1'
.\.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider
Remove-Item Env:TEST_POSTGRES
```

Không sửa CSV, không tải model, tạo embedding hay ghi dữ liệu vào Qdrant/Redis trong bước này.

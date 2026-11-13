# Nhập snapshot CSV

Chạy tại thư mục `backend`, với Python 3.13.5 và thư viện đã cài:

```powershell
.\.venv\Scripts\python.exe -B -m alembic upgrade head
.\.venv\Scripts\python.exe -B -m scripts.ingest --validate-only
.\.venv\Scripts\python.exe -B -m scripts.ingest
```

`--validate-only` chỉ đọc nguồn, không kết nối database. `--data-dir PATH` đổi thư mục nguồn; mặc định là `data/categories_vs1` của dự án. Danh sách CSV danh mục lấy từ `_reports/source_manifest.csv` và đối chiếu SHA-256 processed. Ba file rag được kiểm tra schema, ID duy nhất, liên kết, số chunk và hash nội dung.

Nhập entities trước, rồi facts, chunks, relations. Đọc theo hàng, ghi theo batch 1.000; không tải toàn bộ nội dung vào RAM. Dùng một transaction cho toàn lần nhập. Upsert theo khóa chính giúp chạy lại không nhân bản và cập nhật các ID đã có. Lỗi ràng buộc, sai số lượng hoặc nguồn đổi trong lúc nhập sẽ rollback.

Database hiện dành cho một snapshot. Script không tự xóa hàng cũ nếu snapshot mới bỏ ID; kiểm tra số lượng sẽ từ chối trường hợp còn dữ liệu thừa và rollback. Đổi snapshot cần quy trình migration/đồng bộ rõ ràng sau này. Không chạy downgrade hoặc xóa volume để nhập lại.

Sau khi nhập, đối chiếu tổng từng bảng và số facts theo từng danh mục. Foreign key kiểm tra ID trên database. Đã kiểm tra thêm toàn bộ JSONB với CSV, chạy nhập hai lần và kiểm thử rollback/FK/giá trị trống.

Chạy kiểm thử tại backend:

```powershell
.\.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider
```

Để bật ba kiểm thử tích hợp PostgreSQL (thao tác thử nghiệm đều rollback):

```powershell
$env:TEST_POSTGRES = '1'
.\.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider
Remove-Item Env:TEST_POSTGRES
```

Không sửa CSV, không tải model, tạo embedding hay ghi dữ liệu vào Qdrant/Redis trong bước này.

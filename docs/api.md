# API tra cứu PostgreSQL

Chạy PostgreSQL và backend tại gốc dự án:

```powershell
docker compose up -d --wait postgres
docker compose up --build backend
```

Mở http://localhost:28000/docs, nhóm `entities`. Các endpoint chỉ đọc dữ liệu, chưa dùng embedding hoặc LLM.

## Tìm thực thể

`GET /api/entities?name=Fire%20Keeper&table_name=npcs&limit=20&offset=0`

| Tham số | Ý nghĩa |
| --- | --- |
| name | Bắt buộc, 1–200 ký tự; không nhận tên chỉ có khoảng trắng |
| table_name | Tùy chọn, lọc bảng nguồn như npcs, weapons, weapons_upgrades |
| limit | Số mục/trang, mặc định 20, từ 1 đến 100 |
| offset | Số mục bỏ qua, mặc định 0, không âm |

Tìm một phần tên, không phân biệt hoa/thường. `%` và `_` được coi là ký tự văn bản, không phải wildcard. SQL dùng tham số; không ghép input thành câu SQL. Xếp tên khớp hoàn toàn trước, sau đó tên/bảng/ID để phân trang ổn định.

Response có `items`, `total`, `limit`, `offset`. Mỗi item có table_name, entity_id, name, source_url và record_role. Không tìm thấy trả HTTP 200 với danh sách rỗng. View và stats/upgrades vẫn là bản ghi riêng; lọc table_name để tránh nhầm loại.

## Chi tiết thực thể

`GET /api/entities/{table_name}/{entity_id}`

Lấy cả hai khóa từ kết quả tìm tên. Response gồm:

- `entity`: danh tính, cha/canonical, số chunk và metadata nguồn.
- `facts`: toàn bộ hàng CSV của đúng bản ghi, giữ nguyên chuỗi và ô trống.
- `chunks`: trang văn bản, URL và metadata; xếp theo unit_index, unit_part, chunk_index.
- `relations`: trang quan hệ đi ra và đi vào, thêm tên hai đầu from_name/to_name. Giữ hướng cạnh, group_id và bằng chứng nguồn; không tự suy diễn thêm cạnh.

`chunks` và `relations` đều có items, total, limit, offset. Dùng `chunks_limit`, `chunks_offset`, `relations_limit`, `relations_offset`; mặc định 20/0, limit từ 1–100. Cần tăng offset để đọc phần tiếp theo nếu total lớn hơn số items.

Chỉ trả dữ liệu của đúng (table_name, entity_id). Không tự gộp thông số các cấp/NG/infusion hoặc theo cha/canonical; có thể tra các ID đó ở lượt tiếp theo. Chưa có tìm kiếm vector hoặc xếp hạng ngữ nghĩa.

## Mã trạng thái

- 200: truy vấn thành công.
- 404: ID/bảng của endpoint chi tiết không tồn tại.
- 422: tên hoặc tham số phân trang không hợp lệ.
- 503: PostgreSQL không kết nối được hoặc truy vấn lỗi/quá hạn. Không trả chi tiết kết nối hoặc mật khẩu ra response.

Kết nối được lấy từ pool và trả lại sau request. Các truy vấn chạy trong transaction chỉ đọc, với statement_timeout 5 giây; timeout kết nối 5 giây. Backend vẫn khởi động được nếu PostgreSQL chưa chạy, các API tra cứu sẽ trả 503.

`/api/health` và `/api/health/connections` vẫn giữ chức năng cũ. Docker healthcheck TCP không tạo log HTTP; thao tác thử API của bạn vẫn hiện log truy cập.

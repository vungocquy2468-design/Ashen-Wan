# API tra cứu PostgreSQL và tìm kiếm vector

Muốn theo các file liên quan, xem [sơ đồ import của API tra cứu](code-guide.md#lookup); phần [khởi động và kiểm tra kết nối](code-guide.md#api) giải thích điểm bắt đầu của API.

Chạy PostgreSQL và backend tại gốc dự án:

```powershell
docker compose up -d --wait postgres qdrant redis
docker compose up --build backend
```

Mở http://localhost:28000/docs. Nhóm `entities` tra dữ liệu có cấu trúc; nhóm `search` dùng embedding và Qdrant. Các endpoint truy vấn không sửa PostgreSQL hoặc Qdrant; chưa gọi LLM.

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

Chỉ trả dữ liệu của đúng (table_name, entity_id). Không tự gộp thông số các cấp/NG/infusion hoặc theo cha/canonical; có thể tra các ID đó ở lượt tiếp theo. Endpoint này vẫn tra PostgreSQL trực tiếp.

## Tìm kiếm ngữ nghĩa

`GET /api/search?query=Who%20is%20the%20Fire%20Keeper%3F&limit=5&table_name=npcs`

| Tham số | Ý nghĩa |
| --- | --- |
| query | Câu hỏi bắt buộc, 1–4.000 ký tự, bỏ khoảng trắng hai đầu; không nhận câu hỏi trống |
| limit | Tối đa số chunk trả về, mặc định 5, từ 1 đến 20 |
| table_name | Tùy chọn, lọc danh mục như npcs, items, weapons |

Phải chạy [script index vector](../README.md#vectors) trước. API dùng model trong cache local, không tự tải model khi nhận request. Lần truy vấn đầu tiên nạp model vào bộ nhớ nên chậm hơn; các lần sau dùng lại model. Backend Docker mặc định chạy CPU; [file override GPU](../README.md#docker-gpu) cho phép API và index dùng CUDA trong container.

Luồng: embedding câu hỏi bằng Qwen → Qdrant tìm điểm gần nhất → PostgreSQL lấy văn bản gốc theo chunk_id → trả `items` và `limit`. Mỗi item có chunk_id, table_name, entity_id, entity_name, section, text, source_url và score. Score là độ tương đồng Cosine, không phải xác suất câu trả lời đúng. Chưa có câu trả lời do LLM viết.

Một thực thể có thể có nhiều chunk trong kết quả. Vector bị lỗi thời do text PostgreSQL đổi hoặc chunk bị xóa sẽ bị bỏ qua, nên số items có thể ít hơn limit; cần index lại để cập nhật. Lệnh index thử với `--limit` chỉ tạo một phần kho tìm kiếm.

Ví dụ nhập query trong Swagger:

- `Fire Keeper giúp Ashen One như thế nào?` — có thể lọc table_name=npcs.
- `Which item increases the Estus Flask count?` — có thể lọc table_name=items.
- `Chiếc nhẫn nào liên quan đến Artorias và tăng poise?` — có thể lọc table_name=rings.

## Mã trạng thái

- 200: truy vấn thành công.
- 404: ID/bảng của endpoint chi tiết không tồn tại.
- 422: tên, query, phân trang không hợp lệ hoặc câu hỏi vượt giới hạn token embedding.
- 503: PostgreSQL không kết nối được hoặc truy vấn lỗi/quá hạn. Không trả chi tiết kết nối hoặc mật khẩu ra response.
- 503 cho /api/search: Qdrant không sẵn sàng, collection chưa index/khác cấu hình, thiếu model cache hoặc inference lỗi. Response chỉ trả thông báo chung.

Kết nối được lấy từ pool và trả lại sau request. Các truy vấn chạy trong transaction chỉ đọc, với statement_timeout 5 giây; timeout kết nối 5 giây. Backend vẫn khởi động được nếu PostgreSQL chưa chạy, các API tra cứu sẽ trả 503.

`/api/health` và `/api/health/connections` vẫn giữ chức năng cũ. Docker healthcheck TCP không tạo log HTTP; thao tác thử API của bạn vẫn hiện log truy cập.

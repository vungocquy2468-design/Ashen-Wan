# Lộ trình Ashen Wan

[Mục lục](README.md) · [Quyết định kỹ thuật](decisions.md) · [Bước tiếp theo](decisions.md#bước-tiếp-theo)

## Hiện tại

| Hạng mục | Kết quả đã kiểm tra | Chi tiết |
| --- | --- | --- |
| Mã nguồn | [PR #8](https://github.com/vungocquy2468-design/Ashen-Wan/pull/8) đã đưa bộ tài liệu và `make docs-check` vào `main` tại `6cf3bda`. VPS chạy cùng bản này. | [Khởi động](../README.md#daily-use) |
| Vận hành | VPS chạy 5 dịch vụ web, API và lưu trữ đều healthy, cùng bot Discord kết nối Gateway. Web trả HTTP 200. Đã kiểm tra tìm kiếm, ảnh và 34.747 vector v2. | [Triển khai](deployment/deploy.md) |
| Discord | Bot chạy trên VPS. Đã đối chiếu kênh, chế độ hỏi và danh sách quản trị với local. Đã kiểm tra quyền kênh, API điều khiển và việc ẩn `/ask`. Local đã kiểm tra `make dev` bật 5 dịch vụ và bỏ qua bot dù có token giả. `make bot` dừng khi thiếu token và đã qua kiểm tra luồng đăng ký, khởi động với container mô phỏng ngắt mạng. Chưa thử tin nhắn thật sau khi chuyển. | [Bot](discord/bot.md) |
| Dữ liệu | Snapshot v2 có 27.314 thực thể, 34.747 chunk và vector, 26.258 quan hệ. Đã đối chiếu 52 tệp và giữ 1.678 trường lore. Bản v1 lưu riêng trong `data/archive/categories_vs1.zip`. | [Dữ liệu](data/format.md) |
| Máy mới | Đã thử `make setup-check` cho CSV và backup. Trên Docker local riêng, nhập rồi khôi phục vào volume trống được cùng 34.747 chunk, 1.730 dòng ảnh và 16 vector mẫu. `make model` nạp từ cache. Web và hai chế độ tìm kiếm trả HTTP 200. Chưa thử toàn bộ vector và cache trống trên máy khác. | [Cài đặt](getting-started/installation.md) |
| Ảnh | 1.450/1.588 thực thể gốc có ảnh đã duyệt, trong đó 1.204/1.217 thuộc tám nhóm chính. | [Danh mục](data/image-catalog.md) |
| Agent | Tối đa 3 lượt mỗi lần chạy. Thiếu nguồn cho phép bắt đầu lại đúng một lần. Số HTTP tính riêng. | [Ngân sách](agent/restart.md) |
| Kiểm thử trước đây | 762 unit backend và 17 test bot ở mốc tích hợp Discord. Tra cứu v2 đạt 40/40 và 46/46. Bộ C đạt 36/44 trước khi sửa. | [Đánh giá](agent/evaluation.md) |
| Tìm kiếm | Trên 310 câu độc lập, số câu khớp đoạn nguồn trong top 5 tăng từ 154 lên 271. Bộ H đã dùng để chỉnh, đạt 78/90. | [Mốc đo](agent/evaluation.md#mốc-đo-với-vs2-local) |
| Chat thật | Bộ F tăng từ 42/50 lên 48/50. Bộ G có 200 câu, đã kiểm tra tìm kiếm trên 175 câu độc lập. Chưa chạy chat trả phí cho bộ G trên phiên bản này. | [Giai đoạn 7](agent/evaluation.md#giai-đoạn-7) |
| Tài liệu | Đã tổ chức theo chủ đề. Kiểm thử local đạt 762 bài backend, 17 bài bot và 4 bài kiểm tra công cụ. `make docs-check` kiểm liên kết và lệnh Make. Chưa chạy lại tích hợp hoặc gọi model thật. | [Cách kiểm tra](README.md#kiểm-tra-tài-liệu) |

## Việc còn mở

| Mục | Trạng thái | Ghi chú |
| --- | --- | --- |
| Dữ liệu còn thiếu | ◐ | Quan hệ Two-handing, 40 dòng chỉ số enemy thiếu nội dung. Giữ 17 đoạn trùng liên quan đến phần tiếp nối. |
| Đánh giá lại chat | ◐ | Chưa chạy lại tám ca sau khi sửa. Cần tách lỗi chọn nguồn, thiếu bằng chứng và thiếu bảng chỉ số. |
| Lời bình ngoài nguồn | ◐ | Kiểm quote chứng minh nguồn của trích dẫn, chưa chặn câu chữ thêm nhận xét không có trong nguồn |
| Ảnh còn thiếu | ☐ | Ảnh vị trí/bản đồ chưa có nguồn đối chiếu được; 13 đối tượng tám nhóm chính và 125 đối tượng nhóm khác chưa có ảnh nhận diện |
| Kiến trúc K2 | ☐ | `storage/qdrant` import `embedding_config`/`embedding_id` từ `rag/embeddings.py`: tách cấu hình embedding xuống tầng thấp hơn |
| Kiến trúc K3 | ☐ | `services/chat_service.py` import schema tầng API (`ChatResponse`, `Source`): chuyển kiểu dùng chung xuống |
| Kiến trúc K4 | ☐ | File rỗng `rag/pipeline.py`, `rag/reranker.py`: xóa hoặc giữ đến khi có code |
| Migration | ☐ | `alembic check` lệch index `ix_chunks_text_fts` có sẵn |
| Tài khoản | ☐ | Thu hồi phiên đăng nhập |
| Vận hành | ☐ | eKYC tên miền (hết hạn 06/12/2027); tắt SSH bằng mật khẩu; cron `make backup` trên VPS; GitHub Actions deploy |

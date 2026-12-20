# Tài liệu Ashen Wan

[Trang chủ dự án](../README.md) · [Trạng thái và việc còn mở](roadmap.md) · [Quyết định kỹ thuật](decisions.md)

## Chạy dự án

| Nhu cầu | Hướng dẫn |
| --- | --- |
| Chuyển sang máy mới | [Cài từ CSV hoặc khôi phục backup, kiểm tra máy với `make setup-check`](getting-started/installation.md) |
| Tìm lệnh và xử lý lỗi | [Makefile](getting-started/makefile.md) |
| Kết nối Discord | [Cài bot, bật hỏi đáp và đổi kênh](discord/bot.md) |
| Kiểm tra container, cổng và log | [Vận hành Docker](deployment/operations.md) |
| Triển khai, sao lưu hoặc khôi phục VPS | [Hướng dẫn hiện hành cho v2](deployment/deploy.md) |

## Đọc và sửa mã nguồn

- [Sơ đồ hệ thống](architecture/overview.md) mô tả đường đi của câu hỏi. [Hướng dẫn đọc code](architecture/code-guide.md) chỉ ra các file và trách nhiệm từng tầng.
- [API](architecture/api.md) mô tả đầu vào, đầu ra và mã lỗi. [Web React](architecture/frontend.md) giải thích giao diện, tài nguyên và cách chạy trên host.
- [Dữ liệu v2](data/format.md) mô tả CSV và quan hệ. [Danh mục ảnh](data/image-catalog.md) hướng dẫn thu và duyệt ảnh. [Ảnh trong câu trả lời](data/answer-images.md) mô tả điều kiện hiển thị.
- Tài khoản web dùng [Google](authentication/google.md) hoặc [Discord OAuth](authentication/discord.md). Xem [quyền quản trị](authentication/admin.md) và [hạn mức khách](authentication/guest-quota.md). Đăng nhập Discord trên web và bot Gateway có cấu hình riêng.

## Agent và đánh giá

| Câu hỏi | Tài liệu chính |
| --- | --- |
| Agent chọn công cụ và kết thúc khi nào? | [Lượt và công cụ](agent/turns-and-tools.md) |
| Nếu thiếu nguồn thì sao? | [Điều kiện bắt đầu lại](agent/restart.md) |
| Đổi model, timeout và HTTP retry ở đâu? | [Cấu hình OpenAI](agent/openai.md) |
| Vì sao câu hỏi chậm và cần đọc log nào? | [Cache và hiệu năng](agent/performance.md) |
| Các bộ câu hỏi, kết quả và chi phí ở đâu? | [Đánh giá tìm kiếm và chat](agent/evaluation.md) |

## Học và tra cứu lịch sử

[Ghi chú học tập](learning/notes.md) giải thích các khái niệm nền tảng. [Lần cài VPS đầu tiên](deployment/vps-walkthrough.md) ghi lại quá trình dùng v1. Khi vận hành, dùng [hướng dẫn v2](deployment/deploy.md).

## Kiểm tra tài liệu

Chạy `make docs-check` tại gốc dự án với Git và Python 3.10 trở lên. Trên Linux có thể chỉ định `make docs-check DOCS_PYTHON=python3`. Lệnh đọc các file Markdown được Git theo dõi và Makefile trên máy, không gọi mạng, model hay Docker.

- Liên kết tương đối phải trỏ đến tệp hoặc thư mục có trong Git. Thêm từng tệp tài liệu mới vào index bằng `git add` trước khi kiểm tra. Dùng đường dẫn tương đối tính từ trang đang đọc.
- Dùng liên kết Markdown trực tiếp và tiêu đề hoặc thẻ `<a id="...">` cho đích trong trang. Với dữ liệu riêng, ghi đường dẫn local dưới dạng mã nội dòng.
- Đặt ví dụ lệnh trong dấu backtick hoặc khối mã. Trình kiểm tra đối chiếu tên tác vụ với Makefile mà không thực thi lệnh.
- Liên kết ngoài và nội dung nghiệp vụ cần người viết xác minh riêng. Khi thay đổi hành vi, sửa trang chính của chủ đề rồi dẫn liên kết từ trang tóm tắt.

Để kiểm thử chính công cụ, chạy `python scripts/test_check_docs.py`. Bộ kiểm thử tạo kho Git tạm với các liên kết đúng và sai, độc lập với dữ liệu dự án.

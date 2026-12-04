# Session: Xác định vị trí gọi LLM

- Ngày: 2026-12-03
- Số thứ tự trong ngày: 01
- Phạm vi: Frontend + Tài liệu
- Nội dung chính theo phạm vi: đọc code Backend và chỉ ra nơi gửi request nhà cung cấp cũ, điều phối agent, prompt và cấu hình model.

## Yêu cầu

Người dùng hỏi chỗ viết lệnh gọi mô hình LLM trong dự án.

## Công việc đã thực hiện

- Đọc CLAUDE.md, danh sách/mẫu và bản ghi session mới nhất; đối chiếu roadmap, decisions với code hiện có.
- Xác định backend/app/rag/generator.py dùng httpx gửi POST đến nhà cung cấp cũ REST Interactions API; call_agent dựng payload, _post gửi request, _with_fallback xử lý retry/model dự phòng. request_json dành cho đầu ra JSON của bộ chấm offline.
- Đối chiếu luồng API chat → chat_service → run_agent → call_agent → _post; prompt trong backend/app/rag/prompts/agent.md, công cụ trong backend/app/rag/agent/tools.py và cấu hình model trong backend/app/config.py.
- Giữ nguyên các thay đổi code/tài liệu có sẵn trong working tree; chỉ thêm bản ghi này và liên kết trong danh sách session.

## File thay đổi

- docs/history-session/2026-12-03-01-vi-tri-goi-llm.md (mới).
- docs/history-session/README.md (thêm liên kết).

## Kiểm tra

- Đọc và tìm kiếm code tĩnh, kiểm tra git status; xác nhận vị trí các hàm và lệnh POST thực tế.
- Không chạy test, build, Docker, benchmark hoặc gọi nhà cung cấp cũ vì chỉ giải thích vị trí code, không thay hành vi ứng dụng.

## Việc còn dở và bước tiếp theo

Không có; đã xác định vị trí gọi LLM để trả lời người dùng. Tiếp tục cập nhật cùng bản ghi này nếu có yêu cầu tiếp theo trong cuộc trò chuyện.

## Bổ sung — Gộp các nhánh vào develop và chỉ giữ main/develop

### Yêu cầu và kiểm tra trước gộp

- Người dùng yêu cầu gộp các nhánh khác vào develop rồi xóa chúng, chỉ giữ main và develop. Yêu cầu này cho phép commit phần việc đang dở trước khi gộp.
- Có đúng ba nhánh local: main, develop và codex/show-all-answer-images; hai nhánh sau cùng tại e5317f5, chỉ một worktree. Remote-tracking hiện chỉ có origin/main và origin/develop; không fetch/push hoặc xóa remote.
- Thay đổi chưa commit gồm hai file UI hiện toàn bộ ảnh, tài liệu/kiểm chứng liên quan và lịch sử tư vấn từ phiên trước. Không có thay đổi Backend.
- Áp dụng git-workflow-and-versioning và code-review-and-quality; rà soát đúng yêu cầu, độ đơn giản, ranh giới module, an toàn link và hiệu năng: render mọi ảnh trong hợp đồng tối đa 10, giữ lazy loading/dialog/focus, không có lỗi chặn merge.
- Chạy mới npm test: 13 đạt, không skip; npm run build: typecheck và Vite production build đạt. git diff --check đạt. Hai hash source LF-normalized khớp runtime_source_hashes_lf_normalized trong docs/all-answer-images-evaluation.json, nên giữ bằng chứng browser trước đó; không chạy lại browser, Backend test, Docker hoặc nhà cung cấp cũ trong lượt này.
- Chuẩn bị tách commit UI/tài liệu và lịch sử, sau đó fast-forward develop và xóa nhánh bằng git branch -d. Kết quả thực tế sẽ bổ sung sau thao tác.

### Kết quả gộp và dọn nhánh

- Đã tạo commit 6cf04a7 (UI/tài liệu/kiểm chứng) và c9d5c6e (lịch sử). Fast-forward develop e5317f5→c9d5c6e thành công, không xung đột.
- Đối chiếu tree develop và nhánh tính năng giống nhau, xác nhận nhánh là tổ tiên develop rồi xóa bằng git branch -d codex/show-all-answer-images; không dùng -D.
- Xác nhận chỉ còn hai nhánh local main/develop; HEAD ở develop, main vẫn 651475f1c8bea0c06cd3fc5030b5e1649be9dfa2. Working tree sạch sau merge; tiếp tục commit tài liệu kết quả để giữ trạng thái sạch khi chốt. Không push/fetch hoặc đổi remote.
- Cập nhật trạng thái hiện tại trong README, roadmap, decisions, tasks/plan, tasks/todo, báo cáo UI và lịch sử/index. Các mục phiên trước được giữ làm lịch sử. Không sửa thêm code sau bộ test/build đã đạt.
- Hoàn tất yêu cầu; chưa chạy lại Backend test/browser/Docker vì chỉ commit/gộp đúng cây source đã kiểm.

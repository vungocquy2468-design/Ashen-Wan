# Ashen Wan

Hệ thống hỏi đáp có nguồn về Dark Souls III: backend FastAPI (PostgreSQL, Qdrant, Qwen3 embedding, Gemini Flash-Lite free tier), web React, bot Discord (mới có khung). Người dùng làm việc bằng tiếng Việt.

## Đọc trước khi làm

- Tiến độ, việc đang dở: `docs/roadmap.md` (đoạn **Hiện tại** đầu file + bảng trạng thái của phần mới nhất) và mục **Bước tiếp theo** cuối `docs/decisions.md`.
- Lý do một lựa chọn kỹ thuật: tìm theo ngày trong `docs/decisions.md` (nhật ký, giữ nguyên mục cũ).
- Luồng chat và tầng code: `docs/architecture.md` (mục 0 đọc nhanh), `docs/code-guide.md` (cây import, vai trò từng file).
- Lệnh Make và lỗi thường gặp: `docs/makefile.md`.

## Kiến trúc chat hiện tại (Phần C)

Chat là **agentic RAG một agent**: Gemini tự chọn công cụ (`backend/app/rag/agent/tools.py`), tự viết chuỗi tìm kiếm; server chỉ chạy công cụ được gọi, giữ ngân sách `AGENT_MAX_ROUNDS=3` (lượt cuối chỉ `final_answer`) và đối chiếu đoạn trích. Agent làm sai thì sửa ở **mô tả công cụ, hành vi công cụ hoặc `prompts/agent.md`**, giữ luồng chat không có router, planner hay regex đoán ý. `GET /api/search` vẫn dùng pipeline quy tắc (`retriever.py`).

Tầng phụ thuộc: API → service → RAG → storage; `tests/unit/test_architecture.py` chặn import ngược.

Mục tiêu chat: lấy đủ bằng chứng ở lượt 1, trả lời ở lượt 2; lượt 3 chỉ dự phòng khi thiếu thông tin. Trần 3 lượt được chặn ở cả cấu hình và vòng lặp. `find_entity` kèm bằng chứng của tối đa 3 ứng viên, ưu tiên tên khớp chính xác; `get_entity` kèm chỉ số gốc và dùng cùng cơ chế tìm tên gần đúng nếu tên chính xác không có. Agent kiểm tra ứng viên trước khi dùng. `search(read_sections=[...])` đọc thêm một chunk mỗi nhóm section cho tối đa 3 đối tượng tìm được. Mọi tối ưu phải giữ nguồn và độ đúng.

## Cách làm việc

- Khi sửa tra cứu nhiều section, giữ cách chọn trong `find_entity_chunks`: lấy một chunk mỗi nhóm được yêu cầu trước khi lấy chunk thứ hai; tôn trọng thứ tự nhóm và limit. Đọc [docs/code-guide.md](docs/code-guide.md#chat), kiểm PostgreSQL và đo trước/sau; không suy ra giảm lượt ổn định từ một lần Gemini chạy.

- Khi sửa/đo cache hoặc log chat, đọc [docs/chat-performance.md](docs/chat-performance.md): TTL 600 giây, hit có 0 lượt/0 HTTP; evaluate-chat dùng `use_cache=false`. Sau ingest/index thay dữ liệu, tăng `CHAT_CACHE_VERSION` rồi tạo lại backend.

- **Đo trước, sửa sau**: mỗi thay đổi tra cứu chạy lại bộ đánh giá; ghi số đo vào roadmap/decisions.
- Code đơn giản, có type hint, comment chỉ giải thích lý do.
- Mỗi bước xong, báo trong chat các file đã sửa theo nhóm (code, test, tài liệu).
- Sửa code thì cập nhật **mọi** `.md` liên quan; chốt phiên bằng cách cập nhật bảng trạng thái trong `roadmap.md` và **Bước tiếp theo** trong `decisions.md`.
- Commit message mô tả việc đã làm; làm việc lớn trên nhánh riêng.
- Asset giao diện chỉ lấy từ Dark Souls III; không có nguồn DS3 thì tự vẽ.

## Chạy và kiểm thử

- Người dùng chạy app bằng `make dev` (build → `alembic upgrade head` → bật API/web). Sau khi sửa Python, image cần build lại.
- Unit test: `cd backend && .venv/Scripts/python -m pytest tests/unit -q` (image runtime không có pytest).
- Integration: thêm `TEST_POSTGRES=1`, cần container PostgreSQL đang chạy (`make up`); `TEST_QDRANT=1` cho test vector.
- Script chạy ngoài Docker không tự đọc `.env`: nạp `GEMINI_*` vào biến môi trường trước, không in key ra.
- Trong Git Bash, `make evaluate*` bị đổi đường dẫn `/cases`: đặt `MSYS_NO_PATHCONV=1` hoặc chạy từ PowerShell.

## Hạn mức Gemini (free tier: 15 request/phút, 500 request/ngày)

- Không tốn: unit/integration test, `make evaluate` (chỉ tra cứu).
- Tốn: thử `/api/chat` (1–3 lượt agent/câu; retry/model dự phòng có thể tăng HTTP request, tối đa 3 HTTP/lượt), `make evaluate-chat` (cả bộ ~110 lượt trước retry; ưu tiên `ONLY="…"`), `JUDGE=1` (thêm một lần gọi judge/câu, cũng có retry/fallback). Báo dự kiến trước khi chạy nhiều; không chạy song song với lúc người dùng đang thử tay.
- Gặp 429 thì chờ hạn mức hồi (ngày mới tính theo giờ Thái Bình Dương), không thử lại liên tục.

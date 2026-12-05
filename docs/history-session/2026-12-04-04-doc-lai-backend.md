# Session: Chuyển sang OpenAI và bắt đầu lại một lần

- Ngày: 2026-12-04 · Phạm vi: Frontend + Backend + Tài liệu
- Bản đầy đủ (358 dòng) trong lịch sử Git; cấu hình chi tiết ở `docs/openai-migration.md`, hợp đồng bắt đầu lại ở `docs/chat-restart.md`.

## Đã làm

- Tư vấn chuyển OpenAI, ngân sách token, quy mô 10–50 người dùng.
- Thay nhà cung cấp cũ bằng OpenAI Responses, model `gpt-6-luna`, reasoning low; key trong `.env` (ignore). Prompt và mô tả công cụ giữ nguyên.
- Dọn tên/code/comment/tài liệu/cache của provider cũ, giữ số đo lịch sử. Rà lại: 0 file văn bản, 0 tên file, 0 biến `.env` cũ trong workspace/runtime.
- Thiếu thông tin/nguồn thì service bắt đầu lại từ lượt 1 đúng một lần (tối đa sáu lượt/câu); lần hai vẫn thiếu trả thông báo cố định, không hiện đáp án chưa kiểm.
- Commit `afdb41c`/`65d6af2`, fast-forward develop, xóa hai nhánh tính năng; chỉ giữ `develop`/`main` local.

## Kiểm tra

474 unit / 29 integration / 9 runtime mock và 1 câu thật (chuyển OpenAI); sau phần bắt đầu lại: 493 unit, 13 web, build, 13 runtime mock đạt.

## Còn dở

Chưa push; chưa benchmark 44 câu hoặc thử tải 50 người.

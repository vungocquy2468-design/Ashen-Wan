# Session: Gộp các nhánh vào develop, trừ main

- Ngày: 2026-12-05 · Phạm vi: Git, Tài liệu

## Đã làm

- Fetch origin; chỉ codex/google-login có commit chưa vào develop.
- Gộp fast-forward develop từ d2e8ad0 đến ca2d486, gồm OAuth/bảng tài khoản 3db602d và rút gọn lịch sử ca2d486; không xung đột.
- Mọi nhánh local/remote trừ main đã nằm trong develop; giữ nhánh nguồn, không push/xóa remote.
- Main local/origin giữ 651475f; .env và thay đổi local .env.example giữ nguyên SHA-256, .env.example không đưa vào commit.

## File

- Code/test: nhận nguyên các file đã commit trên nhánh nguồn, không sửa logic.
- Tài liệu: docs/roadmap.md, docs/decisions.md, docs/history-session/README.md và bản ghi này.

## Kiểm tra

- Backend: 575 unit đạt; mutation issuer bị ba test bắt, khôi phục nguyên byte và 77 test auth đạt.
- Web: 19 test, TypeScript/Vite build đạt; git diff --check cho nhánh nguồn đạt.
- Không chạy lại integration/browser/OpenAI; Docker Compose không có service đang chạy.

## Còn dở

- Chưa push; thay đổi có sẵn trong .env.example vẫn chưa commit.
- Quota/usage/admin/hàng chờ theo yêu cầu riêng; xem Bước tiếp theo trong docs/decisions.md.

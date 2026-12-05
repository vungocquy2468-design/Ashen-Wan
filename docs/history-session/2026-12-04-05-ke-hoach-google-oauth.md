# Session: Google/Discord OAuth và SDK OpenAI

- Ngày: 2026-12-04 (kéo sang 05/12) · Phạm vi: Frontend + Backend + Tài liệu
- Báo cáo chi tiết: [google-login.md](../google-login.md), [discord-login.md](../discord-login.md), [oauth-login-plan.md](../oauth-login-plan.md), [openai-migration.md](../openai-migration.md), [frontend.md](../frontend.md) (Bảng tài khoản).

## Đã làm

- **Kế hoạch OAuth**: OAuth phía server, cookie HttpOnly chứa token ngẫu nhiên, DB lưu SHA-256, không lưu email, role `user`/`admin`, quyền kiểm ở backend.
- **SDK OpenAI** (`8eb10bd`): `generator.py` dùng SDK chính thức, `max_retries=0` để giữ retry/deadline riêng; pin `openai 3.63.0`, `httpx2 2.16.0`, `opentelemetry-api 1.45.2` (1.46.0 làm FastAPI lỗi). Đã gộp develop, xóa nhánh.
- **Google login** (nhánh `codex/google-login`): Authorization Code + PKCE/OIDC, state Redis gắn trình duyệt, me/logout/CSRF, giao diện đăng nhập/đăng xuất.
- **Discord login**: scope `identify`, PKCE, kiểm issuer, dùng chung cơ chế phiên; hai provider là hai user riêng.
- **Bảng tài khoản** mở từ nút bánh răng ở chân thanh bên (`AccountMenu.tsx`), hỗ trợ bàn phím, mobile 390/320px.
- Tư vấn user/admin: admin đầu tiên cấp thủ công bằng SQL theo `user_id`; xem DB bằng pgAdmin/DBeaver (`127.0.0.1:25432`).

## Kiểm tra

- SDK: 497 unit, 12 ca runtime với HTTP giả, 0 lần gọi OpenAI thật.
- OAuth cuối: 575 unit + 13 integration (PostgreSQL/Redis thật), 19 web test, build, browser desktop/390px đạt; 5 service Docker healthy.
- User xác nhận Google và Discord thật: đăng nhập, tải lại, đăng xuất đều được.

## Còn dở

- `codex/google-login` chưa commit/gộp/push.
- Chưa có quota/usage/admin/rate limit/hàng chờ; chat khách vẫn mở nên chưa chặn chi phí API.
- Chưa cấp admin (users hiện đều là `user`); chưa deploy HTTPS.

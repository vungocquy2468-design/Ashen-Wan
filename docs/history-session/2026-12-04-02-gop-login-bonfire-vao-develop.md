# Session: Gộp login-bonfire vào develop

- Ngày: 2026-12-04 · Phạm vi: Frontend + Backend + Tài liệu

## Đã làm

- Commit phần đang làm của `feature/login-bonfire`: schema/test users-sessions (`472eb02`), giao diện màn vào/Dùng thử và tài liệu (`a5539a5`), bản ghi (`c711167`).
- `git merge --ff-only` vào develop: `1599ccf` → `c711167`, không xung đột. Giữ nhánh tính năng; video `login.webm/mp4` vẫn local (ignore).

## Kiểm tra

455 unit, 4 integration users/sessions, 13 web test, build, browser màn vào đạt; migration upgrade/downgrade/upgrade đạt.
`alembic check` chỉ báo lệch index `ix_chunks_text_fts` có sẵn từ trước, không do thay đổi này.

## Còn dở

OAuth, giới hạn câu hỏi, admin (đã làm OAuth ở phiên 04/12-05); lệch index Alembic xử lý sau.

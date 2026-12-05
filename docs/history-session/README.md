# Lịch sử session

Tóm tắt ngắn các phiên có thay đổi file (code, tài liệu, Git). Quyết định kỹ thuật và việc còn dở chính thức nằm ở `docs/decisions.md` (**Bước tiếp theo**) và `docs/roadmap.md`; thư mục này chỉ là mục lục phiên.

## Cách ghi

- Chỉ ghi khi phiên **thay đổi file**. Hỏi đáp, tư vấn, hướng dẫn thao tác trên web không ghi.
- Tên file `YYYY-MM-DD-NN-chu-de.md` (ngày Việt Nam, `NN` từ `01`); dùng [template](template.md). Mỗi bản ghi tối đa khoảng 40 dòng: cập nhật, không nối thêm từng lượt.
- Mỗi dòng bảng dưới đây một câu ngắn.
- Không ghi mật khẩu, API key, nội dung `.env`.
- Bản ghi cũ dài đã được rút gọn ngày 05/12/2026; bản đầy đủ xem bằng `git log -p -- docs/history-session/`.

## Các session

| Ngày | Phạm vi | Nội dung |
| --- | --- | --- |
| 05/12/2026 | Git + BE + Test + Tài liệu | [Gộp nhánh và quản lý quyền chat](2026-12-05-02-gop-cac-nhanh-vao-develop.md): hủy trial cũ rồi làm codex/admin-account-access bỏ dùng thử, admin danh sách/khóa/mở chat; develop giữ nguyên, chưa merge/push. |
| 05/12/2026 | Tài liệu | [Rút gọn lịch sử session](2026-12-05-01-rut-gon-lich-su-session.md): nén bản ghi, xóa 3 bản hỏi đáp, đổi quy tắc ghi. |
| 04/12/2026 | FE + BE + Tài liệu | [Google/Discord OAuth và SDK OpenAI](2026-12-04-05-ke-hoach-google-oauth.md): SDK đã gộp develop; OAuth trên `codex/google-login` chưa commit. |
| 04/12/2026 | FE + BE + Tài liệu | [Chuyển OpenAI và bắt đầu lại một lần](2026-12-04-04-doc-lai-backend.md): Responses/Luna, tối đa sáu lượt/câu, đã gộp develop. |
| 04/12/2026 | FE + BE + Tài liệu | [Gộp login-bonfire vào develop](2026-12-04-02-gop-login-bonfire-vao-develop.md): fast-forward đến `c711167`. |
| 03/12/2026 | Tài liệu | [Bỏ file hướng dẫn và data khỏi Git](2026-12-03-02-bo-file-huong-dan-khoi-git.md): ignore, lọc lịch sử, push develop. |
| 03/12/2026 | FE + Tài liệu | [Vị trí gọi LLM và gộp nhánh](2026-12-03-01-vi-tri-goi-llm.md): gộp UI ảnh vào develop `c9d5c6e`. |
| 02/12/2026 | FE + BE + Tài liệu | [Câu hỏi Khám phá, ảnh có nguồn, hộp nguồn](2026-12-02-01-doc-lich-su-session.md): 1.450/1.582 đích có ảnh. |
| 01/12/2026 | FE + BE + Tài liệu | [Đo hiệu năng, cache, độ phủ section](2026-12-01-04-doc-session-backend-cho-lenh.md): gom về develop. |
| 01/12/2026 | FE + Tài liệu | [Tinh chỉnh giao diện chat](2026-12-01-02-do-trong-suot-khung-ashen-one.md): khung trong suốt, loading, mép mờ. |
| 01/12/2026 | BE + FE + Tài liệu | [Thiết lập lịch sử, cải tiến agent](2026-12-01-01-tao-thu-muc-lich-su-session.md): trần 3 lượt, retry, khung Nội dung. |

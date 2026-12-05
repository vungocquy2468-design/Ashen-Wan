# Session: Đọc Backend, đo hiệu năng, cache và truy xuất

- Ngày: 2026-12-01 (kéo sang 02/12) · Phạm vi: Frontend + Backend + Tài liệu
- Bản đầy đủ (239 dòng) trong lịch sử Git.

## Đã làm

- Giải thích kiến trúc agentic RAG một agent, Redis, các loại cache và memory (chỉ tư vấn).
- Ưu tiên 1–2: đo hiệu năng và cache đáp án Redis (chi tiết ở `docs/chat-performance.md`).
- Ưu tiên 3: cải thiện độ phủ section khi tra cứu nhiều nhóm ở lượt đầu; bằng chứng ở `docs/chat-section-coverage-evaluation.json`.
- Đối chiếu lại `docs/agent-turns-and-tools.md`.
- Gom code các nhánh về `develop`, xóa nhánh tạm, chỉ giữ `main`/`develop`; xác nhận cả ba ref cũ là ancestor của develop.

## Còn dở (đề xuất 02/12, chưa làm)

- Giảm lời bình ngoài nguồn (ví dụ A01); kiểm quote chưa xác minh mọi ý.
- Tránh chọn trùng chunk tổng hợp và chunk con để giảm token.
- Khảo sát cache bản dịch nguồn; đo nhiều cách hỏi trước khi kết luận độ ổn định.

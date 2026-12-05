# Session: Thiết lập lịch sử, cải tiến agent và luồng chat

- Ngày: 2026-12-01 · Phạm vi: Backend + Frontend + Tài liệu
- Bản đầy đủ (474 dòng) trong lịch sử Git; bản này chỉ giữ ý chính.

## Đã làm

- Tạo `docs/history-session/` (README, template) và hướng dẫn agent đọc/ghi lịch sử.
- Agent: trần cứng 3 lượt, ưu tiên kết thúc ở lượt 2 (nhánh `codex/two-turn-agent`); `find_entity` kèm bằng chứng tối đa 3 ứng viên, `get_entity` dùng tên gần đúng và trả overview khi thiếu section.
- Log terminal in `requests=N` mỗi câu; bỏ mã nguồn dài khỏi phần chữ trả lời.
- Frontend: khung **Nội dung** gộp nguồn sau Nguồn tham khảo, Trích nội dung dịch toàn bộ nguồn, đóng/mở các khối, nhãn Ashen One.
- Tự thử lại lỗi tạm thời trong lượt (không thêm lượt điều phối).
- Bản dịch lời Fire Keeper gọi người chơi là **người** (sửa `prompts/agent.md`, `SourceTranslation.text_vi`); bằng chứng ở `docs/chat-fire-keeper-address-evaluation.json`.

## Kiểm tra

Test công cụ/vòng lặp/ngân sách đạt; Docker build đạt. Một lần chạy model thật: 2 lượt, dịch đúng. Chưa đo mọi lời thoại.

## Còn dở

Không. Theo dõi độ ổn định/độ trung thực tiếp ở `decisions.md`.

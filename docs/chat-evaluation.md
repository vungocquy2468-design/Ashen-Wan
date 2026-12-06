# Đánh giá chat

Cách đo chất lượng `POST /api/chat` và kết quả còn dùng làm mốc. Báo cáo kiểm tra 90 câu ngày 29/11/2026 (thời nhà cung cấp cũ và planner, đều đã bỏ) đã rút gọn ngày 07/12/2026; bản đầy đủ: `git show 96a7556:docs/chat-evaluation.md`.

## Cách chạy

```powershell
make evaluate-chat
```

- Bộ câu: [chat_cases.json](../backend/tests/fixtures/chat_cases.json), 44 ca. Mỗi ca khai báo kết quả mong đợi (`answer`, `clarify` hoặc `insufficient`) và tùy chọn `entities`/`contains` (nguồn và chữ/số phải có), `expect_all_entities`, `expect_stats`.
- Chạy vài ca: `make evaluate-chat ONLY="C26 C33"`. Chấm độ trung thực bằng OpenAI: thêm `JUDGE=1` (+1 request mỗi câu đã trả lời, chỉ chạy offline).
- **Tốn phí:** mỗi câu thường 2–3 request, có thể tới 6 khi bắt đầu lại; cả bộ khoảng 90–130 request, chưa tính judge. Báo chi phí trước khi chạy, không chạy lúc người dùng đang thử tay. Bộ luôn bỏ qua cache.
- Báo cáo ghi kết quả từng ca, `steps`, số request và `agent_requests.by_rounds`. Lỗi OpenAI (429/5xx) được báo riêng; evaluator không tự retry hoặc chạy lại ca.
- `make evaluate` (miễn phí) đo pipeline `/api/search`, không đo chat; `SEARCH_TOOL=1` đo riêng công cụ `search` của agent.

## Phân loại câu sai

1. Log có citation bị bỏ hoặc `unverified=true` → lỗi trích dẫn: agent không chép đúng nguyên văn. Sửa mô tả `quote` hoặc prompt.
2. Không có → xem `steps` và dữ liệu PostgreSQL. Dữ liệu có mà agent tra sai → sửa mô tả/hành vi công cụ hoặc `prompts/agent.md` (không thêm router hay regex). Dữ liệu không có → từ chối là đúng.
3. Thêm câu vào `chat_cases.json`, đo trước và sau khi sửa, ghi số vào [roadmap.md](roadmap.md)/[decisions.md](decisions.md). Không kết luận giảm lượt từ một lần chạy model.

Ví dụ 07/12/2026: "Pontiff Sulyvahn rơi ra bao nhiêu souls" trả "Cần làm rõ câu hỏi" dù `bosses_stats` có số souls → loại 2: `get_entity` không chọn section trả 5 chunk của `bosses`, không có dòng chỉ số. Sửa ở `find_entity_chunks` ([decisions.md](decisions.md#chat-agentic-rag-một-agent)).

## Mốc hiện có

| Ngày | Phạm vi | Kết quả |
| --- | --- | --- |
| 04/12/2026 | Chuyển sang OpenAI, model giả lập (0 HTTP thật) | [openai-migration-evaluation.json](openai-migration-evaluation.json) |
| 04/12/2026 | Bắt đầu lại một lần khi thiếu bằng chứng, model giả lập | [chat-restart-evaluation.json](chat-restart-evaluation.json) |
| 05/12/2026 | SDK `openai`, 12 ca runtime, model giả lập | [openai-sdk-evaluation.json](openai-sdk-evaluation.json) |
| 07/12/2026 | Một câu Pontiff qua web, OpenAI thật | 28.000 souls ở NG, 3 request, 1 lần chạy |

Chưa có lần chạy đủ 44 câu với OpenAI thật. Các số đo trước 04/12/2026 thuộc nhà cung cấp cũ, không so sánh trực tiếp với OpenAI.

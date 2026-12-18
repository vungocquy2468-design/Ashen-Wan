# Đánh giá chat

Cách đo chất lượng `POST /api/chat` và kết quả còn dùng làm mốc. Báo cáo kiểm tra 90 câu ngày 29/11/2026 (thời nhà cung cấp cũ và planner, đều đã bỏ) đã rút gọn ngày 07/12/2026; bản đầy đủ: `git show 96a7556:docs/chat-evaluation.md`.

Ca C26 yêu cầu nguồn đúng thực thể Coiled Sword đã bổ sung ở v2. Bộ tra cứu mở rộng dùng cùng tiêu chí và yêu cầu URL nguồn. Trước khi sửa tra cứu, cùng tiêu chí này cho kết quả v1 đạt 41/46 và v2 đạt 42/46. Sau khi sửa, local v2 đạt 46/46 câu mở rộng và 40/40 câu cơ bản ở top 5. Điểm chat được đo riêng ở cuối trang.

## Cách chạy

```powershell
make evaluate-chat
```

- Bộ câu: [chat_cases.json](../backend/tests/fixtures/chat_cases.json), 44 ca. Mỗi ca khai báo kết quả mong đợi (`answer`, `clarify` hoặc `insufficient`) và tùy chọn `entities`/`contains` (nguồn và chữ/số phải có), `expect_all_entities`, `expect_stats`.
- Chạy vài ca: `make evaluate-chat ONLY="C26 C33"`. Chấm độ trung thực bằng OpenAI: thêm `JUDGE=1` (+1 request mỗi câu đã trả lời, chỉ chạy offline).
- Mỗi câu thường dùng 2–3 lượt model, tối đa 6 khi bắt đầu lại. Cả bộ dự kiến khoảng 90–130 lượt, chưa tính judge. Retry HTTP có thể làm số request khác số lượt. Báo chi phí trước khi chạy, tránh lúc người dùng đang thử tay. Bộ luôn bỏ qua cache.
- Báo cáo ghi kết quả từng ca, `steps`, số request và `agent_requests.by_rounds`. Lỗi OpenAI (429/5xx) được báo riêng; evaluator không tự retry hoặc chạy lại ca.
- `make evaluate` (miễn phí) đo pipeline `/api/search`, không đo chat; `SEARCH_TOOL=1` đo riêng công cụ `search` của agent.

## Kiểm tra tìm kiếm gameplay

Chạy `make evaluate SEARCH_TOOL=1 RETRIEVAL_CASES=agent_search_queries.json` trên local. Bộ này đo đối tượng mục tiêu có URL nguồn trong 5 kết quả đầu với truy vấn cố định. Kết quả tăng từ 6/10 lên 10/10. Với `increase item discovery`, Symbol of Avarice đứng thứ tư sau khi ưu tiên các nguồn khác nhau cho hiệu ứng khớp đủ từ. Bộ nhỏ này có bốn cách hỏi về farm souls và một số câu có nhiều đáp án phù hợp. Điểm chỉ đo khả năng tìm đúng đối tượng trong bộ thử.

Kiểm thử tích hợp dùng PostgreSQL thật và mô phỏng lời gọi model để kiểm đường đi của trích dẫn từ nhiều nguồn. Khi đánh giá chat thật, kiểm tra thêm việc chọn đúng công cụ, nêu điều kiện áp dụng và không suy ra souls/phút từ souls/lần hạ địch. Chưa đo lại chất lượng hoặc số lượt của OpenAI thật cho giai đoạn này.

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
| 17/12/2026 | Local v2, GPT-6 Luna, 44 câu không dùng judge | 36 đạt, 8 trượt, 0 lỗi API. Tổng 99 lượt model, trung bình 2,25 và tối đa 5 lượt/câu |

### Tám ca cần xem lại

| Ca | Kết quả ghi nhận |
| --- | --- |
| C03, C58, C60 | Trích Estus Flask nhưng thiếu nguồn trực tiếp từ Estus Shard hoặc Undead Bone Shard. |
| C07, N01 | Bộ chấm ghi nhận yêu cầu làm rõ cho câu cần từ chối vì thiếu dữ liệu. |
| C23 | Có câu trả lời cho Claymore Heavy +100, trong khi bộ kiểm tra yêu cầu từ chối. |
| C04 | Yêu cầu làm rõ câu hỏi về chiếc nhẫn liên quan đến Artorias và poise. |
| A05 | Thiếu bảng chỉ số khi so sánh hai nhẫn. |

Đây là số đo trước khi bổ sung bốn dòng sát thương, sửa mô tả công cụ và prompt, cho phép truyền nguyên cấp +100 và sửa bộ chấm. Khi service đã hết lượt, thông báo cố định thiếu nguồn cũng bật `needs_clarification`. Bộ chấm mới nhận diện thông báo đó, tách lỗi trích dẫn và vẫn kiểm tra câu hỏi làm rõ. Giữ nguyên điểm cũ vì chưa chạy lại model sau khi sửa.

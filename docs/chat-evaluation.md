# Đánh giá chat

Cách đo chất lượng `POST /api/chat` và kết quả còn dùng làm mốc. Báo cáo kiểm tra 90 câu ngày 29/11/2026 (thời nhà cung cấp cũ và planner, đều đã bỏ) đã rút gọn ngày 07/12/2026; bản đầy đủ: `git show 96a7556:docs/chat-evaluation.md`.

Ca C26 yêu cầu nguồn đúng thực thể Coiled Sword đã bổ sung ở v2. Bộ tra cứu mở rộng dùng cùng tiêu chí và yêu cầu URL nguồn. Trước khi sửa tra cứu, cùng tiêu chí này cho kết quả v1 đạt 41/46 và v2 đạt 42/46. Sau khi sửa, local v2 đạt 46/46 câu mở rộng và 40/40 câu cơ bản ở top 5. Điểm chat được đo riêng ở cuối trang.

## Bộ câu hỏi người chơi trên local

[player_cases.json](../backend/tests/fixtures/player_cases.json) gồm 340 câu tự soạn theo tình huống chơi Dark Souls III, có cả câu tiếng Anh, tên viết tắt, lỗi gõ và cách gọi theo ngoại hình. P041 giữ nguyên câu farm soul người dùng đã đưa. Bộ này tách riêng khỏi 44 ca hồi quy chat. Các câu mô phỏng không cho biết tần suất người chơi thực sự hỏi từng chủ đề.

| Mã | Nhóm theo thứ tự | Số câu |
| --- | --- | ---: |
| P001–P060 | `starter`, `attributes`, `farming` | 60 |
| P061–P120 | `bosses`, `dlc`, `navigation` | 60 |
| P121–P180 | `quests`, `npcs`, `weapons` | 60 |
| P181–P240 | `infusion`, `equipment`, `spells` | 60 |
| P241–P300 | `multiplayer`, `lore`, `comparison` | 60 |
| P301–P310 | `variants` yêu cầu đúng hệ, cấp và bảng chỉ số | 10 |
| P311–P320 | `followup` cần ngữ cảnh từ câu trước | 10 |
| P321–P330 | `clarify` cần hỏi rõ đối tượng hoặc điều kiện | 10 |
| P331–P340 | `insufficient` thiếu dữ liệu hoặc biến thể không tồn tại | 10 |

Sau `make build`, hai lệnh sau chỉ dùng tài nguyên local. Có thể chọn một nhóm bằng `GROUP` hoặc danh sách mã bằng `ONLY`.

```powershell
make check-player
make check-player GROUP=followup
make evaluate-player
make evaluate-player GROUP=farming
make evaluate-player ONLY="P041 P281"
```

- `check-player` kiểm tra trùng mã và câu, cấu trúc kỳ vọng, đối chiếu 320 câu cần trả lời với `rag_chunks.csv`. Mỗi đối tượng phải có ít nhất một đoạn có URL chứa đủ cụm từ trong `source_terms` của nó. 21 câu yêu cầu nhiều đối tượng. Với 37 câu có `contains`, các giá trị phải xuất hiện trong những đoạn khớp và sẽ được kiểm lại trong câu trả lời khi chấm chat.
- `evaluate-player` chạy thêm công cụ `search` với nguyên câu hỏi, dùng PostgreSQL, Qdrant và Qwen local. Chỉ 310 câu độc lập có đáp án phù hợp với phép đo này. 10 câu nối tiếp cần lịch sử và 20 câu hỏi lại hoặc thiếu nguồn cần quyết định của agent.
- `hits_at_5` đếm số câu tìm đủ đối tượng có URL trong 5 kết quả đầu. `evidence_hits_at_5` đòi thêm các cụm từ quy định cho từng đối tượng. `misses` liệt kê mã thiếu đối tượng, `entity_only` liệt kê mã đủ đối tượng nhưng thiếu đoạn khớp. Báo cáo theo nhóm dùng hai cột `passed` và `evidence_hits`.

Kết quả khớp nguồn chỉ là chỉ báo. Ví dụ, P041 dùng đoạn mô tả triệu hồi Drakeblood Knight liên tục. Một phương án farm khác có thể hợp lệ dù trượt tiêu chí này. Tìm thấy đoạn nguồn cũng chưa chứng minh phương án nhanh nhất. Cần kiểm riêng điều kiện áp dụng, căn cứ so sánh và chất lượng tổng hợp. Các câu nâng cấp cần lưu ý rằng `search` mặc định loại bảng nâng cấp, còn agent có thể gọi `get_variant`.

### Mốc đo với VS2 local

**Giai đoạn 3**

Trên cùng 310 câu độc lập, sau giai đoạn 3, số câu đủ đối tượng trong top 5 tăng từ 235 lên 247 (79,7%). Số câu khớp đoạn nguồn tăng từ 154 lên 191 (61,6%). Đối chiếu từng mã cho thấy các câu đã đạt trước đó vẫn đạt ở từng tiêu chí. Còn 63 câu thiếu đối tượng và 56 câu chỉ đúng đối tượng. Đây là bộ đã dùng để tinh chỉnh. Cần đo thêm trên câu hỏi mới và kiểm tra tổng hợp với model thật khi được phép.

| Nhóm | Đủ đối tượng trước → sau | Khớp đoạn nguồn trước → sau |
| --- | ---: | ---: |
| Nhiệm vụ | 18 → 18/20 | 16 → 16/20 |
| Thuộc tính nhân vật | 18 → 20/20 | 11 → 19/20 |
| Farm | 17 → 17/20 | 12 → 14/20 |
| Vũ khí | 11 → 12/20 | 6 → 9/20 |
| So sánh | 9 → 12/20 | 4 → 11/20 |
| Biến thể nâng cấp | 9 → 9/10 | 0 → 0/10 |

P041 nay có cả ghi chú về farm souls và cơ chế triệu hồi liên tục của Drakeblood Knight trong 5 kết quả. Khi gọi riêng `get_variant` với cấp và hệ đã xác định, cả 10 câu P301–P310 và hai vũ khí của P281 đều có nguồn khớp, kể cả `Uchi`, `claymor` và `Lothric Knigt Sword`. Các phép đo bằng công cụ giữ riêng với điểm tìm nguyên câu.

Kiểm thử tích hợp mô phỏng quyết định của model và lấy bằng chứng PostgreSQL thật. P281 hoàn thành trong hai lượt với hai trích dẫn và hai dòng Heavy +10. P041 dùng bốn trích dẫn trong hai lượt. Chưa chạy chat OpenAI thật sau khi sửa prompt.

**Giai đoạn 4**

Giữ nguyên câu và tiêu chí chấm. Trong 119 câu thiếu bằng chứng ở giai đoạn 3, có 79 câu chuyển sang khớp đủ nguồn, gồm 37 câu từng thiếu đối tượng và 42 câu từng thiếu đoạn khớp. Không có mã nào mất điểm đã đạt ở cả hai tiêu chí. Còn 23 câu thiếu đối tượng và 17 câu chỉ đúng đối tượng. Trong số đó, 10 câu P301–P310 cần bảng nâng cấp vốn được tra riêng bằng `get_variant`.

| Nhóm | Đủ đối tượng trước → sau | Khớp đoạn nguồn trước → sau |
| --- | ---: | ---: |
| Cả bộ 310 câu | 247 → 287 | 191 → 270 |
| NPC | 15 → 17/20 | 7 → 16/20 |
| Tìm đường | 14 → 18/20 | 11 → 17/20 |
| Vũ khí | 12 → 17/20 | 9 → 15/20 |
| So sánh | 12 → 18/20 | 11 → 18/20 |
| Farm | 17 → 19/20 | 14 → 19/20 |

Điểm 92,6% đủ đối tượng và 87,1% khớp bằng chứng thuộc bộ đã tinh chỉnh. Dùng kết quả độc lập bên dưới để đánh giá mức khái quát. Các phép đo này không chấm lời giải của model.

## Bộ kiểm tra độc lập

[holdout_cases.json](../backend/tests/fixtures/holdout_cases.json) chứa 100 câu tự soạn, khóa tại commit `47a42be`. Bộ này có 73 đối tượng chưa từng là mục tiêu của bộ 340 câu. Các câu độc lập về cách hỏi, một số vẫn có chung đối tượng với bộ cũ. Không dùng kết quả của bộ độc lập để chỉnh trọng số. Đây là mẫu tình huống chơi, chưa đo được tần suất câu hỏi ngoài thực tế.

| Mã | Nhóm | Số câu |
| --- | --- | ---: |
| H001–H040 | Mô tả không nêu tên đối tượng cần tìm | 40 |
| H041–H060 | Biệt danh, tiếng lóng, viết tắt | 20 |
| H061–H075 | Nhiều điều kiện | 15 |
| H076–H090 | Tư vấn, so sánh, chiến thuật | 15 |
| H091–H100 | Hỏi lại hoặc thiếu dữ liệu | 10 |

```powershell
make check-holdout
make evaluate-holdout
```

Kiểm tra cấu trúc cả 100 câu và đối chiếu nguồn của 90 câu. Tìm kiếm dùng nguyên văn câu hỏi với cùng giới hạn 5 đoạn như bộ cũ. H091–H095 cần hỏi lại, H096–H100 thiếu dữ liệu và không thuộc mẫu số của phép đo. Chưa chạy OpenAI để đánh giá hành vi chat.

### Kết quả độc lập trên VS2 local

| Nhóm | Đủ đối tượng trước → sau | Khớp đoạn nguồn trước → sau |
| --- | ---: | ---: |
| Mô tả không nêu tên | 19 → 19/40 | 18 → 16/40 |
| Biệt danh và viết tắt | 6 → 14/20 | 6 → 11/20 |
| Nhiều điều kiện | 14 → 15/15 | 13 → 15/15 |
| Tư vấn và so sánh | 13 → 13/15 | 12 → 12/15 |
| Tổng | 52 → 61/90 | 49 → 54/90 |

Chín câu mới khớp bằng chứng. Bốn câu từng khớp bị mất đoạn nguồn, gồm H024 (giấu vũ khí), H039 và H040 (công dụng chìa khóa), H042 (phản ứng của Fire Keeper). H024 cũng mất đối tượng đích. Điểm khớp đoạn nguồn tăng từ 54,4% lên 60,0%, thấp hơn mức 87,1% trên bộ đã tinh chỉnh. Nhóm mô tả không nêu tên giảm hai câu, cần ưu tiên kiểm tra độ liên quan của các đoạn được thay thế. Không thay đổi thuật toán sau khi xem kết quả này.

## Cách chạy chat trả phí

Chỉ chạy khi đã được phép dùng OpenAI. Mặc định giữ bộ 44 câu. Để chấm câu người chơi, chọn `CHAT_CASES=player_cases.json` và giới hạn bằng `ONLY="P041 P311"` khi gọi `make evaluate-chat`. Bỏ `ONLY` sẽ chạy cả bộ đã chọn. Lịch sử `history` được truyền trực tiếp vào service, không gọi model để tạo hội thoại trước.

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

# API backend: tra cứu, tìm kiếm và hỏi đáp

## Tài khoản và quyền chat

- `POST /api/chat`: cần cookie phiên còn hiệu lực, hoặc là khách khi `GUEST_CHAT_ENABLED=true` (khách không được đếm vào chat_usage nhưng bị [hạn mức khách](../authentication/guest-quota.md): 429 `guest_rate_limit`/`guest_daily_limit`/`guest_total_limit` kèm `Retry-After`, 503 khi Redis lỗi; response có `guest_remaining` = lượt còn hôm nay, `null` với tài khoản); không phiên và cờ tắt thì 401, 403 `Chat access blocked` nếu tài khoản bị khóa. Kiểm trước retrieval/cache/model. Tài khoản khóa vẫn login, `/me` và logout được.
- `/api/auth/me`: có `user.chat_blocked: boolean`; user_id vẫn chuỗi, role theo allowlist Discord phía backend.
- `GET /api/admin/accounts?page=1&q=&provider=&status=`: chỉ admin, 20 hàng/trang; `{items,total,page,page_size}`, mới nhất theo created_at rồi user_id. Lọc tùy chọn: `q` tên chứa chuỗi (không phân biệt hoa thường, tối đa 100 ký tự, `%`/`_` là ký tự thường), `provider` google|discord, `status` blocked|allowed; total đếm theo bộ lọc. Mỗi hàng: user_id chuỗi, display_name, provider, role hiệu lực, chat_blocked, created_at, last_login_at, questions_today, questions_7d (số câu chat theo ngày giờ Việt Nam: hôm nay và 7 ngày gồm hôm nay). Không provider ID/email/token/phiên/hội thoại.
- `PUT /api/admin/accounts/{user_id}/chat-access`: chỉ admin, Origin đúng `AUTH_PUBLIC_ORIGIN`, `X-CSRF-Token` lấy từ phiên hiện tại; JSON strict `{"chat_blocked":true,"reason":"…"}` khóa, false mở; `reason` tùy chọn, tối đa 200 ký tự, chuỗi trống coi như không có. Gửi lại cùng boolean giữ cùng trạng thái và không ghi log; không toggle trên server. Mỗi thay đổi thật ghi một dòng `admin_actions` trong cùng transaction. Không khóa được tài khoản có role hiệu lực admin (409), kể cả chính mình; vẫn mở được admin đã bị khóa từ trước.
- `GET /api/admin/actions?page=1`: chỉ admin, 20 dòng/trang, mới nhất trước; mỗi dòng action_id chuỗi, action block_chat|unblock_chat, reason, created_at, admin_name, target_name (null nếu tài khoản đã bị xóa).
- API admin: 401 khách, 403 user/CSRF/Origin sai, 404 tài khoản không có, 409 khóa tài khoản admin, 422 ID/body/page sai, 503 DB lỗi (thông báo an toàn); phản hồi dữ liệu không cache. [Chi tiết](../authentication/admin.md).

Chat dùng một agent OpenAI Responses (`gpt-6-luna`/low, trần output 16.384 token/lượt, tối đa ba lượt mỗi lần chạy, một retry HTTP trong lượt, không model dự phòng; [openai.md](../agent/openai.md)). Thiếu thông tin/nguồn thì chạy lại từ lượt 1 đúng một lần (tối đa sáu lượt/câu); hai lần vẫn thiếu thì trả thông báo cố định, không hiện đáp án chưa kiểm; direct/clarify và lỗi API không bắt đầu lại ([restart.md](../agent/restart.md)).

Muốn hiểu tổng quan backend trước, xem [Luồng xử lý câu hỏi](overview.md#0-luồng-một-câu-hỏi--đọc-nhanh). Muốn theo các file liên quan, xem [sơ đồ import của API tra cứu](code-guide.md#lookup); phần [khởi động và kiểm tra kết nối](code-guide.md#api) giải thích điểm bắt đầu của API.

Chạy PostgreSQL và backend tại gốc dự án:

```powershell
make backend
```

Mở http://localhost:28000/docs. Nhóm `entities` tra dữ liệu có cấu trúc; nhóm `search` chọn tra cứu SQL chính xác hoặc kết hợp SQL/vector theo câu hỏi. Các endpoint truy vấn không sửa PostgreSQL hoặc Qdrant. Nhóm `chat` gọi OpenAI để tổng hợp bằng chứng.

## Tìm thực thể

`GET /api/entities?name=Fire%20Keeper`

| Tham số | Ý nghĩa |
| --- | --- |
| name | Bắt buộc, 1–200 ký tự; không nhận tên chỉ có khoảng trắng |
| table_name | Tùy chọn, lọc bảng nguồn như npcs, weapons, weapons_upgrades |
| limit | Số mục/trang, mặc định 20, từ 1 đến 100 |
| offset | Số mục bỏ qua, mặc định 0, không âm |

Tìm một phần tên, không phân biệt hoa/thường. `%` và `_` được coi là ký tự văn bản, không phải wildcard. SQL dùng tham số; không ghép input thành câu SQL. Xếp tên khớp hoàn toàn trước, sau đó tên/bảng/ID để phân trang ổn định.

Response có `items`, `total`, `limit`, `offset`. Mỗi item có table_name, entity_id, name, source_url và record_role. Không tìm thấy trả HTTP 200 với danh sách rỗng. View và stats/upgrades vẫn là bản ghi riêng; lọc table_name để tránh nhầm loại.

## Chi tiết thực thể

`GET /api/entities/{table_name}/{entity_id}`

Lấy cả hai khóa từ kết quả tìm tên. Response gồm:

- `entity`: danh tính, cha/canonical, số chunk và metadata nguồn.
- `facts`: toàn bộ hàng CSV của đúng bản ghi, giữ nguyên chuỗi và ô trống.
- `chunks`: trang văn bản, URL và metadata; xếp theo unit_index, unit_part, chunk_index.
- `relations`: trang quan hệ đi ra và đi vào, thêm tên hai đầu from_name/to_name. Giữ hướng cạnh, group_id và bằng chứng nguồn; không tự suy diễn thêm cạnh.

`chunks` và `relations` đều có items, total, limit, offset. Dùng `chunks_limit`, `chunks_offset`, `relations_limit`, `relations_offset`; mặc định 20/0, limit từ 1–100. Cần tăng offset để đọc phần tiếp theo nếu total lớn hơn số items.

Chỉ trả dữ liệu của đúng (table_name, entity_id). Không tự gộp thông số các cấp/NG/infusion hoặc theo cha/canonical; có thể tra các ID đó ở lượt tiếp theo. Endpoint này vẫn tra PostgreSQL trực tiếp.

## Tìm kiếm kết hợp và thông số chính xác

`GET /api/search?query=Who%20is%20the%20Fire%20Keeper%3F`

| Tham số | Ý nghĩa |
| --- | --- |
| query | Câu hỏi bắt buộc, 1–4.000 ký tự, bỏ khoảng trắng hai đầu; không nhận câu hỏi trống |
| limit | Tối đa số chunk trả về, mặc định 5, từ 1 đến 20 |
| table_name | Tùy chọn, lọc danh mục như npcs, items, weapons |

Tên/cấp/infusion rõ ràng được nhận diện bằng quy tắc từ dữ liệu PostgreSQL. Ví dụ `Lothric Knight Sword Heavy +10` lọc chính xác metadata `level=+10`, `infusion=Heavy`, rồi lấy văn bản và facts của bản ghi; nhánh này không cần embedding hoặc Qdrant hoạt động. Nếu không có đúng biến thể, trả items rỗng và warnings, không thay bằng cấp khác. Một câu yêu cầu nhiều cấp/infusion trả cảnh báo để tách thành từng truy vấn.

Câu hỏi còn lại kết hợp các chunk khớp tên trong PostgreSQL với kết quả vector, bỏ trùng bằng chunk_id và xếp bằng Reciprocal Rank Fusion (RRF). Khi có chunk gốc khớp tên, các kết quả có level không rỗng được bỏ khỏi nhánh vector để giảm nhiễu nâng cấp. Câu không nhận diện được tên vẫn dùng vector. Nhánh có vector cần [index và model cache](../getting-started/installation.md#vectors); API không tự tải model. `make backend` dùng CPU, `make backend-gpu` dùng GPU cho các truy vấn cần embedding.

Trong nhánh SQL theo tên, câu hỏi chung ưu tiên general_information, description, facts và lore trước các hàng stats lặp theo NG. Câu hỏi có từ chỉ thông số như HP, damage, sát thương hoặc thông số vẫn ưu tiên stats/upgrade; câu hỏi lore/mô tả ưu tiên lore/description. Đây là quy tắc chọn bằng chứng đơn giản, chưa hiểu đầy đủ mọi ý định. Ví dụ hỏi Andre giúp gì cần đoạn dịch vụ, chỉ lấy đúng tên trong một hàng HP sẽ không đủ để trả lời.

Response giữ `items`, `limit`, bổ sung:

| Trường | Ý nghĩa |
| --- | --- |
| mode | structured, hybrid hoặc semantic |
| warnings | Cảnh báo không có biến thể hoặc yêu cầu chưa hỗ trợ; không phải câu trả lời LLM |
| items[].match_type | structured, semantic hoặc both |
| items[].score | Cosine nếu chunk có kết quả vector; null với kết quả chỉ từ SQL |
| items[].retrieval_score | Điểm RRF khi hợp nhất thứ hạng; không phải cosine/xác suất |
| items[].level, infusion | Giá trị metadata, chuỗi rỗng khi không có |
| items[].facts | Dữ kiện CSV của đúng bản ghi khi lấy qua SQL; null khi chỉ lấy qua vector |

Mỗi item vẫn có chunk_id, table_name, entity_id, entity_name, section, text và source_url. Không so sánh trực tiếp retrieval_score với score. Endpoint `/api/search` chỉ trả bằng chứng; `/api/chat` mới gọi LLM viết câu trả lời.

Nhận diện hiện hỗ trợ tên tiếng Anh có trong database, không phân biệt hoa thường, cấp dạng `+N` và các infusion tiếng Anh như Heavy, Sharp, Chaos. Câu hỏi biến thể hoặc hỏi chỉ số gõ sai tên vẫn được sửa khi đủ giống (`Claymor Heavy +10`, `Claymor sát thương bao nhiêu?` → Claymore; dùng pg_trgm, không đoán khi hai tên giống ngang nhau). Từ trùng tên infusion với đối tượng không có biến thể nâng cấp được hiểu là từ thường (`Karla dark sorceries` không bị lọc thành bản Dark). Chưa hiểu toàn bộ tên dịch/viết tắt, phủ định hoặc câu so sánh phức tạp; nên hỏi một thực thể/biến thể mỗi lần. Quan hệ đầy đủ, có phân trang vẫn lấy qua endpoint chi tiết thực thể ở trên.

Đã bổ sung nhận diện tên ngắn NPC từ tên đầy đủ trong PostgreSQL, ví dụ Rosaria, Andre, Siegward. Bỏ các từ gọi chung như mother, soul, knight; xét từ tên dài ít nhất 4 ký tự, theo ranh giới từ và tối đa 16 từ có nghĩa trong câu. Không có bảng alias viết riêng cho từng nhân vật. Biệt danh/tên dịch không nằm trong tên đầy đủ và lỗi chính tả chưa được giải quyết đầy đủ.

Câu hỏi dịch vụ/vai trò hoặc phân bổ chỉ số ưu tiên NPC và phần general_information/facts. Từ chỉ loại như khiên/shield hoặc nhẫn/ring hỗ trợ phân biệt vật phẩm liên quan. Các hàng NPC cùng tên ở npcs/enemies/quests được xem là cùng danh tính và ưu tiên npcs. Khi câu hỏi chỉ nhắc NPC để hỏi một vật phẩm khác, tìm vector vẫn giữ phạm vi danh mục ban đầu; không mặc định khóa toàn bộ kết quả vào npcs.

Nếu tên ngắn còn khớp nhiều đối tượng (ví dụ `Rosaria`), `/api/search` không hỏi lại mà trả bằng chứng của tối đa 3 đối tượng, NPC trước, xen kẽ nhau, kèm cảnh báo `Ambiguous name; evidence covers: …`. Bước này không chạy embedding hoặc gọi OpenAI. Tên đầy đủ được ưu tiên trước tên gọi ngắn; bộ lọc table_name do người dùng gửi vẫn được tôn trọng.

### Câu hỏi tìm người dạy phép

Ví dụ `tôi muốn học phép thuật hỏa thì học ở ai`: không cần nêu trước tên nhân vật. Khi câu có ý học/dạy và một nhóm phép rõ ràng, backend nhận Pyromancy (hỏa thuật, phép lửa, phép thuật hỏa), Sorcery (tên tiếng Anh hoặc phép thuật linh hồn), Miracles (phép màu/thần thuật). Đây là quy tắc thuật ngữ, không phải hiểu đầy đủ mọi cách diễn đạt.

Nếu chưa nhận một tên cụ thể và table_name chưa đặt hoặc bằng npcs, backend tìm các đoạn general_information/facts/description của NPC có nhóm phép và dấu hiệu train/teach/merchant/sells. Tìm vector trong npcs với câu gốc bổ sung từ khóa nhóm phép và teacher/trainer/learn; khi SQL đã tìm được người dạy thì chỉ gộp vector của các NPC đó. `mode=hybrid` nếu có bằng chứng SQL. OpenAI vẫn nhận câu hỏi gốc và các bằng chứng, không nhận câu trả lời được viết sẵn. Không đoán nhóm khi không rõ hoặc có nhiều nhóm; lúc đó giữ luồng tra cứu thông thường. Bộ lọc danh mục rõ ràng vẫn được giữ, chẳng hạn table_name=weapons không tự bị đổi sang npcs.

Một thực thể có thể có nhiều chunk trong kết quả. Vector bị lỗi thời do text PostgreSQL đổi hoặc chunk bị xóa sẽ bị bỏ qua, nên số items có thể ít hơn limit; cần index lại để cập nhật.

Ví dụ nhập query trong Swagger:

- `Fire Keeper giúp Ashen One như thế nào?`
- `Which item increases the Estus Flask count?`
- `Chiếc nhẫn nào liên quan đến Artorias và tăng poise?`
- `Lothric Knight Sword Heavy +10 có sát thương vật lý bao nhiêu?`
- `Lothric Knight Sword Sharp +10`
- `Lothric Knight Sword Heavy +99` → không tìm thấy biến thể, không thay bằng +10.
- `Claymore Heavy +10 vs Lothric Knight Sword Heavy +10` → lấy cùng biến thể được ghi rõ sau từng tên. Nếu cấp hoặc infusion khác nhau, cần tra riêng.
- `Karla và Cornyx dạy phép gì?` → kết hợp tên đầy đủ và tên gọi tắt của hai NPC.
- `Linh hồn boss nào dùng để tạo Moonlight Greatsword và boss đó ở đâu?` → đối chiếu công thức với danh sách vật phẩm boss để lại và trả kèm vị trí khi không giới hạn bảng.

## Ảnh thực thể đã duyệt

`GET /api/media/{image_id}` — image_id là 64 ký tự hex chữ thường trong manifest, không phải đường dẫn hoặc URL.

- 200: byte JPEG/PNG/WebP của ảnh approved đã đăng ký; file/hash/dung lượng được kiểm trước khi trả. `Content-Disposition: inline`, `X-Content-Type-Options: nosniff`.
- `ETag: "<content_hash>"`, `Cache-Control: private, max-age=600, must-revalidate`. If-None-Match khớp (kể cả weak/list/*) trả 304 không body, sau khi vẫn kiểm DB và file.
- 404/no-store: không có ID, pending/rejected, file mất/hỏng hoặc path không hợp lệ. Không trả đường dẫn local hay tải ảnh thay thế từ Internet.
- 422: sai định dạng ID. 503: lỗi PostgreSQL theo dependency kết nối hiện có.

Docker đọc MEDIA_DIR=/media qua mount chỉ đọc. Nguồn ảnh/ghi công/manifest, quy trình import và cache version ở [data/media](../data/image-catalog.md). Phạm vi ảnh hiện có: [image-catalog.md](../data/image-catalog.md).

## Hỏi đáp có nguồn (agent)

**Bot Discord** dùng `POST /api/chat/discord` với `ChatRequest`, `guild_id` và `discord_user_id`. Chat thường gửi thêm `chat_channel_id`, yêu cầu slash bỏ qua trường này. API kiểm tra Bearer key, guild, quyền admin ở chế độ thử và tài khoản bị khóa. Tắt bot, sai cách hỏi hoặc sai kênh trả 423 trước khi gọi model. Mặc định các giới hạn số câu hỏi bằng 0, `discord_remaining` trả null. Khi cấu hình giới hạn dương, hết hạn mức trả 429 và lỗi Redis trả 503. Khóa sai trả 401, thiếu quyền trả 403.

`POST /api/chat/discord/control` yêu cầu khóa bot, `guild_id`, `discord_user_id` của admin và `action` (`on`, `off`, `status`). `target=bot` là mặc định để tương thích với công tắc cũ. `target=ask` chọn cách hỏi. Chỉ `target=ask` cùng `action=off` yêu cầu `channel_id`. `GET /api/chat/discord/control?guild_id=...` dùng khóa bot để đọc trạng thái. Cả hai trả `bot_enabled`, `chat_channel_id` (null khi dùng lệnh) và `ask_enabled` (true khi bot bật và dùng lệnh). [Cấu hình bot](../discord/bot.md).

**Ảnh:** ChatResponse có `images` mặc định `[]`, tối đa 10 ảnh approved của thực thể thuộc nguồn đã kiểm; web hiện toàn bộ ngay từ đầu và cho phóng to. Ảnh khu vực là kind=entity, không phải vị trí nhặt. [Hợp đồng](../data/answer-images.md), [dữ liệu/lệnh](../data/image-catalog.md).

Mỗi AnswerImage có image_id, entity_name, media_url, caption, kind=entity, source_ids, source_page_url, credit, width và height. Credit vẫn bắt buộc trong response/validation/cache; gallery/dialog không render dòng credit, chỉ hiện caption và link nguồn. media_url phải là `/api/media/<image_id>` do server tạo. source_ids không rỗng/trùng, phải trỏ đúng nguồn theo thứ tự đã đánh số lại. Nhiều chunk/view cùng thực thể dùng một ảnh và gộp source_ids; không suy ảnh từ tên được nhắc trong văn bản.

Ghép ảnh sau kiểm quote; direct/clarify/insufficient/unverified trả images rỗng. Không có ảnh hoặc file hỏng/mất vẫn trả chữ; lỗi database giữ cơ chế 503 hiện có. Payload/cache cũ không có images đọc thành []; metadata ảnh sai URL/ID/kích thước/số nguồn bị validation chặn. Cache hit giữ images, không chạy lại agent hoặc lookup ảnh; endpoint media vẫn kiểm approved/file khi tải ảnh.

Với `get_entity`/`find_entity`, nếu `sections` có nhiều nhóm khác nhau, backend lấy một chunk mỗi nhóm theo thứ tự agent yêu cầu trước khi lấy chunk tiếp theo của từng nhóm. Chỉ xét nhóm có dữ liệu và vẫn giữ `limit`; nếu limit nhỏ hơn số nhóm có dữ liệu, nhóm được yêu cầu trước được ưu tiên. Không lọc section hoặc chỉ một nhóm thì xoay vòng theo bảng: Pontiff Sulyvahn có 11 section ở `bosses`, nên không xoay vòng thì `limit=5` chỉ lấy `bosses` và mất dòng `bosses_stats` chứa souls/HP; xoay vòng lấy `bosses`, `bosses_stats`, `bosses`… Dòng chỉ số xếp theo `ng` rồi `variant` để NG đầu tiên luôn có mặt. Mô tả `sections` của `get_entity`/`find_entity` ghi rõ souls/HP/poise theo NG nằm ở nhóm `stats`, `item_drops` chỉ là vật phẩm. Nhóm không có dữ liệu không được dựng nội dung thay thế. Với câu hỏi dịch vụ/giảng dạy/điều kiện NPC, prompt hướng dẫn lấy `general_information` ngay lượt đầu, không dựa riêng vào `dialogue` hoặc `facts` chỉ có thông tin vai trò.

**Cache:** request có `use_cache` mặc định `true`; đặt `false` để không đọc/ghi cache. Response có `http_requests` (lần thử HTTP OpenAI kể cả retry) và `cache_hit`. `requests` vẫn đếm lượt agent. Cache hit giữ nguyên answer/sources/text_vi/stats nhưng `requests=0`, `http_requests=0`, `steps=[]`. Chỉ đáp án đã kiểm nguồn, đủ bản dịch và không cảnh báo được lưu, mặc định 10 phút. Khóa xét history/cấu hình/code và phiên bản dữ liệu, không chỉ câu hỏi. Xem [hợp đồng và giới hạn](../agent/performance.md). Luồng agent bên dưới áp dụng khi miss/bypass cache.

`POST /api/chat` giao câu hỏi cho **agent OpenAI** (agentic RAG một agent). Agent tự quyết gọi công cụ nào, tự viết chuỗi tìm kiếm và tham số, tự quyết khi nào trả lời; server chỉ chạy công cụ được gọi, giữ ngân sách và đối chiếu trích dẫn. Backend không lưu lịch sử hội thoại và chưa có streaming; để hỏi tiếp, client gửi kèm tối đa 2 lượt trước trong `history`.

Quy ước vai trong system prompt: trợ lý là Ashen Wan, người chơi mang vai Ashen One. Câu chỉ hỏi nhân vật chính/Ashen One là ai được trả `status=direct` với giải thích đây chính là nhân vật người chơi điều khiển (“chính là bạn”), không dựng nguồn giả. Đây là ngữ cảnh ứng dụng đã cấu hình, không phải bằng chứng cho cốt truyện/nhiệm vụ/chỉ số; các câu có nội dung game bổ sung vẫn phải tra và trích nguồn. “Bạn là ai?” vẫn hỏi trợ lý Ashen Wan. Không suy đoán danh tính ngoài đời của người dùng.

```text
Lượt 1..N-1  OpenAI gọi ≥ 1 công cụ (song song được, tối đa AGENT_MAX_TOOL_CALLS=4) hoặc final_answer
             server chạy công cụ (0 request), gửi kết quả gọn + turns_left cho lượt sau
Lượt N       chỉ được gọi final_answer → luôn có câu trả lời       (N = AGENT_MAX_ROUNDS = 3)
Sau cùng     đối chiếu đoạn trích với bằng chứng, dựng bảng chỉ số → answer + sources + stats
```

Mục tiêu là thu bằng chứng ở lượt 1 và trả lời ở lượt 2; lượt 3 chỉ dự phòng khi còn thiếu thông tin. `AGENT_MAX_ROUNDS` nhận 1–3; vòng lặp cũng từ chối ngân sách lớn hơn 3. Mỗi lượt gọi lớp transport một lần; mỗi lần thử HTTP được ghi riêng trong `http_requests`.

| Công cụ agent gọi | Việc |
| --- | --- |
| `search` | Tìm chunk bằng chuỗi agent tự viết: `keyword` (full-text PostgreSQL), `semantic` (vector Qdrant) hoặc `hybrid` (cả hai, gộp RRF). Mặc định bỏ dòng nâng cấp vũ khí/khiên |
| `find_entity` | Tên gần đúng + danh sách ứng viên; kèm chunk và chỉ số gốc của tối đa 3 ứng viên, ưu tiên tên khớp chính xác. Lọc `table`, `sections`, `limit` (chunk/ứng viên); agent chọn ứng viên phù hợp |
| `get_entity` | Chunk và chỉ số gốc; nếu tên chính xác không có thì trả danh sách tên gần đúng và bằng chứng tối đa 3 ứng viên. Lọc nhóm section (location, lore, dialogue…) |
| `get_variant` | Chỉ số đúng cấp/infusion; thiếu cấp thì trả cấp thấp nhất và cao nhất; không có thì rỗng kèm các cấp có thật, không thay biến thể khác |
| `rank` | Top biến thể theo một chỉ số ở cấp/infusion cho trước |
| `related` | Đối tượng liên quan qua bảng `relations` |
| `final_answer` | `status` (`answer`, `direct`, `clarify`, `insufficient`), `answer`, `citations` [{chunk_id, quote, text_vi}], `stat_ids` |

`search` nhận thêm `read_sections` (tối đa 3 nhóm section). Nhóm đầu xác định ngữ cảnh bắt buộc, ví dụ `location`; công cụ tìm trong pool rộng hơn (tối đa 4 × `limit`, không quá 32), bỏ qua đối tượng thiếu nhóm đầu, đọc một chunk mỗi nhóm cho tối đa 3 đối tượng có ngữ cảnh và bỏ trùng chunk. Phần này bổ sung tối đa 9 chunk ngoài kết quả tìm kiếm. Nếu không lọc bảng, nhóm `stats` có thể đọc một dòng NG 0 của NPC, boss hoặc enemy bằng khóa cha, ưu tiên biến thể Main hoặc Default. Khi hai bảng NPC và enemy cùng ghi một đoạn trùng tên, mục, nội dung và URL, công cụ giữ ID đầu tiên. Chỉ số gốc trong `get_entity`/`find_entity` xuất hiện một lần mỗi đối tượng trong từng kết quả; khi trích từ bảng chỉ số, dùng đúng nhãn nhận được như `STR req: 11`, không tự đổi thành tên trường khác.

Ký hiệu nguồn trong `answer` được chuẩn hóa về `[1]`, `[2]`… Nếu model chèn `[chunk_id]` hoặc nhóm nhiều mã SHA-256, backend đổi từng mã sang số của nguồn đã qua kiểm trích dẫn, bỏ mã không hợp lệ và gộp ký hiệu trùng trong cùng nhóm. Mã có trong dữ liệu tra cứu nhưng chưa được trích dẫn hợp lệ cũng không tạo thành nguồn mới. `sources[].chunk_id` vẫn là metadata để đối chiếu; mã dài không được hiển thị trong phần chữ thay cho số nguồn. Web mở hộp khi bấm [n] bằng cách tra sources[].id trong chính response; dùng text/source_url đã trả, không thêm endpoint hoặc lượt OpenAI.

Nếu tên chính xác tồn tại nhưng `get_entity` không tìm thấy nhóm section được yêu cầu, công cụ trả overview của đúng tên đó, kèm `requested_sections_missing` và lời nhắc không suy ra các thông tin còn thiếu từ overview. Việc này giúp agent đọc nguồn gốc trước khi tìm đối tượng liên quan, thay vì nhầm section không có với tên không tồn tại.

**Kiểm trích dẫn.** Với `status=answer`, server đổi mã ngắn của lần chạy về mã chunk thật và kiểm nguyên văn từng phần trích trong nội dung nguồn có URL hoặc dòng chỉ số. Dấu âm, phần thập phân và phần trăm có ý nghĩa. Nếu mất nguồn được đánh dấu, mất nguồn của đối tượng đã trích sai mà vẫn nêu tên hoặc thiếu nguồn riêng của một bên trong `comparison_entities`, đáp án bị chặn theo [quy tắc bắt đầu lại](../agent/restart.md). URL nguồn lấy từ PostgreSQL. Đối chiếu chữ và số chưa chứng minh mọi nhận định đúng về ngữ nghĩa.

**Thử lại trong lượt.** OpenAI Responses dùng một model, không fallback. Mạng/timeout/5xx, 429 rate limit tạm thời và JSON HTTP lỗi được retry một lần trong deadline; tôn trọng Retry-After/retry-after-ms hợp lệ, mặc định một giây. Không retry auth/config, hết credit, incomplete hoặc final sai. Tối đa hai HTTP/lượt, agent tối đa ba lượt/lần chạy. Service bắt đầu lại tối đa một lần chỉ khi thiếu thông tin/nguồn; không vì lỗi API. Tổng tối đa sáu lượt agent và mười hai lần thử HTTP/câu (không gồm judge offline). Xem [hợp đồng hiện tại](../agent/openai.md).

Timeout lần thử đầu là 120 giây; mọi retry dùng phần thời gian còn lại trong cửa sổ 150 giây của lượt đó, không cấp lại 120 giây mỗi lần. Chỉ thử lại khi còn đủ thời gian chờ. Bộ chấm offline dùng chung transport: timeout đầu 30 giây, cửa sổ 60 giây. Giới hạn này chặn bắt đầu lần thử mới quá hạn và giới hạn timeout I/O của lần thử; không phải cơ chế hủy toàn bộ tác vụ backend khi client ngắt kết nối. Response gọi công cụ/final_answer sai schema, trích dẫn sai hoặc thiếu bản dịch vẫn theo cơ chế kiểm hiện có, không được thêm lượt để sửa. Log retry chứa call_id, model, mã lỗi và số lần thử, không chứa key/payload.

| Trường request | Ý nghĩa |
| --- | --- |
| `query` | Bắt buộc, 1–4.000 ký tự sau khi bỏ khoảng trắng hai đầu |
| `limit` | Giữ để tương thích client cũ (1–5); số nguồn do agent chọn, tối đa 10 trích dẫn |
| `table_name` | Tùy chọn, bộ lọc mặc định cho công cụ `search`; khi có phải dài 1–64 ký tự |
| `history` | Tùy chọn, tối đa 2 lượt trước trong cùng phiên `[{question, answer}]`, cũ trước mới sau; nhiều hơn 2 trả 422 |

**Nhớ 2 câu trước.** Web gửi `history` gồm 2 lượt gần nhất đã có trả lời (đáp án cắt còn 1.500 ký tự). Agent dùng lịch sử để hiểu "nó", "cái đó", "what about"; lịch sử không phải bằng chứng.

Chỉ cần nhập `query` trong Swagger. Các trường không khai báo bị từ chối với 422.

```json
{"query": "Lothric Knight Sword Heavy +10 có sát thương vật lý bao nhiêu?"}
```

| Trường response | Ý nghĩa |
| --- | --- |
| `answer` | Câu trả lời, có ký hiệu `[1]`, `[2]` trỏ tới ID nguồn |
| `sources` | Chỉ những chunk được trích dẫn hợp lệ: id, chunk_id, table_name, entity_id, entity_name, source_url, text (gốc, tối đa 8.000 ký tự), text_vi (bản dịch toàn bộ text sang tiếng Việt; chuỗi rỗng nếu agent bỏ sót) |
| `insufficient_evidence` | `true` khi agent báo không đủ bằng chứng, hỏi lại, hoặc không còn trích dẫn hợp lệ; khi đó sources rỗng |
| `mode` | Luôn `agentic` với luồng agent (`structured`/`hybrid`/`semantic` giữ cho client cũ) |
| `warnings` | Cảnh báo trích dẫn bị bỏ, mất nguồn, số liệu cần kiểm tra, nguồn chưa đánh dấu hoặc thiếu bản dịch. Phản hồi có cảnh báo không được lưu cache. |
| `stats` | Dòng chỉ số agent chọn (`stat_ids`), số đọc thẳng từ bảng `facts`: `[{entity, table, level, infusion, attributes, source_url}]` |
| `requests` | Tổng lượt agent, tối đa 3 mỗi lần chạy và tối đa 6 cho cả câu nếu bắt đầu lại |
| `http_requests` | Tổng lần thử HTTP tới OpenAI, gồm retry và lỗi kết nối |
| `cache_hit` | Khi dùng lại đáp án, hai bộ đếm trên đều bằng 0 |
| `guest_remaining` | Hạn mức ngày còn lại của khách, trả `null` cho tài khoản hoặc khi không giới hạn |
| `steps` | Công cụ agent đã gọi theo thứ tự, ví dụ `get_variant(name='Claymore', level='+10', …)` |
| `needs_clarification` | `true` khi agent yêu cầu làm rõ hoặc khi cả hai lần chạy vẫn thiếu bằng chứng |
| `unverified` | `true` khi không xác minh đủ nguồn bắt buộc. Khi đó `insufficient_evidence=true` và chỉ trả thông báo cố định đề nghị làm rõ. |
| `clarification_options` | Luôn rỗng; giữ trường để tương thích client cũ |

Ví dụ: `Claymore Heavy +10 và Lothric Knight Sword Heavy +10 cái nào mạnh hơn?` → agent gọi song song `get_variant` cho hai vũ khí rồi `final_answer`: `requests=2`, `stats` có hai dòng (Physical 255 và 190), mỗi dòng có `source_url`.

Gửi câu hỏi, khai báo công cụ và kết quả công cụ tới OpenAI bằng HTTPS, timeout ban đầu 120 giây và thêm 30 giây dự phòng chung cho retry như trên; `store=false` nên mỗi request gửi lại hội thoại của câu hỏi này (kể cả các step suy luận của OpenAI, như API yêu cầu). Mỗi chunk có preview `text` 400 ký tự và toàn văn `source_text` tối đa 8.000 ký tự; toàn văn chỉ được bổ sung một lần/chunk vào lịch sử. Prompt yêu cầu dịch toàn bộ `source_text` của mọi chunk được trích trong cùng `final_answer`, không dùng thêm lượt. Trần đầu ra agent là 16.384 token, bộ chấm offline vẫn 2.048 token và timeout ban đầu 30 giây. Nguồn dài/retry làm tăng chi phí và thời gian; web chờ tối đa 500 giây, có thể hủy.

Mỗi phần tử `citations` có bản dịch `text_vi` cùng mã nguồn và đoạn trích. Sau khi kiểm đoạn trích, server gắn bản dịch vào `sources[].text_vi` và bỏ bản sao y nguyên toàn văn gốc. Phép kiểm này chưa chứng minh bản dịch đúng nghĩa. Giữ text gốc để đối chiếu. store=false là chế độ stateless, không phải khẳng định mọi chính sách lưu/xử lý dữ liệu đều tắt. Xem [Responses](https://developers.openai.com/api/docs/guides/function-calling) và [chính sách dữ liệu](https://developers.openai.com/api/docs/guides/your-data).

### Khi API hỏi lại

Quy ước dịch Fire Keeper: khi cô ấy nói với Ashen One/người chơi, bản dịch trong `answer` và `sources[].text_vi` dùng **người**, không dùng **ngươi**; thee/thy được dịch theo ngữ cảnh là người/của người. Quy ước nằm trong prompt và mô tả công cụ; không thay từ hàng loạt ở server, không sửa `sources[].text` hoặc `citation.quote` nguyên bản, không gọi thêm lượt để sửa bản dịch.

Agent tự quyết hỏi lại (`status=clarify`) khi câu không nêu gì, ví dụ `{"query": "Cái đó dùng ở đâu?"}` mà không có `history` cho biết "cái đó" là gì. Response có needs_clarification=true, insufficient_evidence=true, sources rỗng. Câu có tên ngắn như `{"query": "Rosaria"}` được agent tự tra bằng `find_entity`, không hỏi lại.

Lỗi riêng của `/api/chat`:

| HTTP | Trường hợp |
| --- | --- |
| 429 | OpenAI báo hết hạn mức hoặc quá nhiều yêu cầu; với khách, `detail` là `guest_rate_limit`/`guest_daily_limit`/`guest_total_limit` (chặn trước khi gọi model, có `Retry-After`) |
| 502 | OpenAI từ chối request/model, không gọi công cụ nào, hoặc trả `final_answer` sai schema |
| 503 | Khách khi Redis không đếm được hạn mức; thiếu key, OpenAI từ chối quyền truy cập, không kết nối được OpenAI hoặc lỗi dịch vụ; cũng dùng khi PostgreSQL không sẵn sàng |
| 504 | Một lượt gọi OpenAI timeout |

Chẩn đoán 502: log có event `agent_output_error` (`no_tool_call` hoặc `invalid_final_answer`) cùng trace/lượt/model và trường/loại lỗi validation đã lọc; [cách đọc log](../agent/performance.md#chẩn-đoán-lỗi-đầu-ra-502).

Lỗi của từng công cụ (SQL, Qdrant, tham số sai) không làm hỏng request: công cụ chạy trong savepoint và trả `{"error": …}` để agent tự sửa ở lượt sau. Response không trả key hoặc nội dung lỗi riêng của OpenAI.

## Mã trạng thái cho tra cứu

- 200: truy vấn thành công.
- 404: ID/bảng của endpoint chi tiết không tồn tại.
- 422: tên, query, phân trang không hợp lệ hoặc câu hỏi vượt giới hạn token embedding.
- 503: PostgreSQL không kết nối được hoặc truy vấn lỗi/quá hạn. Không trả chi tiết kết nối hoặc mật khẩu ra response.
- 503 cho nhánh có vector của /api/search: Qdrant không sẵn sàng, collection chưa index/khác cấu hình, thiếu model cache hoặc inference lỗi. Response chỉ trả thông báo chung; nhánh SQL chính xác không dùng model hoặc query vector.

Kết nối được lấy từ pool và trả lại sau request. Các truy vấn chạy trong transaction chỉ đọc, với statement_timeout 5 giây; timeout kết nối 5 giây. Backend vẫn khởi động được nếu PostgreSQL chưa chạy, các API tra cứu sẽ trả 503.

`/api/health` và `/api/health/connections` vẫn giữ chức năng cũ. Docker healthcheck TCP không tạo log HTTP; thao tác thử API của bạn vẫn hiện log truy cập.

## Xác thực Google và Discord

| Method / route | Hợp đồng |
| --- | --- |
| GET /api/auth/config | Cờ google_enabled, discord_enabled và guest_enabled (GUEST_CHAT_ENABLED), không credentials |
| GET /api/auth/google/login | 303 Google + cookie flow, 503 nếu chưa cấu hình/dịch vụ lỗi |
| GET /api/auth/google/callback | Kiểm state/browser/nonce/PKCE/OIDC; 303 origin cố định, phát cookie sau commit |
| GET /api/auth/discord/login | 303 Discord, chỉ scope identify, PKCE S256; 503 nếu chưa cấu hình |
| GET /api/auth/discord/callback | State/browser/provider một lần, kiểm iss=https://discord.com trước đổi code; lấy /users/@me, phát cookie sau commit |
| GET /api/auth/me | 200 user_id dạng chuỗi/display_name/avatar_url/role và csrf_token; 401 khách hoặc hết hạn; 503 DB lỗi |
| POST /api/auth/logout | Origin chính xác + X-CSRF-Token từ me; 204 idempotent; 403 nếu Origin/CSRF sai |

Không yêu cầu email, không trả provider ID hoặc token phiên. Auth không cache. Cookie HttpOnly giữ token ngẫu nhiên; DB giữ SHA-256. Role hiệu lực chỉ user/admin: backend đối chiếu provider/ID đã xác thực trong DB với `ADMIN_DISCORD_IDS` trên mỗi request; chỉ Discord khớp danh sách là admin, bảng users không còn cột role (bỏ ở migration d4f8a1c6e295). `get_current_user`/`require_admin` trả 401 khách, 403 user, 503 DB lỗi. API quản trị ở [mục đầu](#tài-khoản-và-quyền-chat). [Quyền admin và thu hồi](../authentication/admin.md#quyền-admin-bằng-discord-user-id), [Google](../authentication/google.md), [cấu hình Discord, payload và lỗi callback](../authentication/discord.md).

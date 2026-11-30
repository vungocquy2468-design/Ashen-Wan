# API backend: tra cứu, tìm kiếm và hỏi đáp

Muốn hiểu tổng quan backend trước, xem [sơ đồ trong README](../README.md#architecture). Muốn theo các file liên quan, xem [sơ đồ import của API tra cứu](code-guide.md#lookup); phần [khởi động và kiểm tra kết nối](code-guide.md#api) giải thích điểm bắt đầu của API.

Chạy PostgreSQL và backend tại gốc dự án:

```powershell
make backend
```

Mở http://localhost:28000/docs. Nhóm `entities` tra dữ liệu có cấu trúc; nhóm `search` chọn tra cứu SQL chính xác hoặc kết hợp SQL/vector theo câu hỏi. Các endpoint truy vấn không sửa PostgreSQL hoặc Qdrant. Nhóm `chat` gọi Gemini để tổng hợp bằng chứng.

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

Câu hỏi còn lại kết hợp các chunk khớp tên trong PostgreSQL với kết quả vector, bỏ trùng bằng chunk_id và xếp bằng Reciprocal Rank Fusion (RRF). Khi có chunk gốc khớp tên, các kết quả có level không rỗng được bỏ khỏi nhánh vector để giảm nhiễu nâng cấp. Câu không nhận diện được tên vẫn dùng vector. Nhánh có vector cần [index và model cache](../README.md#vectors); API không tự tải model. `make backend` dùng CPU, `make backend-gpu` dùng GPU cho các truy vấn cần embedding.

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

Nếu tên ngắn còn khớp nhiều đối tượng (ví dụ `Rosaria`), `/api/search` không hỏi lại mà trả bằng chứng của tối đa 3 đối tượng, NPC trước, xen kẽ nhau, kèm cảnh báo `Ambiguous name; evidence covers: …`. Bước này không chạy embedding hoặc gọi Gemini. Tên đầy đủ được ưu tiên trước tên gọi ngắn; bộ lọc table_name do người dùng gửi vẫn được tôn trọng.

### Câu hỏi tìm người dạy phép

Ví dụ `tôi muốn học phép thuật hỏa thì học ở ai`: không cần nêu trước tên nhân vật. Khi câu có ý học/dạy và một nhóm phép rõ ràng, backend nhận Pyromancy (hỏa thuật, phép lửa, phép thuật hỏa), Sorcery (tên tiếng Anh hoặc phép thuật linh hồn), Miracles (phép màu/thần thuật). Đây là quy tắc thuật ngữ, không phải hiểu đầy đủ mọi cách diễn đạt.

Nếu chưa nhận một tên cụ thể và table_name chưa đặt hoặc bằng npcs, backend tìm các đoạn general_information/facts/description của NPC có nhóm phép và dấu hiệu train/teach/merchant/sells. Tìm vector trong npcs với câu gốc bổ sung từ khóa nhóm phép và teacher/trainer/learn; khi SQL đã tìm được người dạy thì chỉ gộp vector của các NPC đó. `mode=hybrid` nếu có bằng chứng SQL. Gemini vẫn nhận câu hỏi gốc và các bằng chứng, không nhận câu trả lời được viết sẵn. Không đoán nhóm khi không rõ hoặc có nhiều nhóm; lúc đó giữ luồng tra cứu thông thường. Bộ lọc danh mục rõ ràng vẫn được giữ, chẳng hạn table_name=weapons không tự bị đổi sang npcs.

Một thực thể có thể có nhiều chunk trong kết quả. Vector bị lỗi thời do text PostgreSQL đổi hoặc chunk bị xóa sẽ bị bỏ qua, nên số items có thể ít hơn limit; cần index lại để cập nhật.

Ví dụ nhập query trong Swagger:

- `Fire Keeper giúp Ashen One như thế nào?`
- `Which item increases the Estus Flask count?`
- `Chiếc nhẫn nào liên quan đến Artorias và tăng poise?`
- `Lothric Knight Sword Heavy +10 có sát thương vật lý bao nhiêu?`
- `Lothric Knight Sword Sharp +10`
- `Lothric Knight Sword Heavy +99` → không tìm thấy biến thể, không thay bằng +10.

## Hỏi đáp một lượt có nguồn

`POST /api/chat` nhận JSON, dùng chung `retrieve()` với `/api/search`, rồi gọi Gemini 3.5 Flash-Lite viết đáp án. Backend không lưu lịch sử hội thoại và chưa có streaming; để hỏi tiếp, client gửi kèm tối đa 2 lượt trước trong `history`. Câu hỏi về chính bot ("Bạn là ai?", "Bạn tên gì?", "Who are you?") được trả lời cố định "Tôi là Ashen Wan…" mà không tra cứu hay gọi Gemini.

```text
1. retrieve(câu hỏi)            ← Tìm bằng chứng bằng SQL/vector, không gọi Gemini
2. Không có bằng chứng?         ← Trả insufficient_evidence=true, dừng (0 request)
3. generate(câu hỏi, bằng chứng) ← Gọi Gemini đúng 1 lần
4. Kiểm tra ID nguồn → trả answer + sources
```

**Nguyên tắc: trả lời thay vì hỏi lại.** Câu chưa rõ vẫn được trả lời bằng các trường hợp có thật trong dữ liệu:

| Câu hỏi | Cách xử lý |
| --- | --- |
| Tên ngắn khớp nhiều đối tượng, ví dụ `Rosaria`, `Andre` | Lấy bằng chứng của tối đa 3 đối tượng, NPC trước; đáp án nêu từng đối tượng |
| Hỏi thông số nhưng thiếu cấp, ví dụ `Lothric Knight Sword Heavy có sát thương bao nhiêu?` | Lấy cấp thấp nhất và cao nhất có thật của infusion đó (Heavy +0 và +10) |
| Có cấp nhưng thiếu infusion, ví dụ `Claymore +10 physical damage?` | Lấy nhánh nâng cấp chuẩn (Physical/Default/Unique…); không có thì tối đa 3 infusion |
| Biến thể không tồn tại, ví dụ `Heavy +99` | Từ chối, không thay bằng cấp gần giống |
| Câu không có đối tượng nào, ví dụ `Cái đó dùng ở đâu?` | Có `history` thì hiểu theo 2 câu trước; không có hoặc lịch sử không rõ mới hỏi lại (needs_clarification=true, không có lựa chọn) |

**Mỗi câu hỏi gọi Gemini đúng một lần.** `answer_question()` dùng `retrieve()` với câu gốc (quy tắc + vector, giống `GET /api/search`); câu phức thêm planner bằng code (không gọi Gemini, xem đoạn "Câu phức" bên dưới), rồi gọi Gemini một lần để viết đáp án. Không có bước Gemini phân tích câu hỏi trước tra cứu. Câu không có đối tượng nào được hỏi lại trong chính lượt viết đáp án: model trả `needs_clarification=true` và `answer` là câu hỏi lại.

Bước viết đáp án được trả lời một phần và nói rõ phần thiếu; nhiều đối tượng hoặc nhiều biến thể thì nêu từng cái. Tên gần giống (Coiled Sword và Coiled Sword Fragment) là hai đối tượng khác nhau.

**Model dự phòng.** Khi model chính trả 429 (hết hạn mức) hoặc 503 (quá tải, mất kết nối), backend gọi lại một lần với `GEMINI_FALLBACK_MODEL` (mặc định `gemini-3.1-flash-lite`; để trống để tắt). Lỗi key, cấu hình hoặc timeout không chuyển model. Hai model đều hết hạn mức thì trả 429.

| Trường request | Ý nghĩa |
| --- | --- |
| `query` | Bắt buộc, 1–4.000 ký tự sau khi bỏ khoảng trắng hai đầu |
| `limit` | Số chunk tối đa lấy làm bằng chứng; mặc định 5, từ 1 đến 5 |
| `table_name` | Lọc danh mục, khi có phải dài 1–64 ký tự |
| `history` | Tùy chọn, tối đa 2 lượt trước trong cùng phiên `[{question, answer}]`, cũ trước mới sau; nhiều hơn 2 trả 422 |

**Nhớ 2 câu trước.** Web gửi `history` gồm 2 lượt gần nhất đã có trả lời. Backend tra câu gốc trước; nếu câu không tự tìm ra đối tượng (không có bằng chứng, hoặc chỉ có kết quả vector mà câu có từ tiếp nối như "nó", "cái đó", "còn … thì sao", "it", "what about"), backend tra lại với câu hỏi trước ghép vào, mới nhất trước. Tra được thì gửi Gemini thêm `follow_up_of` là câu hỏi đã dùng. `history` chỉ để hiểu câu hỏi, không phải bằng chứng; vẫn gọi Gemini đúng một lần. Câu tự nêu tên đối tượng thì bỏ qua lịch sử khi tra cứu.

Chỉ cần nhập `query` trong Swagger. Các trường không khai báo bị từ chối với 422.

```json
{"query": "Lothric Knight Sword Heavy +10 có sát thương vật lý bao nhiêu?"}
```

| Trường response | Ý nghĩa |
| --- | --- |
| `answer` | Câu trả lời, có ký hiệu `[1]`, `[2]` trỏ tới ID nguồn |
| `sources` | Chỉ những chunk được trích dẫn: id, chunk_id, table_name, entity_id, entity_name, source_url và text đã gửi cho model |
| `insufficient_evidence` | `true` khi không có bằng chứng dùng được hoặc model báo không đủ thông tin; khi đó sources rỗng |
| `mode`, `warnings` | Nhánh tra cứu (`structured`, `hybrid`, `semantic`; `agentic` khi planner đã tra thêm cho câu phức) và cảnh báo từ retriever, không phải điểm tin cậy của Gemini. Khi validator lược câu không có nguồn, `warnings` có thêm ghi chú kèm số câu đã lược |
| `stats` | Bảng chỉ số đọc thẳng từ bảng `facts` (không qua Gemini): `[{entity, table, level, infusion, attributes, source_url}]`, `attributes` là nhãn → giá trị theo thứ tự hiển thị. Tối đa 10 dòng; rỗng khi không có facts, khi câu chỉ tìm theo nghĩa, hoặc khi không trả lời được |
| `needs_clarification` | Mặc định false; true chỉ khi câu không có đối tượng nào để tìm (ví dụ “Cái đó dùng ở đâu?”) |
| `clarification_options` | Luôn rỗng; giữ trường để tương thích client cũ |

**Câu phức (agentic, `AGENTIC_CHAT=true` mặc định).** Câu so sánh, nhiều đối tượng, xếp hạng hoặc nhiều bước được router nhận ra bằng rule; planner bằng code tra thêm từng đối tượng/biến thể/bước rồi gộp với bằng chứng của pipeline (tối đa 12 đoạn). Vẫn **đúng 1 request Gemini**. Bằng chứng có facts được gửi kèm `stats` để Gemini dẫn đúng số. Sau khi Gemini trả lời, validator bỏ từng câu có số hoặc tên (nhiều chữ) không nằm trong bằng chứng đã trích; bỏ hết thì trả `insufficient_evidence`. Planner lỗi thì dùng bằng chứng pipeline như trước.

Ví dụ: `Claymore Heavy +10 và Lothric Knight Sword Heavy +10 cái nào mạnh hơn?` trả `mode=agentic` và `stats` có hai dòng (Physical 255 và 190…), mỗi dòng có `source_url`.

Mỗi đoạn gửi bước viết đáp án giới hạn 8.000 ký tự; giữ tên, cấp và infusion trong ngữ cảnh. Không có chunk với text và URL HTTP/HTTPS hợp lệ thì không gọi Gemini, nên không tốn hạn mức. Nếu model đã nhận bằng chứng nhưng báo không trả lời được thì lượt đó vẫn tiêu thụ hạn mức.

Gemini trả nội dung và danh sách ID trích dẫn; backend lấy URL từ PostgreSQL. Backend hiển thị các ID hợp lệ dưới dạng `[1] [2]`: nếu model chỉ ghi ID trong JSON thì thêm ký hiệu ở cuối câu trả lời; nếu model ghi `[1, 2]` thì tách thành `[1] [2]`. ID lạ, ký hiệu không khớp danh sách JSON hoặc URL tự sinh trong câu trả lời bị từ chối với 502. Kiểm tra này bảo đảm tham chiếu trỏ tới bằng chứng đã cấp, chưa chứng minh nội dung mọi phát biểu được nguồn hỗ trợ.

Gửi câu hỏi và bằng chứng tới Google bằng HTTPS, timeout 30 giây mỗi lượt; chỉ chuyển sang model dự phòng khi 429/503. Tổng request chat có thể lâu hơn 30 giây vì gồm tra cứu (embedding) và viết đáp án. `store=false` tắt lưu interaction để tiếp tục hội thoại phía Gemini; không có nghĩa Google không áp dụng chính sách xử lý dữ liệu của gói dịch vụ. Xem [Interactions API](https://aistudio.google.com/docs/interactions-overview) và [structured output](https://aistudio.google.com/docs/structured-output).

### Khi API hỏi lại

Chỉ còn một trường hợp: câu không nêu đối tượng nào, ví dụ `{"query": "Cái đó dùng ở đâu?"}` khi không có `history` hoặc lịch sử không cho biết "cái đó" là gì. Response có needs_clarification=true, insufficient_evidence=true, sources rỗng. Gửi lại câu hỏi kèm tên đối tượng. Backend không tự nhớ request trước; chỉ dùng `history` có trong request.

Câu như `{"query": "Rosaria"}` không còn bị hỏi lại: đáp án nêu NPC Rosaria, Mother of Rebirth và các đối tượng cùng tên (Rosaria's Fingers…). Muốn chỉ một đối tượng thì dùng tên đầy đủ hoặc `table_name`.

Lỗi riêng của `/api/chat`:

| HTTP | Trường hợp |
| --- | --- |
| 429 | Gemini báo hết hạn mức hoặc quá nhiều yêu cầu |
| 502 | Gemini từ chối request/model hoặc trả JSON/trích dẫn không hợp lệ, kết quả chưa hoàn tất |
| 503 | Thiếu key, Google từ chối quyền truy cập, không kết nối được Gemini hoặc lỗi dịch vụ; cũng dùng khi tra cứu không sẵn sàng |
| 504 | Lời gọi Gemini timeout |

Response không trả key hoặc nội dung lỗi riêng của Google. Ngoài việc chuyển sang model dự phòng khi 429/503, backend không tự đổi model và không chuyển sang trả lời bằng kiến thức ngoài dữ liệu khi lỗi.

## Mã trạng thái cho tra cứu

- 200: truy vấn thành công.
- 404: ID/bảng của endpoint chi tiết không tồn tại.
- 422: tên, query, phân trang không hợp lệ hoặc câu hỏi vượt giới hạn token embedding.
- 503: PostgreSQL không kết nối được hoặc truy vấn lỗi/quá hạn. Không trả chi tiết kết nối hoặc mật khẩu ra response.
- 503 cho nhánh có vector của /api/search: Qdrant không sẵn sàng, collection chưa index/khác cấu hình, thiếu model cache hoặc inference lỗi. Response chỉ trả thông báo chung; nhánh SQL chính xác không dùng model hoặc query vector.

Kết nối được lấy từ pool và trả lại sau request. Các truy vấn chạy trong transaction chỉ đọc, với statement_timeout 5 giây; timeout kết nối 5 giây. Backend vẫn khởi động được nếu PostgreSQL chưa chạy, các API tra cứu sẽ trả 503.

`/api/health` và `/api/health/connections` vẫn giữ chức năng cũ. Docker healthcheck TCP không tạo log HTTP; thao tác thử API của bạn vẫn hiện log truy cập.

# Lượt agent, công cụ và số request trong Ashen Wan

Hỏi–đáp về cách agent dùng lượt và công cụ (tổng hợp từ 5 ảnh chụp cuộc trao đổi). Model hiện là OpenAI Responses `gpt-6-luna`/low; mỗi lần chạy tối đa ba lượt, thiếu thông tin/nguồn thì bắt đầu lại một lần (tối đa sáu lượt/câu, [restart.md](restart.md)). Ví dụ dưới đây minh họa cách hệ thống có thể chạy, không phải lộ trình cố định model bắt buộc chọn.

Ảnh trong response được backend gắn sau khi kiểm nguồn ([answer-images.md](../data/answer-images.md)); không phải công cụ hay lượt model, cache hit giữ ảnh với 0 lượt/0 HTTP.

## 1. Một câu hỏi đi qua các lượt model thế nào?

```text
LƯỢT 1:
  Gửi câu hỏi → model yêu cầu gọi công cụ
                         ↓
  Backend chạy công cụ, lấy kết quả
  (không tính thêm lượt model)
                         ↓
LƯỢT 2:
  Gửi kết quả → model đọc và quyết định:
    ├─ Đủ bằng chứng → final_answer → kết thúc
    └─ Thiếu dữ kiện → yêu cầu công cụ tra thêm
                         ↓
             Backend chạy công cụ
                         ↓
LƯỢT 3:
  model đọc kết quả mới → chỉ được final_answer
```

**Model đọc kết quả công cụ ở lượt tiếp theo so với lượt đã yêu cầu công cụ đó.** Backend gửi lại lịch sử tích lũy, gồm câu hỏi, các lời gọi công cụ và kết quả trước đó; không chỉ gửi riêng kết quả mới nhất.

- Mỗi lần chạy agent có tối đa **3 lượt điều phối model** và kết thúc ngay khi gọi `final_answer`. Khi thiếu thông tin hoặc nguồn hợp lệ, service có thể bắt đầu lại đúng một lần với bằng chứng và lịch sử công cụ mới. Chào hỏi, câu cần làm rõ và lỗi API không kích hoạt cơ chế này. Xem [giới hạn và cách tính lượt](restart.md).
- Mục tiêu là lấy đủ bằng chứng ở lượt 1 và trả lời ở lượt 2. Lượt 3 là dự phòng.
- Trước lượt 2, agent biết số đoạn và dòng chỉ số đã thu được. Cần kiểm tra từng yêu cầu, điều kiện và nguồn, chỉ tra phần còn thiếu. Nếu gọi lại cùng công cụ với cùng tham số đã trả bằng chứng, `previous_call_id` trỏ về kết quả cũ trong cùng lần chạy. Lỗi và kết quả rỗng có thể được tra lại trong ngân sách hiện có. `tool_calls` chỉ đếm lần thực thi.
- Lượt 1 hoặc 2 có thể yêu cầu công cụ tra cứu hoặc gọi `final_answer`. Chào hỏi có thể kết thúc ngay lượt 1.
- Trong cấu hình 3 lượt hiện tại, lượt 3 chỉ cho phép `final_answer`, không tra cứu nữa. Nếu bằng chứng vẫn thiếu thì phải nói rõ phần thiếu, không tự đoán.
- model tự đánh giá bằng chứng theo hướng dẫn trong prompt. Backend không có workflow phân nhánh cố định tự chọn công cụ thay model.
- Ưu tiên trả lời lượt 2 là hướng dẫn cho model; ngân sách lượt được kiểm soát trong code. Nếu lỗi transport hoặc đầu ra không hợp lệ, câu hỏi có thể thất bại, không bảo đảm lúc nào cũng nhận được đáp án thành công.

Xem [vòng lặp agent](../../backend/app/rag/agent/loop.py) và [prompt](../../backend/app/rag/prompts/agent.md).

## 2. Dự án có bao nhiêu công cụ?

Dự án khai báo **7 công cụ cho model: 6 công cụ tra cứu và 1 công cụ kết thúc**.

| Công cụ | Chức năng |
| --- | --- |
| `find_entity` | Tìm đối tượng theo tên, kể cả tên gần đúng; trả các ứng viên cùng bằng chứng và chỉ số |
| `get_entity` | Đọc nội dung và chỉ số cơ bản của đối tượng |
| `get_variant` | Tra đúng cấp và hệ. Tên viết tắt hoặc sai chính tả có thể trả `requested_name` và `candidate_name` để agent kiểm tra. Tên mơ hồ chỉ trả gợi ý. Cấp hoặc hệ không hợp lệ trả bằng chứng rỗng. |
| `search` | Tìm theo từ khóa, theo nghĩa hoặc kết hợp. Khi dùng hybrid mặc định, có thể bổ sung đoạn cùng chủ đề trong giới hạn kết quả. `read_sections` yêu cầu đọc riêng các mục chỉ định. |
| `rank` | Xếp hạng biến thể vũ khí hoặc khiên theo một chỉ số ở cùng cấp và infusion |
| `related` | Tìm quan hệ giữa các đối tượng |
| `final_answer` | Gửi câu trả lời cuối cùng và kết thúc |

Model tự chọn trong bộ này. **Mặc định backend thực thi tối đa 4 lời gọi công cụ trong một lượt**, không tự chạy cả 7.

Danh sách nằm trong `TOOLS` của [tools.py](../../backend/app/rag/agent/tools.py).

Ba công cụ tra cứu có bộ lọc bảng chỉ cho chọn tên có đoạn nguồn hoặc `null`. Backend chuyển tên bảng phụ cũ sang bảng chính nếu liên kết trong PostgreSQL là duy nhất. Chẳng hạn, `miracles` trỏ về `spells`, còn `consumables` trỏ về `items`. Khi tra phép, yêu cầu `stats` và `requirements` cùng đọc `facts` để lấy FP và điều kiện sử dụng.

Công cụ gửi mã ngắn như `source-7` theo thứ tự từng lần chạy. Mỗi trích dẫn ghép mã, đoạn nguyên văn và bản dịch vào cùng phần tử. `[1]` trỏ tới phần tử đầu của `citations`, độc lập với số trong mã. Backend khôi phục SHA-256 trước khi trả nguồn. `quote_hint` lấy từ nội dung ngắn hoặc câu đầu ngắn. Khi so sánh đối tượng khác nhau, model điền tên từng bên vào `comparison_entities` và đánh dấu nguồn của từng bên. Bảng mã và lịch sử công cụ không chuyển sang lần chạy mới.

### Chọn bằng chứng cho câu hỏi có nhiều phần

Ở bước đầu, với hybrid trả ít nhất bốn kết quả thuộc nhiều mục, [passages.py](../../backend/app/rag/agent/passages.py) giữ hai kết quả đầu và có thể thay tối đa hai kết quả phía sau. Công cụ ưu tiên thay đoạn lặp để lấy công dụng, thông số, vị trí hoặc công thức của tối đa hai đối tượng. Tên đầy đủ được ưu tiên hơn tên nằm bên trong. Nếu đoạn đầu là ghi chú ngắn, công cụ cũng tìm nội dung chính của đối tượng đó. Bộ lọc bảng vẫn áp dụng. Khi có `read_sections`, bước này được bỏ qua.

Tiếp theo, hybrid với `limit` từ 4 trở lên và không tìm trong bảng nâng cấp có thể dùng từ vựng Việt–Anh. Tên, nội dung, độ hiếm của từ và nhóm mục giúp lựa chọn tối đa hai đoạn bổ sung. Công cụ ưu tiên thay đoạn lặp, tôn trọng bộ lọc bảng và sau đó đọc các mục do `read_sections` yêu cầu. Tìm riêng từ khóa hoặc vector giữ nguyên. Từ gợi ý và biệt danh chỉ giúp tìm nguồn. Với tên được mở rộng ở `find_entity`, `get_entity` hoặc `get_variant`, agent nhận cả `requested_name` và `candidate_name` để kiểm tra lại với ngữ cảnh trước khi kết luận.

Với mô tả không nêu tên, [descriptions.py](../../backend/app/rag/agent/descriptions.py) ưu tiên các dấu hiệu xuất hiện cùng đoạn. Chẳng hạn, hồi HP khi chí mạng khác hồi FP hoặc hồi khi hạ địch. Đoạn khớp mô tả có thể bổ sung vào cả danh sách cùng loại mục. Khi hỏi nơi lấy, công cụ có thể trả kèm `availability` của chính đối tượng đó. Các ứng viên bổ sung còn trong kết quả được ưu tiên khi đọc `read_sections`.

Khi so sánh, agent tra từng bên trong cùng lượt đầu, kiểm tra cả hai nguồn và điều kiện áp dụng trước khi tổng hợp. Với trang bị cần so cùng hệ và cấp nếu người chơi yêu cầu như vậy. Với hai món đổi từ cùng linh hồn, đối chiếu `boss_soul` và phí `cost_souls` của từng món. Giá trị `consumption_souls` cho biết lượng souls khi tiêu thụ linh hồn.

### Câu hỏi hướng dẫn chơi

Với câu “cách farm soul nhanh nhất trong DS3”, agent có thể gọi `search("farm souls")` kèm `read_sections=["location","general_information","stats"]` và tìm riêng `increases souls gained` trong cùng lượt. Không lọc bảng khi cần đọc cả chỉ số liên kết. Dùng lượt hai để tổng hợp vị trí, điều kiện lặp và phần thưởng từ các nguồn đã tìm thấy. Chỉ số souls mỗi lần hạ địch chưa đủ để kết luận tốc độ. Có thể đưa một cách phù hợp và nói rõ thiếu số đo so sánh.

Khi người chơi hỏi một con số cụ thể hoặc yêu cầu một điều kiện bắt buộc, không dùng thông tin gần đúng để thay thế. Chỉ hỏi làm rõ khi chưa hiểu mục tiêu hoặc đối tượng sau khi xét lịch sử. Giới hạn lượt và quy tắc bắt đầu lại vẫn áp dụng.

## 3. Có gọi cả 7 công cụ một lần không?

Không. **7 là số công cụ có sẵn để lựa chọn**; model yêu cầu lời gọi nào thì backend xử lý lời gọi đó trong giới hạn được cấu hình.

Ví dụ câu hỏi: **“Uchigatana cần bao nhiêu Strength?”**

```text
Lượt 1: model chọn get_entity("Uchigatana")
        → Backend chạy công cụ đó

Lượt 2: model đọc kết quả, gọi final_answer
        → Kết thúc
```

Trong ví dụ này, backend không tự gọi thêm `search`, `rank` hay `related`.

Nếu hỏi so sánh hai vũ khí, model có thể yêu cầu ngay trong cùng một lượt:

```text
get_entity("Uchigatana")
get_entity("Claymore")
```

Đây là **2 lời gọi của cùng một công cụ**, với hai tham số khác nhau. Backend chạy lần lượt rồi gửi cả hai kết quả cho lượt model tiếp theo.

Bên trong một công cụ có thể có nhiều thao tác code được viết sẵn. Ví dụ `search` có thể tìm từ khóa, tìm vector rồi gộp kết quả; `get_entity` có thể dùng lại hàm `find_entity` khi tên không khớp. Đó không phải những lời gọi mới do model lựa chọn, và không phát sinh thêm HTTP model cho chính các thao tác đó.

Các biểu thức gọi hàm ở đây là cách viết rút gọn để minh họa, không phải JSON request đầy đủ gửi API.

## 4. Mỗi lượt chỉ được gọi một công cụ hay nhiều công cụ?

**Được gọi nhiều công cụ.** Trong lượt 1 hoặc 2 của cấu hình hiện tại, backend thực thi tối đa **4 lời gọi công cụ**.

Ví dụ cùng một lượt model có thể yêu cầu:

```text
① get_entity("Uchigatana")
② get_entity("Claymore")
③ related(...)
```

Model trả cả 3 yêu cầu trong **một phản hồi**. Backend chạy tuần tự ① → ② → ③; hiện không chạy các công cụ này song song.

**Lượt model đó bình thường chỉ tốn 1 HTTP request gửi OpenAI, không phải 3.** Riêng lượt 3 chỉ cho phép `final_answer`.

Cần phân biệt:

| Con số | Ý nghĩa |
| --- | --- |
| 7 | Số công cụ được khai báo cho model |
| 4 | Số lời gọi công cụ tối đa backend thực thi mỗi lượt theo mặc định và cấu hình đang chạy khi kiểm chứng |
| 3 | Trần số lượt điều phối model cho một câu hỏi |

**4 không phải giới hạn bất biến:** `AGENT_MAX_TOOL_CALLS` mặc định là 4, schema cấu hình cho phép từ 1–8. Lời gọi vượt giới hạn thực thi sẽ nhận kết quả `Skipped`, không được chạy.

Không có một lần gọi model chen giữa từng công cụ trong cùng lượt. Nếu lời gọi sau cần dữ kiện mới từ kết quả lời gọi trước, model phải đọc kết quả ở lượt tiếp theo rồi mới quyết định. Vì vậy, không phải mọi câu hỏi nhiều bước đều có thể gom toàn bộ công cụ vào lượt 1.

Khi phản hồi có `final_answer`, vòng lặp ưu tiên kết thúc, không tiếp tục chạy các lời gọi tra cứu khác trong cùng phản hồi đó.

Xem [cấu hình](../../backend/app/config.py), [Compose](../../docker-compose.yml) và [vòng lặp](../../backend/app/rag/agent/loop.py).

## 5. Bốn lời gọi công cụ có chỉ tốn một request không?

**Đúng, nếu cả 4 lời gọi nằm trong cùng một phản hồi model và không có retry.**

```text
model yêu cầu 4 lời gọi công cụ  → 1 request OpenAI (lượt 1)
Backend chạy cả 4                → 0 request OpenAI
model đọc kết quả và trả lời    → thêm 1 request OpenAI (lượt 2)
```

Ví dụ này dùng 2 lượt agent và 2 lần gọi HTTP tới OpenAI khi không có retry.

Ở đây, “request” đang nói đến HTTP gửi OpenAI. Backend vẫn có thể gửi truy vấn PostgreSQL hoặc request đến Qdrant khi chạy công cụ; chúng không phải request OpenAI.

| Hoạt động | Có phát sinh request OpenAI không? |
| --- | --- |
| Gửi câu hỏi để model chọn một hoặc nhiều công cụ | Có; bình thường 1 HTTP cho lượt đó |
| Backend thực thi công cụ SQL/vector và embedding local | Không |
| Gửi kết quả công cụ để model đọc, quyết định và trả lời | Có; đây là lượt model tiếp theo |
| Kiểm trích dẫn và dựng bảng chỉ số bằng code | Không |

### Ngoại lệ retry

- Một lượt có thể phát sinh thêm một HTTP khi OpenAI trả lỗi tạm thời (tối đa **2 HTTP/lượt**, tôn trọng `Retry-After` trong deadline). Không có model dự phòng.
- Retry diễn ra trong lượt đang lỗi, không thêm lượt agent và không chạy lại cả câu hỏi; hết credit thì không retry.
- Trường `requests` đếm **lượt điều phối agent**; `http_requests` đếm các lần thử HTTP, không chứng minh OpenAI đã tính phí từng lần. Cache hit có `cache_hit=true`, `requests=0`, `http_requests=0`. Xem [cache và đo hiệu năng](performance.md).

Xem [transport OpenAI](../../backend/app/rag/generator.py).

## Cách kiểm lại

Unit test vòng lặp/ngân sách/công cụ/transport dùng transport giả, không tốn phí OpenAI. Từ thư mục `backend/`:

```powershell
.venv/Scripts/python -m pytest tests/unit/test_agent_loop.py tests/unit/test_agent_budget.py tests/unit/test_agent_tools.py tests/unit/test_generator.py -q
```

Mô phỏng với transport giả (HTTP thứ nhất trả 4 lời gọi `get_entity`, HTTP thứ hai trả `final_answer`) cho **2 lượt agent, 2 HTTP, 4 lời gọi công cụ**; nó kiểm cách điều phối/đếm, không chứng minh model thật luôn chọn đúng công cụ.

# Lượt Gemini, công cụ và số request trong Ashen Wan

**Ảnh trong response (02/12/2026, bước 4):** backend gắn metadata images sau khi kiểm nguồn, dựa trên entity/canonical/parent đã có. Đây không phải công cụ/lượt Gemini mới và không chạy embedding/vector cho ảnh. Cache hit giữ ảnh với 0 lượt/0 HTTP Gemini. [Hợp đồng](answer-images.md), [kiểm chứng](chat-images-evaluation.json). Gallery còn chờ bước 5.

Tài liệu tổng hợp nội dung của 5 ảnh chụp cuộc trao đổi, kèm các điều kiện đã kiểm chứng với code và backend đang chạy ngày 01/12/2026. Các ví dụ dưới đây minh họa cách hệ thống có thể hoạt động, không phải lộ trình cố định Gemini bắt buộc chọn.

## 1. Một câu hỏi đi qua các lượt Gemini thế nào? — Ảnh 1

```text
LƯỢT 1:
  Gửi câu hỏi → Gemini yêu cầu gọi công cụ
                         ↓
  Backend chạy công cụ, lấy kết quả
  (không tính thêm lượt Gemini)
                         ↓
LƯỢT 2:
  Gửi kết quả → Gemini đọc và quyết định:
    ├─ Đủ bằng chứng → final_answer → kết thúc
    └─ Thiếu dữ kiện → yêu cầu công cụ tra thêm
                         ↓
             Backend chạy công cụ
                         ↓
LƯỢT 3:
  Gemini đọc kết quả mới → chỉ được final_answer
```

**Gemini đọc kết quả công cụ ở lượt tiếp theo so với lượt đã yêu cầu công cụ đó.** Backend gửi lại lịch sử tích lũy, gồm câu hỏi, các lời gọi công cụ và kết quả trước đó; không chỉ gửi riêng kết quả mới nhất.

- Mỗi câu hỏi tối đa **3 lượt điều phối Gemini**. Kết thúc ngay khi có `final_answer`; không bắt buộc dùng hết 3 lượt.
- Mục tiêu là lấy đủ bằng chứng ở lượt 1 và trả lời ở lượt 2. Lượt 3 là dự phòng.
- Lượt 1 hoặc 2 có thể yêu cầu công cụ tra cứu hoặc gọi `final_answer`. Chào hỏi có thể kết thúc ngay lượt 1.
- Trong cấu hình 3 lượt hiện tại, lượt 3 chỉ cho phép `final_answer`, không tra cứu nữa. Nếu bằng chứng vẫn thiếu thì phải nói rõ phần thiếu, không tự đoán.
- Gemini tự đánh giá bằng chứng theo hướng dẫn trong prompt. Backend không có workflow phân nhánh cố định tự chọn công cụ thay Gemini.
- Ưu tiên trả lời lượt 2 là hướng dẫn cho model; ngân sách lượt được kiểm soát trong code. Nếu lỗi transport hoặc đầu ra không hợp lệ, câu hỏi có thể thất bại, không bảo đảm lúc nào cũng nhận được đáp án thành công.

Xem [vòng lặp agent](../backend/app/rag/agent/loop.py) và [prompt](../backend/app/rag/prompts/agent.md).

## 2. Dự án có bao nhiêu công cụ? — Ảnh 2

Dự án khai báo **7 công cụ cho Gemini: 6 công cụ tra cứu và 1 công cụ kết thúc**.

| Công cụ | Chức năng |
| --- | --- |
| `find_entity` | Tìm đối tượng theo tên, kể cả tên gần đúng; trả các ứng viên cùng bằng chứng và chỉ số |
| `get_entity` | Đọc nội dung và chỉ số cơ bản của đối tượng |
| `get_variant` | Lấy chỉ số theo cấp nâng và infusion |
| `search` | Tìm theo từ khóa, theo nghĩa hoặc kết hợp |
| `rank` | Xếp hạng theo một chỉ số |
| `related` | Tìm quan hệ giữa các đối tượng |
| `final_answer` | Gửi câu trả lời cuối cùng và kết thúc |

Gemini tự chọn trong bộ này. **Mặc định backend thực thi tối đa 4 lời gọi công cụ trong một lượt**, không tự chạy cả 7.

Danh sách nằm trong `TOOLS` của [tools.py](../backend/app/rag/agent/tools.py).

## 3. Có gọi cả 7 công cụ một lần không? — Ảnh 3

Không. **7 là số công cụ có sẵn để lựa chọn**; Gemini yêu cầu lời gọi nào thì backend xử lý lời gọi đó trong giới hạn được cấu hình.

Ví dụ câu hỏi: **“Uchigatana cần bao nhiêu Strength?”**

```text
Lượt 1: Gemini chọn get_entity("Uchigatana")
        → Backend chạy công cụ đó

Lượt 2: Gemini đọc kết quả, gọi final_answer
        → Kết thúc
```

Trong ví dụ này, backend không tự gọi thêm `search`, `rank` hay `related`.

Nếu hỏi so sánh hai vũ khí, Gemini có thể yêu cầu ngay trong cùng một lượt:

```text
get_entity("Uchigatana")
get_entity("Claymore")
```

Đây là **2 lời gọi của cùng một công cụ**, với hai tham số khác nhau. Backend chạy lần lượt rồi gửi cả hai kết quả cho lượt Gemini tiếp theo.

Bên trong một công cụ có thể có nhiều thao tác code được viết sẵn. Ví dụ `search` có thể tìm từ khóa, tìm vector rồi gộp kết quả; `get_entity` có thể dùng lại hàm `find_entity` khi tên không khớp. Đó không phải những lời gọi mới do Gemini lựa chọn, và không phát sinh thêm HTTP Gemini cho chính các thao tác đó.

Các biểu thức gọi hàm ở đây là cách viết rút gọn để minh họa, không phải JSON request đầy đủ gửi API.

## 4. Mỗi lượt chỉ được gọi một công cụ hay nhiều công cụ? — Ảnh 4

**Được gọi nhiều công cụ.** Trong lượt 1 hoặc 2 của cấu hình hiện tại, backend thực thi tối đa **4 lời gọi công cụ**.

Ví dụ cùng một lượt Gemini có thể yêu cầu:

```text
① get_entity("Uchigatana")
② get_entity("Claymore")
③ related(...)
```

Gemini trả cả 3 yêu cầu trong **một phản hồi**. Backend chạy tuần tự ① → ② → ③; hiện không chạy các công cụ này song song.

**Lượt Gemini đó bình thường chỉ tốn 1 HTTP request gửi Google, không phải 3.** Riêng lượt 3 chỉ cho phép `final_answer`.

Cần phân biệt:

| Con số | Ý nghĩa |
| --- | --- |
| 7 | Số công cụ được khai báo cho Gemini |
| 4 | Số lời gọi công cụ tối đa backend thực thi mỗi lượt theo mặc định và cấu hình đang chạy khi kiểm chứng |
| 3 | Trần số lượt điều phối Gemini cho một câu hỏi |

**4 không phải giới hạn bất biến:** `AGENT_MAX_TOOL_CALLS` mặc định là 4, schema cấu hình cho phép từ 1–8. Lời gọi vượt giới hạn thực thi sẽ nhận kết quả `Skipped`, không được chạy.

Không có một lần gọi Gemini chen giữa từng công cụ trong cùng lượt. Nếu lời gọi sau cần dữ kiện mới từ kết quả lời gọi trước, Gemini phải đọc kết quả ở lượt tiếp theo rồi mới quyết định. Vì vậy, không phải mọi câu hỏi nhiều bước đều có thể gom toàn bộ công cụ vào lượt 1.

Khi phản hồi có `final_answer`, vòng lặp ưu tiên kết thúc, không tiếp tục chạy các lời gọi tra cứu khác trong cùng phản hồi đó.

Xem [cấu hình](../backend/app/config.py), [Compose](../docker-compose.yml) và [vòng lặp](../backend/app/rag/agent/loop.py).

## 5. Bốn lời gọi công cụ có chỉ tốn một request không? — Ảnh 5

**Đúng, nếu cả 4 lời gọi nằm trong cùng một phản hồi Gemini và không có retry/fallback.**

```text
Gemini yêu cầu 4 lời gọi công cụ  → 1 request Gemini (lượt 1)
Backend chạy cả 4                → 0 request Gemini
Gemini đọc kết quả và trả lời    → thêm 1 request Gemini (lượt 2)
```

**Toàn bộ ví dụ là 2 request Gemini**, không phải toàn bộ câu hỏi chỉ tốn 1 request.

Ở đây, “request” đang nói đến HTTP gửi Gemini/Google. Backend vẫn có thể gửi truy vấn PostgreSQL hoặc request đến Qdrant khi chạy công cụ; chúng không phải request Gemini.

| Hoạt động | Có phát sinh request Gemini không? |
| --- | --- |
| Gửi câu hỏi để Gemini chọn một hoặc nhiều công cụ | Có; bình thường 1 HTTP cho lượt đó |
| Backend thực thi công cụ SQL/vector và embedding local | Không |
| Gửi kết quả công cụ để Gemini đọc, quyết định và trả lời | Có; đây là lượt Gemini tiếp theo |
| Kiểm trích dẫn và dựng bảng chỉ số bằng code | Không |

### Ngoại lệ retry và model dự phòng

- Một lượt điều phối có thể phát sinh nhiều HTTP do retry lỗi tạm thời hoặc chuyển model dự phòng.
- Transport hiện cho phép tối đa **3 HTTP/lượt**; không phải lượt nào cũng dùng cả 3.
- Retry/fallback diễn ra trong lượt đang lỗi, không thêm lượt agent thứ 4 và không tự chạy lại toàn bộ câu hỏi trong luồng API chat.
- Trường `requests` trong response/log đếm **lượt điều phối agent**, không cộng HTTP retry/fallback. Trường mới `http_requests` đếm các lần thử HTTP transport; không chứng minh quota Google thực tế đã tính. Cache hit có `cache_hit=true`, `requests=0`, `http_requests=0`, không chạy vòng lặp bên trên. Xem [cache và đo hiệu năng](chat-performance.md).

Xem [Gemini transport](../backend/app/rag/generator.py).

## Bằng chứng kiểm chứng ngày 01/12/2026

- Backend Docker đang chạy xác nhận: `agent_max_rounds=3`, `agent_max_tool_calls=4`, danh sách 7 công cụ như mục 2.
- SHA-256 của `loop.py`, `tools.py`, `generator.py`, `config.py` trong container khớp các file local được đọc khi kiểm chứng.
- Chạy 4 file unit test về vòng lặp, ngân sách, công cụ và transport: **74 test đạt**. Có cảnh báo pytest-asyncio về fixture loop scope chưa đặt; không có test thất bại.
- Mô phỏng dùng vòng lặp và transport thật, thay Google bằng `httpx.MockTransport` và thay thực thi công cụ bằng kết quả giả: HTTP thứ nhất trả 4 lời gọi `get_entity`; backend chạy đủ 4 trước HTTP thứ hai; HTTP thứ hai nhận đủ 4 kết quả rồi trả `final_answer`. Kết quả: **2 lượt agent, 2 HTTP giả, 4 lời gọi công cụ**.
- **Không gọi Google và không tốn quota Gemini** cho lần kiểm chứng này. Mô phỏng kiểm cách điều phối/đếm HTTP, không chứng minh Gemini thật luôn chọn đúng 4 công cụ hoặc bảo đảm chất lượng đáp án.

Lệnh đã chạy từ thư mục `backend/`:

```powershell
.venv/Scripts/python -m pytest tests/unit/test_agent_loop.py tests/unit/test_agent_budget.py tests/unit/test_agent_tools.py tests/unit/test_generator.py -q
```

Chi tiết diễn biến nằm trong [lịch sử session](history-session/2026-12-01-03-doc-lai-session-backend.md).

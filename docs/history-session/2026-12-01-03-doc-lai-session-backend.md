# Session: Đọc lại tài liệu và lịch sử Backend

- Ngày: 2026-12-01
- Số thứ tự trong ngày: 03
- Phạm vi: **Tài liệu**; đọc ngữ cảnh Backend, không sửa code ứng dụng.
- Nội dung chính theo phạm vi: đọc lại quy ước, session có Backend và trạng thái hệ thống để chờ lệnh tiếp theo.

## Yêu cầu

Người dùng yêu cầu đọc lại tài liệu/session Backend để hiểu rõ và chờ lệnh.

## Công việc đã thực hiện

- Đọc `CLAUDE.md`, danh sách và mẫu lịch sử; đọc session 01 có Backend + Frontend + Tài liệu và session mới nhất 02 về Frontend + Tài liệu.
- Đọc phần liên quan trong `docs/architecture.md`, `docs/code-guide.md`, trạng thái đầu roadmap và bước tiếp theo trong decisions.
- Nắm luồng chat một agent tự chọn công cụ; tối đa 3 lượt, ưu tiên đủ bằng chứng lượt 1 và kết thúc lượt 2, lượt cuối chỉ `final_answer`. Retry/fallback ở transport không đồng nghĩa với thêm lượt agent; số HTTP thực tế có thể cao hơn `requests`.
- Nắm các thay đổi đã ghi: công cụ trả thêm bằng chứng/chỉ số, log số lượt, chuẩn hóa citation, dịch nguồn ngay trong `final_answer`, vai Ashen One và Fire Keeper xưng hô với người chơi là “người”.
- Nắm việc còn theo dõi: đánh giá rộng hơn độ đúng/ổn định, bản dịch và latency; bộ 42 câu/judge chưa hoàn tất theo lịch sử. Không tự triển khai các việc này.
- Đối chiếu tĩnh cấu hình, vòng lặp và chat service hiện tại; thấy giới hạn cấu hình/vòng lặp tối đa 3, kết thúc ngay khi có `final_answer`, service kiểm nguồn và trả `text_vi`.
- Kiểm tra trạng thái Git: working tree có nhiều thay đổi sẵn từ trước; giữ nguyên.

## File thay đổi

- Tạo bản ghi session này.
- Thêm liên kết trong `docs/history-session/README.md`.

## Kiểm tra

- Đọc và đối chiếu tĩnh tài liệu với các file Backend nêu trên.
- Kiểm tra liên kết bản ghi và whitespace của hai file lịch sử.
- Không chạy test, build, ứng dụng hoặc gọi nhà cung cấp cũ; không xác nhận lại các kết quả kiểm thử lịch sử bằng một lần chạy mới.

## Việc còn dở và bước tiếp theo

Đã hoàn thành việc đọc ngữ cảnh theo yêu cầu. Chờ lệnh tiếp theo của người dùng; các yêu cầu tiếp theo trong cuộc trò chuyện tiếp tục cập nhật bản ghi này.

## Bổ sung cùng phiên — Giải thích giới hạn 3 lượt nhà cung cấp cũ

- Người dùng yêu cầu mô tả lại ràng buộc tối đa 3 lượt nhà cung cấp cũ.
- Giải thích theo tài liệu và code đã đối chiếu: ngân sách tính cho mỗi câu hỏi; lượt 1 và 2 có thể gọi công cụ hoặc kết thúc bằng `final_answer`, lượt 3 chỉ `final_answer`. Kết thúc ngay khi có kết quả cuối, ưu tiên tra đủ lượt 1 và trả lời lượt 2; không bắt buộc dùng hết 3.
- Công cụ SQL/vector và kiểm trích dẫn không tạo lượt nhà cung cấp cũ riêng. Retry/model dự phòng diễn ra trong lượt đang lỗi, có thể tăng HTTP request; `requests` là lượt điều phối. Không thêm lượt 4 hoặc chạy lại cả câu để sửa trích dẫn/bản dịch.
- Chỉ giải thích và bổ sung lịch sử; không sửa code, chạy test/build hoặc gọi nhà cung cấp cũ.

## Bổ sung cùng phiên — Làm rõ quyết định ở lượt 2

- Người dùng hỏi chi tiết ý nghĩa đọc kết quả công cụ và tra thêm nếu thiếu dữ kiện.
- Đọc lại toàn bộ system prompt và phần vòng lặp thực thi: lượt 2 nhận lịch sử tích lũy gồm lời gọi/kết quả công cụ; nhà cung cấp cũ tự đánh giá bằng chứng có trả lời đủ câu hỏi hay không. Server không có bộ chấm điểm tự động cho quyết định đủ bằng chứng này.
- Giải thích hai nhánh: đủ thì gọi `final_answer` và dừng ở 2; thiếu thì gọi công cụ cụ thể ở lượt 2, backend chạy và đưa kết quả sang lượt 3 chỉ để `final_answer`. Không có một lần gọi nhà cung cấp cũ xem trước miễn phí để quyết định có dùng lượt 2 hay không.
- Dùng ví dụ chỉ số Uchigatana và tình huống giả định hỏi cả vai trò/vị trí NPC; phân biệt ví dụ minh họa với một lần chạy thật. Nêu rõ không tra lặp chỉ để xác nhận dữ kiện đã có, và thiếu nguồn khi hết lượt thì nói rõ giới hạn.
- Phân biệt ưu tiên kết thúc lượt 2 là hướng dẫn model với trần 3 và hạn chế công cụ lượt cuối được code chặn.
- Chỉ đọc/giải thích và cập nhật lịch sử; không sửa code, chạy test/build hoặc gọi nhà cung cấp cũ.

## Bổ sung cùng phiên — Lượt 2 do agent hay workflow quyết định

- Người dùng hỏi lượt 2 là workflow định sẵn hay để agent gọi.
- Làm rõ: backend chủ động gọi nhà cung cấp cũ lần 2 nếu lần 1 chưa có `final_answer`, gửi kèm lịch sử/kết quả công cụ. Trong lượt 2, nhà cung cấp cũ tự chọn `final_answer` hoặc công cụ tra cứu; backend chỉ thực thi lời gọi và giữ ngân sách. Đây là vòng lặp agent có giới hạn, không phải workflow phân nhánh cố định theo ý định câu hỏi.
- Lượt 3 là ngoại lệ bị code giới hạn danh sách công cụ còn `final_answer`. Không sửa code hoặc gọi nhà cung cấp cũ; chỉ bổ sung lịch sử.

## Bổ sung cùng phiên — Số công cụ và cách thực thi trong một lượt

- Người dùng hỏi có phải chỉ một luồng công cụ chạy hay không.
- Làm rõ theo `run_agent` đã đọc: nhà cung cấp cũ có thể yêu cầu nhiều lời gọi công cụ trong cùng lượt; cấu hình mặc định backend thực thi tối đa 4 lời gọi/lượt. Các lời gọi hiện được backend chạy tuần tự bằng vòng `for`, không chạy song song và không phải chuỗi công cụ cố định.
- nhà cung cấp cũ nhận kết quả ở lượt kế tiếp; không có lần gọi nhà cung cấp cũ chen giữa từng công cụ trong cùng lượt. Nếu tham số công cụ sau phụ thuộc kết quả công cụ trước, cần lượt nhà cung cấp cũ tiếp theo để quyết định lời gọi đó; trong lượt 2, việc này dẫn tới lượt 3 chỉ được kết luận.
- Chỉ giải thích và ghi lịch sử; không sửa code, chạy test hoặc gọi nhà cung cấp cũ.

## Bổ sung cùng phiên — Số công cụ khai báo cho nhà cung cấp cũ

- Người dùng hỏi dự án có bao nhiêu công cụ.
- Trả lời theo `TOOLS` đã đối chiếu trong `backend/app/rag/agent/tools.py`: 7 công cụ gồm 6 công cụ tra cứu (`find_entity`, `get_entity`, `get_variant`, `search`, `rank`, `related`) và `final_answer` để kết thúc. Phân biệt số công cụ có sẵn với giới hạn mặc định 4 lời gọi công cụ được thực thi mỗi lượt.
- Chỉ giải thích và cập nhật lịch sử; không sửa code hoặc gọi nhà cung cấp cũ.

## Bổ sung cùng phiên — Có chạy cả 7 công cụ cùng lúc không

- Người dùng hỏi 7 công cụ có được gọi một lần hết không.
- Làm rõ 7 là danh sách lựa chọn gửi nhà cung cấp cũ; agent chỉ yêu cầu các lời gọi cần cho câu hỏi, có thể dùng lại cùng một công cụ với tham số khác. Backend chạy tuần tự các lời gọi tra cứu được chọn, mặc định tối đa 4 lời gọi/lượt; các công cụ còn lại không tự chạy. `final_answer` được dùng để kết thúc.
- Dùng ví dụ minh họa hỏi chỉ số một vũ khí (một lời gọi get_entity rồi final_answer ở lượt sau) và so sánh hai vũ khí (hai lời gọi get_entity trong cùng lượt). Không chạy các ví dụ thật, không sửa code hoặc gọi nhà cung cấp cũ.

## Bổ sung cùng phiên — Có giới hạn chỉ một công cụ mỗi lượt không

- Người dùng hỏi agent chỉ được phép gọi một công cụ hay không.
- Xác nhận không giới hạn một: mỗi lượt tra cứu backend mặc định chạy tối đa 4 lời gọi do nhà cung cấp cũ chọn, có thể cùng hoặc khác loại công cụ. Nhiều lời gọi có thể nằm trong cùng phản hồi nhà cung cấp cũ, bình thường vẫn một HTTP nhà cung cấp cũ cho lượt đó; backend thực thi tuần tự. Lượt 3 vẫn chỉ `final_answer`.
- Chỉ giải thích và ghi lịch sử; không sửa code, chạy test hoặc gọi nhà cung cấp cũ.

## Bổ sung cùng phiên — Bốn lời gọi công cụ trong một request

- Người dùng xác nhận bốn lời gọi công cụ có chỉ tốn một request không.
- Xác nhận nếu cả bốn lời gọi nằm trong một phản hồi nhà cung cấp cũ và không retry/fallback thì lượt đó tốn một HTTP request nhà cung cấp cũ; backend chạy bốn công cụ không thêm request nhà cung cấp cũ. Gửi kết quả để model đọc/trả lời là lượt tiếp theo, bình thường thêm một request; không đánh đồng chi phí lượt chọn công cụ với toàn bộ câu hỏi.
- Chỉ giải thích và lưu lịch sử; không sửa code hoặc gọi nhà cung cấp cũ.

## Bổ sung cùng phiên — Kiểm chứng 5 ảnh chụp các giải thích trước

### Yêu cầu

Người dùng gửi 5 ảnh chụp và yêu cầu kiểm chứng toàn bộ giải thích về lượt nhà cung cấp cũ, 7 công cụ, nhiều lời gọi trong cùng lượt và số request.

### Đối chiếu code và backend đang chạy

- Đọc lại loop, generator, cấu hình, khai báo/thân công cụ, prompt và các test liên quan.
- Backend Docker đang chạy trả cấu hình `agent_max_rounds=3`, `agent_max_tool_calls=4`, danh sách 7 công cụ đúng như đã giải thích.
- SHA-256 của loop.py, tools.py, generator.py, config.py trong container khớp từng file local được kiểm tra.
- Xác nhận nhà cung cấp cũ có thể trả nhiều function_call trong một phản hồi; loop chạy tuần tự tối đa max_calls, lưu function_result rồi gửi tất cả ở lượt tiếp theo. Lời gọi vượt số này nhận kết quả Skipped, không thực thi. Khi có final_answer, vòng lặp kết thúc ngay.
- Cần diễn đạt chính xác: 4 là mặc định và giá trị runtime hiện tại, không phải trần cấu hình bất biến (schema cho phép 1–8). Lượt cuối chỉ cho phép final_answer qua allowed_tools; nếu cấu hình giảm số lượt, lượt cuối có thể là lượt 1 hoặc 2.
- Quyết định đủ bằng chứng/tra thêm do nhà cung cấp cũ theo hướng dẫn, không phải workflow bắt buộc. Các ví dụ Uchigatana/Claymore mô tả khả năng, không bảo đảm model luôn chọn cùng lộ trình.
- Số HTTP bình thường là một mỗi lượt, tăng được khi retry/fallback. Công cụ có nhiều thao tác code nội bộ, ví dụ get_entity có thể dùng lại find_entity khi tên không khớp; đây không phải thêm function_call do nhà cung cấp cũ chọn hoặc thêm HTTP nhà cung cấp cũ.

### Kiểm thử đã chạy

- `.venv/Scripts/python -m pytest tests/unit/test_agent_loop.py tests/unit/test_agent_budget.py tests/unit/test_agent_tools.py tests/unit/test_generator.py -q`: **74 passed in 1.10s**. Có cảnh báo pytest-asyncio về fixture loop scope chưa đặt, không có test thất bại.
- Smoke qua stdin Python, dùng loop và transport thật nhưng httpx.MockTransport cùng công cụ giả: HTTP đầu trả 4 get_entity riêng biệt; cả 4 thực thi khi bộ đếm HTTP vẫn là 1; HTTP thứ hai nhận đủ 4 function_result và trả final_answer. Kết quả: **2 lượt agent, 2 HTTP giả, 4 lời gọi công cụ**, **0 HTTP Google thật**. Không tạo file test/smoke mới.
- Các test hiện có kiểm kết thúc sớm, lịch sử công cụ, lượt cuối, bỏ qua lời gọi vượt giới hạn, cấu hình tối đa 3 lượt, retry/fallback, và nhiều HTTP trong cùng lượt mà không chạy lại công cụ.
- Không chạy toàn bộ unit/integration/build, không đo hành vi chọn công cụ bằng nhà cung cấp cũ thật hoặc chất lượng dữ liệu/đáp án vì ngoài phạm vi kiểm chứng này. Không tốn quota nhà cung cấp cũ.

### Kết quả và file thay đổi

Các ý chính của 5 ảnh đúng theo code/cấu hình hiện tại, với các điều kiện nêu trên. Chỉ cập nhật bản ghi session này, không sửa code ứng dụng hoặc thay đổi container.

## Bổ sung cùng phiên — Lưu nội dung 5 ảnh vào một file Markdown

- Người dùng yêu cầu chuyển nội dung cả 5 ảnh chụp vào một file `.md`.
- Tạo `docs/agent-turns-and-tools.md`, gồm 5 mục tương ứng ảnh 1–5: luồng lượt, danh sách công cụ, cách chọn, nhiều lời gọi cùng lượt và cách đếm request. Giữ sơ đồ/ví dụ, thêm các điều kiện đã kiểm chứng và liên kết đến code; không chỉ nhúng ảnh từ đường dẫn tạm.
- Áp dụng skill documentation-and-adrs để ghi lại phần giải thích thường được hỏi; không tạo ADR vì không có quyết định kiến trúc mới.
- Thêm liên kết vào bảng tài liệu trong README gốc; cập nhật cùng bản ghi session này.
- Kiểm tra đủ 5 mục, liên kết file nội bộ và whitespace. Không chạy lại test/build hoặc nhà cung cấp cũ vì chỉ thay đổi tài liệu; số liệu 74 test và smoke là của lần kiểm chứng ngay trước đó.
- File thay đổi: `docs/agent-turns-and-tools.md` (mới), `README.md`, bản ghi session này. Hoàn thành yêu cầu, không có triển khai code còn dở.

## Bổ sung cùng phiên — Xác nhận phạm vi bảng kiểm chứng

- Người dùng hỏi toàn bộ 5 dòng trong bảng kiểm chứng có mô tả chính dự án này không.
- Xác nhận bảng mô tả Ashen Wan trong `D:/Workspace/Ashen-Wan`, dựa trên code, cấu hình backend Docker và kiểm thử đã thực hiện ngày 01/12/2026; không phải chỉ là mô tả chung về LLM. Giữ điều kiện nhiều lời gọi phải cùng phản hồi và không retry/fallback để đếm một HTTP; 4 là cấu hình hiện tại.
- Chỉ xác nhận và lưu lịch sử; không chạy lại test, sửa code hoặc gọi nhà cung cấp cũ.

## Bổ sung cùng phiên — Sơ đồ tổng quan và giải thích chi tiết dự án

- Người dùng yêu cầu sơ đồ dự án và trình bày chi tiết.
- Đối chiếu tài liệu kiến trúc với Compose, route/schema chat, service/vòng lặp/công cụ đã đọc; đọc thêm schema PostgreSQL, bộ kiểm trích dẫn, nhà cung cấp cũ transport, hook/API chat web và kiểm tra kích thước các file bot.
- Chuẩn bị sơ đồ Mermaid tổng quan và trình tự chat minh họa: web → API → service → vòng lặp nhà cung cấp cũ/công cụ → kiểm nguồn → response. Giải thích riêng luồng nạp CSV/index embedding, vai trò PostgreSQL/Qdrant/Qwen/nhà cung cấp cũ, 6 công cụ tra cứu và `final_answer`.
- Nêu rõ một lượt nhà cung cấp cũ có thể trả nhiều lời gọi công cụ; backend thực thi tuần tự, mặc định tối đa 4 lời gọi/lượt; tối đa 3 lượt điều phối, HTTP có thể tăng do retry/fallback. Trong cùng câu hỏi, lịch sử công cụ tích lũy; giữa các câu web gửi tối đa 2 lượt hội thoại trước và đây không phải bằng chứng nguồn.
- Phân biệt triển khai đang có với phần khung: bot có các file nguồn rỗng; Redis hiện dùng health check, chưa cache đáp án/rate limit. Nêu kiểm quote không chứng minh toàn bộ ngữ nghĩa câu trả lời/bản dịch.
- Không sửa code ứng dụng, chạy test/build hoặc gọi nhà cung cấp cũ. Các sơ đồ mô tả code/cấu hình được đọc, không xác nhận trạng thái container thực tế.

## Bổ sung cùng phiên — Phân biệt một lượt nhà cung cấp cũ với lời gọi công cụ

- Người dùng làm rõ đang hiểu một lần gọi công cụ có chứa nhiều công cụ bên trong và hỏi đúng cách dự án vận hành.
- Đọc khai báo `TOOLS`, `run_tool` và thân các công cụ trong `backend/app/rag/agent/tools.py`.
- Giải thích một lần backend gọi nhà cung cấp cũ có thể nhận nhiều lời gọi công cụ riêng biệt do nhà cung cấp cũ chọn. `run_tool` là hàm thực thi nội bộ, không phải công cụ tổng mà nhà cung cấp cũ gọi rồi tự chọn các công cụ con.
- Phân biệt với các thao tác nội bộ của một công cụ như search kết hợp nhiều cách tìm: đó là hành vi được code sẵn của công cụ, không có agent con hay lần gọi nhà cung cấp cũ bổ sung bên trong công cụ.
- Ví dụ hai lời gọi `get_entity` cho hai vũ khí trong một lượt chỉ là minh họa, không phải chạy API thật. Không sửa code, chạy test hoặc gọi nhà cung cấp cũ; cập nhật cùng bản ghi lịch sử.

## Bổ sung cùng phiên — Một lượt nhà cung cấp cũ tốn bao nhiêu request

- Người dùng hỏi một lượt nhà cung cấp cũ có tốn một request không.

- Xác nhận tiếp theo: mỗi câu hỏi tối đa 3 lượt nhà cung cấp cũ, có thể dừng ở 1 hoặc 2; khi không retry/fallback thì tương ứng tối đa 3 HTTP request nhà cung cấp cũ. Không khẳng định HTTP thực tế luôn bị giới hạn tổng cộng 3 vì retry/fallback trong lượt có thể gửi thêm. Chỉ giải thích và ghi lịch sử, không chạy ứng dụng hoặc gọi nhà cung cấp cũ.
- Làm rõ theo cơ chế transport đã đối chiếu: bình thường một lượt là một HTTP request gửi nhà cung cấp cũ; nhiều lời gọi công cụ được trả trong cùng lượt không nhân số HTTP nhà cung cấp cũ. Gửi kết quả công cụ để model đọc/trả lời là lượt tiếp theo, bình thường thêm một HTTP.
- Khi retry/fallback có thể có nhiều HTTP trong cùng lượt, giới hạn transport hiện tại tối đa 3 HTTP/lượt. `requests` trong response/log vẫn đếm lượt agent, không phải bộ đếm HTTP thực tế hoặc bằng chứng quota bị tính chính xác.
- Chỉ giải thích và ghi lịch sử; không sửa code, chạy test hoặc gọi nhà cung cấp cũ.

## Bổ sung cùng phiên — Chi phí request khi LLM gọi công cụ

- Người dùng hỏi thông thường LLM gọi công cụ có tốn request không.
- Phân biệt request đến nhà cung cấp cũ để model chọn công cụ (bình thường một request), việc backend thực thi công cụ tra cứu của dự án (không phát sinh request nhà cung cấp cũ), và gửi kết quả công cụ để model đọc/trả lời (lượt mới, bình thường thêm một request).
- Minh họa một lượt chọn công cụ, backend thực thi, một lượt trả lời là 2 request nhà cung cấp cũ nếu không retry/fallback; không cộng thêm request nhà cung cấp cũ cho việc chạy SQL/vector/embedding local.
- Chỉ giải thích và cập nhật lịch sử; không sửa code, chạy test hoặc gọi nhà cung cấp cũ.

## Bổ sung cùng phiên — Xác định lượt trong sơ đồ ba dòng

- Người dùng hỏi sơ đồ gửi câu hỏi → chạy công cụ → gửi kết quả có phải là lượt 2 hay không.
- Làm rõ dòng đầu là lượt nhà cung cấp cũ 1; backend chạy công cụ nằm giữa hai lượt và không tính lượt nhà cung cấp cũ; dòng cuối là lượt nhà cung cấp cũ 2. Toàn bộ ví dụ gồm 2 lượt, không phải tất cả cùng thuộc lượt 2. Nếu lượt 2 tiếp tục yêu cầu công cụ, kết quả đó được đọc ở lượt 3 chỉ để `final_answer`.
- Chỉ giải thích và lưu lịch sử, không sửa code hoặc gọi nhà cung cấp cũ.

## Bổ sung cùng phiên — Lượt được phép gọi công cụ tra cứu

- Người dùng hỏi trong dự án công cụ có được gọi ở lượt 1 không.
- Xác nhận lượt 1 được phép gọi công cụ tra cứu và đây là cách xử lý thông thường cho câu hỏi về game; lượt 2 vẫn được phép tra thêm khi thiếu bằng chứng hoặc kết thúc ngay. Lượt 3 chỉ `final_answer`, không tra cứu. Lượt 1 cũng có thể kết thúc ngay bằng `final_answer` khi phù hợp như chào hỏi.
- Chỉ giải thích và ghi lịch sử; không sửa code, chạy test hoặc gọi nhà cung cấp cũ.

## Bổ sung cùng phiên — Xác nhận lịch sử session đã lưu

- Người dùng hỏi lịch sử cuộc trò chuyện này đã được lưu chưa.
- Đã kiểm tra bản ghi hiện tại tồn tại, có nội dung giải thích lượt/công cụ/request, kiểm chứng 5 ảnh với 74 test đạt, tạo tài liệu tổng hợp và xác nhận bảng mô tả chính Ashen Wan.
- Bản ghi được liên kết trong `docs/history-session/README.md`. Tiếp tục dùng cùng file cho cuộc trò chuyện này, không tạo session trùng.
- Chỉ kiểm tra và bổ sung lịch sử; không sửa code, chạy lại test hoặc gọi nhà cung cấp cũ.

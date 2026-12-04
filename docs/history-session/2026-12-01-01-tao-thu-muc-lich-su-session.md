# Session: Tạo thư mục lưu lịch sử session

- Ngày: 2026-12-01
- Số thứ tự trong ngày: 01
- Phạm vi: **Backend + Frontend + Tài liệu**.
- Backend: vòng lặp/công cụ agent, ngân sách nhà cung cấp cũ, retry, log số lượt, trích dẫn, dịch nguồn và quy ước xưng hô.
- Frontend: hiển thị nguồn và bản dịch, đóng/mở các khối nội dung, timeout, nhãn Ashen One.
- Tài liệu: thiết lập lịch sử phiên, hướng dẫn agent và cập nhật tài liệu hệ thống. Phiên này có cả Backend và Frontend, không phải phiên chỉ làm Backend.

## Yêu cầu

Tạo một thư mục bên trong `docs` chứa các file Markdown để lưu lịch sử các phiên làm việc.

## Công việc đã thực hiện

- Tạo thư mục `docs/history-session`.
- Thêm hướng dẫn đặt tên, danh sách session và mẫu ghi chép để dùng cho các phiên tiếp theo.
- Ghi lại phiên hiện tại; thêm liên kết trong README gốc để dễ tìm.

## File thay đổi

- `docs/history-session/README.md`
- `docs/history-session/template.md`
- `docs/history-session/2026-12-01-01-tao-thu-muc-lich-su-session.md`
- `README.md`

## Kiểm tra

- Kiểm tra các file Markdown đã được tạo và các liên kết nội bộ trỏ đến file tồn tại.
- Không chạy test ứng dụng vì chỉ thay đổi tài liệu.

## Việc còn dở và bước tiếp theo

Không có việc còn dở trong yêu cầu này. Phiên tiếp theo có thể sao chép `template.md`, điền nội dung và thêm liên kết vào danh sách trong `README.md` của thư mục.

## Bổ sung trong cùng phiên — Thiết lập hướng dẫn cho phiên mới

### Yêu cầu

Người dùng yêu cầu triển khai `AGENTS.md` ở gốc dự án để các phiên mới tìm đến lịch sử session.

### Công việc đã thực hiện

- Tạo `AGENTS.md`, dẫn đến `CLAUDE.md` để dùng lại quy ước dự án hiện có.
- Hướng dẫn đọc danh sách session, bản ghi mới nhất và các bản ghi liên quan khi bắt đầu phiên.
- Hướng dẫn lưu lịch sử trước khi kết thúc mỗi lượt làm việc, cập nhật cùng bản ghi cho cùng cuộc trò chuyện và thêm liên kết khi tạo bản ghi mới.
- Thêm liên kết từ hướng dẫn lịch sử tới `AGENTS.md`.

### File thay đổi

- `AGENTS.md` (tạo mới).
- `docs/history-session/README.md`.
- `docs/history-session/2026-12-01-01-tao-thu-muc-lich-su-session.md` (bổ sung bản ghi này).

### Kiểm tra

- Kiểm tra các liên kết Markdown trong `AGENTS.md` và thư mục lịch sử đều trỏ đến file tồn tại.
- Kiểm tra định dạng diff bằng `git diff --check`.
- Chưa xác minh bằng một phiên Codex mới; không chạy test ứng dụng vì chỉ thay đổi hướng dẫn và tài liệu.

### Việc còn dở và bước tiếp theo

Không có việc còn dở trong yêu cầu triển khai. Phiên mới dùng `AGENTS.md` làm điểm bắt đầu để đọc lịch sử và tiếp tục công việc.

## Bổ sung trong cùng phiên — Tìm hiểu hệ thống hiện tại

### Yêu cầu

Người dùng muốn hiểu hệ thống hiện tại trước khi tiếp tục phát triển.

### Công việc đã thực hiện

- Đọc tài liệu kiến trúc, hướng dẫn code, trạng thái roadmap và bước tiếp theo trong decisions.
- Đối chiếu route chat, service, vòng lặp agent, công cụ tra cứu, bộ kiểm trích dẫn, schema PostgreSQL, frontend và cấu hình Compose.
- Chuẩn bị giải thích tổng quan: nạp CSV vào PostgreSQL; tạo embedding lưu Qdrant; web gửi câu hỏi cho backend; nhà cung cấp cũ chọn công cụ, tổng hợp đáp án; backend kiểm trích dẫn trước khi trả về web.
- Xác nhận mặc định vòng lặp agent có 3 lượt; `/api/search` dùng pipeline riêng; lịch sử chat web giữ trong bộ nhớ trang và gửi tối đa 2 lượt gần nhất.
- Xác nhận bot Discord còn là khung file rỗng; Redis chưa triển khai cache câu trả lời hoặc giới hạn tốc độ.

### File thay đổi

Chỉ bổ sung bản ghi session này; không thay đổi code ứng dụng.

### Kiểm tra

- Đối chiếu tĩnh tài liệu với các file code nêu trên; không chạy ứng dụng, test hoặc gọi nhà cung cấp cũ.
- Kiểm tra định dạng diff bằng `git diff --check`.

### Việc còn dở và bước tiếp theo

Người dùng đang tìm hiểu tổng quan hệ thống. Khi đi sâu có thể lần theo một câu hỏi qua `web/src/api/chat.ts`, `backend/app/services/chat_service.py`, `backend/app/rag/agent/loop.py` và `backend/app/rag/agent/tools.py`.

## Bổ sung trong cùng phiên — Vẽ luồng câu hỏi trong chat

### Yêu cầu

Vẽ ngay trong chat cấu trúc câu hỏi đi vào hệ thống, các bước xử lý và kết quả trả ra.

### Công việc đã thực hiện

- Đối chiếu `ChatRequest`, `ChatResponse`, `Source`, cấu trúc `final_answer`, công cụ search và cách web gửi lịch sử.
- Chuẩn bị sơ đồ luồng có vòng lặp nhà cung cấp cũ → công cụ → bằng chứng → nhà cung cấp cũ, nhánh SQL/vector và bước kiểm trích dẫn trước khi trả về web.
- Minh họa request và response rút gọn; phân biệt kết quả minh họa với một lượt gọi API thực tế.

### File thay đổi

Chỉ bổ sung bản ghi session này.

### Kiểm tra

Đọc schema và code hiện tại; không gọi nhà cung cấp cũ. `git diff --check` kiểm tra định dạng thay đổi tài liệu.

### Việc còn dở và bước tiếp theo

Chưa có yêu cầu sửa code; tiếp tục giải thích từng bước trong sơ đồ theo phần người dùng muốn tìm hiểu.

## Bổ sung trong cùng phiên — Giới hạn 3 lượt nhà cung cấp cũ

- Người dùng hỏi backend có 3 lần request hay không.
- Đối chiếu `config.py`, `agent/loop.py` và `generator.py`: mặc định tối đa 3 lượt agent cho một câu hỏi; web gửi một request chat, backend có thể kết thúc sớm khi nhà cung cấp cũ gọi `final_answer`. Lượt cuối chỉ cho phép `final_answer`.
- Làm rõ công cụ SQL/vector không tiêu thụ lượt nhà cung cấp cũ riêng. Giới hạn 3 là số lượt điều phối; cơ chế chuyển sang model dự phòng khi gặp lỗi phù hợp có thể phát sinh thêm HTTP request, không được đếm riêng trong `requests` hiện tại.
- Chỉ cập nhật lịch sử; không sửa code, không gọi API. Kiểm tra định dạng bằng `git diff --check`.

## Bổ sung trong cùng phiên — Kết thúc ở lượt 2

- Người dùng xác nhận nếu lượt 2 đã đủ thì lượt 3 có cần chạy không.
- Giải thích theo vòng lặp đã đối chiếu: khi nhà cung cấp cũ gọi `final_answer` ở lượt 2, `run_agent` trả kết quả ngay; lượt 3 không chạy. Backend vẫn xử lý và kiểm trích dẫn sau vòng lặp, không gọi thêm nhà cung cấp cũ cho bước kiểm này.
- Chỉ bổ sung lịch sử; không thay đổi code hoặc gọi API.

## Bổ sung trong cùng phiên — Ngữ cảnh gửi sang lượt 3

- Người dùng hỏi dữ liệu lượt 2 có được đưa sang lượt 3 hay không.
- Giải thích theo `run_agent` đã đọc: danh sách `inputs` tích lũy câu hỏi, lịch sử gửi kèm, các lời gọi công cụ và kết quả trả về; mỗi lượt gửi lại danh sách đó cùng system prompt. Lượt 3 có cả kết quả lượt 1 và lượt 2, chỉ được gọi `final_answer`.
- Kết quả gửi model là dữ liệu công cụ đã chọn và rút gọn, không phải toàn bộ database.
- Chỉ bổ sung lịch sử; không thay đổi code hoặc gọi API.

## Bổ sung trong cùng phiên — Đánh giá độ đơn giản và mức chuyên nghiệp

### Yêu cầu

Người dùng muốn đánh giá chương trình hiện tại về độ đơn giản, khả năng nắm tổng quan và mức độ chuyên nghiệp.

### Công việc đã thực hiện

- Áp dụng skill `code-review-and-quality` để đánh giá cấu trúc, cách xử lý lỗi, kiểm thử và vận hành trong phạm vi code hiện có.
- Xác nhận lõi agent có vòng lặp ngắn, công cụ và kiểm trích dẫn riêng; có schema dữ liệu, logging, timeout, giới hạn lượt và công cụ.
- Ghi nhận các phần còn cần hoàn thiện: file khung rỗng, phụ thuộc ngược giữa tầng được ghi ở K2/K3, rate limiting chưa triển khai, số lượt `requests` chưa đếm riêng HTTP request do fallback và chưa thấy cấu hình CI trong repo.
- Phân biệt kiểm tra trích dẫn khớp văn bản với kiểm chứng toàn bộ nội dung đáp án; roadmap C8 còn ghi chưa đo Q01/Q02 bằng evaluate-chat.
- Kết luận ở phạm vi đã xem: MVP có tổ chức, lõi khá đơn giản; chưa đủ bằng chứng xác nhận sẵn sàng vận hành công khai.

### Kiểm tra

- Frontend: `npm test` đạt 9/9; `npm run typecheck` đạt.
- Backend: bộ chọn gồm test_agent_loop, test_agent_tools, test_agent_answer, test_chat và test_architecture đạt 30/30.
- Lượt chạy toàn bộ `tests/unit` ngừng tiến triển sau 30 dấu chấm và đã dừng; chưa xác định nguyên nhân, không kết luận toàn bộ unit test đạt. Bộ chọn ở trên chạy xong sau đó.
- Có cảnh báo pytest-asyncio về cấu hình fixture loop scope; không thay đổi cấu hình trong lượt đánh giá.
- Không chạy integration, build hoặc gọi nhà cung cấp cũ; không đánh giá giao diện bằng trình duyệt.

### File thay đổi và bước tiếp theo

Chỉ bổ sung lịch sử session. Chưa sửa code. Các ưu tiên đề xuất: làm rõ phần đang dùng và phần dự kiến, giảm phụ thuộc ngược, bổ sung kiểm tra tự động và kiểm soát tài nguyên khi mở cho nhiều người, hoàn tất đánh giá chất lượng câu trả lời.

## Bổ sung trong cùng phiên — Đánh giá mức tối ưu

- Người dùng hỏi chương trình đã tối ưu chưa; áp dụng skill `performance-optimization` để phân biệt tối ưu có trong code với kết quả cần đo thực tế.
- Đối chiếu embedding, vòng lặp agent, công cụ và nhà cung cấp cũ transport: kết thúc sớm, giới hạn 3 lượt mặc định, lịch sử 2 lượt, bằng chứng rút gọn, cache model/prompt/danh mục và kiểm trích dẫn bằng code là các biện pháp hiện có.
- Công cụ trong cùng lượt đang chạy tuần tự; cache đáp án Redis chưa triển khai. Đây là các hướng cần đo trước khi quyết định thay đổi, không phải kết luận chúng đang là nút thắt.
- Roadmap có số liệu lịch sử cho nhóm câu chọn lọc, chưa hoàn tất bộ 42 câu chat; số đo retriever cũ không đại diện cho độ trễ toàn bộ chat hiện tại. Chưa đo lại tải đồng thời hoặc thời gian từng bước trong lượt này.
- Đề xuất lấy baseline thời gian tra cứu, thời gian từng lượt nhà cung cấp cũ, token và request thực tế (kể cả fallback), độ đúng của đáp án; sau đó mới chọn tối ưu phù hợp.
- Chỉ bổ sung lịch sử; không thay đổi code, không chạy benchmark hoặc gọi nhà cung cấp cũ. Kiểm tra định dạng bằng `git diff --check`.

## Bổ sung trong cùng phiên — Ghi nhớ trần 3 lượt

- Người dùng nhấn mạnh luôn giữ giới hạn chỉ 3 lượt.
- Ghi ràng buộc vào `AGENTS.md`: tối đa 3 lượt điều phối, kết thúc sớm khi gọi `final_answer`, lượt 3 chỉ trả kết quả cuối; mọi tối ưu phải nằm trong ngân sách này.
- Kiểm tra cấu hình hiện tại: mặc định là 3 nhưng `Settings.agent_max_rounds` vẫn cho phép giá trị đến 6 (`le=6`). Lượt này chỉ ghi nhớ quy tắc theo yêu cầu; chưa thay đổi cấu hình hoặc thực thi runtime. Khi chỉnh ngân sách cần đối chiếu giới hạn cấu hình này với ràng buộc người dùng.
- Phân biệt số lượt với HTTP request do fallback khi đo quota.
- File thay đổi: `AGENTS.md` và bản ghi session này. Kiểm tra định dạng bằng `git diff --check`; không gọi nhà cung cấp cũ.

## Bổ sung trong cùng phiên — Tối ưu ưu tiên kết thúc ở lượt 2

### Yêu cầu và ràng buộc

Người dùng muốn phần lớn câu hỏi kết thúc ở lượt 2; lượt 3 vẫn có nhưng ít dùng. Giữ trần cứng 3, không tăng ngân sách hoặc ép trả lời khi thiếu bằng chứng. Người dùng đã bật full access và yêu cầu tiếp tục sau khi lượt làm việc bị ngắt.

### Công việc đã thực hiện

- Tạo nhánh `codex/two-turn-agent`, tiếp tục lượt đo đang chạy sau khi bị ngắt để tránh gọi nhà cung cấp cũ trùng.
- Thêm test thất bại trước khi sửa: trần cấu hình/vòng lặp, bằng chứng khi tìm tên, chỉ số gốc vượt phần text rút gọn, khử lặp bảng chỉ số, đọc đủ ngữ cảnh, tên gần đúng, section thiếu và báo cáo số lượt.
- Siết cấu hình và vòng lặp về tối đa 3 lượt; ưu tiên kết thúc ở lượt 2 trong prompt, vẫn cho phép tra thêm khi còn thiếu thông tin.
- `find_entity` trả bằng chứng/chỉ số tối đa 3 ứng viên, ưu tiên tên khớp chính xác. `get_entity` dùng lại cơ chế tên gần đúng; section thiếu thì trả overview đúng đối tượng kèm cảnh báo rõ phần thiếu.
- `search(read_sections=[...])` đọc thêm ngữ cảnh trong cùng công cụ. Pool mở rộng có giới hạn; chỉ chọn tối đa 3 đối tượng có nhóm section đầu, mỗi nhóm một chunk, tối đa 3 nhóm. Kết quả bỏ trùng chunk.
- Chỉ số gốc được trả trực tiếp, mỗi bảng chỉ số một lần mỗi đối tượng trong từng kết quả. Trích dẫn dùng đúng nhãn stats như `STR req`, tránh tìm lại chỉ để đổi tên trường.
- `evaluate-chat` lưu kết quả cả câu đạt và phân bố 1/2/3 lượt. Báo cáo JSON giữ baseline, toàn bộ các vòng trung gian và vòng cuối.

### Kết quả kiểm chứng

- 239 unit test đạt; 14 test công cụ với PostgreSQL thật đạt; Docker backend build thành công.
- Kiểm tra đột biến nâng trần cấu hình lên 6 làm 2 test thất bại như dự kiến; sau đó khôi phục nguyên file.
- Cùng 8 câu: số câu kết thúc trong 2 lượt tăng 1/8 → 7/8; số câu cần lượt 3 giảm 7/8 → 1/8; tổng lượt 23 → 17; số câu đạt bộ kiểm tra hiện có 6/8 → 8/8.
- Câu nhiều bước A03 lấy đủ nguồn và dùng lượt 3. Có biến động giữa các vòng; chưa thể suy rộng tỷ lệ này cho mọi câu hỏi.
- Tổng các vòng đo dùng 114 lượt agent. C02 ở vòng cuối có một lần model chính trả 503 rồi dùng model dự phòng; HTTP request thực tế nhiều hơn số lượt. Chưa đo token hoặc kết luận tốc độ tốt hơn.
- Chưa chạy đủ 42 câu hoặc LLM-as-judge. Còn hiện tượng một số câu dùng chunk ID làm ký hiệu trích dẫn; bộ chấm nguồn/chỉ số chưa bắt lỗi định dạng hoặc chứng minh mọi câu chữ được nguồn hỗ trợ.

### File thay đổi

- Code: `backend/app/config.py`, `backend/app/rag/agent/loop.py`, `backend/app/rag/agent/tools.py`, `backend/app/rag/prompts/agent.md`, `backend/scripts/evaluate_chat.py`.
- Test: `backend/tests/unit/test_agent_budget.py`, `test_agent_loop.py`, `test_agent_tools.py`, `test_evaluate_chat.py` và `backend/tests/integration/test_agent_tools.py`.
- Tài liệu: `AGENTS.md`, `CLAUDE.md`, `README.md`, `docs/api.md`, `architecture.md`, `code-guide.md`, `makefile.md`, `roadmap.md`, `decisions.md`, `chat-two-turn-evaluation.json` và bản ghi này.

### Bước tiếp theo

Đo bộ chat rộng hơn, kiểm tra độ ổn định A03 và chất lượng/định dạng trích dẫn. Bản build backend mới đã sẵn sàng; người dùng bật ứng dụng bằng `make dev`. PostgreSQL/Qdrant chỉ được bật để đo và được dừng lại sau khi kiểm chứng, theo trạng thái trước lượt làm việc.

## Bổ sung trong cùng phiên — Hiện số request trên terminal

### Yêu cầu

Người dùng gửi ảnh terminal và yêu cầu hiện số request trên dòng log của mỗi câu hỏi, sau đó nhấn mạnh vị trí là terminal.

### Công việc đã thực hiện

- Route chat đưa `ChatResponse.requests` vào state của đúng HTTP request; middleware in `requests=N` trước câu hỏi trên dòng log hiện có.
- Câu hỏi lỗi chưa có kết quả đếm hiện `requests=?`; endpoint khác không nhận nhầm số của câu trước.
- Số này là lượt điều phối agent, chưa cộng riêng HTTP request do model dự phòng; trần 3 lượt không thay đổi.
- Backend đang chạy CPU được build và nạp lại bằng image mới, giữ các dịch vụ còn lại.

### Kiểm tra

- Thêm test trước khi sửa; 4 ca mới thất bại do thiếu số đếm trên terminal.
- Sau sửa: 243 unit test đạt, bao gồm 1/2/3 lượt, không rò số sang health endpoint và trường hợp lỗi nhà cung cấp cũ.
- Build image backend đạt. TestClient chạy trong image in đúng `POST /api/chat → 200 (0.0s) requests=2`, với đáp án giả lập, không gọi nhà cung cấp cũ và không tốn quota.

### File thay đổi

- Code: `backend/app/api/routes/chat.py`, `backend/app/middleware.py`.
- Test: `backend/tests/unit/test_chat_route.py`.
- Tài liệu/hướng dẫn: `Makefile` (comment), `README.md`, `docs/api.md`, `docs/makefile.md`, `docs/operations.md`, `docs/code-guide.md`, `docs/roadmap.md`, `docs/decisions.md` và bản ghi này.

### Bước tiếp theo

Gửi câu hỏi trên web để xem dòng terminal có `requests=1`, `2` hoặc `3`. Mở lại `make logs-api` nếu terminal theo dõi container cũ đã dừng sau khi backend được tạo lại.

## Bổ sung trong cùng phiên — Bỏ mã nguồn dài khỏi phần chữ trả lời

### Yêu cầu và nguyên nhân

Người dùng gửi ảnh câu trả lời Abyss Watchers chứa các đoạn `[mã SHA-256, ...]` khó hiểu và muốn chúng không hiện trong phần chữ. Model dùng chunk ID thay cho số nguồn; formatter trước đó chỉ xử lý ký hiệu số nên bỏ sót dạng này.

### Công việc đã thực hiện

- Chuẩn hóa cả ký hiệu số và nhóm mã SHA-256 thành số nguồn ngắn `[1]`, `[2]` sau khi kiểm trích dẫn.
- Bỏ mã không có trích dẫn hợp lệ, kể cả mã có trong Evidence nhưng chưa được trích đúng; gộp nguồn trùng trong cùng nhóm. Giữ văn bản trong ngoặc thông thường.
- Giữ metadata nguồn và chức năng mở Nguồn tham khảo; không gọi thêm nhà cung cấp cũ, không đổi trần 3 lượt.
- Build và nạp lại backend đang chạy. Câu đã có trong bộ nhớ trang cần được hỏi lại để nhận phần chữ mới.

### Kiểm chứng

- Test tái hiện thất bại trước sửa. Sau sửa, 251 unit test đạt, gồm cả service trả số nguồn ngắn kèm metadata và số lượt đúng.
- Đột biến ánh xạ toàn bộ Evidence sang số nguồn làm 3 ca bảo vệ thất bại như dự kiến; đã khôi phục nguyên file.
- Build backend đạt. Kiểm tra API trong image với PostgreSQL thật, vòng lặp agent giả lập và các mã thực của Abyss Watchers trả `Abyss Watchers [1][2].`, đủ 2 nguồn và không còn mã dài trong `answer`. Không gọi nhà cung cấp cũ hoặc tốn quota.

### File thay đổi

- Code: `backend/app/rag/agent/answer.py`.
- Test: `backend/tests/unit/test_agent_answer.py`, `backend/tests/unit/test_chat.py`.
- Tài liệu: `README.md`, `docs/api.md`, `architecture.md`, `code-guide.md`, `frontend.md`, `roadmap.md`, `decisions.md` và bản ghi này.

### Bước tiếp theo

Người dùng gửi lại câu hỏi để xem phần chữ dùng số nguồn ngắn. Bộ đo C9 lưu trong JSON là kết quả lịch sử trước thay đổi C11; chưa chạy thêm bộ chat bằng nhà cung cấp cũ trong lượt sửa định dạng này.

## Bổ sung trong cùng phiên — Làm rõ khung Nội dung tổng hợp

- Người dùng gửi ảnh phần Nguồn tham khảo thu gọn/mở rộng, yêu cầu giữ phần này và hỏi agent có hiểu ý thêm một bản sao nội dung các nguồn, gộp vào một khung riêng sau phần nguồn hay không.
- Diễn đạt lại cách hiểu: sau câu trả lời chính, thứ tự các khối là Thông số (nếu có), Nguồn tham khảo như hiện tại, rồi Nội dung chứa bản sao gộp các đoạn nguồn. Với câu không có bảng chỉ số, vẫn có Nguồn tham khảo và Nội dung.
- Phần tổng hợp này có thể dùng các đoạn nguồn đã có trong response, không cần thêm lượt nhà cung cấp cũ. Chưa thay đổi giao diện trong lượt trao đổi xác định bố cục này.

### Làm rõ thuật ngữ câu trả lời chính

- Người dùng hỏi câu trả lời chính ở đâu. Đối chiếu `MessageList.tsx` để giải thích đó là phần `response.answer` do AI viết, hiện hiển thị phía trên các khối thông số và nguồn.
- Cần phân biệt hai bố cục trước khi sửa: chuyển phần AI trả lời vào khung Nội dung ở cuối, hoặc giữ phần AI trả lời phía trên và thêm bản sao nguyên văn các nguồn ở cuối. Chưa sửa giao diện trong lượt giải thích này.

## Bổ sung trong cùng phiên — Triển khai khung Nội dung gộp nguồn

### Yêu cầu đã xác nhận

Người dùng xác nhận câu trả lời AI giữ ở phần đầu; khung Nội dung riêng chỉ chứa bản sao nội dung bên trong các nguồn [1], [2]… gộp lại. Phần Nguồn tham khảo vẫn giữ nguyên, khung mới nằm sau nó; Thông số vẫn nằm trước nguồn nếu có.

### Công việc đã thực hiện

- Thêm `SourceContent.tsx`, ghép nguyên văn `sources[].text` theo đúng thứ tự, cách nhau một dòng trống và hiển thị trong một khung chung có tiêu đề Nội dung.
- Gắn component sau `SourceList` trong `MessageList`; câu trả lời AI vẫn ở đầu. Không có nguồn thì không hiện khung rỗng.
- Dùng lại kiểu chữ, màu và đường phân cách DS3; khung giữ xuống dòng và tự ngắt chữ trên màn hẹp. Render text thuần, không thực thi HTML từ nguồn.
- Dùng dữ liệu response hiện có, không tạo câu trả lời mới hoặc gọi API/nhà cung cấp cũ; trần 3 lượt giữ nguyên.
- Build và nạp lại web đang chạy. Dừng dev server kiểm tra riêng ở cổng 25174 và đóng tab preview sau kiểm chứng.

### Kiểm chứng

- Trước sửa, trình duyệt có 2 nguồn và chưa có khung Nội dung. Sau sửa, có đúng một khung, nội dung DOM khớp hoàn toàn hai blockquote nguồn gộp lại; các nguồn cùng tên vẫn được giữ đủ.
- Kiểm tra case Claymore: câu trả lời AI ở đầu, sau đó Thông số → Nguồn tham khảo → Nội dung. Accordion nguồn vẫn mở được độc lập.
- Kiểm tra case không có nguồn: không hiện Nguồn tham khảo hoặc Nội dung rỗng.
- Kiểm tra ảnh và DOM ở desktop, 390px và 768px; không tràn ngang, không lỗi console.
- 9 test web đạt; TypeScript/Vite build đạt; Docker image web build đạt. Dữ liệu kiểm tra đọc từ PostgreSQL và render bằng component thật trên một trang preview tạm trong thư mục `.vite` được Git bỏ qua, không đưa vào image ứng dụng. Không gọi nhà cung cấp cũ hoặc tốn quota.

### File thay đổi

- Giao diện: `web/src/components/SourceContent.tsx` (mới), `web/src/components/MessageList.tsx`, `web/src/styles/index.css`.
- Tài liệu: `README.md`, `docs/frontend.md`, `docs/code-guide.md`, `docs/architecture.md`, `docs/roadmap.md`, `docs/decisions.md` và bản ghi này.

### Bước tiếp theo

Người dùng tải lại trang để dùng giao diện mới. Các nguồn và bản sao gộp trong khung Nội dung cùng dùng dữ liệu `sources` của mỗi câu trả lời.

## Bổ sung trong cùng phiên — Trích nội dung dịch toàn bộ nguồn

### Yêu cầu đã xác nhận

Đổi tên khung Nội dung thành **Trích nội dung**. Người dùng chọn rõ **dịch toàn bộ nội dung các nguồn đang được gộp**, không chỉ trích đoạn liên quan. Câu trả lời AI vẫn ở đầu; Thông số và Nguồn tham khảo giữ vị trí, nguồn gốc vẫn mở riêng.

### Công việc đã thực hiện

- Công cụ bổ sung `source_text` đủ toàn bộ văn bản đang hiển thị (tối đa 8.000 ký tự/chunk), cùng giới hạn service dùng cho nguồn; gửi một lần/chunk vào lịch sử và giữ preview 400 ký tự.
- nhà cung cấp cũ tạo `source_translations` theo chunk_id ngay trong `final_answer`. Không có lượt dịch riêng hoặc tăng ngân sách; vẫn tối đa 3 lượt, lượt 3 chỉ final_answer.
- Chỉ gắn bản dịch vào nguồn đã qua kiểm quote, giữ nguyên văn bản gốc và Evidence; xử lý dấu nháy bị model escape thêm một lần. API thêm `text_vi`, web kiểm kiểu và gộp bản dịch vào khung Trích nội dung với `lang=vi`, vẫn render text thuần. Nếu thiếu bản dịch thì báo nguồn nào chưa có; không có nguồn thì không hiện khung.
- Trần đầu ra agent 65.536 token, HTTP timeout 120 giây; bộ chấm offline giữ 2.048 token/30 giây. GET metadata cả hai model mặc định trả 200, xác nhận giới hạn đầu ra 65.536 token. Web chờ tối đa 400 giây, vẫn hủy được. Nguồn dài có thể làm chậm câu trả lời.
- Build/nạp lại backend và web đang chạy. Dùng preview tạm trong `.vite` bị Git bỏ qua để kiểm tra component thật với response vừa thu; đóng tab và khôi phục viewport sau kiểm tra.

### Kiểm tra và kết quả

- Test viết trước sửa tái hiện việc thiếu toàn văn/bản dịch, ánh xạ sai hoặc kiểu bản dịch không hợp lệ; test dấu nháy cũng thất bại trước sửa.
- Cuối cùng **256 unit backend**, **14 integration PostgreSQL** (công cụ agent, transaction chỉ đọc), **10 test web** đạt. TypeScript/Vite và Docker backend/web build đạt. Không thêm hoặc bỏ qua test để lấy kết quả xanh.
- Thử nhà cung cấp cũ thật 2 câu: Abyss Watchers và yêu cầu chỉ số Uchigatana. Lần đầu mỗi câu kết thúc lượt 2 nhưng trường bản dịch sao chép tiếng Anh, một đoạn lore chỉ có preview 400 ký tự. Giữ bằng chứng và sửa prompt/mô tả công cụ bằng chỉ dẫn tiếng Việt rõ ràng + ví dụ dịch.
- Chạy lại 2 câu: đều có đủ bản dịch tiếng Việt, không có cảnh báo citation, vẫn **2 lượt/câu**; thời gian 5,32 giây và 2,98 giây. Nguồn lore Abyss Watchers 638 ký tự được dịch đủ đến cuối, bản dịch 699 ký tự trước chuẩn hóa dấu nháy. Uchigatana vẫn trả thông số 11 Strength/16 Dexterity từ dữ liệu.
- Tổng cộng 8 lượt điều phối cho 4 lần thử, chưa đếm riêng HTTP fallback; không dùng số này để khẳng định HTTP thực tế. Hai GET metadata không phải generation. Lưu trước/sau trong `docs/chat-source-translation-evaluation.json`. Sửa dấu nháy cuối cùng chỉ chạy test, không gọi thêm nhà cung cấp cũ.
- Trình duyệt: đúng thứ tự AI → Thông số (nếu có) → nguồn → một khung Trích nội dung; gộp đủ 3 nguồn Abyss Watchers. Accordion giữ nguyên tiếng Anh; thiếu bản dịch báo rõ, không nguồn không khung. Desktop/390px không tràn ngang, console không lỗi.

### File thay đổi

- Backend: `app/rag/agent/tools.py`, `app/rag/agent/answer.py`, `app/rag/prompts/agent.md`, `app/rag/generator.py`, `app/services/chat_service.py`, `app/api/schemas/source.py` trong `backend/`.
- Web: `web/src/components/SourceContent.tsx`, `web/src/api/types.ts`, `web/src/api/chat.ts`, `web/src/api/client.ts`.
- Test: `backend/tests/unit/test_agent_tools.py`, `test_agent_answer.py`, `test_chat.py`, `test_generator.py`; `web/tests/api.test.ts`.
- Tài liệu: `README.md`, `docs/api.md`, `frontend.md`, `architecture.md`, `code-guide.md`, `operations.md`, `roadmap.md`, `decisions.md`, báo cáo JSON mới và bản ghi này.

### Việc còn dở và bước tiếp theo

Người dùng tải lại web và hỏi câu mới; response cũ chưa có `text_vi` không tự được dịch. Bản dịch do nhà cung cấp cũ tạo, kiểm quote không xác minh được hoàn toàn ngữ nghĩa bản dịch. Chưa chạy 42 câu, judge, hoặc đo ổn định/latency với nguồn gần giới hạn 8.000 ký tự; bộ đo C9 trước đây chưa phản ánh chi phí dịch toàn văn. Khi cần đo tiếp, chọn ca có chủ đích và giữ trần 3 lượt.

## Bổ sung trong cùng phiên — Gợi ý 50 câu hỏi để thử chatbot

- Người dùng yêu cầu khoảng 50 câu để hỏi. Đã tham khảo `backend/tests/fixtures/chat_cases.json` và soạn 50 câu tiếng Việt, gồm vũ khí/chỉ số, NPC/phép thuật, boss/cốt truyện, vật phẩm/trang bị và so sánh/tìm kiếm nhiều bước.
- Danh sách gửi trực tiếp trong chat, giữ tên riêng tiếng Anh để dễ tra cứu. Câu so sánh sát thương nêu rõ cấp/infusion và chỉ số cần so; câu tìm mạnh nhất nêu rõ tiêu chí sát thương vật lý cơ bản, tránh đánh đồng với sát thương theo build.
- Chỉ đề xuất câu hỏi, không thực thi 50 lần gọi chat hoặc tốn thêm quota nhà cung cấp cũ, không sửa code. Chưa xác minh chatbot trả lời đúng toàn bộ danh sách mới; đây không phải báo cáo đánh giá đã chạy. Trần 3 lượt/câu giữ nguyên.

## Bổ sung trong cùng phiên — Đóng/mở Nguồn tham khảo và Trích nội dung

### Yêu cầu

Người dùng muốn cả hai phần có thao tác bấm để hiện, bấm lần nữa để thu lại. Chọn mặc định thu gọn để câu trả lời gọn, hai khối hoạt động độc lập.

### Công việc đã thực hiện

- Đổi wrapper của `SourceList` và `SourceContent` sang `details/summary`, giữ tiêu đề, số nguồn và nội dung cũ; thêm mũi tên phản ánh trạng thái. Vùng bấm tiêu đề tối thiểu 44px, dùng được Enter/Space và focus sẵn có của giao diện.
- Từng nguồn con vẫn mở/đóng riêng. `AnswerBody` mở khối nguồn cha trước khi mở, focus và cuộn đến nguồn con khi bấm citation [n], tránh để mục đích nằm trong khối ẩn.
- Không thêm thư viện, state hay request. Giữ bản gốc nguồn và bản dịch trong Trích nội dung. Trần 3 lượt nhà cung cấp cũ không thay đổi, không gọi nhà cung cấp cũ trong lượt sửa UI này.
- Build image web và cập nhật container web cục bộ; giữ các dịch vụ backend/storage. Dừng preview server ở cổng 25174, đóng tab kiểm tra và reset viewport.

### File thay đổi

- Code: `web/src/components/SourceList.tsx`, `web/src/components/SourceContent.tsx`, `web/src/components/AnswerBody.tsx`, `web/src/styles/index.css`.
- Test: không thêm test mô phỏng hành vi chuẩn của thẻ details; chạy bộ test web hiện có và kiểm tra thực tế trên browser.
- Tài liệu: `README.md`, `docs/frontend.md`, `docs/code-guide.md`, `docs/architecture.md`, `docs/roadmap.md` (C14), `docs/decisions.md` và bản ghi này.

### Kiểm tra

- Trước sửa: tiêu đề hai khối chưa có nút đóng/mở. Sau sửa trên component thật với response đã lưu: cả hai mặc định đóng, bấm mở rồi bấm lại đóng từng khối, mở đồng thời độc lập; Enter đóng và Space mở Trích nội dung.
- Khi Nguồn tham khảo đóng, bấm citation [2] tự mở cả khối cha và nguồn 2, focus đúng mục và thấy nguyên văn. Từng nguồn con vẫn có trạng thái riêng. Câu không nguồn không tạo hai khối rỗng.
- Desktop/390px không tràn ngang, không lỗi/warning console. Nguồn giữ nguyên tiếng Anh và Trích nội dung vẫn là bản dịch gộp tiếng Việt.
- 10 test web đạt; TypeScript/Vite build và Docker web build đạt; `git diff --check` không có lỗi whitespace (Git chỉ thông báo quy ước CRLF). Không chạy lại backend test/bộ đánh giá nhà cung cấp cũ vì chỉ đổi tương tác frontend.

### Bước tiếp theo

Người dùng tải lại trang để dùng thao tác đóng/mở mới. Không còn phần triển khai nào dở trong yêu cầu này.

## Bổ sung trong cùng phiên — Kiểm tra cơ chế tự thử lại khi lỗi

- Người dùng hỏi hệ thống hiện có tự thử lại khi gặp lỗi hay chưa. Đọc transport nhà cung cấp cũ, vòng lặp/tool agent, chat route, client/useChat, nút Thử lại và script evaluate_chat; không sửa hành vi.
- Xác nhận cấu hình trong backend đang chạy: model chính legacy-3.5-lightweight-model, dự phòng legacy-3.1-lightweight-model, max_rounds=3. Không gọi nhà cung cấp cũ generation hoặc in thông tin bí mật.
- Google trả HTTP 429 hoặc HTTP >=500: transport gửi lại cùng lượt cho model dự phòng một lần. Không có vòng retry/backoff cùng model; dự phòng lỗi thì trả lỗi. Timeout, lỗi kết nối, key/quyền, cấu hình và response sai định dạng không tự chuyển model hoặc thử lại.
- Lỗi công cụ được trả thành kết quả error cho agent; agent có thể đổi tham số/công cụ ở lượt còn lại, không bảo đảm sửa thành công. Lượt 3 vẫn chỉ final_answer. Sai quote được bỏ khi kiểm; không có lượt riêng để sửa trích dẫn/bản dịch.
- Web không tự gửi lại toàn câu; người dùng bấm Thử lại sẽ tạo một lần xử lý mới. `requests` vẫn đếm lượt điều phối, HTTP request model dự phòng có thể nhiều hơn.
- Script đánh giá offline có retry toàn ca khi LegacyModelError thuộc nhóm TRANSIENT, mặc định tối đa 2 lần thử lại và chờ tăng dần; đây là hành vi riêng của script, không phải luồng web/API và có thể tăng tổng lượt/quota qua các lần chạy lại.
- Chỉ kiểm tra code/cấu hình runtime; không chạy lại test hoặc bộ đánh giá, không triển khai retry mới. Đã giải thích các giới hạn cho người dùng.

## Bổ sung trong cùng phiên — Triển khai tự thử lại lỗi tạm thời

### Yêu cầu và phạm vi

Người dùng cho phép phần có lỗi được thử lại và yêu cầu triển khai. Áp dụng ở transport nhà cung cấp cũ của lượt đang lỗi; giữ trần 3 lượt điều phối và lượt 3 chỉ final_answer, không tự gửi lại cả câu hỏi.

### Công việc đã thực hiện

- Lỗi mạng, timeout, HTTP 5xx khi không còn model để chuyển và JSON/vỏ response hỏng/không hoàn tất được retry tối đa một lần, chờ 1 giây. HTTP 429/5xx ưu tiên chuyển model dự phòng như trước. Allowance retry dùng chung giữa hai model, không nhân riêng mỗi model: tối đa 3 HTTP/lượt (2 khi không có dự phòng).
- Không retry cùng model khi hết quota, sai key/quyền/cấu hình. Hai model hết quota trả lỗi ngay. Semantic lỗi trong function_call/final_answer, quote không khớp hoặc thiếu bản dịch không được thêm lượt để sửa. Công cụ đã thực thi không bị thực thi lại do retry transport.
- Thời gian transport có timeout đầu 120 giây + cửa sổ dự phòng chung 30 giây; lần sau dùng phần timeout còn lại, không bắt đầu retry khi hết thời gian chờ. Bộ chấm offline dùng cùng cơ chế với timeout đầu 30 giây, cửa sổ 60 giây. Không bảo đảm hủy backend khi client ngắt kết nối; đây là giới hạn bắt đầu lần thử và timeout I/O.
- Log event=legacy_llm_retry/legacy_llm_fallback có call_id theo lượt transport, model, status, retry=1/1, delay_s=1; không chứa key/payload/lỗi thô. requests=N trên dòng chat vẫn đếm lượt agent, chưa đếm HTTP retry/fallback.
- Web chờ tối đa 500 giây để đủ các lượt có retry và tra cứu, vẫn có hủy chờ và nút Thử lại khi đã thất bại. Frontend không tự gửi lại toàn câu. Build/nạp backend và web, không đổi dữ liệu hay model embedding.

### Kiểm tra và bằng chứng

- Test thêm trước sửa: 13 ca thất bại, 20 ca đạt. Sau sửa: **269 unit backend đạt**, **10 test web đạt**, TypeScript/Vite build và Docker backend/web build đạt. Không gọi Google trong kiểm tra này.
- HTTP giả kiểm hồi phục và dừng đúng giới hạn cho ConnectError/ReadError/ReadTimeout/RemoteProtocolError, HTTP 5xx, JSON hỏng/incomplete; chuyển model trước, dùng chung retry, key/config/429 không retry. Mô phỏng timeout 120 giây + chờ 1 giây cho lần tiếp theo timeout 29 giây; hết ngân sách không gửi HTTP/chờ tiếp. Thành công lần đầu không gửi thêm hoặc sleep; log không có secret.
- Test loop dùng transport thật/HTTP giả: 2 lượt với 4 HTTP và 3 lượt với 6 HTTP khi mỗi lượt lỗi một lần; công cụ chạy đúng rounds−1 lần, lượt cuối chỉ final_answer. Đây là số HTTP giả đã đếm, không lấy số lượt suy ra HTTP thực tế.
- Smoke API trong Docker image với TestClient và MockTransport: một ConnectError, tự chờ 1 giây, sau đó HTTP 200, agent requests=2, HTTP giả=3, get_entity chạy một lần, nguồn gốc/text_vi giữ nguyên. Terminal có event retry và dòng chat requests=2. Script tạm ở backend/.pytest_cache/retry-runtime-smoke.py, Git bỏ qua.
- Không cố gây lỗi provider thật, không chạy bộ 42 câu hoặc tiêu thụ quota nhà cung cấp cũ. Chưa đo tỷ lệ phục hồi với lỗi Google thực tế. `git diff --check` không có lỗi whitespace; Git có thông báo quy ước CRLF như trước.

### File thay đổi

- Code: `backend/app/rag/generator.py`; comment đếm lượt trong `backend/app/rag/agent/loop.py`; `web/src/api/client.ts` (timeout).
- Test: `backend/tests/unit/test_generator.py` (HTTP giả, đồng hồ giả và loop thật).
- Tài liệu/quy ước: `AGENTS.md`, `CLAUDE.md`, `README.md`, `docs/api.md`, `architecture.md`, `code-guide.md`, `frontend.md`, `operations.md`, `makefile.md`, `roadmap.md` (C15), `decisions.md` và bản ghi này.

### Việc còn dở và bước tiếp theo

Không còn phần triển khai dở. Người dùng tải lại web để nhận timeout mới; nếu terminal theo dõi container cũ đã dừng thì chạy lại make logs-api. Theo dõi log retry, quota HTTP thực tế và thời gian trả lời khi có lỗi thật. Retry có thể tốn thêm quota, kể cả khi lần trước đã timeout; script đánh giá còn có retry toàn ca riêng.

## Bổ sung trong cùng phiên — Nhãn Ashen One và nhận diện nhân vật chính

### Yêu cầu

Người dùng gửi ảnh nhãn Bạn trên câu hỏi và muốn đổi thành Ashen One. Khi được hỏi về nhân vật chính, chatbot cần giải thích đó chính là bạn/nhân vật người chơi điều khiển.

### Công việc đã thực hiện

- Đổi duy nhất nhãn người hỏi trong `MessageList` thành Ashen One; tên trợ lý vẫn Ashen Wan, không thay đại từ bạn trong mọi câu trả lời.
- Thêm quy ước vai tin cậy trong system prompt, phân biệt câu hỏi nhân vật chính/Ashen One/người chơi với câu “Bạn là ai?” hỏi trợ lý. Câu chỉ nhận diện vai người chơi được direct ngay lượt 1 và nói rõ “chính là bạn”. Đồng bộ mô tả FinalAnswer.status với ngoại lệ hẹp này.
- Định danh vai là ngữ cảnh ứng dụng theo yêu cầu người dùng, không dựng nguồn giả: kho hiện không có thực thể Ashen One chính xác, tìm tên trả các Ashen Estus gần đúng. Nội dung cốt truyện, nguồn gốc, nhiệm vụ, ending, chỉ số… vẫn tra và trích nguồn, không suy diễn từ nhãn vai.
- Không thêm router, regex đoán ý hoặc server viết đáp án. Giữ trần 3 lượt. Build/nạp lại backend/web, không thay dữ liệu nguồn. Preview tạm trong .vite dùng component thật và response vừa thu; đóng tab, dừng dev server sau kiểm tra.

### File thay đổi

- Code/giao diện: `web/src/components/MessageList.tsx`; prompt `backend/app/rag/prompts/agent.md`; mô tả schema `backend/app/rag/agent/tools.py`.
- Test/bằng chứng: không thêm test so khớp chuỗi nhãn/prompt; lưu 4 response nhà cung cấp cũ thật trong `docs/chat-ashen-one-evaluation.json`.
- Tài liệu: `README.md`, `docs/frontend.md`, `docs/api.md`, `docs/code-guide.md`, `docs/roadmap.md` (C16), `docs/decisions.md`, bản ghi này.

### Kiểm tra

- 269 unit backend và 10 test web đạt; TypeScript/Vite và Docker backend/web build đạt. Sau khi đồng bộ mô tả schema, 75 test công cụ/vòng lặp/service/transport liên quan đạt. `git diff --check` không lỗi whitespace.
- 4 câu nhà cung cấp cũ thật qua API đều HTTP 200: “Nhân vật chính trong Dark Souls III là ai?” và “Ashen One là ai?” đều trả “Nhân vật chính là Ashen One — chính là bạn, nhân vật mà bạn điều khiển trong Dark Souls III.”, mỗi câu 1 lượt, 1,49/1,35 giây. Không giả lập citation cho quy ước vai.
- “Bạn là ai?” trả đúng trợ lý Ashen Wan, 1 lượt/1,52 giây. Uchigatana vẫn yêu cầu 11 Strength/16 Dexterity [1], có nguồn, 2 lượt/2,89 giây, không chèn định danh người chơi vào câu hỏi không liên quan.
- Tổng 5 lượt điều phối cho 4 câu, chưa đếm riêng HTTP retry/fallback. Không chạy full bộ hoặc judge. Bộ đo nhỏ này chưa kiểm mọi cách hỏi, câu trộn định danh với lore hoặc độ ổn định dài hạn.
- Browser hiển thị nhãn Ashen One ở khung hỏi và đúng nội dung nhận diện nhân vật chính, trợ lý vẫn ASHEN WAN. Desktop không tràn ngang, console không lỗi/warning. Dùng response thật đã lưu để render, không tốn thêm nhà cung cấp cũ cho preview.

### Bước tiếp theo

Người dùng tải lại trang để thấy nhãn mới, hỏi câu mới để nhận cách giải thích mới. Không còn phần triển khai dở. Nếu mở rộng bộ đánh giá, thêm ca hỏi về nhân vật chính kèm lore và kiểm vẫn có nguồn; giữ trần 3 lượt.

### Tiếp tục và chốt sau gián đoạn

- Người dùng yêu cầu tiếp tục. Đối chiếu file thật và báo cáo đã lưu: nhãn Ashen One, quy ước vai trong prompt và mô tả FinalAnswer.status đều đã có; 4 ca API đã kiểm chứng trước đó vẫn được lưu đầy đủ.
- Kiểm tra runtime ở lượt chốt: backend, web, PostgreSQL, Qdrant và Redis đều healthy; health API và trang web trả HTTP 200. Không còn bước triển khai nào của yêu cầu này bị bỏ dở.
- Không sửa thêm code, không chạy lại test hoặc gọi thêm nhà cung cấp cũ vì không có thay đổi mới; số liệu 269 unit/10 test web và 4 câu thật là kết quả của lượt triển khai trước, không phải lần chạy mới.

## Bổ sung trong cùng phiên — Fire Keeper gọi người chơi là người

- Yêu cầu: khi dịch lời Fire Keeper, dùng **người** thay vì **ngươi** để gọi Ashen One/người chơi.
- Sửa `backend/app/rag/prompts/agent.md` và mô tả `SourceTranslation.text_vi` trong `backend/app/rag/agent/tools.py`; áp dụng cho bản dịch trong câu trả lời và Trích nội dung. Giải thích thee/thy theo ngữ cảnh là người/của người, dùng ví dụ từ lời gặp lần đầu có thật trong dữ liệu. Giữ nguyên nguồn và quote kiểm chứng; không thay từ toàn cục hoặc thêm lượt sửa dịch, giữ trần 3.
- Build/nạp lại backend. 40 test công cụ, vòng lặp và ngân sách đạt sau lần sửa cuối; Docker build đạt, diff không lỗi whitespace. Không sửa frontend, không thêm test so khớp chuỗi prompt, không chạy lại full bộ/judge.
- Kiểm nhà cung cấp cũ thật lần đầu hỏi lời chào/mong muốn: 3 lượt/38,09 giây, nhưng text_vi vẫn tiếng Anh nên không xem là đã kiểm dịch thành công. Làm rõ hướng dẫn và hỏi câu gặp lần đầu đúng dữ liệu: 2 lượt/4,96 giây, một nguồn, không cảnh báo; cả câu chính và text_vi dịch đầy đủ, có “Ta chăm sóc ngọn lửa và chăm sóc người… Vì lẽ đó, ta ở bên người”, không có ngươi. Tổng 5 lượt, chưa đếm riêng HTTP retry/fallback. Bằng chứng hai lần lưu trong `docs/chat-fire-keeper-address-evaluation.json`.
- Cập nhật `README.md`, `docs/frontend.md`, `docs/api.md`, `docs/roadmap.md` (C17), `docs/decisions.md` và bản ghi này. Câu cũ không tự dịch lại; hỏi câu mới để áp dụng. Chưa đo mọi lời thoại hoặc bảo đảm model luôn tuân thủ trong mọi cách hỏi; phần triển khai yêu cầu đã hoàn tất.

### Xác nhận lưu lịch sử

- Người dùng hỏi session này đã được lưu vào history của docs chưa. Đã kiểm tra file bản ghi tồn tại, có các diễn biến đến thay đổi cách xưng hô Fire Keeper và đã được liên kết trong docs/history-session/README.md.
- Tiếp tục cập nhật cùng bản ghi của cuộc trò chuyện này, không tạo session trùng. Chỉ kiểm tra/cập nhật tài liệu, không sửa code hoặc gọi nhà cung cấp cũ.

# Session: Nơi mua OpenAI API

- Ngày: 2026-12-04
- Số thứ tự trong ngày: 01
- Phạm vi: Tài liệu
- Nội dung chính theo phạm vi: Kiểm tra nguồn chính thức và hướng dẫn nơi thanh toán OpenAI API.

## Yêu cầu

Người dùng hỏi trả tiền mua dịch vụ API của OpenAI ở đâu.

## Công việc đã thực hiện

- Đọc CLAUDE.md, danh sách và bản ghi session mới nhất, mẫu lịch sử.
- Đối chiếu Help Center chính thức: trang prepaid billing và phân biệt billing ChatGPT/API.
- Hướng dẫn mở API billing overview, đăng nhập, Add payment details, mua credit tối thiểu 5 USD; có thể tắt Use auto-reload nếu không muốn tự nạp.
- API tính phí theo sử dụng và billing riêng với ChatGPT.
- Nguồn: https://help.openai.com/en/articles/8264644-setting-up-and-managing-prepaid-api-billing và https://help.openai.com/en/articles/9039756-managing-billing-for-chatgpt-and-the-api-platform .
- Chỉ tư vấn; không đăng nhập, nạp tiền, tạo key hoặc thay cấu hình/code.

## File thay đổi

- docs/history-session/2026-12-04-01-noi-mua-openai-api.md
- docs/history-session/README.md

## Kiểm tra

- Đã mở hai trang Help Center chính thức để kiểm tra minimum purchase, auto-reload và billing riêng.
- Đã xem git status; giữ nguyên các thay đổi có sẵn.
- Không chạy test/build hoặc gọi API model vì chỉ tư vấn và ghi lịch sử.

## Việc còn dở và bước tiếp theo

Không có.

## Bổ sung — Gửi lại link trực tiếp

- Người dùng yêu cầu link; gửi lại https://platform.openai.com/account/billing đã xác minh trong lượt trước.
- Không kiểm tra web lại, không đổi code/cấu hình hoặc thực hiện thanh toán.


## Bổ sung — Chỉ vị trí nút trên ảnh

- Người dùng gửi ảnh Project Settings và hỏi bấm ở đâu để thanh toán.
- Xác định nút Go to Billing trong ô Add credits ở góc dưới bên trái ảnh; hướng dẫn tiếp Add payment details và chọn mức nạp, theo nguồn chính thức đã kiểm ở lượt trước.
- Chỉ hướng dẫn từ ảnh; không điều khiển trình duyệt, nhập thanh toán, nạp tiền, sửa code hoặc chạy test.


## Bổ sung — Mở Billing khi đã đóng ô Add credits

- Người dùng hỏi sau khi tắt ô thì tìm ở đâu; diễn giải có điều kiện là đóng ô Add credits trong ảnh.
- Hướng dẫn Organization settings ở góc trên phải rồi Billing; cung cấp lại link Billing đã kiểm trước đó.
- Không thao tác trình duyệt/thanh toán hoặc đổi cấu hình; không chạy test.


## Bổ sung — Xác định vị trí Organization settings

- Người dùng hỏi nút nằm cạnh chữ nào. Chỉ theo ảnh: Organization settings nằm góc trên cùng bên phải của trang, ngang hàng tiêu đề Project Settings, có mũi tên hướng lên phải bên phải chữ.
- Không thao tác trình duyệt, thanh toán, sửa code hoặc chạy test.


## Bổ sung — Tự động nạp tiền

- Người dùng hỏi có tự bật gia hạn không. Mở lại nguồn prepaid billing chính thức: Use auto-reload bật mặc định khi thiết lập; nếu bật thì nạp khi số dư dưới ngưỡng, không phải chu kỳ gia hạn tháng.
- Hướng dẫn tắt Use auto-reload trước khi xác nhận nếu muốn tự nạp thủ công. Không khẳng định trạng thái tài khoản thực tế vì chưa thấy trang billing.
- Không thao tác tài khoản/thanh toán, không chạy test hoặc gọi model.


## Bổ sung — Hướng dẫn tắt tự động nạp

- Người dùng yêu cầu chỉ chỗ tắt tự động nạp. Kiểm lại nguồn prepaid billing chính thức và hướng dẫn mở Billing, tìm Auto recharge/Automatic recharge, mở chỉnh sửa rồi tắt Use auto-reload và lưu nếu có.
- Chưa thấy ảnh Billing hiện tại nên không khẳng định vị trí/nút chỉnh sửa cụ thể; đề nghị gửi ảnh trang đó nếu chưa tìm thấy.
- Không điều khiển trình duyệt hoặc thay đổi tài khoản/thanh toán; không chạy test.


## Bổ sung — Billing vẫn ở Free trial

- Ảnh mới hiển thị Free trial, Credit remaining 0 USD và yêu cầu Add payment details để thiết lập billing; chưa có mục auto-reload trong ảnh.
- Đính chính hướng dẫn trước thiếu bước: hiện chưa thiết lập thanh toán, không cần tìm nút tắt tại trang này. Nếu muốn mua API, bấm Add payment details (nút trắng cạnh View usage and spend); ở bước chọn tiền nạp bỏ chọn Use auto-reload trước khi xác nhận.
- Dựa trên ảnh và nguồn prepaid đã kiểm; không thao tác tài khoản, thanh toán, code hoặc chạy test.


## Bổ sung — Phân biệt hạn mức Codex và số dư API

- Người dùng hỏi trò chuyện trong Codex có trừ số dư API trên web không.
- Kiểm nguồn OpenAI chính thức ChatGPT Work and Codex: đăng nhập bằng ChatGPT dùng hạn mức/billing của gói ChatGPT; dùng API key riêng thì theo giá API.
- Trả lời theo hai cách đăng nhập, không khẳng định cách xác thực phiên hiện tại vì chưa có bằng chứng. Nạp credit API không tự tăng hạn mức Codex đăng nhập qua ChatGPT.
- Nguồn: https://help.openai.com/en/articles/20001275-chatgpt-work-and-codex ; https://developers.openai.com/api/docs/guides/chatgpt-api-credits .
- Không đọc/in khóa hoặc auth, không đổi tài khoản/cấu hình/thanh toán, không gọi API model hoặc chạy test.


## Bổ sung — Cơ sở cho khả năng dùng Luna tháng sau

- Người dùng hỏi đọc đâu để biết Luna không mất khi sang tháng. Mở lại trang GPT-6 Luna, Deprecations và prepaid billing chính thức ngày 04/12/2026.
- Trang model hiện có gpt-6-luna; Deprecations liệt kê Luna ở cột Recommended replacement cho các model ngừng ngày 14/01/2027 và 01/04/2027, không phải model bị ngừng trong các dòng đó.
- Làm rõ đây là bằng chứng hiện trạng/định hướng thay thế, không phải cam kết chắc chắn khả dụng tháng tới. Không suy từ chưa thấy thông báo thành bảo đảm tương lai.
- Nếu ý người dùng là tiền nạp: credit mua thông thường hết hạn sau một năm, không reset theo tháng; tài liệu có ngoại lệ Nhật Bản 180 ngày.
- Nguồn: https://developers.openai.com/api/docs/models/gpt-6-luna ; https://developers.openai.com/api/docs/deprecations ; https://help.openai.com/en/articles/8264644-setting-up-and-managing-prepaid-api-billing .
- Chỉ kiểm nguồn/tư vấn/lưu lịch sử; không sửa code/cấu hình/thanh toán hoặc chạy test/model.


## Bổ sung — Xác nhận hạn credit một năm

- Người dùng hỏi có hạn 12 tháng không. Làm rõ credit API tự mua có hạn một năm theo nguồn prepaid vừa kiểm, không phải thời hạn hỗ trợ Luna hoặc gói tháng; số dư chưa dùng tiếp tục sang tháng sau cho đến khi hết hạn.
- Không kiểm web lại vì nội dung nguồn đã có trong lượt ngay trước; không thay cấu hình/thanh toán/code hoặc chạy test.

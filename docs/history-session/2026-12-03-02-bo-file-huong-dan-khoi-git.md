# Session: Hướng dẫn bỏ file chỉ dẫn khỏi Git

- Ngày: 2026-12-03
- Số thứ tự trong ngày: 02
- Phạm vi: Tài liệu
- Nội dung chính theo phạm vi: giải thích dùng .gitignore để bỏ AGENTS.md và CLAUDE.md khỏi Git.

## Yêu cầu

Người dùng hỏi thêm gì vào .env để không đẩy hai file hướng dẫn lên repo.

## Công việc đã thực hiện

- Đọc CLAUDE.md, danh sách và bản ghi session mới nhất, mẫu session; đối chiếu trạng thái Git.
- Xác nhận AGENTS.md và CLAUDE.md đều đang được Git theo dõi; .gitignore chưa có quy tắc bỏ qua chúng.
- Hướng dẫn thêm /AGENTS.md và /CLAUDE.md vào .gitignore, sau đó dùng git rm --cached -- AGENTS.md CLAUDE.md để ngừng theo dõi nhưng giữ file local; commit thay đổi khi sẵn sàng.
- Chỉ tư vấn, chưa sửa .gitignore hoặc .env, chưa chạy lệnh ngừng theo dõi, commit hay push. Lưu ý cách này không xóa các phiên bản đã nằm trong lịch sử commit.
- Giữ nguyên các thay đổi có sẵn trong lịch sử phiên trước và index Git.

## File thay đổi

- docs/history-session/2026-12-03-02-bo-file-huong-dan-khoi-git.md (mới).
- docs/history-session/README.md (thêm liên kết).

## Kiểm tra

- git status --short và git ls-files -- AGENTS.md CLAUDE.md: hai file đều đang tracked.
- Đã đọc .gitignore; không đọc nội dung .env.
- Không chạy test/build/Gemini vì chỉ tư vấn Git và ghi lịch sử, không sửa code ứng dụng.

## Việc còn dở và bước tiếp theo

Ở lượt tư vấn ban đầu, chưa áp dụng cấu hình; kết quả triển khai tiếp theo ở dưới.

## Bổ sung — Triển khai theo yêu cầu

- Người dùng yêu cầu thực hiện cách đã hướng dẫn.
- Thêm /AGENTS.md và /CLAUDE.md vào .gitignore; chạy git rm --cached -- AGENTS.md CLAUDE.md thành công, giữ cả hai file local.
- Stage riêng .gitignore để quy tắc ignore đi cùng thay đổi ngừng theo dõi. Giữ nguyên các thay đổi staged/unstaged có sẵn trong lịch sử phiên.
- git check-ignore -v xác nhận cả hai file khớp quy tắc mới; git ls-files không còn liệt kê hai file; Test-Path trả True cho cả hai; git diff --check đạt (chỉ cảnh báo chuyển LF sang CRLF).
- File cấu hình thay đổi: .gitignore. Hai file hướng dẫn chỉ bị gỡ khỏi index, không bị xóa trên đĩa. Tài liệu thay đổi: bản ghi này và dòng tóm tắt trong README lịch sử.
- Không chạy test/build/Gemini vì không sửa hành vi ứng dụng. Chưa commit/push; cần commit và push để cập nhật repo remote, lịch sử commit cũ vẫn giữ phiên bản trước.

## Bổ sung — Đẩy develop lên GitHub

- Người dùng yêu cầu đẩy lên GitHub, cho phép commit thay đổi đang chờ và push nhánh hiện tại develop.
- Đã fetch origin thành công; origin/develop không có commit riêng, develop local có 43 commit chưa push trước khi tạo commit lần này. Remote là https://github.com/vungocquy2468-design/Ashen-Wan.git.
- Rà soát diff cấu hình và tài liệu đang chờ; gồm .gitignore, gỡ hai file hướng dẫn khỏi index, lịch sử phiên hiện tại và phần tư vấn quota đã staged từ trước. .env không được Git theo dõi; không đọc nội dung .env.
- Kiểm git check-ignore, file local còn tồn tại và git diff --check đã đạt; không chạy lại test/build vì phần sửa mới chỉ là cấu hình Git và lịch sử. Không gọi Gemini, không sửa code, không force-push.
- Tiếp theo: commit các thay đổi đã rà soát, push develop rồi đối chiếu hash remote.

## Bổ sung — Dừng push, bỏ thư mục con data và lọc lịch sử chưa công bố

- Đã tạo commit 46b6c7b và bắt đầu push; theo yêu cầu tạm dừng của người dùng, dừng tiến trình push trước khi remote cập nhật. Đối chiếu trực tiếp bằng git ls-remote: develop trên GitHub vẫn ở 045df4b77a43828d8f5bf0929d64918a2d531846.
- Người dùng yêu cầu bỏ các thư mục trong data vào .gitignore trước khi đẩy. Đổi quy tắc riêng categories_vs1 thành /data/*/, bỏ 1.621 file data/media khỏi index; tất cả dữ liệu local được giữ. Không còn file tracked trong data.
- Kiểm tra lịch sử chưa push cho thấy khoảng 313 MB blob tổng cộng (gồm nhiều phiên bản), nên chỉ bỏ index hiện tại không ngăn dữ liệu cũ được gửi lên.
- Đã hỏi và được người dùng đồng ý lọc các thư mục data khỏi 44 commit chưa push, giữ bản dự phòng local, không sửa lịch sử remote và không force-push. Lưu ý mã commit local sẽ thay đổi.
- Tiếp theo: lưu thay đổi hiện tại, tạo ref dự phòng, lọc lịch sử develop sau origin/develop rồi xác minh dữ liệu local và phạm vi commit trước khi push.

### Kết quả lọc và kiểm tra trước push

- Tạo commit bỏ data 139d99e trước khi lọc và ref dự phòng refs/codex/backup/develop-before-data-filter-20261203. Ref này chỉ ở local, không đưa vào lệnh push.
- Lọc 45 commit (44 commit chưa push ban đầu cộng commit bỏ data) bằng index-filter, chỉ trên develop sau origin/develop. Đã kiểm không có file trực tiếp dưới data trong lịch sử cần giữ; loại các thư mục con data khỏi lịch sử chưa công bố. Không thay đổi nhánh main hoặc commit đã có trên remote.
- HEAD sau lọc là 06bae43915dcd69708e5bc032127e4ab368067ef. So sánh cây file với ref dự phòng giống hệt; không thay đổi code ứng dụng khi lọc.
- Snapshot và đối chiếu SHA-256/đường dẫn/kích thước toàn bộ 1.671 file data trước/sau: không có khác biệt. Cả hai file hướng dẫn vẫn local và bị ignore.
- Không còn commit chạm data trong origin/develop..HEAD; tổng blob chưa push giảm từ 313.123.978 xuống 13.299.532 byte. Đây là tổng dung lượng blob, không phải số byte truyền qua mạng đã nén.
- origin/develop vẫn là tổ tiên HEAD, nên push thường được; không cần force. Working tree sạch sau lọc trước khi bổ sung kết quả này. Chuẩn bị commit lịch sử kiểm tra và push develop.

### Kết quả đẩy GitHub

- Commit báo cáo 515c993 đã push thành công bằng git push origin develop, fast-forward 045df4b→515c993, không force-push.
- git ls-remote xác nhận remote develop đúng 515c9930d935541a4892c505f124bea66cdebaf7, trùng HEAD. git ls-tree xác nhận phiên bản hiện tại không còn data, AGENTS.md hoặc CLAUDE.md; working tree sạch tại thời điểm kiểm.
- Đã hoàn tất loại thư mục con data khỏi các commit chưa công bố và đẩy nhánh develop. Ref dự phòng vẫn ở local; dữ liệu local và code được bảo toàn. Bổ sung kết quả này vào lịch sử rồi commit/push bản ghi để đồng bộ tài liệu.

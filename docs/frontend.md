# Frontend — màn hình chat Ashen Wan

**Log thao tác, số câu hỏi, lọc tài khoản, bỏ cột role — 05/12/2026, nhánh `codex/admin-audit-usage`:** admin xem lịch sử khóa/mở chat (ai, lúc nào, lý do), số câu hỏi hôm nay/7 ngày của từng tài khoản (chỉ đếm, không lưu nội dung), lọc theo tên/nhà cung cấp/quyền chat; bỏ cột users.role không dùng, quyền admin chỉ từ ADMIN_DISCORD_IDS. [Chi tiết](admin-account-access.md#log-thao-tác-số-câu-hỏi-lọc-và-bỏ-cột-role--05122026).

**Hộp thoại Về Ashen Wan — 06/12/2026, nhánh `codex/about-story`:** thêm hai đoạn do người dùng viết (đã sửa chính tả): lý do làm dự án (học hỏi; được anh em kênh Discord Homelander giới thiệu game, mê Dark Souls III) và nền tảng là dự án [Index-Beast](https://github.com/vungocquy2468-design/Index-Beast) của nhóm 4 Hollows ; địa chỉ GitHub hiện nguyên văn và bấm được (mở tab mới, `rel="noopener noreferrer"`, `.about-link` cho xuống dòng ở mọi ký tự để không tràn trên điện thoại). Câu về DS3 theo người dùng: "tôi đã mê lối chơi lẫn phong cảnh của game"; "kênh Discord nào đó có tên Homelander"; Index-Beast là "dự án anh", Ashen Wan là "dự án em" lấy ý tưởng từ đó. Hộp thoại cao 765 px trên màn 949 px; màn 375 px không tràn ngang.

**Màn đăng nhập — 06/12/2026, nhánh `codex/remove-login-note`:** theo yêu cầu người dùng, bỏ dòng ghi chú dưới các nút ("không lưu email… lịch sử chỉ giữ trong bộ nhớ trang") và `aria-describedby` trỏ tới nó; thông báo lỗi đăng nhập vẫn dùng class `login-note`.

**Chế độ khách — 05/12/2026, nhánh `codex/guest-chat`:** `GUEST_CHAT_ENABLED=true` thêm lại nút "Vào với tư cách khách": chat không cần đăng nhập, dành cho máy vào bằng IP Wi-Fi/Radmin (Google/Discord không nhận redirect IP). Tắt cờ (mặc định) thì chat vẫn bắt buộc đăng nhập. [Chi tiết](admin-account-access.md#chế-độ-khách). **Hạn mức khách:** 429 của khách hiện thông báo theo lý do (hỏi nhanh quá / hết lượt của bạn / hết lượt chung), sau mỗi câu trả lời hiện "Chế độ khách: còn N lượt hỏi hôm nay" ([thiết kế](guest-quota.md)).

**Quyền chat và quản lý tài khoản — 05/12/2026, nhánh `codex/admin-account-access`:** bỏ Dùng thử, chat yêu cầu đăng nhập; chỉ admin xem danh sách tài khoản và khóa/mở quyền chat. Trạng thái lưu trong `users.chat_blocked`, kiểm lại mỗi request, không mất khi login lại. [Hợp đồng, API và kiểm chứng](admin-account-access.md). Từ codex/admin-block-guard: hàng admin không có nút khóa, khóa người dùng cần bấm Xác nhận (Hủy để thôi), mở chat làm ngay. Các đợt mô tả trước thay đổi này bên dưới là lịch sử; không tiếp tục trial/quota/thống kê hoặc mở rộng quyền quản trị cũ.

**Quyền admin — 05/12/2026:** `/me` hiện trả role do backend đối chiếu Discord ID với allowlist, bảng tài khoản hiện có tự hiển thị Quản trị viên. Đợt này không sửa frontend; tải lại trang để đọc quyền mới. [Cấu hình và thu hồi](discord-admin.md).

**Google/Discord login — 05/12/2026:** đã mở cả hai provider phía server, từng nút theo cờ /api/auth/config. App kiểm `/me`, hiển thị tên/role và đăng xuất trong Sidebar; reload giữ phiên, logout reset trang chat và hủy request. Không lưu auth token/user trong localStorage/sessionStorage. Giao diện, asset và chat khách giữ nguyên. Người dùng đã xác nhận Google và Discord thật/reload/logout; [bổ sung Discord](discord-login.md); [file và kiểm thử](google-login.md). Mục màn vào bên dưới mô tả bản thiết kế lịch sử trước tích hợp auth.

**Cập nhật provider 04/12/2026:** luồng chat hiện dùng OpenAI Responses (gpt-6-luna/low), prompt giữ nguyên và tối đa ba lượt; không còn model dự phòng nhà cung cấp cũ hoặc retry toàn câu. Xem [hợp đồng/cấu hình/log mới và kiểm chứng](openai-migration.md). Các mô tả, ảnh chụp và số đo nhà cung cấp cũ phía dưới thuộc triển khai trước lần chuyển này; không dùng làm benchmark OpenAI. Luồng dữ liệu/ảnh/kiểm nguồn không đổi.

Ảnh có nguồn (03/12/2026): web đọc metadata images trong ChatResponse/cache và tải [API media](api.md#ảnh-thực-thể-đã-duyệt). Đã khảo sát toàn bộ 24 bảng gốc, 1.450/1.582 đích có ảnh; đợt ngoài tám ô bổ sung 246/371 đích. Đợt thu ảnh không đổi UI; yêu cầu bổ sung mới đã đổi gallery sang hiện toàn bộ ảnh. Các kiểm 4→10→4 sau đây là lịch sử trước thay đổi đó. Browser Docker 1440/390px với response thật qua model giả lập kiểm 4→10→4, chỉ tải bốn ảnh ban đầu, nguồn/phóng to/bàn phím/focus, không tràn/lỗi console. Các kiểm bốn bề rộng/hai môi trường trước giữ trong báo cáo lịch sử. [Danh mục](image-catalog.md), [kiểm chứng mới](extra-image-catalog-evaluation.json), [tiến độ](../tasks/todo.md). Ảnh khu vực không phải vị trí nhặt.

`api/types.ts` định nghĩa AnswerImage; `api/chat.ts` chuẩn hóa images vắng thành [], kiểm URL cùng origin đúng ID, nguồn HTTPS Wikidot, giới hạn/kích thước/metadata và source_ids theo nguồn response. Nếu trường có mặt nhưng sai hợp đồng thì báo dữ liệu không hợp lệ như các trường chat khác; không tự đổi thành ảnh khác. HTML/ảnh bên ngoài trong Markdown vẫn bị chặn.

`components/AnswerImages.tsx` được MessageList gắn trước Thông số/Nguồn. Không có ảnh thì không tạo khối. Gallery hiện ngay toàn bộ ảnh có trong response (API tối đa 10), không có nút Xem thêm/Thu gọn. Thay đổi 03/12 đã kiểm browser production preview/Docker ở 320/390/768/1024/1440px; số đo 4→10→4 trong các báo cáo cũ là hành vi lịch sử. Ảnh gốc giữ màu, lazy-load; thumbnail cao 150px giữ chỗ và dùng object-fit: contain. Lỗi tải thay bằng chữ “Không tải được ảnh”, tắt nút phóng to ảnh đó, giữ chú thích/nguồn và đáp án. Không tự gọi lại /chat.

Theo yêu cầu ngày 02/12/2026, thẻ ảnh và dialog chỉ hiện ảnh → chú thích → Nguồn ảnh; đã bỏ dòng credit và CSS image-credit. Credit vẫn bắt buộc trong metadata/API/cache và được parser kiểm, không đổi dữ liệu nguồn. 13 test web/build đạt; browser production preview/Docker ở bốn bề rộng kiểm credit không render, caption/link đúng và phóng to/focus/xem thêm hoạt động. [Kiểm chứng](image-credit-display-evaluation.json).

Dialog native nhận focus ở nút Đóng; Enter/Space mở ảnh, Escape/nút Đóng/bấm nền ngoài đóng và trả focus về nút mở. Tab ở trong modal, nền trang inert. Kích thước co theo viewport, ảnh lớn tối đa 60dvh, nội dung dài cuộn trong dialog. Khung và màu DS3 hiện có được giữ; không thêm thư viện gallery.

## Đã triển khai

Màn hình chat React + TypeScript + Vite, tham khảo bố cục chat của Index-Beast: sidebar thu gọn, trò chuyện mới, lịch sử trong phiên, màn chào và ô nhập ở giữa khi chưa có tin nhắn. Đổi nhận diện sang Dark Souls III với nền Firelink Shrine, Darksign, màu tro tối và cam/đồng dịu. Không chuyển sang dữ liệu Elden Ring. Từ 03/12/2026 có màn vào trước chat (xem [mục riêng](#màn-vào--03122026)); Google login đã triển khai ngày 05/12 (xem cập nhật đầu trang).

- Gửi câu hỏi đến `POST /api/chat`, tối đa 4.000 ký tự. Enter gửi, Shift + Enter xuống dòng; không gửi khi đang gõ tổ hợp IME.
- Nhãn người hỏi trên mỗi tin nhắn là **Ashen One**, tên trợ lý vẫn **Ashen Wan**. Prompt hiểu vai Ashen One là nhân vật chính do người chơi điều khiển, nên câu hỏi nhận diện nhân vật chính có thêm giải thích “chính là bạn”; không thay mọi đại từ “bạn” trong phần chữ trả lời.
- Tin nhắn Ashen One dùng kiểu băng nhận vật phẩm DS3, được người dùng chấp nhận ngày 01/12/2026: hai nét ngang mảnh mờ về hai đầu, không viền dọc; nền giữa dùng `rgb(23 21 19 / var(--panel-alpha))` (60%) và mờ ra hai mép. Đây là CSS tự tái tạo theo ảnh tham khảo, không phải texture gốc của game. Chữ giữ nguyên, padding desktop 14px/30px và mobile 12px/24px. Bản CSS trước thay đổi còn được lưu ở `.taste-skill/user-banner/before-index.css`.
- Ô nhập Hỏi ASHEN WAN dùng cùng nền và ảnh góc với khung trả lời. Vì hộp thấp, viền được chia thành hai lớp trang trí trên/dưới, mỗi lớp cao 50% và mờ dần về giữa để ảnh góc không chồng đậm. Giữ cỡ hoa văn 240px (170px khi ≤540px); hai lớp bỏ qua chuột bằng `pointer-events: none`.
- Khung đang tải dùng chung hai lớp viền của ô nhập qua `.assistant-message:has(> .thinking)`, giữ icon lửa và dòng trạng thái. Khi nhận câu trả lời, khung dùng lại bốn góc hiện có trên lớp trang trí riêng.
- Khung trả lời, ô nhập và khung đang tải đang thử nền mờ dần ở cả bốn mép theo yêu cầu người dùng. `.frame-backdrop` là lớp nền riêng alpha 60%, kết hợp hai mask bằng `intersect` (24px desktop/tablet, 16px khi ≤540px); lớp này ẩn khỏi accessibility tree và không bắt chuột. Chữ và hoa văn không bị mask. Ba file trước thử nghiệm được lưu trong `.taste-skill/frame-feather/before-*` để có thể hoàn tác khi được yêu cầu.
- Bản dịch lời thoại Fire Keeper tự xưng **“tôi”** / “của tôi”, gọi Ashen One là **“người”** / “của người”; không dùng “ta”/“ngươi”. Quy ước áp dụng cho phần chữ AI và `text_vi` mới; nguồn tham khảo giữ bản gốc. Không thay từ hàng loạt ở frontend; backend hướng dẫn model trong lượt trả lời hiện có. Payload runtime đã kiểm bằng transport giả lập, chưa đánh giá lại nhà cung cấp cũ thật cho mọi lời thoại.
- Hiển thị câu trả lời Markdown, danh sách và bảng. HTML không được thực thi; ảnh do câu trả lời đề xuất chỉ hiện mô tả, không tự tải ảnh bên ngoài.
- Bấm `[n]` mở SourceDialog cho đúng source.id của lượt đó, có số nguồn/tên đối tượng/text gốc/link HTTP/HTTPS. Hộp không có ×; bấm ra ngoài hoặc Escape để đóng, Tab/Shift+Tab ở trong hộp và đóng xong focus về số vừa bấm. Khối Nguồn tham khảo thu gọn đã bỏ; Trích nội dung vẫn dùng details/summary và đóng/mở bằng chuột/Enter/Space. Không gửi thêm /api/chat khi mở hộp.
- Tiêu đề Trích nội dung dùng ánh vàng DS3 qua `.source-section-toggle` khi rê chuột/focus; chế độ giảm chuyển động giữ quầng sáng tĩnh. Danh sách nguồn cũ không còn render trong MessageList.
- Thứ tự sau câu trả lời AI: Ảnh minh họa (nếu có) → Thông số (nếu có) → **Trích nội dung**. Khung ghép `sources[].text_vi` theo thứ tự nguồn, cách nhau một dòng trống; đây là bản dịch toàn bộ văn bản nguồn hiển thị, không chứa câu trả lời AI. Nguồn gốc mở riêng qua [n] trong hộp SourceDialog. Không có nguồn thì không hiện khung; thiếu bản dịch thì báo rõ nguồn nào chưa có, không giả lập bản dịch bằng tiếng Anh. Backend cũ có thể không có `text_vi`. nhà cung cấp cũ dịch ngay trong lượt `final_answer`, giữ trần 3 lượt; trình duyệt chờ tối đa 500 giây và vẫn hỗ trợ hủy yêu cầu.
- Backend đổi mã nguồn dài trong ký hiệu trích dẫn thành `[1]`, `[2]` trước khi gửi câu trả lời mới; mã chưa được xác minh bị bỏ. Những câu đã có trong bộ nhớ trang không tự được xử lý lại: gửi lại câu hỏi để nhận phần chữ mới.
- Có trạng thái đang suy nghĩ, thiếu bằng chứng, cần làm rõ, lỗi và nút thử lại. Frontend không tự gửi lại cả câu hỏi. Retry lỗi tạm thời chạy ở transport backend trong cùng lượt (một lần dùng chung giữa hai model); trình duyệt chờ tối đa 500 giây để đủ cửa sổ 3 lượt × 150 giây và tra cứu, vẫn hủy được. Cả hai model hết quota thì báo lỗi.
- **Dừng chờ** hủy request phía trình duyệt; không đảm bảo tác vụ đang chạy trên backend đã dừng.
- Sidebar có lịch sử trong bộ nhớ của trang. Tải lại hoặc đóng trang sẽ mất lịch sử; chưa lưu database/localStorage, chưa đồng bộ tài khoản.
- Mỗi request gửi câu hiện tại kèm tối đa **2 lượt trước đã có trả lời** của cuộc trò chuyện đang mở (`history`), nên hỏi tiếp kiểu "Tìm nó ở đâu?" được hiểu theo câu trước. Đổi chủ đề thì nên nêu rõ tên. Cách backend dùng `history`: [API](api.md#hỏi-đáp-có-nguồn-agent).
- Mỗi request gửi header `X-Visitor-Id`: mã ngẫu nhiên 6 ký tự cho mỗi trình duyệt (lưu localStorage), để log backend phân biệt khách và, khi `GUEST_CLIENT_KEY=visitor`, đếm [hạn mức khách](guest-quota.md); không chứa thông tin cá nhân.
- Mở được qua IP (LAN/Radmin VPN), không chỉ `localhost`: mã cuộc trò chuyện dùng `crypto.getRandomValues()` khi trình duyệt không có `crypto.randomUUID()` (hàm này chỉ có trên localhost/HTTPS).
- Responsive; menu màn nhỏ khóa tương tác vùng chat khi mở, hỗ trợ Tab/Escape và trả focus về nút mở menu.
- Khám phá ở thanh bên có 8 nhóm câu hỏi mẫu. Ngày 02/12/2026 bổ sung 3 câu hỏi vị trí/cách lấy hoặc mở khóa cho mỗi nhóm, giữ toàn bộ câu cũ: Vũ khí/Boss có 7 câu mỗi nhóm, các nhóm còn lại có 6 câu (tổng 50). Vật phẩm có câu hỏi vị trí bốn Coal, tất cả Estus Shard và tất cả Undead Bone Shard. Bấm câu hỏi vẫn gửi nguyên nội dung theo luồng chat hiện có; danh sách dài cuộn trong phần giữa thanh bên.

Backend hiện trả JSON hoàn chỉnh, nên frontend không giả lập streaming, phần trăm tiến độ hay quá trình suy luận. Web dùng chung backend, PostgreSQL và Qdrant; không tạo hệ thống RAG riêng.

## Chạy bằng Docker — cách dùng chính

Đã nạp dữ liệu và tạo vector theo [README](../README.md), tại **gốc dự án** chạy:

```powershell
make dev
```

Mở **http://localhost:25173**. Lệnh bật hạ tầng, build/bật backend CPU và web; không chạy ingest/index; in địa chỉ các cổng rồi theo dõi lượt gọi API (Ctrl+C chỉ thoát xem log). Node và thư viện frontend nằm trong image, không cần `.venv` hoặc `node_modules` trên host cho cách chạy này.

Cho máy khác trong LAN/Radmin VPN vào: đặt `WEB_BIND=0.0.0.0` trong `.env` rồi chạy lại `make dev`; lệnh in sẵn địa chỉ cho máy khác. Máy vào bằng IP không đăng nhập Google/Discord được (chỉ nhận redirect localhost/HTTPS); đặt `GUEST_CHAT_ENABLED=true` để họ bấm "Vào với tư cách khách" và chat. Chỉ web được mở, backend và database vẫn chỉ ở localhost. Khách bị giới hạn lượt hỏi theo [hạn mức khách](guest-quota.md); chi tiết ở [vận hành](operations.md).

```powershell
make stop-web
```

Chỉ dừng web; backend và dữ liệu vẫn giữ. Bật lại bằng `make dev`. Dùng `make stop` để dừng cả dự án. Xem log bằng `make logs-web`.

| Thành phần | Cổng host | Cổng container |
| --- | ---: | ---: |
| Web | 25173 | 15173 |
| Backend | 28000 | 18000 |

Compose cho web chuyển tiếp `/api` đến `http://backend:18000`. Trình duyệt gọi cùng origin của web; không cần thêm CORS hoặc đưa nhà cung cấp cũ key vào frontend. Healthcheck web chỉ kiểm tra trang HTML, không gọi nhà cung cấp cũ hay database.

## Phát triển bằng npm trên máy

Đường chạy này dành cho lúc sửa giao diện. Dùng Node đáp ứng `web/package.json` (từ 24.22.2 đến dưới 25). Backend chạy qua Docker như hiện tại.

Tại gốc dự án:

```powershell
make backend
cd web
npm install
npm run dev
```

Mở **http://localhost:15173**. Giữ terminal này chạy; Ctrl+C dừng Vite. Proxy Vite chuyển `/api` đến `http://127.0.0.1:28000`; đường này khác cổng web Docker. Không cần kích hoạt `.venv` để chạy npm.

`node_modules/` do npm tạo, đã bị Git bỏ qua. `package-lock.json` được giữ để ghi phiên bản dependency; Docker dùng `npm ci` từ lockfile. Không cài lại thư viện sau mỗi lần sửa TSX/CSS. Vite trên host tự cập nhật; chạy bằng Docker thì dùng lại `make dev` sau khi sửa để cập nhật image.

## Đọc file theo import và hàm gọi

Đường dẫn trong cây tính từ `web/`. Bắt đầu ở đầu cây, đọc file con rồi quay lại xem hàm được dùng ở file cha.

```text
index.html                                      ← HTML, favicon PNG và nạp main.tsx
└── src/main.tsx                                ← createRoot(...).render(<App />)
    ├── src/styles/index.css                    ← Màu, font, nền và responsive
    └── src/App.tsx                             ← Chưa vào trong phiên thì render LoginPage, rồi ChatPage
        ├── src/pages/LoginPage.tsx              ← Màn vào: Google/Discord OAuth, Dùng thử, trailer (styles/login.css)
        │   └── src/components/LoginBackdrop.tsx ← Nền cả trang: ảnh tĩnh + canvas vẽ đốm lửa, đốm li ti, nến, ánh sáng ở tay
        └── src/pages/ChatPage.tsx               ← Ghép sidebar, vùng chat, ô nhập và hộp giới thiệu
            ├── src/hooks/useChat.ts             ← Giữ cuộc trò chuyện và request đang chạy; newId() tạo mã
            │   ├── src/api/chat.ts              ← askQuestion(query, {signal, history}), chatHistory(), kiểm tra JSON
            │   │   ├── src/api/client.ts        ← apiRequest(), header X-Visitor-Id, timeout (api/abort.ts), ánh xạ lỗi HTTP
            │   │   └── src/api/types.ts         ← Hợp đồng ChatResponse/Source/StatRow/HistoryTurn
            │   └── src/api/types.ts             ← Conversation/Turn cho trạng thái giao diện
            ├── src/components/Sidebar.tsx       ← Chọn cuộc trò chuyện hoặc tạo mới
            ├── src/components/BrandWearFilter.tsx ← Filter SVG #brand-wear làm sờn wordmark, dùng ở màn vào và màn chat
            ├── src/components/MessageInput.tsx  ← Nhập câu, gửi hoặc dừng chờ
            └── src/components/MessageList.tsx   ← Câu hỏi, đáp án, trạng thái
                ├── src/components/AnswerBody.tsx← Markdown câu trả lời + nút trích dẫn [n]; chunk tải lười, có memo
                │   └── src/components/SourceDialog.tsx← Hộp nguồn theo số, bấm ngoài/Escape đóng, giữ focus
                ├── src/components/StatTable.tsx ← Bảng chỉ số (stats) đọc từ database, nhóm theo loại, mỗi dòng có nguồn
                ├── src/components/SourceContent.tsx← Khung Trích nội dung gộp bản dịch text_vi của các nguồn
                └── src/api/client.ts           ← safeSourceUrl() chặn URL chạy script
```

Luồng gửi một câu:

```text
MessageInput.submit() hoặc bấm gợi ý
└── ChatPage.send(value)
    └── useChat.send(question)
        ├── chatHistory(turns, retryId) lấy tối đa 2 lượt trước đã có trả lời
        ├── Thêm Turn pending=true, khóa gửi trùng
        └── askQuestion(question, { signal, history })
            └── apiRequest('/chat', ...)            ← kèm header X-Visitor-Id
                └── POST /api/chat { "query": "...", "history": [...] }  (bỏ history khi rỗng)
                    └── Nhận JSON → cập nhật đúng Turn → MessageList/SourceList render lại
```

`MessageInput` chỉ gọi `onSend`; `useChat` quản lý request bằng `AbortController`. `stop()` abort tín hiệu, rồi nhánh catch ghi “Đã dừng chờ”. Retry dùng lại ID của lượt lỗi để không nhân đôi câu hỏi. Không đổi cuộc trò chuyện khi một request còn đang chạy.

**Bảng chỉ số (B6, 30/11/2026).** Response có thêm `stats` (xem [api.md](api.md)). `isChatResponse()` chấp nhận `mode="agentic"` và kiểm tra mọi giá trị trong `stats` là chuỗi; backend cũ không có `stats` thì coi là rỗng. `StatTable` nhóm dòng theo `table` (vũ khí, khiên, giáp… có cột khác nhau). Cột đầu là tên kèm infusion và cấp (`Claymore Heavy +10`; infusion Physical bị ẩn), cột cuối là link nguồn qua `safeSourceUrl()`, ô thiếu giá trị hiện `–`. Bảng nằm giữa câu trả lời và danh sách nguồn.

**Agent (Phần C, 01/12/2026).** Backend dùng agent nhà cung cấp cũ tự chọn công cụ; `mode=agentic`, `stats` là các dòng agent chọn. Response có `requests` (lượt agent), `steps`, cùng `http_requests` và `cache_hit`; web chưa hiển thị các trường đo này và `isChatResponse()` bỏ qua trường bổ sung, nên không cần sửa frontend. Cache hit giữ đáp án/nguồn/bản dịch và có bộ đếm 0; khác history sẽ có khóa khác. Khi chờ backend, dòng "Đang nhen lửa...." vẫn hiện. Xem [cache và đo hiệu năng](chat-performance.md).

## Ảnh và font

| File | Vai trò và nguồn |
| --- | --- |
| `web/public/darksign.png` | PNG Darksign đã sưu tầm trong `suu-tap/dark-souls-iii-icons/00_items/`; dùng cho favicon và dấu nhận diện. Giữ nguyên dữ liệu PNG và độ trong suốt. Nguồn bộ icon: [bài chia sẻ](https://www.reddit.com/r/darksouls3/comments/1ucuys6/highres_ds3_item_icon_archive/). |
| `web/public/images/firelink-shrine.jpg` | Screenshot Firelink Shrine do người dùng cung cấp ngày 29/11/2026 (PNG gốc 1324×746, 1.3 MB, SHA-256 `3839E21E…9965`). Từ 30/11/2026 nén sang JPEG chất lượng 86 (152 KB, SHA-256 `ed7f89ff56c87c9b4264b87fd8f8d7bbb64ce61bf0951b3cc4af07236c44c93d`) vì nằm dưới lớp phủ tối, không thấy khác biệt; PNG gốc còn trong lịch sử Git. |
| `web/public/fonts/noto-serif-regular.ttf` | Noto Serif regular từ Google Fonts, có chữ tiếng Việt. |
| `web/public/fonts/noto-serif-semibold.ttf` | Noto Serif semibold từ Google Fonts. |
| `web/public/fonts/OFL.txt` | Bản quyền và giấy phép SIL Open Font License của Noto Serif. |
| `web/public/fonts/cinzel/cinzel-variable.ttf` | Cinzel variable (400–900) từ [google/fonts](https://github.com/google/fonts/tree/main/ofl/cinzel), tải ngày 29/11/2026; chỉ dùng cho wordmark ASHEN WAN ở sidebar và màn vào (kèm filter SVG `#brand-wear` trong `BrandWearFilter.tsx` và đường kẻ ngang). Cinzel chỉ có chữ hoa (chữ thường hiển thị dạng small caps), nên không dùng cho nội dung. |
| `web/public/fonts/cinzel/OFL.txt` | Giấy phép SIL Open Font License của Cinzel. |
| `web/public/ui/ds3/icons/*.png` | Icon vật phẩm 128px (bản cắt) cho menu, Khám phá, thẻ gợi ý, nguồn và lịch sử; gọi qua `icon('tên')` trong `src/ui/icons.ts`. `white-sign-soapstone` cho Trò chuyện mới, `great-swamp-pyromancy-tome` cho Về dự án. |
| `web/public/ui/ds3/menu-frame/corner-{tl,tr,bl,br}.png` | Khung menu DS3 (30/11/2026) cho khung câu trả lời, hộp Về dự án và (từ 01/12/2026) ô nhập Hỏi ASHEN WAN, qua lớp `.menu-frame`. Ô nhập không vẽ viền khi focus (từ 01/12/2026, theo yêu cầu chỉ thấy họa tiết khung); con trỏ trong ô là dấu hiệu đang nhập. Từ 01/12/2026 nền khung là `rgb(23 21 19 / var(--panel-alpha))` (60%), cùng độ trong suốt với thẻ gợi ý. Bốn góc 320×320 cắt từ ảnh khung menu cộng đồng, nền chuyển trong suốt; mỗi góc mang sẵn đoạn viền mờ dần nên được ghim vào 4 góc bằng background nhiều lớp, không kéo giãn. Cỡ mỗi góc là `--frame-size` (240px, 170px khi ≤540px). Nguồn và SHA-256 trong README của bộ asset. |
| `web/public/ui/ds3/bonfire.png` | Đống lửa ở góc màn hình load map DS3, tách nền đen từ ảnh chụp do người dùng cung cấp ngày 01/12/2026 thành PNG trong suốt (116×81); icon ở dòng "Đang nhen lửa...." (thay ember), hiện 64×45, lửa bập bùng bằng `brightness` + `drop-shadow`. Chi tiết trong `web/public/ui/ds3/README.md`. |
| `web/public/ui/ds3/button-idle.svg`, `button-selected.svg` | Nền/viền nút gợi ý và Gửi/Dừng chờ; bản selected dùng khi hover/focus. |
| `web/public/ui/ds3/separator.svg` | Đường phân cách ở chân sidebar và phần nguồn tham khảo. |

Tám asset bổ sung được sao chép nguyên file từ `suu-tap/`; bảng nguồn và SHA-256 nằm trong [README của bộ asset web](../web/public/ui/ds3/README.md). PNG Darksign đã được sao chép từ bộ sưu tầm ở bước frontend trước. Chỉ đưa các asset thực dùng vào web, không chép toàn bộ kho ảnh. SVG tái tạo được ghi rõ nguồn gốc, không trình bày như texture gốc của game.

**Fire Keeper trong ảnh nền (01/12/2026).** Cô ngồi ở khoảng (1000, 315) trên ảnh gốc 1324×746, tức ~73% ngang, ~42% dọc của khung chat ở 1440×900, đúng chỗ ô nhập từng che. Đã: dời tâm sáng của lớp che (`.chat-panel::before`) về 73% 40% và làm nhạt (màn chào 8% → 80% ở rìa; khi đang trò chuyện 35% → 85%); đặt cụm ô nhập + thẻ gợi ý ở màn chào thấp hơn giữa (`.welcome { margin: auto auto 13vh }` trên desktop, sát đáy khi ≤900px); mép trên ô nhập gần ngang chân Fire Keeper: cách 9px ở 1920×950, chồng 12px lên chân (khung trong suốt) ở 1440×900; ≤900px đặt `background-position: 80% center`; ≤540px (điện thoại) theo mẫu người dùng: ảnh căn giữa (vòm cổng và đống lửa ở trung tâm), tâm sáng lớp che về 50% 40%, không cần thấy Fire Keeper. Đã xem ở 1440, 768 và 375px; Taste Skill lint và inspector vẫn 0 FAIL, 0 WARN.

Ảnh chỉ nằm trên nền `.chat-panel`, không trải dưới sidebar. `background-size: cover` giữ tỷ lệ, chấp nhận cắt mép khi khung hẹp; không kéo giãn ảnh. Lớp phủ tối phẳng giúp giữ chữ dễ đọc. Không đổi ảnh game hoặc thay bằng ảnh AI. Tài nguyên được đóng gói cùng web, không cần thư mục `suu-tap/` trên máy người clone.

Ảnh game thuộc FromSoftware/Bandai Namco; không coi đây là tài nguyên có giấy phép mở. Font dùng [Noto Serif](https://fonts.google.com/noto/specimen/Noto+Serif) và [Cinzel](https://fonts.google.com/specimen/Cinzel) (riêng wordmark), đều giữ [OFL](https://github.com/google/fonts/blob/main/ofl/notoserif/OFL.txt); không lấy font cộng đồng chưa rõ giấy phép hoặc font riêng của Index-Beast.

## Kiểm tra

### Áp dụng Taste Skill

Đã sử dụng `design-taste-frontend` (Taste Skill), luồng **app screen**: đọc reference, xem ảnh thật, kiểm tra layout/state, chạy inspector rồi xem screenshot desktop/tablet/mobile. Bố cục và palette theo yêu cầu tham khảo Index-Beast + menu Dark Souls III, không đổi sang một theme rút ngẫu nhiên. Đặc trưng riêng là Darksign, nền Firelink Shrine và khung/nút/ảnh vật phẩm lấy từ kho sưu tầm.

Ngoại lệ có chủ đích với bộ quy tắc giao diện tối giản: giữ texture khung, thanh cam và nền nút SVG để thể hiện menu Dark Souls III. Các hiệu ứng nằm trong asset tham khảo, không thêm animation/glow toàn trang. Chữ Việt dùng Noto Serif có giấy phép, còn ảnh và asset trang trí được giữ tỷ lệ, góc khung dùng border-image.

**Lượt áp dụng lại ngày 01/12/2026** (skill ở `C:\Users\Riley\.codex\skills\design-taste-frontend`, luồng app screen, chạy trên bản build production qua `vite preview` cổng 4173, cấu hình `web-preview` trong `.claude/launch.json`):

| Đo | Trước | Sau |
| --- | --- | --- |
| `lint.mjs --app` | 7 FAIL, 17 WARN | 0 FAIL, 0 WARN |
| `inspect.mjs --app` (1440/768/390) | 4 FAIL, 2 WARN | 0 FAIL, 0 WARN |

Đã sửa: thanh bên bỏ gradient và làm mờ nền (glass), thành nền phẳng 92%; bỏ `text-shadow` (quầng chữ) ở ô nhập, ghi chú và logo; bỏ bóng đổ của ô nhập, khung câu trả lời, tin nhắn người dùng, viền bóng trong của ô Khám phá và drop-shadow của icon; tin nhắn người dùng nền phẳng; nhãn nhỏ viết hoa giãn chữ ("Khám phá", "Trong phiên này", "Bạn", "Thông số", "Nguồn tham khảo", nhãn thẻ gợi ý) thành chữ thường 12–13px; h1 24px; ghi chú dưới ô nhập ngắt dòng cân đối (`text-wrap: balance`). Bảng Thông số: bỏ dải nền tiêu đề, cột số căn phải với chữ số đều.

Giữ có chủ đích, đánh dấu `taste-skill-ignore` kèm lý do: đường kẻ đứt của logo ASHEN WAN (thương hiệu), ánh vàng nhấp nháy khi chọn mục (hiệu ứng chọn của menu DS3, người dùng yêu cầu), lớp che tối trung tính trên ảnh nền (scrim, skill cho phép), `padStart` trong mã khách (mã hex, không phải đánh số). Khung menu và ảnh game là ngoại lệ phong cách DS3 như trên.

Giới hạn: inspector chỉ đo màn hình chào; phần hội thoại (câu trả lời, bảng, nguồn) được xem bằng mẫu chèn tạm trong trình duyệt, không gọi nhà cung cấp cũ. Screenshot trước/sau ở `.taste-skill/before` và `.taste-skill/after` (không đưa lên Git).

Trong `web/`:

```powershell
npm test
npm run build
```

`npm test` dùng test runner có sẵn của Node (9 test): gửi đúng payload, phân biệt hỏi lại, lỗi quota không tự retry, dữ liệu sai định dạng, hủy request, URL nguồn, nhận `stats` và `mode="agentic"` (stats sai kiểu thì báo lỗi), backend cũ không có `stats` vẫn dùng được.

Xem thử trong Browser của Claude Code qua [.claude/launch.json](../.claude/launch.json): `web` (Vite dev, cổng 15173), `web-preview` (bản build, cổng 4173) và `web-alt` (Vite dev, cổng 15174, dùng khi cổng 15173 đang bận). Build gồm TypeScript check và Vite bundle. Không thêm framework kiểm thử frontend khác.

Kiểm tra trình duyệt được thực hiện bằng Chrome headless với profile riêng, dùng response giả chỉ trong phiên kiểm tra để thử loading, retry, cancel, hỏi lại, mở trích dẫn và chặn HTML/script; không đưa câu trả lời giả vào ứng dụng. Có kiểm tra giao diện ở 1440, 768, 390 và 320px. Bố cục theo reference Index-Beast và ảnh menu Dark Souls III; ngoại lệ thiết kế có chủ đích là ảnh game thật và chữ trắng ngà trên nền tối.

Kết quả ngày 29/11/2026: 6 test API đạt; 8 nhóm tương tác Chrome đạt, không lỗi JavaScript hoặc tràn ngang tại các kích thước đã thử. Inspector trên bản build static đạt 0 FAIL; còn 1 WARN về màu chữ ngà, được giữ theo phong cách Dark Souls III. Lệnh chạy Docker đã build và bật web/backend thành công, in `Web: http://localhost:25173`. Sau đó tác vụ được đổi tên thành `make dev`; kiểm tra `make -n dev` xác nhận chuỗi lệnh Docker giữ nguyên. Thử từ giao diện Docker qua `/api/chat` thật: HTTP 200, câu “Claymore Heavy +10 có sát thương vật lý bao nhiêu?” trả **255** và **1 nguồn**, không lỗi console. Đây là smoke test kết nối, không phải đánh giá toàn bộ chất lượng RAG.

Đã kiểm tra riêng Shift + Enter xuống dòng, Enter trong lúc IME không gửi câu hỏi, Tab/Shift + Tab giữ focus trong menu mobile. Các phép thử bàn phím này chặn request API bằng response giả, không gọi thêm nhà cung cấp cũ. Các dev server host dùng để thử và xem reference đã dừng; web Docker vẫn chạy ở cổng 25173.

Web Docker hiện dùng Vite development server cho chạy local. `npm run build` tạo bản static ở `web/dist`; chưa thiết lập hosting production; Google login localhost đã triển khai (xem cập nhật đầu trang).

## Tối ưu frontend (30/11/2026)

| Việc | Trước → sau |
| --- | --- |
| Ảnh nền Firelink Shrine PNG → JPEG q86 | 1.3 MB → 152 KB |
| Xóa 7 asset không còn dùng (`panel-frame.svg`, `ornament-corner.svg`, `item-banner.svg`, `keycap.svg`, `selection-strip.svg`, hai PNG 512px cũ ở `ui/ds3/`) | −340 KB |
| Tách Markdown (`react-markdown` + `remark-gfm`) sang `AnswerBody.tsx`, tải lười bằng `lazy` | JS lúc mở trang 408 KB → 245 KB (gzip 127 → 77 KB); chunk Markdown 166 KB bắt đầu tải khi có lượt hỏi đầu tiên, trong lúc chờ backend |
| `AnswerBody` bọc `memo` | Gõ phím không còn phân tích lại Markdown của mọi câu trả lời |
| Gọn code: hằng `SMALL_SCREEN` thay 3 chuỗi media query; icon qua `icon()` thay đường dẫn viết cứng; `groupByTable` không chép mảng mỗi dòng; gộp CSS trùng (`.ai-note`, tiêu đề `.stats`/`.sources`) | Không đổi giao diện |

Chưa làm: font Noto Serif vẫn là TTF (2 × 444 KB). Chuyển sang WOFF2 cần tải công cụ hoặc file mới, nên chờ người dùng đồng ý.

## File đã thay đổi và thứ tự nên đọc

1. `README.md` → `docs/makefile.md` → tài liệu này: cách mở/dừng web và giới hạn hiện tại.
2. `web/index.html` → `src/main.tsx` → `src/App.tsx` → `src/pages/ChatPage.tsx`: điểm bắt đầu và ghép màn hình.
3. `src/hooks/useChat.ts` → `src/api/chat.ts` → `src/api/client.ts` → `src/api/types.ts`: request, trạng thái và hợp đồng dữ liệu.
4. `src/components/Sidebar.tsx`, `MessageInput.tsx`, `MessageList.tsx`, `AnswerBody.tsx`, `SourceDialog.tsx`, `StatTable.tsx`, `SourceContent.tsx` → `src/styles/index.css`: thành phần và cách hiển thị.
5. `web/tests/api.test.ts`: các trường hợp kiểm tra lớp API. `web/package.json`, `package-lock.json`, `vite.config.ts`, `Dockerfile`, `Makefile`, `docker-compose.yml`: thư viện và cách chạy.
6. `web/public/darksign.png`, `images/firelink-shrine.jpg`, hai font và `fonts/OFL.txt`: tài nguyên thực dùng.
7. `docs/code-guide.md`, `docs/operations.md`, `docs/learning-notes.md`, `docs/decisions.md`: cập nhật liên kết, tiến độ và quyết định.

Lượt bổ sung asset từ `suu-tap/`: thêm `web/public/ui/ds3/` (8 ảnh/SVG + README nguồn); sửa `Sidebar.tsx`, `MessageInput.tsx`, `ChatPage.tsx`, `index.css`, tài liệu này và `docs/decisions.md`. Đọc bảng Ảnh và font trước, rồi xem CSS và các component dùng chúng.

Kiểm tra lại sau lượt bổ sung này: SHA-256 của 8 file sao chép đều khớp; build và 6 test API đạt; 8 nhóm tương tác Chrome đạt. Taste Skill Inspector trên bản build mới tại 1440/768/390px báo 0 FAIL, còn cảnh báo màu chữ ngà đã giải thích ở trên. Đã xem lại screenshot ba kích thước và kiểm tra không tràn ngang ở 320px; web Docker đã được build và cập nhật asset mới. Không gọi thêm nhà cung cấp cũ cho các phép thử giao diện này.

Các đường dẫn `src/` và `public/` trong mục này tính từ `web/`. Code Python backend và dự án Index-Beast không được sửa trong bước frontend này.

## Hộp nguồn khi bấm trích dẫn — 03/12/2026

AnswerBody giữ nguồn đang chọn trong phạm vi mỗi lượt. CitedText chỉ biến [n] thành button khi sources của chính lượt đó có id tương ứng, không dùng vị trí mảng hoặc tên đối tượng. Hỗ trợ trong đoạn văn/danh sách/heading, chữ đậm/nghiêng/gạch và bảng; ký hiệu không có nguồn hoặc ở inline code vẫn là chữ. Sau cập nhật cùng ngày theo yêu cầu, SourceList không còn gắn trong MessageList; SourceContent vẫn hiển thị bản dịch.

SourceDialog dùng dialog.showModal, tiêu đề “Nguồn tham khảo [n]”, icon/tên đối tượng, text gốc đã có và safeSourceUrl cho link. Bấm ra ngoài hoặc Escape để đóng, không có nút ×; focus đầu ở tiêu đề, có hướng dẫn ẩn cho trình đọc màn hình, vòng Tab/Shift+Tab và trả focus. Nội dung dài cuộn bên trong, tiêu đề vẫn thấy được; dialog co theo màn hình và nằm giữa. Tham chiếu hành vi [WAI-ARIA modal dialog](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/).

MarkdownAnswer là component memo tách riêng để mở/đóng hộp không dựng lại nút đang focus hoặc phân tích lại câu trả lời. Dialog là sibling của .answer-body để quy tắc margin first/last-child của Markdown không làm lệch tâm hộp. Source.text được render như chuỗi, không HTML; URL ngoài HTTP/HTTPS không tạo link. Dữ liệu nguồn/citation/ảnh/backend/cache và trần ba lượt nhà cung cấp cũ không thay đổi; mở hộp không gửi request chat.

Kiểm phiên bản đầu (trước yêu cầu bỏ ×) bằng browser: trước thay đổi bấm [1] không có modal; kiểm sau đã bắt/sửa lỗi trả focus, vòng Tab và căn giữa. Bản cuối 13 test web/0 skip và TypeScript/build đạt; production preview/Docker ở 320/390/768/1440px kiểm [1]/[2], bold/table, nhiều lượt cùng có [1], mã [99]/inline code, URL lỗi, ×/Escape/Enter/Tab/Shift+Tab/focus, không tràn/lỗi console. Kiểm thêm source 8.000 ký tự ở 320px trên hai môi trường: đoạn trích cuộn được, hộp/nút đóng trong viewport. Fixture chat, 0 Google HTTP. Web Docker đã cập nhật; chưa commit. [Báo cáo](citation-dialog-evaluation.json).

### Cập nhật: bấm ngoài để đóng, bỏ danh sách nguồn — 03/12/2026

Theo hai ảnh người dùng: bỏ × trong SourceDialog và bỏ hàng Nguồn tham khảo thu gọn ở cuối câu trả lời vì đã đọc nguồn qua [n]. MessageList bỏ import/render SourceList, giữ Trích nội dung và gallery. SourceList.tsx cũ còn trong repository nhưng không nằm trong cây render/bundle đang dùng.

SourceDialog chỉ đóng bởi thao tác pointer bắt đầu và kết thúc ngoài bounds hộp, hoặc Escape. Bấm trong hộp/viền/padding và kéo chọn chữ từ trong ra ngoài không đóng nhầm. Focus đầu đặt ở h3 tabindex=-1; sr-only hướng dẫn cách đóng. Vòng Tab bao gồm phần trích và link nguồn, xử lý cả Shift+Tab từ tiêu đề và nguồn không có URL hợp lệ; khi đóng trả focus về [n].

Browser red trước sửa còn nút ×. Sau sửa 13 test web/0 skip và TypeScript/build đạt; production preview/Docker bốn bề rộng kiểm không ×/không danh sách nguồn, Trích nội dung còn, bấm ngoài đóng, bấm/kéo trong không đóng, Escape/Enter/Tab/Shift+Tab/focus, nguồn id giống nhau ở nhiều lượt, nguồn 8.000 ký tự và URL lỗi; không tràn/console. 0 Google HTTP, web Docker đã cập nhật, chưa commit. [Kiểm chứng](citation-outside-evaluation.json).

### Hiện toàn bộ ảnh — 03/12/2026

Theo yêu cầu người dùng, AnswerImages bỏ expanded/setExpanded, slice(0,4) và nút image-more; CSS của nút bị xóa. Map toàn bộ images, giữ nguồn/caption/ẩn credit, lazy loading và phóng to/đóng/focus. Trước sửa browser báo 4≠10 đúng dự kiến; sau sửa 13 test web/0 skip và TypeScript/build đạt. Production preview/Docker kiểm năm bề rộng 320/390/768/1024/1440, đủ 6 và 10 thẻ ngay từ đầu, không nút toggle/tràn/console, nguồn/phóng to/Escape/Enter/focus đúng; không ảnh thì không gallery. 0 Google HTTP, web Docker đã nạp lại, chưa commit. [Bằng chứng](all-answer-images-evaluation.json).

## Màn vào — 03/12/2026

Nhánh `feature/login-bonfire`. Người dùng muốn màn đăng nhập giống Index-Beast nhưng gọn hơn. Hiệu ứng “ĐÃ THẮP LỬA” trong khung chat đã làm rồi bỏ theo yêu cầu người dùng (xem decisions.md 03/12/2026).

- `App.tsx`: chưa có `sessionStorage['ashen-wan:entered']` thì hiện `LoginPage`; bấm Dùng thử thì ghi khóa và vào `ChatPage`. Tải lại trong phiên đi thẳng vào chat.
- `LoginPage.tsx` + `styles/login.css`: menu trên áo choàng Fire Keeper, trailer giữa thân Ashen One (44vw), đặc, mép mờ rộng trộn vào nền, trên nền động (từ 04/12; trước đó hai cột, menu trái, video phải). `object-fit: contain` để hiện đủ khung hình trailer, không cắt; dưới 900px trailer nằm dưới menu. Google/Discord `disabled`, ghi “sắp có” vì chưa có backend đăng nhập. Ba hàng menu dùng chung class `.menu-row` với thanh bên chat nên có cùng quầng vàng nhấp nháy khi trỏ/focus (nút khóa không sáng); không tự focus nút Dùng thử để trang mở ra không có mục nào sáng sẵn, giống màn chat. Ba icon menu là SVG nội tuyến **chỉ một màu trắng ngà** (`currentColor`, 22px, mờ .45 khi khóa) theo yêu cầu người dùng: logo Google/Discord dạng một màu (ngoại lệ của quy tắc asset chỉ lấy từ DS3 vì là nút nhận diện nhà cung cấp đăng nhập), Dùng thử là ngọn lửa tự vẽ; không dùng màu hãng hay icon vật phẩm DS3 có màu. Video đọc `/videos/login.webm` rồi `/videos/login.mp4`, poster và dự phòng là `images/firelink-shrine.jpg`; dừng khi tab ẩn hoặc bật giảm chuyển động.
- Video: trailer phát hành DS3 (YouTube cWBwFhUv1-8) đoạn 00:07–02:40. Video bị giới hạn tuổi nên không nhúng được; người dùng tự tải file gốc, cắt và nén bằng ffmpeg 9.1 (cài qua winget) thành `login.webm` 17 MB và `login.mp4` 19 MB, 720p, **giữ tiếng** theo yêu cầu. Hai file giữ trên máy, không đưa vào git; lệnh tạo lại và nguồn ở [videos/README.md](../web/public/videos/README.md). Mặc định có tiếng: trang thử phát có tiếng; trình duyệt chặn (khách chưa thao tác gì) thì phát không tiếng và tự mở tiếng ở lần bấm/chạm/gõ phím đầu tiên trên trang. Nút loa ở góc dưới phải video (`.login-sound`) cho khách tự tắt/bật; lần chạm đầu rơi vào chính nút này thì chỉ nút xử lý, không mở rồi tắt ngay. Ảnh dự phòng thì không hiện nút. Phụ đề: `login.en.vtt` (tiếng Anh gốc, chỉ lời Fire Keeper, bỏ lời bài hát nền) gắn bằng `<track default>`, kiểu chữ qua `video::cue`, đặt `line:84%` cho chữ nằm trên dải mờ cạnh dưới; khung video không viền, bốn cạnh mờ dần vào nền bằng `mask` (giao hai gradient), nút loa lùi vào trong 8%/10%; video là phần chính: cột menu cố định 260–340px (hàng 46px, chữ 15px, icon 18px), video chiếm phần còn lại tới 1800px, cao tối đa `100dvh - 120px` (màn 1920×950 đo được khung 1388×781); cột trái không có tiêu đề/lời giới thiệu hiển thị (chỉ `h1.sr-only` cho trình đọc màn hình), vào thẳng menu; logo góc trái dùng cùng `.wordmark` và `BrandWearFilter` với thanh bên chat, cùng vị trí (hàng 64px, cách mép 18px, vòng cao 44px/40px ở màn hẹp); chép bằng bộ lọc `whisper` của ffmpeg (mô hình whisper.cpp `ggml-small.en`, giữ ngoài repo) rồi sửa tay. Đầu đoạn có logo FromSoftware như trailer gốc.
- Nền động cả trang (04/12/2026): người dùng gửi GIF 256×256 cảnh Fire Keeper trao lửa cho Ashen One và muốn bản nét. Bản gốc là hình nền Wallpaper Engine “Fire Keeper's Blessing” (Steam Workshop `1730392576`, đăng bởi ApagaloOtto); lấy bản xem trước 1920×1080 lặp 10 giây từ wallpaperengine.space, khung đầu và cuối khớp nền (SSIM 0,97 sau làm mờ, chỉ đốm tàn lửa khác) nên lặp không giật. `<video class="login-backdrop">` `position: fixed`, `object-fit: cover`, `z-index: -2` trong `.login-page` (có `isolation`), luôn `muted` nên tự phát được; dừng cùng điều kiện với trailer (tab ẩn, giảm chuyển động). `.login-page::before` chỉ phủ tối sau cột menu trái (60% → trong suốt ở 45% bề ngang); bản đầu phủ tối 45–78% cả trang khiến người dùng không thấy nền chuyển động (chuyển động của tranh chỉ là đốm tàn lửa, nến và ánh sáng ở bàn tay). Trailer cột phải vẫn che phần giữa tranh. Người dùng chỉ ra GIF gốc động ở đốm sáng bàn tay (nhấp nháy ±5 độ sáng) còn bản 1080p gần như đứng yên (±1), nên thêm đốm sáng nhấp nháy có tia vào video bằng `geq` + `overlay` của ffmpeg (±10, lặp liền). Người dùng tiếp tục báo cả khung nền trôi (bản gốc có parallax) và chỉ muốn hiệu ứng: dựng lại từ ảnh tĩnh (trung vị theo thời gian xóa đốm lửa bay) + đốm lửa/nến lấy từ video qua mặt nạ màu đỏ-cam + đốm sáng ở tay; bản đồ khác biệt so với ảnh gốc chỉ còn sáng ở tay, đốm lửa và nến. File còn 0,5 MB WebM / 0,6 MB MP4; lệnh ở videos/README. Sau đó người dùng chọn thu trailer xuống góc: `.login-visual` `position: fixed` góc dưới phải (cách mép 24px, rộng `clamp(280px, 24vw, 440px)`, vẫn 16:9, phụ đề 12px) để lộ trọn cảnh trao lửa; dưới 900px trailer theo dòng chảy, nằm dưới menu, rộng tối đa 440px. Kiểm 1600×900 và 375px: thấy bàn tay sáng, không tràn ngang, không lỗi console. Người dùng tiếp tục muốn đốm lửa và ánh sáng trắng chuyển động **mượt và đều**, thêm đốm lửa li ti: bỏ video nền, thay bằng `components/LoginBackdrop.tsx` — ảnh tĩnh `images/login-bg.jpg` (1920×1080, 220 KB, trung vị theo thời gian của bản xem trước) + `<canvas>` vẽ theo `requestAnimationFrame` (chạy theo tần số màn hình, đo 144 khung/giây), vị trí tính thẳng từ thời gian nên không giật: 56 tàn lửa bay lên vận tốc đều, mỗi đốm một ô theo chiều ngang để phủ đều, mờ dần hai đầu; lưới 16×9 đốm li ti nhấp nháy sin chậm 2,5–5,5 giây; 5 ngọn nến lay nhẹ; ánh sáng trắng ở tay (980, 615 trên ảnh gốc) “thở” chu kỳ 4 giây kèm tia ngang/dọc. Canvas dùng cùng khung cover với ảnh (`scale = max(W/1920, H/1080)`, căn giữa) nên hiệu ứng bám đúng tranh ở mọi khổ; số giả ngẫu nhiên có hạt cố định nên bố cục giống nhau mỗi lần mở; quầng sáng vẽ sẵn một sprite, mỗi khung chỉ `drawImage` với `lighter`. Giảm chuyển động: vẽ một khung tĩnh; tab ẩn thì rAF tự dừng. Lý do bỏ video: mặt nạ màu khiến đốm lửa lóe/tắt đột ngột, và video chỉ 30 khung/giây. Trailer góc trong suốt theo yêu cầu: `mix-blend-mode: screen` đặt ở `.login-visual` (không đặt ở `<video>` vì figure `position: fixed` tạo stacking context riêng, blend bên trong chỉ trộn với nền trong suốt) — phần đen của trailer biến mất, chỉ nhân vật, nến, phụ đề sáng hiện lên tranh. Vì đã hòa vào nền nên phóng to, phụ đề 14px. Người dùng thấy phần tối của trailer (xám xanh, không đen hẳn) vẫn hiện thành khối chữ nhật: thêm `filter: contrast(1.3) brightness(.95)` cho vùng gần đen về đen (trong suốt) và mở rộng mép mờ (ngang 20%, trên 22%, dưới 12% để phụ đề ở `line:84%` không nhạt); cỡ `clamp(320px, 34vw, 640px)`, lùi `1.5vw` từ góc dưới phải (1600×900: 544×306; 1280×720: 435×245), nằm trên vùng tối chân Ashen One, không che bàn tay hay mặt nhân vật. Sau đó người dùng muốn trailer lên giữa thân Ashen One và to hơn nữa: `left: 75vw; top: 51%; transform: translate(-50%, -50%)` (thân ở x≈1440, y≈552 trên ảnh 1920×1080), rộng `clamp(360px, 44vw, 900px)` (1600×900: 704×396, mép trái 848px, bàn tay ở 817px nhưng mép mờ 20% nên không đè), phụ đề 16px; màn hẹp vẫn nằm dưới menu (đặt lại `left/top/transform`). Người dùng muốn menu ra giữa thân Fire Keeper: `.login-content` `position: fixed; left: 31vw; top: 57%; transform: translate(-50%, -50%)` (tâm áo choàng x≈600, y≈615 trên ảnh 1920×1080, dưới mặt bà, bên trái bàn tay sáng); lớp tối `::before` đổi từ dải trái sang quầng elip 260×200px tại cùng tâm (55% → 25% → trong) + viền tối nhẹ hai mép, để chữ đọc được mà không tối mặt Fire Keeper. Màn hẹp: menu `position: static` như cũ. Người dùng thấy menu vẫn gần bàn tay sáng, muốn về giữa tay trái Fire Keeper (tay đặt trước ngực): dời tâm menu và quầng tối lên `29vw, 42%` (x≈560, y≈455 trên ảnh), ngay dưới cằm; 1600×900 mép phải menu cách đốm sáng ~180px. Người dùng thấy vậy quá cao, muốn ngang hàng ánh sáng trắng: hạ tâm menu và quầng tối xuống `29vw, 57%` (cùng y 615 với bàn tay sáng trên ảnh), giữ x 29vw để vẫn cách xa đốm sáng. Cuối cùng người dùng gửi ảnh cắt màn hình chỉ vị trí muốn: dò khớp ảnh cắt với ảnh nền (tương quan chuẩn hoá 0,87, màn người dùng tỉ lệ 0,875 ≈ 1680×945) thì đó là bản 34vw/57% đầu tiên; đặt lại menu và quầng tối ở `34vw, 57%` (chấp nhận chữ “sắp có” chạm cánh tay Fire Keeper). Sau đó người dùng muốn menu xa ánh sáng trắng khoảng 4cm: `left: calc(34vw - 4cm)` (đơn vị `cm` của CSS = 37,8px theo 96 dpi, kích thước thật phụ thuộc màn), quầng tối cùng tâm; 1680×945: khối menu 250–590px (trước 401–741px). Rồi nâng lên 2cm: `top: calc(57% - 2cm)` (76px; 1680×945: đỉnh menu 363px, trước 439px). Người dùng thấy trailer trong suốt quá đà (giáp Ashen One xuyên qua cảnh video): thêm vào `.login-page::before` quầng elip tối `21vw × 12.5vw` tại tâm trailer (75vw, 51%; 85% → 70% → trong), làm tối tranh ngay sau video nên screen gần như hiện đúng màu video, mép vẫn tan; video `filter: contrast(1.3) brightness(1.1)` (trước `.95`). Người dùng muốn đậm khoảng 75%: bỏ blend screen, filter và quầng tối sau video; video dùng `opacity: .75` (tranh lộ 25%), mép mờ bằng `mask` như cũ nên không thấy cạnh; opacity đặt ở `<video>`, không ở figure, để nút loa vẫn rõ. Sau đó người dùng muốn đậm 90% và không cần giữ bàn tay sáng lộ rõ: `opacity: .9`; rồi 100%: bỏ hẳn `opacity`, video che tranh, chỉ mép mờ dần bằng `mask`. Cuối cùng người dùng không muốn video hòa vào nền: bỏ luôn `mask`, trailer là khung 16:9 đặc, cạnh rõ. Rồi người dùng muốn khung vẫn mờ dần: đặt lại `mask` nhưng dải hẹp 8% ngang, 10% dọc (bản 20–22% làm video lẫn vào nền). Cuối cùng người dùng đổi ý, muốn trộn với nền: trở lại mép mờ rộng 20% ngang, 22% trên, 12% dưới, video đặc 100%. Rồi muốn to thêm 40%, che cả bàn tay sáng cũng được: rộng `clamp(504px, 61.6vw, 1260px)` (44vw × 1,4); tâm 75vw sẽ tràn mép phải nên neo `right: 1.5vw; top: 51%; transform: translateY(-50%)`. 1680×945: khung 620–1655 × 191–773px, menu kết thúc 590px, không tràn ngang; 1280px: mép trái 473px, menu kết thúc ~454px. Người dùng thấy để ánh sáng hiện vẫn hay hơn: trả về `left: 75vw; top: 51%; translate(-50%, -50%)`, rộng `clamp(360px, 44vw, 900px)`.
- Kiểm tra: `npm run build` và 13 test web đạt; browser 1280×720 và 375px (khung video đo đúng 16:9, `object-fit: contain`); video phát `login.webm` 153 giây, có tiếng ngay (`muted=false`) trong trình duyệt của app; nút loa tắt rồi bật lại đúng (`muted` và nhãn đổi theo); track phụ đề `showing`, 10 cue, tua tới 1:16 hiện đúng câu; không lỗi console. Không gọi nhà cung cấp cũ.

## Bảng tài khoản từ nút cài đặt — 05/12/2026

Bấm biểu tượng bánh răng bên phải tên tài khoản ở chân thanh bên để mở bảng nhỏ ngay phía trên. Dùng nền nâu tối đặc, chữ Noto Serif và đường viền theo màu hiện có. Bảng hiện tên, trạng thái và vai trò user/admin; khách có nút Đăng nhập dẫn về màn chọn Google/Discord, tài khoản đã đăng nhập có Đăng xuất dùng luồng hiện có. Chưa thêm trang admin hoặc hạn mức.

AccountMenu.tsx tách phần chân thanh bên khỏi Sidebar.tsx. Dùng details/summary để mở bằng Enter/Space và thông báo trạng thái mở cho công nghệ hỗ trợ; click bên trong giữ bảng, click ngoài hoặc rời focus đóng, Escape đóng và trả focus về bánh răng. Escape được chặn tại bảng để không đồng thời đóng thanh bên trên điện thoại. ChatPage thêm summary vào vòng Tab của thanh bên; đổi tài khoản, thu thanh bên hoặc chat đang chờ đều đóng bảng. Nút hành động bị khóa khi đang đăng xuất, lỗi được hiển thị trong bảng.

Bảng nằm trong bề rộng thanh bên, giới hạn chiều cao theo viewport và cuộn khi cần. Tên dài cắt gọn tại chân thanh bên nhưng xuống dòng đầy đủ trong bảng. Không thêm thư viện, API hoặc thao tác lưu thông tin tài khoản mới.

Kiểm chứng: trước sửa browser chưa có nút Cài đặt tài khoản; sau sửa 19 web test/0 skip và TypeScript/Vite build đạt. CUA bản Docker kiểm khách mở bảng, click trong/ngoài, Escape/focus và đường Đăng nhập → Dùng thử. Fixture giao diện dùng ChatPage/Sidebar thật kiểm user/admin, tên dài, callback hành động, đang đăng xuất/lỗi, vòng Tab điện thoại, Space/Enter và bố cục 1280×720, 390×844, 320×480; bảng trong viewport, không tràn ngang. Console bản Docker và fixture cuối không lỗi/cảnh báo. Fixture ban đầu dùng module ảo gây createRoot chạy hai lần; sửa harness sang file tạm chuẩn Vite, không đổi code sản phẩm để né lỗi, kiểm lại console sạch rồi dọn file/server/tab. Docker web đã build/recreate; 5 service healthy. Không gọi OpenAI, không phát sinh credit API; chưa chạy lại backend vì chỉ sửa frontend.

File trong đợt này:

- Code: web/src/components/AccountMenu.tsx (mới), web/src/components/Sidebar.tsx, web/src/pages/ChatPage.tsx, web/src/styles/index.css.
- Tài liệu: docs/frontend.md, docs/code-guide.md, docs/roadmap.md, docs/decisions.md, tasks/plan.md, tasks/todo.md, docs/history-session/2026-12-04-05-ke-hoach-google-oauth.md và docs/history-session/README.md.

Giữ nhánh codex/google-login và các thay đổi OAuth đang có; chưa commit/gộp/push.

## Lỗi "AbortSignal.any is not a function" trên iPhone — 06/12/2026

Người dùng mở https://ashenwan.io.vn trong trình duyệt của Messenger trên iPhone, hỏi thì nhận lỗi `AbortSignal.any is not a function`. `apiRequest()` gộp nút Dừng và giới hạn 500 giây bằng `AbortSignal.any` (Safari ≥ 17.4); auth/admin dùng `AbortSignal.timeout` (Safari ≥ 16). WebView iOS cũ hơn không có nên mọi câu hỏi đều lỗi trước khi gửi.

Sửa: `web/src/api/abort.ts` có `timeoutSignal(ms, outer?)` dựng bằng `AbortController` + `setTimeout` (có ở mọi trình duyệt), hủy theo tín hiệu ngoài và giữ lý do, hết giờ thì báo `DOMException` tên `TimeoutError` như trước để `useChat` vẫn hiện "Chờ quá lâu". `apiRequest()` gỡ bộ hẹn giờ/listener sau khi xong. Không thêm polyfill hoặc thư viện.

Kiểm: `tests/abort.test.ts` (4 test, có mô phỏng trình duyệt không có `AbortSignal.any`), 36 web test, `tsc --noEmit`, Vite build; bundle không còn `AbortSignal.any`/`AbortSignal.timeout`. Không gọi OpenAI.

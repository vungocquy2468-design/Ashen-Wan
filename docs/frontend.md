# Frontend — màn hình chat Ashen Wan

## Đã triển khai

Màn hình chat React + TypeScript + Vite, tham khảo bố cục chat của Index-Beast: sidebar thu gọn, trò chuyện mới, lịch sử trong phiên, màn chào và ô nhập ở giữa khi chưa có tin nhắn. Đổi nhận diện sang Dark Souls III với nền Firelink Shrine, Darksign, màu tro tối và cam/đồng dịu. Không thêm màn hình đăng nhập hoặc chuyển sang dữ liệu Elden Ring.

- Gửi câu hỏi đến `POST /api/chat`, tối đa 4.000 ký tự. Enter gửi, Shift + Enter xuống dòng; không gửi khi đang gõ tổ hợp IME.
- Hiển thị câu trả lời Markdown, danh sách và bảng. HTML không được thực thi; ảnh do câu trả lời đề xuất chỉ hiện mô tả, không tự tải ảnh bên ngoài.
- Bấm `[n]` trong đoạn văn hoặc mở từng hàng nguồn để đọc bằng chứng, mở URL HTTP/HTTPS ở tab mới.
- Có trạng thái đang suy nghĩ, thiếu bằng chứng, cần làm rõ, lỗi và nút thử lại. Không tự gửi lại khi lỗi hạn mức.
- **Dừng chờ** hủy request phía trình duyệt; không đảm bảo tác vụ đang chạy trên backend đã dừng.
- Sidebar có lịch sử trong bộ nhớ của trang. Tải lại hoặc đóng trang sẽ mất lịch sử; chưa lưu database/localStorage, chưa đồng bộ tài khoản.
- Mỗi request gửi câu hiện tại kèm tối đa **2 lượt trước đã có trả lời** của cuộc trò chuyện đang mở (`history`), nên hỏi tiếp kiểu "Tìm nó ở đâu?" được hiểu theo câu trước. Đổi chủ đề thì nên nêu rõ tên. Cách backend dùng `history`: [API](api.md#hỏi-đáp-một-lượt-có-nguồn).
- Mỗi request gửi header `X-Visitor-Id`: mã ngẫu nhiên 6 ký tự cho mỗi trình duyệt (lưu localStorage), chỉ để log backend phân biệt khách, không chứa thông tin cá nhân.
- Mở được qua IP (LAN/Radmin VPN), không chỉ `localhost`: mã cuộc trò chuyện dùng `crypto.getRandomValues()` khi trình duyệt không có `crypto.randomUUID()` (hàm này chỉ có trên localhost/HTTPS).
- Responsive; menu màn nhỏ khóa tương tác vùng chat khi mở, hỗ trợ Tab/Escape và trả focus về nút mở menu.

Backend hiện trả JSON hoàn chỉnh, nên frontend không giả lập streaming, phần trăm tiến độ hay quá trình suy luận. Web dùng chung backend, PostgreSQL và Qdrant; không tạo hệ thống RAG riêng.

## Chạy bằng Docker — cách dùng chính

Đã nạp dữ liệu và tạo vector theo [README](../README.md), tại **gốc dự án** chạy:

```powershell
make dev
```

Mở **http://localhost:25173**. Lệnh bật hạ tầng, build/bật backend CPU và web; không chạy ingest/index; in địa chỉ các cổng rồi theo dõi lượt gọi API (Ctrl+C chỉ thoát xem log). Node và thư viện frontend nằm trong image, không cần `.venv` hoặc `node_modules` trên host cho cách chạy này.

Cho máy khác trong LAN/Radmin VPN vào: đặt `WEB_BIND=0.0.0.0` trong `.env` rồi chạy lại `make dev`; lệnh in sẵn địa chỉ cho máy khác. Chỉ web được mở, backend và database vẫn chỉ ở localhost. Mọi người vào được đều dùng chung hạn mức Gemini; chi tiết ở [vận hành](operations.md).

```powershell
make stop-web
```

Chỉ dừng web; backend và dữ liệu vẫn giữ. Bật lại bằng `make dev`. Dùng `make stop` để dừng cả dự án. Xem log bằng `make logs-web`.

| Thành phần | Cổng host | Cổng container |
| --- | ---: | ---: |
| Web | 25173 | 15173 |
| Backend | 28000 | 18000 |

Compose cho web chuyển tiếp `/api` đến `http://backend:18000`. Trình duyệt gọi cùng origin của web; không cần thêm CORS hoặc đưa Gemini key vào frontend. Healthcheck web chỉ kiểm tra trang HTML, không gọi Gemini hay database.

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
    └── src/App.tsx                             ← Render ChatPage
        └── src/pages/ChatPage.tsx               ← Ghép sidebar, vùng chat, ô nhập và hộp giới thiệu
            ├── src/hooks/useChat.ts             ← Giữ cuộc trò chuyện và request đang chạy; newId() tạo mã
            │   ├── src/api/chat.ts              ← askQuestion(query, {signal, history}), chatHistory(), kiểm tra JSON
            │   │   ├── src/api/client.ts        ← apiRequest(), header X-Visitor-Id, timeout, ánh xạ lỗi HTTP
            │   │   └── src/api/types.ts         ← Hợp đồng ChatResponse/Source/StatRow/HistoryTurn
            │   └── src/api/types.ts             ← Conversation/Turn cho trạng thái giao diện
            ├── src/components/Sidebar.tsx       ← Chọn cuộc trò chuyện hoặc tạo mới
            ├── src/components/MessageInput.tsx  ← Nhập câu, gửi hoặc dừng chờ
            └── src/components/MessageList.tsx   ← Câu hỏi, đáp án, trạng thái và trích dẫn
                ├── src/components/StatTable.tsx ← Bảng chỉ số (stats) đọc từ database, nhóm theo loại, mỗi dòng có nguồn
                ├── src/components/SourceList.tsx← Mở từng bằng chứng và link nguồn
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

## Ảnh và font

| File | Vai trò và nguồn |
| --- | --- |
| `web/public/darksign.png` | PNG Darksign đã sưu tầm trong `suu-tap/dark-souls-iii-icons/00_items/`; dùng cho favicon và dấu nhận diện. Giữ nguyên dữ liệu PNG và độ trong suốt. Nguồn bộ icon: [bài chia sẻ](https://www.reddit.com/r/darksouls3/comments/1ucuys6/highres_ds3_item_icon_archive/). |
| `web/public/images/firelink-shrine.png` | Bản sao nguyên file screenshot Firelink Shrine do người dùng cung cấp ngày 29/11/2026; SHA-256 `3839E21E4A9795914B5D9D830019AE4E988E43FA42E480FA2EEA3EE3EF3B9965`. |
| `web/public/fonts/noto-serif-regular.ttf` | Noto Serif regular từ Google Fonts, có chữ tiếng Việt. |
| `web/public/fonts/noto-serif-semibold.ttf` | Noto Serif semibold từ Google Fonts. |
| `web/public/fonts/OFL.txt` | Bản quyền và giấy phép SIL Open Font License của Noto Serif. |
| `web/public/fonts/cinzel/cinzel-variable.ttf` | Cinzel variable (400–900) từ [google/fonts](https://github.com/google/fonts/tree/main/ofl/cinzel), tải ngày 29/11/2026; chỉ dùng cho wordmark ASHEN WAN ở sidebar (kèm filter SVG `#brand-wear` và đường kẻ ngang). Cinzel chỉ có chữ hoa (chữ thường hiển thị dạng small caps), nên không dùng cho nội dung. |
| `web/public/fonts/cinzel/OFL.txt` | Giấy phép SIL Open Font License của Cinzel. |
| `web/public/ui/ds3/white-sign-soapstone.png` | Icon White Sign Soapstone từ bộ items trong `suu-tap/`, dùng cho Trò chuyện mới ở sidebar, thanh thu gọn và mobile. |
| `web/public/ui/ds3/great-swamp-pyromancy-tome.png` | Icon sách Great Swamp Pyromancy Tome từ bộ items, dùng cho Về dự án. |
| `web/public/ui/ds3/panel-frame.svg` | Khung tự tái tạo trong `suu-tap/dark-souls-iii-ui/recreated/`, dùng border-image cho ô nhập và hộp giới thiệu. |
| `web/public/ui/ds3/button-idle.svg`, `button-selected.svg` | Nền/viền nút gợi ý và Gửi/Dừng chờ; bản selected dùng khi hover/focus. |
| `web/public/ui/ds3/selection-strip.svg` | Thanh cam tự tái tạo cho menu hover và cuộc trò chuyện đang chọn. |
| `web/public/ui/ds3/separator.svg` | Đường phân cách ở chân sidebar và phần nguồn tham khảo. |
| `web/public/ui/ds3/keycap.svg` | Nền phím Enter/Shift trong hướng dẫn dưới ô nhập. |

Tám asset bổ sung được sao chép nguyên file từ `suu-tap/`; bảng nguồn và SHA-256 nằm trong [README của bộ asset web](../web/public/ui/ds3/README.md). PNG Darksign đã được sao chép từ bộ sưu tầm ở bước frontend trước. Chỉ đưa các asset thực dùng vào web, không chép toàn bộ kho ảnh. SVG tái tạo được ghi rõ nguồn gốc, không trình bày như texture gốc của game.

Ảnh chỉ nằm trên nền `.chat-panel`, không trải dưới sidebar. `background-size: cover` giữ tỷ lệ, chấp nhận cắt mép khi khung hẹp; không kéo giãn ảnh. Lớp phủ tối phẳng giúp giữ chữ dễ đọc. Không đổi ảnh game hoặc thay bằng ảnh AI. Tài nguyên được đóng gói cùng web, không cần thư mục `suu-tap/` trên máy người clone.

Ảnh game thuộc FromSoftware/Bandai Namco; không coi đây là tài nguyên có giấy phép mở. Font dùng [Noto Serif](https://fonts.google.com/noto/specimen/Noto+Serif) và [Cinzel](https://fonts.google.com/specimen/Cinzel) (riêng wordmark), đều giữ [OFL](https://github.com/google/fonts/blob/main/ofl/notoserif/OFL.txt); không lấy font cộng đồng chưa rõ giấy phép hoặc font riêng của Index-Beast.

## Kiểm tra

### Áp dụng Taste Skill

Đã sử dụng `design-taste-frontend` (Taste Skill), luồng **app screen**: đọc reference, xem ảnh thật, kiểm tra layout/state, chạy inspector rồi xem screenshot desktop/tablet/mobile. Bố cục và palette theo yêu cầu tham khảo Index-Beast + menu Dark Souls III, không đổi sang một theme rút ngẫu nhiên. Đặc trưng riêng là Darksign, nền Firelink Shrine và khung/nút/ảnh vật phẩm lấy từ kho sưu tầm.

Ngoại lệ có chủ đích với bộ quy tắc giao diện tối giản: giữ texture khung, thanh cam và nền nút SVG để thể hiện menu Dark Souls III. Các hiệu ứng nằm trong asset tham khảo, không thêm animation/glow toàn trang. Chữ Việt dùng Noto Serif có giấy phép, còn ảnh và asset trang trí được giữ tỷ lệ, góc khung dùng border-image.

Trong `web/`:

```powershell
npm test
npm run build
```

`npm test` dùng test runner có sẵn của Node: gửi đúng payload, phân biệt hỏi lại, lỗi quota không tự retry, dữ liệu sai định dạng, hủy request và URL nguồn. Build gồm TypeScript check và Vite bundle. Không thêm framework kiểm thử frontend khác.

Kiểm tra trình duyệt được thực hiện bằng Chrome headless với profile riêng, dùng response giả chỉ trong phiên kiểm tra để thử loading, retry, cancel, hỏi lại, mở trích dẫn và chặn HTML/script; không đưa câu trả lời giả vào ứng dụng. Có kiểm tra giao diện ở 1440, 768, 390 và 320px. Bố cục theo reference Index-Beast và ảnh menu Dark Souls III; ngoại lệ thiết kế có chủ đích là ảnh game thật và chữ trắng ngà trên nền tối.

Kết quả ngày 29/11/2026: 6 test API đạt; 8 nhóm tương tác Chrome đạt, không lỗi JavaScript hoặc tràn ngang tại các kích thước đã thử. Inspector trên bản build static đạt 0 FAIL; còn 1 WARN về màu chữ ngà, được giữ theo phong cách Dark Souls III. Lệnh chạy Docker đã build và bật web/backend thành công, in `Web: http://localhost:25173`. Sau đó tác vụ được đổi tên thành `make dev`; kiểm tra `make -n dev` xác nhận chuỗi lệnh Docker giữ nguyên. Thử từ giao diện Docker qua `/api/chat` thật: HTTP 200, câu “Claymore Heavy +10 có sát thương vật lý bao nhiêu?” trả **255** và **1 nguồn**, không lỗi console. Đây là smoke test kết nối, không phải đánh giá toàn bộ chất lượng RAG.

Đã kiểm tra riêng Shift + Enter xuống dòng, Enter trong lúc IME không gửi câu hỏi, Tab/Shift + Tab giữ focus trong menu mobile. Các phép thử bàn phím này chặn request API bằng response giả, không gọi thêm Gemini. Các dev server host dùng để thử và xem reference đã dừng; web Docker vẫn chạy ở cổng 25173.

Web Docker hiện dùng Vite development server cho chạy local. `npm run build` tạo bản static ở `web/dist`; chưa thiết lập hosting production hoặc đăng nhập.

## File đã thay đổi và thứ tự nên đọc

1. `README.md` → `docs/makefile.md` → tài liệu này: cách mở/dừng web và giới hạn hiện tại.
2. `web/index.html` → `src/main.tsx` → `src/App.tsx` → `src/pages/ChatPage.tsx`: điểm bắt đầu và ghép màn hình.
3. `src/hooks/useChat.ts` → `src/api/chat.ts` → `src/api/client.ts` → `src/api/types.ts`: request, trạng thái và hợp đồng dữ liệu.
4. `src/components/Sidebar.tsx`, `MessageInput.tsx`, `MessageList.tsx`, `StatTable.tsx`, `SourceList.tsx` → `src/styles/index.css`: thành phần và cách hiển thị.
5. `web/tests/api.test.ts`: các trường hợp kiểm tra lớp API. `web/package.json`, `package-lock.json`, `vite.config.ts`, `Dockerfile`, `Makefile`, `docker-compose.yml`: thư viện và cách chạy.
6. `web/public/darksign.png`, `images/firelink-shrine.png`, hai font và `fonts/OFL.txt`: tài nguyên thực dùng.
7. `docs/code-guide.md`, `docs/operations.md`, `docs/learning-notes.md`, `docs/decisions.md`: cập nhật liên kết, tiến độ và quyết định.

Lượt bổ sung asset từ `suu-tap/`: thêm `web/public/ui/ds3/` (8 ảnh/SVG + README nguồn); sửa `Sidebar.tsx`, `MessageInput.tsx`, `ChatPage.tsx`, `index.css`, tài liệu này và `docs/decisions.md`. Đọc bảng Ảnh và font trước, rồi xem CSS và các component dùng chúng.

Kiểm tra lại sau lượt bổ sung này: SHA-256 của 8 file sao chép đều khớp; build và 6 test API đạt; 8 nhóm tương tác Chrome đạt. Taste Skill Inspector trên bản build mới tại 1440/768/390px báo 0 FAIL, còn cảnh báo màu chữ ngà đã giải thích ở trên. Đã xem lại screenshot ba kích thước và kiểm tra không tràn ngang ở 320px; web Docker đã được build và cập nhật asset mới. Không gọi thêm Gemini cho các phép thử giao diện này.

Các đường dẫn `src/` và `public/` trong mục này tính từ `web/`. Code Python backend và dự án Index-Beast không được sửa trong bước frontend này.

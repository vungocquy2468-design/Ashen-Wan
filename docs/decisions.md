# Quyết định kỹ thuật

File này giữ các quyết định **còn hiệu lực** và lý do chọn. Nhật ký từng phiên (26/11–07/12/2026) đã được rút gọn ngày 07/12/2026; bản đầy đủ còn trong Git: `git show 96a7556:docs/decisions.md`. Trạng thái công việc ở [roadmap.md](roadmap.md), cách chạy ở [makefile.md](getting-started/makefile.md).

## Embedding và lưu trữ

| Thành phần | Cấu hình |
| --- | --- |
| Model | [Qwen/Qwen3-Embedding-0.6B](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B), Apache 2.0, revision `97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3` |
| Vector | 1.024 chiều, chuẩn hóa, Cosine, `ashen_chunks_qwen3_v2` ở local và trên VPS |
| Câu hỏi | Instruction tiếng Anh về truy hồi đoạn văn Dark Souls III; văn bản tài liệu không thêm instruction |
| Giới hạn | 2.048 token theo tokenizer Qwen, tính cả instruction; vượt thì báo lỗi, không cắt âm thầm |
| Batch | CPU 16, GPU của author 4; đọc PostgreSQL/upsert tối đa 64 |
| Thư viện | Python 3.13.5, sentence-transformers 6.3.0, transformers 5.23.0, torch 2.15.0 (+cpu mặc định, +cu132 tùy chọn) |
| Cache model | `models/huggingface/` trên host, mount vào container |

- **PostgreSQL** giữ văn bản và dữ liệu nghiệp vụ; **Qdrant** chỉ giữ vector và payload (chunk_id, table_name, entity_id, section, source_url, content_hash, embedding_id), văn bản lấy lại từ PostgreSQL khi trả kết quả; **Redis** là cache đáp án, trạng thái OAuth và bộ đếm hạn mức khách, không lưu bền.
- ID nguồn là SHA-256 nên point ID dùng UUID5 ổn định; upsert lại không tạo point trùng. Metadata collection ghi model/revision/số chiều/instruction; code từ chối collection sai cấu hình và không tự xóa. Model khác phải dùng collection khác.
- Index bỏ qua chunk có hash/embedding_id không đổi, ngắt giữa chừng thì chạy lại để tiếp tục. Vector lỗi thời (văn bản đã đổi) bị bỏ qua khi tìm. Chưa có đồng bộ xóa point hay transaction chung PostgreSQL–Qdrant.
- **CPU mặc định, GPU tùy chọn** (`docker-compose.gpu.yml`, lệnh `-gpu`): máy không có NVIDIA vẫn chạy được. Đổi thiết bị không đổi embedding_id nên không phải index lại.

### Làm sạch dữ liệu

Dùng `categories_vs2` làm mặc định cho nhập liệu, tra cứu và danh mục ảnh. Lưu bản gốc tại `data/archive/categories_vs1.zip` ngoài Git để kiểm chứng lore và dựng lại v2. Công cụ kiểm SHA-256 trước khi giải nén tạm nên không cần giữ cây CSV v1. Chỉ khử trùng các đoạn độc lập cùng thực thể, mục, bước và nguồn. Giữ các phần tiếp nối trùng chữ để bảo toàn ngữ cảnh. Kiểm tra PostgreSQL và collection Qdrant riêng rồi chuyển bốn bảng kiến thức trong một transaction, giữ dữ liệu tài khoản và ánh xạ ảnh. [Cách kiểm tra](data/format.md).

V2 bổ sung bốn dòng sát thương sau khi [đối chiếu](data/format.md#dữ-liệu-v2-và-kiểm-tra-lore) dữ liệu Regulation 1.35 với SoulsPlanner. Validator kiểm năm loại sát thương, hash bảng nguồn, báo cáo đối chiếu và liên kết Two-handing tới Strength. Giữ cảnh báo nguồn Two-handing để tránh tạo liên kết tự trỏ.

## Tra cứu `GET /api/search`

Pipeline quy tắc ở `retriever.py`, không gọi LLM; chat không dùng pipeline này.

- Câu có cấp +N/infusion rõ ràng lấy đúng biến thể từ PostgreSQL; không có biến thể đó thì trả rỗng kèm cảnh báo, **không thay bằng biến thể khác**. Câu khác gộp khớp tên SQL và vector bằng RRF.
- Từ "dark"/"fire"… chỉ là infusion khi đối tượng có biến thể nâng cấp (`drop_infusion_word`), để "Karla dark sorceries" không bị coi là hỏi bản Dark.
- Khi tra chỉ số hoặc nâng cấp, ưu tiên một tên duy nhất khớp sau khi đảo hai chữ liền nhau trong nhóm ứng viên `pg_trgm`. Trường hợp khác dùng `strict_word_similarity` ≥ 0,65, bỏ qua nếu hòa điểm.
- Chỉ dùng chung bộ lọc nâng cấp khi từng tên đều ghi rõ cùng infusion và cấp. Câu hỏi dịch vụ giữ cả tên đầy đủ và tên gọi tắt của NPC khác. Khi hỏi linh hồn boss để đổi vật phẩm, lấy công thức từ `soul_transposition`, đối chiếu nguyên cụm với `bosses.item_drops` và trả kèm vị trí.
- Vector loại `weapons_upgrades`/`shields_upgrades` ngay trong filter Qdrant: trước đây 191/200 kết quả là dòng nâng cấp của một vũ khí rồi bị lọc sau top K. Vì vậy không làm BM25 hay reranker.
- Trên local v2, `make evaluate` đạt 40/40 và 46/46 cho pipeline `/api/search`. Công cụ `search` của agent đo với `SEARCH_TOOL=1` đạt 24/40 và 40/46 sau giai đoạn 3, so với 24/40 và 38/46 trước đó. Bộ gameplay riêng giữ 10/10.

## Chat: agentic RAG một agent

Chi tiết luồng ở [overview.md](architecture/overview.md) mục 0 và [turns-and-tools.md](agent/turns-and-tools.md).

- **Agent tự chọn công cụ** (`search`, `find_entity`, `get_entity`, `get_variant`, `rank`, `related`, `final_answer`); server không có router, planner hay regex đoán ý. Bản 1 request/câu với router + planner (30/11) đã bỏ vì phải viết quy tắc cho từng dạng câu. Agent sai thì sửa mô tả/hành vi công cụ hoặc `prompts/agent.md`.
- **Ngân sách:** tối đa 3 lượt mỗi lần chạy, lượt cuối chỉ được gọi `final_answer`. Mục tiêu: lấy bằng chứng ở lượt 1, trả lời ở lượt 2 — nên công cụ trả nhiều bằng chứng một lần (`find_entity` đọc tối đa 3 ứng viên, `search` có `read_sections`). Lượt 2 đối chiếu từng yêu cầu với các đoạn và dòng chỉ số đã có. Cùng lời gọi đã có bằng chứng chỉ trả tham chiếu trong lần chạy hiện tại để tránh thực thi và truyền lại kết quả trùng.
- **Bắt đầu lại đúng một lần** (04/12) khi thiếu thông tin hoặc thiếu nguồn bắt buộc, tối đa 6 lượt/câu; lần hai vẫn thiếu thì trả thông báo cố định đề nghị làm rõ, không hiện đáp án chưa kiểm. Direct/clarify/lỗi API không bắt đầu lại. [Hợp đồng](agent/restart.md). Lần sau chỉ nhận hướng dẫn theo loại lỗi để thử cách tra khác hoặc chép lại trích dẫn chính xác, không nhận bằng chứng hay lịch sử công cụ của lần trước.
- **Hybrid search thật:** full-text PostgreSQL (`ix_chunks_text_fts`) + vector trên chuỗi agent tự viết, gộp RRF. Sau cụm chính xác và đủ từ, ưu tiên cặp từ liền nhau với truy vấn 3–12 từ để cụm ngắn như `farm souls` vẫn nổi bật trong câu dài. Trong các đoạn `effect` khớp đủ từ, ưu tiên mỗi URL một lần để các phiên bản cùng món đồ không chiếm hết kết quả. Khi cần chỉ số, `search` không lọc bảng có thể đọc dòng NG 0 theo khóa cha.
- **Bổ sung đoạn nguồn trong `search`.** Với kết quả hybrid mặc định có nhiều mục, giữ hai đoạn đầu và thay tối đa hai đoạn phía sau, ưu tiên đoạn trùng. Lấy ngữ cảnh cho tối đa hai tên để ghi chú ngắn có thêm cơ chế, hoặc hai món đổi chung linh hồn có công thức riêng. Giữ giới hạn trả về và bộ lọc bảng. Khi agent yêu cầu `read_sections`, ưu tiên đúng các mục đó.
- **Tư vấn có nguồn** dùng `search` để lấy phương pháp và điều kiện, chỉ dùng `rank` cho chỉ số vũ khí hoặc khiên đã nâng cấp. Có thể đưa phương án phù hợp kèm giới hạn so sánh. Nếu thiếu giá trị cụ thể hoặc không có phương án đúng điều kiện, giữ cơ chế thiếu nguồn.
- **So sánh và nâng cấp.** Agent được hướng dẫn tra từng bên trong lượt đầu, đối chiếu cùng điều kiện và gắn từng kết luận với nguồn tương ứng. Nếu tên không có dòng nâng cấp, `get_variant` chỉ đọc thêm cho ứng viên vũ khí hoặc khiên đạt điểm khớp từ 0,75 và hơn tên khác ít nhất 0,1. Đây là ngưỡng thử nghiệm để hạn chế đoán nhầm tên. Công cụ ghi rõ ứng viên, giữ nguyên cấp và hệ, trả rỗng nếu không khớp.
- **`find_entity_chunks` chia đều theo nhóm trước khi cắt `limit`:** nhiều section thì nhóm theo section (theo thứ tự agent yêu cầu); không hoặc một section thì nhóm theo bảng, để `bosses_stats` (souls/HP) không bị 11 section của `bosses` che mất (07/12, câu "Pontiff Sulyvahn rơi ra bao nhiêu souls"). Dòng chỉ số xếp theo NG rồi variant.
- **Kiểm trích dẫn nguyên văn.** Backend xác minh URL, nội dung đã gửi hoặc dòng chỉ số, giữ dấu và phần thập phân. Mất dấu dẫn hợp lệ hoặc thiếu nguồn riêng cho một bên trong `comparison_entities` khiến cả đáp án bị chặn, vì xóa dấu vẫn để lại nhận định thiếu căn cứ. Đối chiếu số theo cụm dấu dẫn chỉ cảnh báo và ngăn cache để tránh từ chối nhầm phép tính.
- **Số liệu không đi qua LLM:** bảng chỉ số do agent chọn (`stat_ids`) nhưng giá trị đọc từ `facts`. Mã chunk SHA-256 lọt vào câu chữ được đổi thành `[1]`, `[2]`.
- **Trích dẫn và bản dịch.** Mỗi lượt chạy có mã ngắn riêng để giảm lỗi chép SHA-256. Model trả `chunk_id`, `quote` và `text_vi` trong cùng phần tử. Server khôi phục mã thật và cảnh báo nguồn thiếu bản dịch, sao chép nội dung gốc hoặc chưa đánh dấu. Không thêm lượt dịch.
- **Vai và xưng hô:** người hỏi là Ashen One (nhân vật người chơi), trợ lý tên Ashen Wan. Fire Keeper tự xưng "tôi", gọi người chơi là "người" (không "ngươi").
- **Cache đáp án Redis** chỉ lưu đáp án đã kiểm nguồn, có `CHAT_CACHE_VERSION`; thay dữ liệu bằng ingest/index thì tăng version. Telemetry theo trace_id đếm cả HTTP retry. [performance.md](agent/performance.md).
- Câu bị từ chối thì phân loại: log có citation bị bỏ → lỗi trích dẫn; không có → xem `steps` và PostgreSQL: dữ liệu có mà agent tra sai thì sửa công cụ/prompt, dữ liệu không có thì từ chối là đúng. Thêm câu vào `chat_cases.json` rồi đo.
- **Đánh giá giai đoạn 2 trên local.** Tách [340 câu người chơi](agent/evaluation.md#bộ-câu-hỏi-người-chơi-trên-local) khỏi 44 ca chat mặc định để tránh phát sinh lượt model ngoài dự kiến. Kiểm nguồn bằng CSV trước, sau đó đo riêng đối tượng và đoạn khớp trên 310 truy vấn độc lập. Giữ 30 ca cần ngữ cảnh hoặc quyết định hỏi lại, từ chối cho bước đánh giá chat.
- **Đánh giá độc lập.** P, H và F dùng cho hồi quy. [Bộ G](../backend/tests/fixtures/challenge_cases.json) khóa tại `6b7b4bc` trước khi sửa thuật toán. Trên 175 câu độc lập, top 5 đủ đối tượng ở 143 câu và đủ đoạn nguồn ở 125 câu. Giữ riêng 25 câu có lịch sử hoặc cần quyết định hỏi lại, từ chối cho đánh giá chat.
- **Chấm nguồn tương đương.** Giữ điểm gốc hai lần chạy F là 42/50 và 48/50. [Chấm lại](agent/evaluation.md#chấm-lại-bộ-f-tại-local) với điều kiện riêng đã kiểm cho đoạn Sirris của F043 đạt 43/50 và 49/50. Cùng đoạn phải có đầy đủ điều kiện và được đánh dấu trong đáp án. Không dùng điểm này để kết luận agent mới tốt hơn.
- **Bộ lọc bảng.** Chỉ đưa bảng có đoạn nguồn vào prompt và schema của ba công cụ tra cứu. Bảng phụ không có đoạn riêng vẫn giải được theo `canonical_table` khi ánh xạ là duy nhất. Trong VS2, 10 bảng phụ từng xuất hiện trong danh mục khiến công cụ tìm nhầm dù có dữ liệu. Điều kiện dùng phép và FP cùng nằm trong `spells.facts`.
- **Tìm theo cách gọi tiếng Việt.** Dùng từ vựng, biệt danh, độ hiếm từ và nhóm mục để bổ sung tối đa hai đoạn cho hybrid trong giới hạn có sẵn. Nạp chỉ mục theo engine, đọc lại nguồn và so mã băm trước khi đưa vào bằng chứng để tránh dùng đoạn cũ. Hai công thức đổi chung linh hồn có thể được lấy cùng nhau. Các thay đổi này nằm trong công cụ agent đã chọn, không thêm lượt. Với mô tả Việt hoặc Anh, ưu tiên các dấu hiệu cùng xuất hiện trong nội dung và ghép công dụng hoặc nơi lấy của cùng đối tượng khi có. Cần phân biệt chỉ số và điều kiện kích hoạt vì các vật phẩm gần giống nhau có thể tác động lên HP hoặc FP khác nhau.

## OpenAI

- **Responses API qua SDK chính thức** `openai` (05/12): `gpt-6-luna`, reasoning low, trần output 16.384 token/lượt, không model dự phòng. [openai.md](agent/openai.md), [đo chuyển đổi](openai-migration-evaluation.json), [đo SDK](openai-sdk-evaluation.json).
- Tắt retry của SDK; dự án tự retry **một lần trong lượt**, tôn trọng Retry-After trong deadline. Hết credit/auth/config/incomplete không retry; lỗi API không bắt đầu lại toàn câu.
- Pin `opentelemetry-api==1.45.2`: bản 1.46.0 đổi chữ ký `get_logger` làm hỏng middleware FastAPI.
- Key chỉ ở `.env` (bị Git bỏ qua); không ghi key vào log, tài liệu hay lịch sử.

## Ảnh trong câu trả lời

[answer-images.md](data/answer-images.md), [image-catalog.md](data/image-catalog.md).

- Chỉ ảnh raster local đã duyệt trong manifest, nối theo thực thể/canonical/parent của **nguồn đã qua kiểm trích dẫn**; model không tạo URL ảnh, không suy ảnh từ tên trong văn bản. Tối đa 10 ảnh, hiện tất cả (bỏ Xem thêm).
- Với máy mới, `make ingest` mặc định nhập danh mục `data/media/entity_images.csv` của v2 nếu có, qua validator hiện tại và cùng transaction với bốn bảng kiến thức. Pillow nằm trong image để xác minh file. Kho ảnh tiếp tục được chuyển riêng, thiếu manifest thì báo bỏ qua. Có thể dùng `INGEST_MEDIA=0` để chỉ nhập kiến thức.
- `GET /api/media/{image_id}` chỉ trả ảnh approved có hash đúng, có ETag/304. Không lưu BLOB trong PostgreSQL, không embedding ảnh.
- Ghi công giữ trong dữ liệu/API nhưng ẩn trên giao diện theo yêu cầu. Chưa có ảnh vị trí/bản đồ vì chưa có nguồn đối chiếu được; không dùng ảnh của bản ghi khác.
- Asset giao diện chỉ từ Dark Souls III (thư mục `hi_01_common` của IndexBeast là Elden Ring); không có nguồn thì tự vẽ.

## Giao diện web

Chi tiết ở [frontend.md](architecture/frontend.md).

- Câu trả lời → ảnh → Thông số → Trích nội dung. Bấm số trích dẫn mở hộp nguồn (dialog native, đóng bằng Escape hoặc bấm ngoài). Khối Trích nội dung dùng `details/summary`, mặc định đóng.
- Tin nhắn Ashen One kiểu băng nhận vật phẩm DS3 (người dùng đã chốt 01/12); khung trả lời, ô nhập và loading dùng chung nền alpha 60% và viền mờ dần.
- Màn vào: nền động Fire Keeper, trailer góc phải, menu đăng nhập Google/Discord/khách; vị trí menu do người dùng chọn bằng ảnh chụp.
- Dùng API có trên trình duyệt cũ: `crypto.getRandomValues()` thay `randomUUID()` (trang mở qua IP không phải secure context), `timeoutSignal()` tự viết thay `AbortSignal.any/timeout` (iPhone Safari < 17.4).

## Tài khoản, quản trị và khách

[google.md](authentication/google.md), [discord.md](authentication/discord.md), [admin.md](authentication/admin.md), [guest-quota.md](authentication/guest-quota.md).

- Đăng nhập Google và Discord (Authorization Code + PKCE). Cookie phiên 32 byte ngẫu nhiên, PostgreSQL chỉ giữ SHA-256, TTL 7 ngày; không lưu email.
- **Admin theo `ADMIN_DISCORD_IDS`** trong `.env`, kiểm ở server mỗi request; đã bỏ cột `users.role` vì dễ nhầm. Admin chỉ quản lý tài khoản và khóa quyền chat (`chat_blocked`), không khóa được admin, có bước xác nhận. Log chỉ ghi thay đổi thật; đếm câu hỏi theo ngày giờ Việt Nam, không lưu nội dung câu hỏi.
- **Chế độ khách** bật bằng `GUEST_CHAT_ENABLED`, không suy từ IP (Host do client gửi được). Lý do: Google/Discord chỉ nhận redirect `localhost` hoặc HTTPS nên máy vào bằng IP LAN/Radmin không đăng nhập được.
- **Discord bot** lưu độc lập trạng thái hỏi đáp (`/bot-control`) và cách hỏi (`/ask-control`) trong PostgreSQL. Cột `ask_enabled` cũ giữ ý nghĩa bật/tắt toàn bộ để tránh vô tình mở lại bot đã tắt. `chat_channel_id` lưu kênh văn bản nơi admin chọn `/ask-control off`, giá trị null yêu cầu `/ask`. Backend kiểm tra trạng thái, cách hỏi, quyền admin thử nghiệm và khóa tài khoản trước khi gọi model. Theo yêu cầu người dùng, cả ba giới hạn số câu hỏi mặc định bằng 0, bỏ qua bộ đếm quota Redis và ẩn số lượt còn lại trong câu trả lời. [Cấu hình và lệnh](discord/bot.md).
- **Hạn mức khách** theo IP: lấy phần tử thứ `TRUSTED_PROXY_HOPS` tính từ **cuối** `X-Forwarded-For` (phần đầu khách tự gửi được), IPv6 gom /64; ba giới hạn (phút, ngày theo khách, tổng ngày) trong một script Lua. Redis lỗi thì khách nhận 503. Docker Desktop che IP thật (mọi request là `172.x`) nên máy local dùng `GUEST_CLIENT_KEY=visitor`; trần tổng ngày mới là chốt chặn chi phí.

## Triển khai và vận hành

[deploy.md](deployment/deploy.md), [vps-walkthrough.md](deployment/vps-walkthrough.md), [operations.md](deployment/operations.md).

- Caddy phục vụ web tĩnh và chuyển `/api` tới backend, tự lấy chứng chỉ Let's Encrypt; chỉ một lớp proxy nên `TRUSTED_PROXY_HOPS=1`. `deploy/Caddyfile` là file riêng chép vào image (dễ đọc, không phải viết `$$` như khi nhúng vào Compose).
- `docker-compose.prod.yml` ghép lên file gốc thay vì viết file mới, để không lặp cấu hình. Backend CPU đỉnh ~3,5 GB RAM nên giới hạn 4 GB, cần VPS 8 GB.
- **Index ở máy mạnh, chuyển kết quả lên server:** index CPU trên VPS chỉ ~0,6 vector/giây (~15–18 giờ), nên dùng `make backup` (pg_dump + snapshot Qdrant) rồi `make restore`. Restore ghi đè cả tài khoản và cấu hình bot. Chỉ dùng cho máy mới hoặc khi chủ đích khôi phục toàn bộ. Xem [cập nhật dữ liệu VPS đang hoạt động](deployment/deploy.md#dữ-liệu-trên-vps-đang-hoạt-động).
- [Cài đặt máy mới](getting-started/installation.md) có hai cách. `make setup-check` kiểm tra nguồn CSV để dựng database sạch. Thêm `BACKUP=...` để kiểm tra dump và snapshot khi chuyển nguyên trạng. Dùng `make model` sau build để nạp hoặc tải model vì snapshot Qdrant không chứa trọng số và API chỉ đọc cache.
- Backup mới dùng SHA-256 dạng nhị phân để kiểm tra file khi chuyển giữa Windows và Linux. Restore kiểm tra trước khi ghi. Chỉ xoay vòng các thư mục theo thời điểm đã có `SHA256SUMS` để giữ lại báo cáo và các bản cũ.
- Giữ dữ liệu game, vector, bản sao database và tệp nén ngoài GitHub. Chuyển trực tiếp qua SSH giữa máy local và VPS. Trước khi đẩy mã, kiểm tra danh sách tệp trong từng commit vì `.gitignore` không chặn tệp đã được Git theo dõi.
- Windows: `make backup`/`make restore` gọi `/usr/bin/bash` (bash của Git) vì `bash` trong PATH có thể là WSL. Make cần `sh.exe` của Git trong PATH.
- Tách lệnh local để việc mở web không tự kết nối Discord. `make dev` chỉ bật web, API và hạ tầng. `make bot` tự chuẩn bị backend, chạy migration và đăng ký lệnh trước khi kết nối Gateway. Cả hai giữ trạng thái đã lưu. Bot chính trên VPS vẫn chạy riêng với chính sách `unless-stopped`.
- [Mục lục tài liệu](README.md) phân theo nhu cầu người đọc. README gốc giữ quy trình khởi động nhanh. Mỗi chủ đề có một trang chính để hạn chế lệch hướng dẫn. Git chỉ chứa tài liệu công khai, các đường dẫn dữ liệu riêng được ghi dưới dạng mã nội dòng. `make docs-check` kiểm tra liên kết và lệnh Make trên local.

## Bước tiếp theo

- Kiểm thử hai cách chuyển trên máy khác với cache trống và toàn bộ vector v2. So sánh số chunk, số điểm Qdrant và thử tìm kiếm sau khôi phục theo [hướng dẫn cài đặt](getting-started/installation.md#run-api).
- Khi thử `make bot` với Discord thật, dùng ứng dụng thử riêng hoặc dừng bản VPS trước khi chuyển cùng token. Kiểm tra mỗi câu hỏi chỉ nhận một phản hồi. Kiểm tra [cấu hình và cách vận hành bot](discord/bot.md) trước khi đổi máy chạy.
- Giai đoạn 7 bước 4 cần dự toán và được phép trước khi gọi model trả phí. Kiểm lại F007, F016, F035, F037, F038, F042, F043 và đo riêng bộ G đã khóa. Giữ tối đa 3 lượt mỗi lần chạy và một lần bắt đầu lại.
- Kiểm lại truy vấn “nhẫn tăng tốc độ hồi thể lực” trên VPS. Tiếp tục đối chiếu Two-handing, 40 dòng chỉ số enemy và nguồn ảnh. Các việc khác nằm trong [roadmap](roadmap.md#việc-còn-mở).

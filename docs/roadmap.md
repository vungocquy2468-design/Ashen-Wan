# Lộ trình Ashen Wan

Trạng thái hiện tại và việc còn lại. Lý do kỹ thuật ở [decisions.md](decisions.md). Bảng trạng thái từng phiên (28/11–07/12/2026) đã rút gọn ngày 07/12/2026; bản đầy đủ: `git show 96a7556:docs/roadmap.md`.

| Hiện tại — 19/12/2026 | Trạng thái | Kết quả |
| --- | --- | --- |
| Dữ liệu mặc định | ☑ | Local và VPS dùng `categories_vs2` cùng `ashen_chunks_qwen3_v2`. Cả 52 tệp khớp giữa hai máy. V1 lưu ở `data/archive/categories_vs1.zip` trên cả hai máy, đã đối chiếu 50/50 tệp trước khi gỡ thư mục cũ. |
| Kiểm tra v2 | ☑ | Dựng lại từ ZIP và nguồn bổ sung cho ba CSV RAG giống từng byte, giữ nguyên 1.678 trường lore. Tra cứu top 5 đạt 40/40 và 46/46. Đạt 732 kiểm thử đơn vị và 136 kiểm thử tích hợp PostgreSQL, Qdrant và Redis. |
| Cài đặt máy mới kèm ảnh | ☑ | Mã `c13a27d` đã merge và triển khai qua [PR #3](https://github.com/vungocquy2468-design/Ashen-Wan/pull/3). Docker project riêng với PostgreSQL/Qdrant/Redis trống đã chạy `make build`, `make migrate`, `make validate-data`, `make ingest` thành công: 27.314 entities/facts, 34.747 chunks, 26.258 relations và 1.730 ánh xạ ảnh (1.729 approved, 1 rejected). `make index LIMIT=16` tạo đủ 16 vector mẫu với cache model có sẵn, `make backend` và `make dev` đều chạy, 5 service healthy, ảnh qua API/web HTTP 200 và hash đúng. 735 unit, 14 integration dữ liệu/ảnh đạt. Chưa index toàn bộ trên database thử mới hoặc thử tải model từ cache trống. [Hướng dẫn](../README.md#fresh-clone). |
| Discord bot | ◐ | Bot local trên `codex/discord-bot` đã online trong Council of Lords. `/bot-control` bật/tắt hỏi đáp, `/ask-control` chọn dùng lệnh hoặc chat tại một kênh văn bản. PostgreSQL lưu cả hai lựa chọn. Đã kiểm tra bốn tổ hợp qua API local và danh sách Discord thật. Ảnh người dùng xác nhận bot đã trả lời lời chào thông thường trong #chung. Mặc định bỏ ba giới hạn số câu hỏi và ẩn dòng lượt còn lại. Sau khi tạo lại hai container, bot đang bật ở chế độ chat thường, giới hạn số câu hỏi (0, 0, 0); 150 lần kiểm hạn mức trong container đều được phép, không truy cập bộ đếm Redis. Đạt 49 unit backend, 17 test bot, typecheck và build Docker. Kiểm định dạng phản hồi trên bot mới thành công; chưa gọi model thật trong đợt sửa hạn mức hoặc triển khai VPS. [Hướng dẫn bot](discord-bot.md). |
| Sát thương v2 | ☑ | Bổ sung bốn dòng theo Regulation 1.35 và SoulsPlanner. Python và Docker đều kiểm tra thành công. Bản trước khi bổ sung ở `backups/categories_vs2_before_damage`. |
| Tìm kiếm và tổng hợp giai đoạn 1 | ◐ | Chỉ local trên `codex/agent-search-synthesis`. Công cụ `search` tìm đúng đối tượng trong top 5 ở 10/10 truy vấn gameplay (trước 6/10), 24/40 cơ bản và 38/46 mở rộng. Ca farm souls mô phỏng model dùng 4 trích dẫn hợp lệ trong 2 lượt. Chưa đo chat OpenAI thật. |
| Bộ câu hỏi người chơi giai đoạn 2 | ☑ | Chỉ local trên `codex/player-question-suite`. [340 câu thuộc 19 nhóm](chat-evaluation.md#bộ-câu-hỏi-người-chơi-trên-local), gồm 320 câu đã đối chiếu nguồn VS2, 10 câu cần hỏi lại và 10 câu thiếu dữ liệu. Tìm nguyên 310 câu độc lập bằng `search` cho 235/310 đủ đối tượng và 154/310 khớp đoạn nguồn trong top 5. Chưa chạy chat trả phí trên bộ này. |
| Tìm kiếm và tổng hợp giai đoạn 3 | ☑ | Local trên `codex/evidence-retrieval`. Cùng 310 câu, `search` tìm đủ đối tượng ở 247 câu (+12), khớp đoạn nguồn ở 191 câu (+37), gồm P041. Nhóm so sánh tăng từ 4 lên 11/20 đoạn nguồn khớp. P281 mô phỏng trả hai dòng Heavy +10 và hai trích dẫn trong 2 lượt. [Kết quả và giới hạn](chat-evaluation.md#mốc-đo-với-vs2-local). Chưa chạy chat OpenAI thật. |
| Giai đoạn 4, bước 1–3 | ☑ | Local trên `codex/vietnamese-retrieval`. Khóa 100 câu ở `47a42be`. Trên 310 câu cũ, đủ đối tượng 247 → 287, đủ đoạn khớp 191 → 270. Trên 90 câu độc lập, đủ đối tượng 52 → 61, đủ đoạn khớp 49 → 54. [Bốn câu mất đoạn nguồn](chat-evaluation.md#kết-quả-độc-lập-trên-vs2-local). Chưa đo chat OpenAI thật hoặc hành vi hỏi lại và từ chối của bộ độc lập. |
| Giai đoạn 5, bước 1–2 | ☑ | Local trên `codex/reverse-search`. Đoạn nguồn khớp trong top 5 tăng 270 → 271/310 câu P, 54 → 78/90 câu H đã dùng để chỉnh và 34 → 37/45 câu F khóa ở `ecc0f97`. So sánh nhẫn hồi HP và FP dùng 2 lượt với model mô phỏng và 2 trích dẫn hợp lệ. Giữ tối đa 3 lượt mỗi lần chạy, bắt đầu lại tối đa một lần. [Đo tìm kiếm trên local](chat-evaluation.md#giai-đoạn-5). |
| Giai đoạn 5, bước 3 | ☑ | GPT-6 Luna trên local ở `b36455e` đạt 42/50, gồm 37/45 câu có đáp án và 5/5 câu hỏi lại hoặc thiếu dữ liệu. 59 lần chạy, 128 lượt, 128 HTTP, 0 lỗi API. Chi phí theo usage 0,04427264 USD. [Kết quả và tám câu cần xem lại](chat-evaluation.md#chat-thật-trên-50-câu). |
| Giai đoạn 6, kiểm tra local | ☑ | Phát lại 64 lệnh tra cứu của 45 câu có đáp án, đủ đoạn nguồn 38 → 44/45. Chỉ cho chọn bảng có nội dung, ghép bản dịch với trích dẫn và hướng dẫn tìm lại theo loại lỗi. [Kết quả và giới hạn](chat-evaluation.md#giai-đoạn-6). |
| Giai đoạn 6, model thật | ☑ | Trên local ở `2fa32af`, bộ F tăng từ 42 lên 48/50. 53 lần chạy, 99 lượt model, 99 HTTP, 0 lỗi API. Tính từ usage là 0,044946295 USD (+1,52%). [So sánh và cảnh báo nguồn](chat-evaluation.md#so-sánh-hai-lần-chạy-model-thật). |
| Giai đoạn 7, bước 1–3 | ☑ | Local trên `codex/verified-citations`. Khóa [200 câu G](../backend/tests/fixtures/challenge_cases.json) ở `6b7b4bc`. Top 5 đủ đối tượng 143/175 và đủ đoạn nguồn 125/175. Kiểm nguồn từng bên, số liệu và bản dịch. F035 mô phỏng đạt trong 2 lượt. Chấm lại hai lần chạy F giữ 42/50 và 48/50, tính nguồn tương đương của F043 đạt 43/50 và 49/50. [Số đo và giới hạn](chat-evaluation.md#giai-đoạn-7). Chưa gọi model trả phí cho giai đoạn 7. |
| Chat OpenAI, bộ C | ◐ | 36/44 đạt, 0 lỗi API, 99 lượt model, không dùng judge. [Tám ca chưa đạt](chat-evaluation.md#tám-ca-cần-xem-lại) được ghi nhận trước khi sửa công cụ và bộ chấm. Chưa chạy lại bộ C trên v2. |
| `make backup`/`make restore` trên Windows | ☑ | Gọi `/usr/bin/bash` của Git thay vì bash WSL (nhánh `codex/entity-stats`) |
| Souls/chỉ số boss trong `get_entity` | ☑ | Chia đều chunk theo bảng, sắp dòng chỉ số theo NG/variant. Pontiff Sulyvahn trả 28.000 souls ở NG. |
| Rút gọn tài liệu | ☑ | Nhánh `codex/docs-cleanup`: bỏ `history-session/`, kế hoạch OAuth và 22 báo cáo JSON cũ; rút gọn `decisions.md`, `roadmap.md`, `chat-evaluation.md`, `learning-notes.md`; bỏ đoạn nhật ký có ngày trong các tài liệu chủ đề (chỉ giữ hành vi hiện tại) |
| GitHub | ☑ | [PR #2](https://github.com/vungocquy2468-design/Ashen-Wan/pull/2) và [PR #3](https://github.com/vungocquy2468-design/Ashen-Wan/pull/3) từ develop sang main đã merge; bản ứng dụng mới `c13a27d` được nhập vào main bằng `8bc5792`. Đã kiểm từng commit, không thêm CSV, dump hoặc tệp nén vector. Lịch sử cũ còn 49 CSV v1 ở `3b8bc77`, đã gỡ tại `816e66e`. |
| Bản chạy trên VPS | ☑ | Đã pull `main` tại PR #3 (`8bc5792`) và chạy `make prod-up`. Cả 5 dịch vụ healthy; pipeline trong container khớp SHA-256 của Git, Pillow 13.0.0, tối đa 3 lượt/lần chạy. PostgreSQL giữ 27.314 entities/facts, 34.747 chunks, 26.258 relations, 1.729 ảnh approved và 1 rejected; Qdrant v2 giữ đủ 34.747 vector. HTTPS, health và ảnh đều HTTP 200, byte ảnh khớp manifest. Lần triển khai v2 trước đã sao lưu PostgreSQL và hai collection tại `backups/20261219-023731`. Chưa gọi chat trả phí sau cập nhật; vấn đề tìm Chloranthy Ring theo tiếng Việt vẫn cần kiểm lại. |

## Đã hoàn thành

| Mảng | Kết quả | Tài liệu |
| --- | --- | --- |
| Dữ liệu và vector | Local và VPS dùng v2 với 27.314 bản ghi, 34.747 chunk, 26.258 quan hệ; Qwen3-Embedding-0.6B, CPU mặc định, GPU tùy chọn | [data-format.md](data-format.md), [makefile.md](makefile.md) |
| Tra cứu `/api/search` | Pipeline quy tắc: đúng biến thể, khớp tên gõ sai, lọc dòng nâng cấp khỏi vector; bộ 40 câu 40/40 | [retrieval-evaluation.json](retrieval-evaluation.json) |
| Chat agent | Một agent tự chọn 6 công cụ + `final_answer`, hybrid search (full-text + vector, RRF), tối đa 3 lượt/lần chạy, bắt đầu lại một lần, kiểm trích dẫn nguyên văn, bảng chỉ số từ `facts`, dịch nguồn sang tiếng Việt | [architecture.md](architecture.md), [agent-turns-and-tools.md](agent-turns-and-tools.md), [chat-restart.md](chat-restart.md) |
| OpenAI | Responses API qua SDK `openai`, `gpt-6-luna` low, một retry/lượt | [openai-migration.md](openai-migration.md) |
| Hiệu năng | Cache đáp án Redis theo `CHAT_CACHE_VERSION`, telemetry theo trace_id, `requests=N` trên log terminal | [chat-performance.md](chat-performance.md) |
| Ảnh | Ảnh nhận diện local đã duyệt cho 1.204/1.217 đối tượng tám nhóm, gắn theo nguồn đã kiểm | [answer-images.md](answer-images.md), [image-catalog.md](image-catalog.md) |
| Giao diện | Màn vào nền động, chat DS3, hộp nguồn, Trích nội dung, ảnh, bảng tài khoản, hộp Về Ashen Wan | [frontend.md](frontend.md) |
| Tài khoản | Google/Discord OAuth, admin theo `ADMIN_DISCORD_IDS`, khóa chat, log thao tác, đếm câu hỏi | [admin-account-access.md](admin-account-access.md) |
| Khách | `GUEST_CHAT_ENABLED`, hạn mức theo IP (phút/ngày/tổng) bằng Lua Redis | [guest-quota.md](guest-quota.md) |
| Triển khai | https://ashenwan.io.vn trên VPS (2 vCPU, 7,8 GB), Caddy + Let's Encrypt, dữ liệu chuyển bằng backup/restore | [deploy.md](deploy.md), [vps-walkthrough.md](vps-walkthrough.md) |

## Việc còn mở

| Mục | Trạng thái | Ghi chú |
| --- | --- | --- |
| Dữ liệu còn thiếu | ◐ | Quan hệ Two-handing, 40 dòng chỉ số enemy thiếu nội dung. Giữ 17 đoạn trùng liên quan đến phần tiếp nối. |
| Đánh giá lại chat | ◐ | Chưa chạy lại tám ca sau khi sửa. Cần tách lỗi chọn nguồn, thiếu bằng chứng và thiếu bảng chỉ số. |
| Lời bình ngoài nguồn | ◐ | Kiểm quote chứng minh nguồn của trích dẫn, chưa chặn câu chữ thêm nhận xét không có trong nguồn |
| Ảnh còn thiếu | ☐ | Ảnh vị trí/bản đồ chưa có nguồn đối chiếu được; 13 đối tượng tám nhóm chính và 125 đối tượng nhóm khác chưa có ảnh nhận diện |
| Kiến trúc K2 | ☐ | `storage/qdrant` import `embedding_config`/`embedding_id` từ `rag/embeddings.py`: tách cấu hình embedding xuống tầng thấp hơn |
| Kiến trúc K3 | ☐ | `services/chat_service.py` import schema tầng API (`ChatResponse`, `Source`): chuyển kiểu dùng chung xuống |
| Kiến trúc K4 | ☐ | File rỗng `rag/pipeline.py`, `rag/reranker.py`: xóa hoặc giữ đến khi có code |
| Migration | ☐ | `alembic check` lệch index `ix_chunks_text_fts` có sẵn |
| Tài khoản | ☐ | Thu hồi phiên đăng nhập |
| Vận hành | ☐ | eKYC tên miền (hết hạn 06/12/2027); tắt SSH bằng mật khẩu; cron `make backup` trên VPS; GitHub Actions deploy |

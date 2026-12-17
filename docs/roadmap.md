# Lộ trình Ashen Wan

Trạng thái hiện tại và việc còn lại. Lý do kỹ thuật ở [decisions.md](decisions.md). Bảng trạng thái từng phiên (28/11–07/12/2026) đã rút gọn ngày 07/12/2026; bản đầy đủ: `git show 96a7556:docs/roadmap.md`.

| Hiện tại — 17/12/2026 | Trạng thái | Kết quả |
| --- | --- | --- |
| Dữ liệu local v2 | ☑ | `codex/data-quality-v2` chạy trên local, 27.314 bản ghi, 34.747 chunk và vector, 26.258 quan hệ. 1.678 trường lore giữ nguyên SHA-256. Bản sao lưu v1 ở `backups/20261217-225119` |
| Kiểm tra v2 | ☑ | Tra cứu top 5 đạt 40/40 cơ bản và 46/46 mở rộng sau khi sửa bốn ca. 654 test đơn vị và 107 test tích hợp đạt, gồm PostgreSQL, Qdrant và Redis. |
| Sát thương v2 | ☑ | Bổ sung bốn dòng theo Regulation 1.35 và SoulsPlanner. Python và Docker đều kiểm tra thành công. Bản trước khi bổ sung ở `backups/categories_vs2_before_damage`. |
| Chat OpenAI | ◐ | 36/44 đạt, 0 lỗi API, 99 lượt model, không dùng judge. [Tám ca chưa đạt](chat-evaluation.md#tám-ca-cần-xem-lại) được ghi nhận trước khi sửa công cụ và bộ chấm. |
| `make backup`/`make restore` trên Windows | ☑ | Gọi `/usr/bin/bash` của Git thay vì bash WSL (nhánh `codex/entity-stats`) |
| Souls/chỉ số boss trong `get_entity` | ☑ | Chia đều chunk theo bảng, sắp dòng chỉ số theo NG/variant. Pontiff Sulyvahn trả 28.000 souls ở NG. |
| Rút gọn tài liệu | ☑ | Nhánh `codex/docs-cleanup`: bỏ `history-session/`, kế hoạch OAuth và 22 báo cáo JSON cũ; rút gọn `decisions.md`, `roadmap.md`, `chat-evaluation.md`, `learning-notes.md`; bỏ đoạn nhật ký có ngày trong các tài liệu chủ đề (chỉ giữ hành vi hiện tại) |
| GitHub | ☑ | Đã gộp `codex/entity-stats` và `codex/docs-cleanup` vào `develop` và đẩy `develop` lên GitHub |
| Bản chạy trên VPS | ☑ | `main` tại `462b484`, đã chạy `make prod-up`; 5 container healthy, trang chủ và tra cứu Pontiff Sulyvahn trả HTTP 200, kết nối PostgreSQL/Qdrant/Redis đều `ok` |

## Đã hoàn thành

| Mảng | Kết quả | Tài liệu |
| --- | --- | --- |
| Dữ liệu và vector | Local v2 có 27.314 bản ghi, 34.747 chunk, 26.258 quan hệ; Qwen3-Embedding-0.6B, CPU mặc định, GPU tùy chọn | [data-format.md](data-format.md), [makefile.md](makefile.md) |
| Tra cứu `/api/search` | Pipeline quy tắc: đúng biến thể, khớp tên gõ sai, lọc dòng nâng cấp khỏi vector; bộ 40 câu 40/40 | [retrieval-evaluation.json](retrieval-evaluation.json) |
| Chat agent | Một agent tự chọn 6 công cụ + `final_answer`, hybrid search (full-text + vector, RRF), tối đa 3 lượt/lần chạy, bắt đầu lại một lần, kiểm trích dẫn nguyên văn, bảng chỉ số từ `facts`, dịch nguồn sang tiếng Việt | [architecture.md](architecture.md), [agent-turns-and-tools.md](agent-turns-and-tools.md), [chat-restart.md](chat-restart.md) |
| OpenAI | Responses API qua SDK `openai`, `gpt-6-luna` low, một retry/lượt | [openai-migration.md](openai-migration.md) |
| Hiệu năng | Cache đáp án Redis theo `CHAT_CACHE_VERSION`, telemetry theo trace_id, `requests=N` trên log terminal | [chat-performance.md](chat-performance.md) |
| Ảnh | Ảnh nhận diện local đã duyệt cho 1.204/1.211 đối tượng tám nhóm, gắn theo nguồn đã kiểm | [answer-images.md](answer-images.md), [image-catalog.md](image-catalog.md) |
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
| Ảnh còn thiếu | ☐ | Ảnh vị trí/bản đồ chưa có nguồn đối chiếu được; 7 đối tượng tám nhóm chính và 125 đối tượng nhóm khác chưa có ảnh nhận diện |
| Kiến trúc K2 | ☐ | `storage/qdrant` import `embedding_config`/`embedding_id` từ `rag/embeddings.py`: tách cấu hình embedding xuống tầng thấp hơn |
| Kiến trúc K3 | ☐ | `services/chat_service.py` import schema tầng API (`ChatResponse`, `Source`): chuyển kiểu dùng chung xuống |
| Kiến trúc K4 | ☐ | File rỗng `rag/pipeline.py`, `rag/reranker.py`: xóa hoặc giữ đến khi có code |
| Migration | ☐ | `alembic check` lệch index `ix_chunks_text_fts` có sẵn |
| Tài khoản | ☐ | Thu hồi phiên đăng nhập |
| Vận hành | ☐ | eKYC tên miền (hết hạn 06/12/2027); tắt SSH bằng mật khẩu; cron `make backup` trên VPS; GitHub Actions deploy |

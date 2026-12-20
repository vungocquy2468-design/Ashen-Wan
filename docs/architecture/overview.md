# Sơ đồ kiến trúc Ashen Wan

Ngoài luồng chat ở mục 0–7, hệ thống còn:

- **Đăng nhập:** web → auth route → `auth_service` → Google OIDC hoặc Discord OAuth / kho PostgreSQL + Redis. Auth dùng transaction ghi riêng, giữ connection READ ONLY của tra cứu; HTTP tới provider xong trước khi mở transaction. Cookie ngẫu nhiên (DB lưu SHA-256), state một lần gắn browser và provider, PKCE S256; không lưu email hay token provider lâu dài ([google.md](../authentication/google.md), [discord.md](../authentication/discord.md)).
- **Quyền:** mỗi request, dependencies → `auth_service` lấy provider/ID từ phiên rồi đối chiếu `ADMIN_DISCORD_IDS` ([admin.md](../authentication/admin.md#quyền-admin-bằng-discord-user-id)). Chat cần đăng nhập; `users.chat_blocked` kiểm lại mỗi request; admin khóa/mở chat, xem log thao tác và số câu hỏi ([admin.md](../authentication/admin.md)). `GUEST_CHAT_ENABLED=true` cho chat không đăng nhập, có hạn mức ([guest-quota.md](../authentication/guest-quota.md)).
- **Ảnh:** collector theo lô → `data/media` → duyệt ID tường minh → importer → `entity_images`; endpoint media phục vụ file chỉ đọc. Sau `check_answer`, service gắn ảnh theo nguồn hợp lệ (canonical/parent), không thêm công cụ hay lượt model ([answer-images.md](../data/answer-images.md), [image-catalog.md](../data/image-catalog.md)).

Model: OpenAI Responses `gpt-6-luna`/low qua SDK Python, trần output 16.384 token/lượt, một retry HTTP trong lượt, không model dự phòng ([openai.md](../agent/openai.md)); thiếu bằng chứng thì bắt đầu lại một lần ([restart.md](../agent/restart.md)).

Tài liệu này vẽ dự án bằng [Mermaid](https://mermaid.js.org/). Mở bằng Markdown Preview có hỗ trợ Mermaid (VS Code: extension Markdown Preview Mermaid Support) hoặc xem trực tiếp trên GitHub/GitLab. Sơ đồ đọc từ tổng quan xuống chi tiết; mỗi sơ đồ có vài dòng giải thích và liên kết tới tài liệu sâu hơn.

| # | Sơ đồ | Trả lời câu hỏi |
|---|---|---|
| 0 | [Luồng một câu hỏi — đọc nhanh](#0-luồng-một-câu-hỏi--đọc-nhanh) | Đọc nhanh bằng chữ: câu hỏi đi qua những bước nào, ai quyết định bước nào? |
| 1 | [Tổng quan hệ thống](#1-tổng-quan-hệ-thống) | Có những dịch vụ nào, chạy ở cổng nào, nói chuyện với nhau ra sao? |
| 2 | [Kiến trúc tầng backend](#2-kiến-trúc-tầng-backend) | File nào thuộc tầng nào, tầng nào được gọi tầng nào? |
| 3 | [Nạp dữ liệu và tạo vector](#3-nạp-dữ-liệu-và-tạo-vector) | CSV đi vào PostgreSQL và Qdrant thế nào? |
| 4 | [Một câu hỏi chat đi qua đâu](#4-một-câu-hỏi-chat-đi-qua-đâu) | Từ lúc bấm gửi đến lúc có câu trả lời, gọi những gì, tốn mấy request OpenAI? |
| 5 | [Công cụ search (hybrid)](#5-công-cụ-search-hybrid) | Agent tìm theo từ khóa và theo nghĩa thế nào? |
| 6 | [Vòng lặp agent và bộ công cụ](#6-vòng-lặp-agent-và-bộ-công-cụ) | Agent có những công cụ nào, ngân sách lượt giữ ra sao? |
| 7 | [Kiểm trích dẫn](#7-kiểm-trích-dẫn) | Server kiểm câu trả lời của agent thế nào mà không quyết định thay agent? |
| 8 | [Mô hình dữ liệu](#8-mô-hình-dữ-liệu-postgresql) | Các bảng kiến thức và ảnh PostgreSQL liên kết thế nào? |
| 9 | [Giao diện web](#9-giao-diện-web) | Component React nào gọi gì? |
| 10 | [Kiểm thử và đánh giá](#10-kiểm-thử-và-đánh-giá) | Lệnh nào đo phần nào, có tốn hạn mức OpenAI không? |

Quy ước màu dùng chung: **hồng viền đậm, khung nét đứt "AGENT"** là phần do agent (OpenAI) quyết định, **xanh dương** là giao diện/API, **xanh lá** là code chạy đúng việc được giao (công cụ, kiểm tra), **cam** là OpenAI (tốn request), **tím** là lưu trữ, **xám** là thành phần chưa dùng hoặc tùy chọn.

### Đoạn nào là agent?

Từ Phần C ([quyết định kỹ thuật](../decisions.md#chat-agentic-rag-một-agent)), chat là **agentic RAG một agent**: OpenAI đọc câu hỏi, **tự quyết** gọi công cụ nào, tự viết chuỗi tìm kiếm và tham số, tự quyết khi nào đủ bằng chứng để trả lời. Server **không có router, planner hay regex đoán ý câu hỏi**; nó chỉ chạy đúng công cụ agent gọi, giữ ngân sách lượt và đối chiếu trích dẫn.

| | Phần | File | Ai quyết định? |
|---|---|---|---|
| 1 | Chọn công cụ, viết chuỗi tìm kiếm, chọn tham số | OpenAI qua `agent/loop.py` | **Agent** |
| 2 | Khi nào trả lời, trả lời thế nào, trích nguồn nào, hiện dòng chỉ số nào | OpenAI (công cụ `final_answer`) | **Agent** |
| 3 | Vòng lặp: gửi lượt, chạy công cụ, gửi kết quả lại, giữ ngân sách 3 lượt | `agent/loop.py` | Code — không chọn thay agent |
| 4 | Công cụ: search, find_entity, get_entity, get_variant, rank, related | `agent/tools.py` → `storage/` | Code — chỉ chạy khi agent gọi |
| 5 | Khôi phục mã nguồn, kiểm đoạn trích và nguồn từng bên, cảnh báo số liệu chưa khớp, lấy chỉ số từ `facts` | `agent/answer.py`, `agent/numbers.py` | Code |
| 6 | Gọi OpenAI (function calling, một retry HTTP) | `generator.py` | Code |

Trong công cụ `search` của chat, [passages.py](../../backend/app/rag/agent/passages.py) chọn thêm ngữ cảnh trong giới hạn số đoạn của tìm kiếm hybrid. `get_variant` có thể đọc biến thể của một tên gần đúng và ghi rõ tên ứng viên. Cả hai xử lý ngay trong lời gọi công cụ ban đầu. Ngân sách điều phối và bước kiểm trích dẫn giữ nguyên.

Nhánh hybrid bổ sung [tìm kiếm tiếng Việt](../../backend/app/rag/agent/localized.py) trong cùng lời gọi. Chỉ mục từ vựng tạo trong RAM khi gặp truy vấn có từ gợi ý, dùng chung theo engine PostgreSQL. Chỉ mục giữ mã đoạn, siêu dữ liệu và mã băm. Mỗi lần dùng, hệ thống đọc lại đoạn thật từ PostgreSQL và kiểm tra nguồn, tên, bảng và nội dung. Sau khi nhập lại dữ liệu, tạo lại backend để nạp chỉ mục mới. Không cần ghi thêm vào VS2 hoặc Qdrant.

[Chỉ mục mô tả](../../backend/app/rag/agent/descriptions.py) so khớp các dấu hiệu trong cùng đoạn, gồm HP, FP và điều kiện kích hoạt. Có thể ghép đoạn nhận diện với công dụng hoặc nơi lấy của cùng đối tượng trong cùng bảng. Agent vẫn chọn công cụ và phải kiểm chứng bằng văn bản nguồn.

`GET /api/search` vẫn dùng pipeline tra cứu theo quy tắc cũ (`retriever.py`) để tra nhanh không tốn request; luồng chat không dùng pipeline đó.

---

## 0. Luồng một câu hỏi — đọc nhanh

Sơ đồ này mô tả một lần chạy của agent. Mỗi lượt là một lần điều phối model. Khi gặp lỗi tạm thời, transport có thể thử lại HTTP một lần ngay trong lượt đó.

Mục tiêu hiện tại: lượt 1 lấy đủ bằng chứng, lượt 2 trả lời; lượt 3 dự phòng. Cấu hình và vòng lặp đều chặn quá 3 lượt. `requests` đếm lượt điều phối, còn `http_requests` đếm các lần thử HTTP kể cả retry. `find_entity` kèm bằng chứng tối đa 3 ứng viên, ưu tiên tên chính xác; `get_entity` kèm chỉ số gốc và xử lý tên gần đúng khi cần; `search(read_sections=[...])` đọc thêm ngữ cảnh ngay trong cùng công cụ (một chunk mỗi nhóm, tối đa 3 nhóm × 3 đối tượng).

Trong một lần chạy, nếu cùng công cụ và cùng bộ tham số đã trả bằng chứng, vòng lặp trả `previous_call_id` để dùng lại kết quả trong lịch sử. Mỗi lời gọi vẫn có một phản hồi. Bắt đầu lại sẽ xóa các tham chiếu đó. Lượt 2 nhận số đoạn và số bản ghi chỉ số riêng biệt để đối chiếu từng yêu cầu trước khi tra thêm.

`tool_catalog()` đọc `entities.chunk_count` và `canonical_table` theo từng engine PostgreSQL. Ba công cụ `search`, `get_entity`, `find_entity` dùng chung danh sách bảng có đoạn nguồn trong prompt và schema. Với bảng phụ không có đoạn riêng, backend chỉ chuyển khi mọi dòng trỏ về cùng một bảng có nội dung. Tên bảng lạ gây lỗi tham số trong công cụ, không tự mở rộng tìm kiếm.

Khi dựng đáp án, `agent/answer.py` đổi ký hiệu chứa mã chunk SHA-256 sang số nguồn ngắn `[1]`, `[2]` sau khi kiểm trích dẫn; mã không được xác minh bị bỏ. Vì vậy web nhận phần chữ đã chuẩn hóa và tiếp tục dùng danh sách nguồn hiện có, không cần một lượt OpenAI sửa định dạng.

```text
Câu hỏi + tối đa 2 lượt hội thoại trước (web gửi kèm)
   │
   ▼
┌─ [AGENT] Lượt 1 — OpenAI, được gọi mọi công cụ ──────────────────────────────┐
│   ├── chào hỏi / "bạn là ai?" ──► final_answer(status=direct) ─► XONG (1)    │
│   ├── câu đủ rõ, đã biết đủ ────► final_answer ──────────────────► XONG (1)  │
│   └── gọi công cụ (có thể nhiều công cụ song song, tối đa 4/lượt)            │
└──────────────────────────────────────────────────────────────────────────────┘
   │  server chạy đúng công cụ được gọi (0 request), trả kết quả gọn
   ▼
┌─ [AGENT] Lượt 2 — OpenAI, được gọi mọi công cụ ──────────────────────────────┐
│   ├── đủ bằng chứng ─────────────► final_answer ──────────────────► XONG (2) │
│   └── gọi thêm công cụ ───────────► server chạy, trả kết quả                 │
└──────────────────────────────────────────────────────────────────────────────┘
   │
   ▼
┌─ [AGENT] Lượt 3 (cuối) — OpenAI, CHỈ được gọi final_answer ──────────────────┐
│   luôn có câu trả lời, kể cả khi hết ngân sách ──────────────────► XONG (3)  │
└──────────────────────────────────────────────────────────────────────────────┘
   │
   ▼
Kiểm trích dẫn (code, 0 request)
   đoạn trích phải có nguyên văn trong chunk được trích ─ sai thì bỏ, đánh số lại [n]
   thiếu nguồn bắt buộc ─► bắt đầu lại một lần, vẫn thiếu thì đề nghị làm rõ
   bảng chỉ số: chỉ các stat_id agent chọn, số đọc từ facts
   │
   ▼
Trả về web: câu trả lời · nguồn · bảng chỉ số · cảnh báo · requests · steps
```

**Khác gì so với Phần B (planner bằng code, 1 request):**

| Phần B | Phần C (hiện tại) | Lý do |
|---|---|---|
| Router + planner bằng quy tắc quyết định tra gì | OpenAI tự chọn công cụ | Yêu cầu: agent quyết, server không xử lý hộ; câu dạng lạ không còn phụ thuộc quy tắc viết sẵn |
| Nhúng nguyên câu hỏi người dùng để tìm vector | Agent tự viết chuỗi tìm kiếm (tiếng Anh) | Câu hỏi tiếng Việt khác ngôn ngữ dữ liệu; agent biết nên tìm từ gì |
| Nhánh "từ khóa" là regex tên + SQL | Full-text PostgreSQL + vector, gộp RRF | Bỏ quy tắc thì nhánh từ khóa phải là tìm kiếm thật |
| Đúng 1 request mỗi câu | Tối đa 3 lượt mỗi lần chạy, lượt cuối chỉ gọi `final_answer` | Khi thiếu bằng chứng, service có thể bắt đầu lại một lần. Số HTTP được đo riêng. |
| Validator lược câu có số/tên lạ | Agent tự kê đoạn trích cho từng nguồn, code đối chiếu | Không cần request thêm, agent vẫn là bên chọn nguồn |
| Regex "bạn là ai", regex câu tiếp nối | Agent tự nhận ra (status=direct), tự hiểu "nó" từ lịch sử | Không còn quy tắc đoán ý |

---

## 1. Tổng quan hệ thống

```mermaid
%%{init: {"flowchart": {"nodeSpacing": 50, "rankSpacing": 120, "curve": "basis"}}}%%
flowchart LR
    subgraph client["Người dùng"]
        direction TB
        user(["Trình duyệt"])
        bot["Discord bot<br/>Lệnh hoặc tin nhắn thường"]
    end

    subgraph app["Ứng dụng — Docker"]
        direction TB
        web["Web React + Vite<br/>:25173"]
        backend["Backend FastAPI<br/>:28000<br/>agent chat"]
    end

    subgraph data["Lưu trữ — Docker"]
        direction TB
        pg[("PostgreSQL 18 · :25432<br/>entities · chunks · facts · relations<br/>entity_images · users · sessions<br/>admin_actions · chat_usage · discord_bot_settings")]
        qd[("Qdrant 1.20 · :26333<br/>34.747 vector 1.024 chiều")]
        rd[("Redis 8 · :26379")]
    end

    subgraph ai["Model AI"]
        direction TB
        qwen["Qwen3-Embedding-0.6B<br/>chạy local CPU/GPU"]
        openai["GPT-6 Luna<br/>OpenAI Responses"]
    end

    user -->|"HTTP"| web
    web -->|"proxy /api"| backend
    bot -->|"POST /api/chat/discord"| backend
    backend -->|"Tra cứu, phiên và cấu hình bot"| pg
    backend -->|"tìm theo nghĩa"| qd
    backend -->|"Cache, hạn mức và kiểm tra kết nối"| rd
    backend -->|"vector câu hỏi"| qwen
    backend -->|"Tối đa 3 lượt/lần, tối đa 2 lần"| openai

    classDef ui fill:#dbeafe,stroke:#2563eb,color:#1e3a8a
    classDef code fill:#dcfce7,stroke:#16a34a,color:#14532d
    classDef llm fill:#ffedd5,stroke:#ea580c,color:#7c2d12
    classDef store fill:#ede9fe,stroke:#7c3aed,color:#3b0764
    class user,web,backend ui
    class qwen code
    class openai llm
    class pg,qd,rd store
    class bot ui
```

- Dữ liệu được nạp trước bằng `make ingest` và `make index` (sơ đồ 3), không nằm trên đường xử lý câu hỏi.
- Mọi cổng chỉ mở trên `127.0.0.1`, riêng web có thể mở LAN bằng `WEB_BIND=0.0.0.0` ([frontend.md](frontend.md)).
- Redis lưu đáp án đã kiểm nguồn, hỗ trợ giới hạn khách và hạn mức Discord khi bật. Cache hit dùng 0 lượt agent và 0 lần gọi HTTP tới OpenAI. Xem [cache và đo hiệu năng](../agent/performance.md).
- Đọc thực thể với nhiều nhóm section lấy luân phiên giữa các nhóm trong cùng limit; prompt hướng dẫn chọn general_information cho dịch vụ/giảng dạy/điều kiện NPC. Không thêm lượt OpenAI hoặc suy đoán ý câu hỏi ở server.
- `bot/` nhận slash command và tin nhắn thường trong kênh text đã cấu hình qua Discord Gateway, gọi chung `POST /api/chat/discord` với khóa nội bộ và Discord User ID. Backend kiểm server, quyền, công tắc hỏi đáp, hạn mức và dùng cùng agent với web. [Hướng dẫn bot](../discord/bot.md).
- Lệnh chạy: [makefile.md](../getting-started/makefile.md). Cấu hình cổng: [docker-compose.yml](../../docker-compose.yml).

---

## 2. Kiến trúc tầng backend

Nguyên tắc **API → service → RAG → storage**: tầng trên chỉ gọi tầng dưới. [test_architecture.py](../../backend/tests/unit/test_architecture.py) đọc câu lệnh import để chặn vi phạm mới.

```mermaid
flowchart TB
    subgraph api["① Tầng API — app/api/routes"]
        direction LR
        r_chat["chat.py<br/>POST /api/chat"]
        r_search["search.py<br/>GET /api/search"]
        r_ent["entities.py<br/>GET /api/entities"]
        r_health["health.py<br/>GET /api/health"]
    end

    subgraph service["② Tầng service — app/services"]
        chat_svc["chat_service.py<br/>giao câu hỏi cho agent,<br/>dựng response"]
    end

    subgraph rag["③ Tầng RAG — app/rag"]
        direction LR
        subgraph agentbox["AGENT — OpenAI quyết định"]
            loop["<b>Vòng lặp agent</b><br/>agent/loop.py<br/>prompts/agent.md"]
        end
        tools["<b>Công cụ</b><br/>agent/tools.py<br/>chỉ chạy khi agent gọi"]
        answer["<b>Kiểm trích dẫn</b><br/>agent/answer.py<br/>stats.py"]
        generator["<b>Gọi OpenAI</b><br/>generator.py<br/>function calling"]
        retriever["<b>Tra cứu theo quy tắc</b><br/>retriever.py …<br/>chỉ cho /api/search"]
    end

    subgraph storage["④ Tầng storage — app/storage"]
        direction LR
        repo[("postgres/<br/>repositories.py<br/>full-text · trigram")]
        vstore[("qdrant/<br/>vector_store.py")]
        rclient[("redis/<br/>client.py")]
    end

    openai(["OpenAI API"])

    r_chat --> chat_svc
    r_search --> retriever
    r_ent --> repo
    r_health --> rclient
    chat_svc -->|"1. chạy agent"| loop
    chat_svc -->|"2. kiểm trích dẫn"| answer
    loop -->|"một lần điều phối mỗi lượt"| generator --> openai
    loop -->|"công cụ agent gọi"| tools
    tools --> repo
    tools --> vstore
    retriever --> repo
    retriever --> vstore

    classDef ui fill:#dbeafe,stroke:#2563eb,color:#1e3a8a
    classDef code fill:#dcfce7,stroke:#16a34a,color:#14532d
    classDef llm fill:#ffedd5,stroke:#ea580c,color:#7c2d12
    classDef store fill:#ede9fe,stroke:#7c3aed,color:#3b0764
    classDef agent fill:#fce7f3,stroke:#db2777,stroke-width:3px,color:#831843
    classDef idle fill:#f3f4f6,stroke:#9ca3af,color:#4b5563
    class r_chat,r_search,r_ent,r_health,chat_svc ui
    class tools,answer code
    class loop agent
    class generator,openai llm
    class repo,vstore,rclient store
    class retriever idle
    style agentbox fill:#fdf2f8,stroke:#db2777,stroke-width:2px,stroke-dasharray: 6 4,color:#831843
```

Các khối trong tầng RAG:

| Khối | File | Việc chính |
|---|---|---|
| **Vòng lặp agent** | `agent/loop.py`, `prompts/agent.md` | Gửi lượt cho OpenAI, chạy công cụ được gọi, gửi kết quả lại, ép `final_answer` ở lượt cuối (sơ đồ 6) |
| Công cụ | `agent/tools.py` | 6 công cụ tra cứu + `final_answer`; tham số khai báo bằng Pydantic, schema gửi OpenAI tự sinh |
| Kiểm trích dẫn | `agent/answer.py`, `stats.py` | Đối chiếu đoạn trích với bằng chứng, dựng bảng chỉ số từ `facts` (sơ đồ 7) |
| Gọi OpenAI | `generator.py` | `call_agent()` (function calling), `request_json()` (bộ chấm offline), một retry HTTP trong lượt cho lỗi tạm thời |
| Tra cứu theo quy tắc | `retriever.py`, `search_query.py`, `entity_resolution.py`, `query_intent.py` | Chỉ phục vụ `GET /api/search` và `make evaluate` |

Schema request/response (`ChatRequest`, `ChatResponse`, `StatRow`, `Source`) nằm ở `app/api/schemas/`. Hàm xử lý chữ dùng chung nằm ở `app/text.py`, không phụ thuộc module nào khác của dự án nên tầng nào cũng dùng được.

Nợ kiến trúc còn lại (theo dõi trong [roadmap.md](../roadmap.md#việc-còn-mở)):

| # | Vi phạm | Hướng sửa |
|---|---|---|
| K2 | `storage/qdrant` import cấu hình embedding từ `rag/embeddings.py` | Tách cấu hình embedding ra module không phụ thuộc model |
| K3 | `services/chat_service.py` dùng schema tầng API (`Source`, `ChatResponse`) | Chuyển kiểu dùng chung xuống tầng dưới |
| K4 | `rag/pipeline.py`, `rag/reranker.py` rỗng | Xóa hoặc giữ đến khi có code |

---

## 3. Nạp dữ liệu và tạo vector

```mermaid
%%{init: {"flowchart": {"nodeSpacing": 40, "rankSpacing": 80, "curve": "basis"}}}%%
flowchart LR
    subgraph src["data/categories_vs2"]
        direction TB
        cat[/"39 CSV theo loại<br/>weapons.csv · armor.csv · npcs.csv …"/]
        ents[/"rag_entities.csv"/]
        chks[/"rag_chunks.csv"/]
        rels[/"rag_relations.csv"/]
    end

    validate{"Kiểm tra dữ liệu<br/>đủ cột, đếm dòng,<br/>băm file"}
    ingest["Nạp vào PostgreSQL<br/>một transaction,<br/>ghi đè theo ID"]

    subgraph pg["PostgreSQL"]
        direction TB
        t_ent[("entities<br/>27.314")]
        t_fact[("facts<br/>27.314")]
        t_chunk[("chunks<br/>34.747")]
        t_rel[("relations<br/>26.258")]
    end

    index["Tạo vector<br/>bỏ qua đoạn văn<br/>không đổi"]
    qwen["Qwen3-Embedding-0.6B<br/>1.024 chiều"]
    qd[("Qdrant<br/>ashen_chunks_qwen3_v2")]

    src --> validate
    validate -->|"make validate-data"| validate_ok(["chỉ kiểm, không ghi"])
    validate -->|"make ingest"| ingest
    ingest -->|"ghi 4 bảng và danh mục ảnh nếu có"| pg
    pg -->|"make index<br/>đọc bảng chunks"| index --> qwen --> qd

    classDef code fill:#dcfce7,stroke:#16a34a,color:#14532d
    classDef store fill:#ede9fe,stroke:#7c3aed,color:#3b0764
    class validate,ingest,index,qwen,validate_ok code
    class t_ent,t_fact,t_chunk,t_rel,qd store
```

- `make migrate` tạo bảng (Alembic), bật `pg_trgm` và tạo index full-text `ix_chunks_text_fts` trước khi `make ingest`. `make dev` tự chạy migration sau khi build.
- Khi có manifest `data/media/entity_images.csv`, ingest v2 dùng validator ảnh để nhập `entity_images` cùng transaction. Các bảng kiến thức và collection Qdrant giữ cấu trúc hiện có.
- `facts` lưu toàn bộ cột của từng bản ghi dạng JSONB; bảng chỉ số trong câu trả lời đọc thẳng từ đây.
- Chi tiết định dạng: [format.md](../data/format.md). Vận hành: [operations.md](../deployment/operations.md).

---

## 4. Một câu hỏi chat đi qua đâu

Ví dụ "Claymore Heavy +10 và Lothric Knight Sword Heavy +10 cái nào mạnh hơn?" (ví dụ 2 lượt agent). Vùng nền hồng là phần **agent quyết định**.

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant W as Web React
    participant S as chat_service
    participant L as Vòng lặp agent
    participant G as OpenAI
    participant T as Công cụ
    participant DB as PostgreSQL / Qdrant

    U->>W: Gõ câu hỏi, Enter
    W->>S: POST /api/chat (câu hỏi, 2 lượt trước)
    S->>L: Chạy agent (tối đa 3 lượt, 4 công cụ/lượt)
    rect rgb(252, 231, 243)
        L->>G: Lượt 1: câu hỏi + khai báo công cụ
        Note over G: AGENT quyết: gọi get_variant cho cả hai vũ khí, song song
        G-->>L: 2 lời gọi công cụ
    end
    L->>T: get_variant Claymore +10 Heavy · get_variant Lothric Knight Sword +10 Heavy
    T->>DB: Đúng biến thể, kèm facts
    T-->>L: Đoạn văn rút gọn, stat_id, chỉ số
    rect rgb(252, 231, 243)
        L->>G: Lượt 2: gửi lại các step + kết quả công cụ
        Note over G: AGENT quyết: đủ bằng chứng, gọi final_answer
        G-->>L: final_answer: câu trả lời, trích dẫn kèm bản dịch, stat_ids
    end
    L-->>S: Câu trả lời cuối, bằng chứng, số lượt, các bước
    S->>S: Đối chiếu đoạn trích, đánh số lại [n], dựng bảng chỉ số
    S-->>W: Câu trả lời, nguồn, bảng chỉ số, requests=2, steps
    W-->>U: Câu trả lời, bảng Thông số, nguồn [1] [2]
```

Một câu chào có thể kết thúc ngay ở lượt 1. Khi cần tra cứu, mục tiêu là thu bằng chứng ở lượt 1 và trả lời ở lượt 2. Lượt 3 chỉ được gọi `final_answer`. Service cộng số lượt của cả hai lần chạy khi [bắt đầu lại vì thiếu nguồn](../agent/restart.md). Transport dùng cùng một model và cho phép tối đa một lần thử lại HTTP trong lượt gặp lỗi tạm thời. Xem [cách đo](../agent/performance.md) và [API](api.md).

---

## 5. Công cụ search (hybrid)

Agent tự viết chuỗi `query` (tiếng Anh, từ nên có trong dữ liệu) và chọn `mode`. Server không nhúng câu hỏi gốc của người dùng.

```mermaid
%%{init: {"flowchart": {"nodeSpacing": 45, "rankSpacing": 60, "curve": "basis"}}}%%
flowchart TD
    call(["search: query, mode, table, include_upgrades, limit<br/>do agent gọi"]):::agent --> m{"mode"}
    m -- "keyword / hybrid" --> fts["Full-text PostgreSQL<br/>to_tsvector english + index GIN<br/>OR, ưu tiên cụm đầy đủ, đủ từ rồi cặp từ"]
    m -- "semantic / hybrid" --> vec["Qdrant: nhúng chuỗi agent viết<br/>Qwen3-Embedding"]
    fts --> rrf["Gộp thứ hạng RRF, k = 60"]
    vec --> rrf
    rrf --> effects["effect khớp đủ từ: ưu tiên các URL khác nhau"]
    effects --> out(["≤ 8 chunk chính + ≤ 9 chunk ngữ cảnh<br/>preview 400 ký tự<br/>source_text ≤ 8.000 ký tự, một lần/chunk<br/>chunk_id · stat_id"])
    note["Mặc định bỏ ~22.000 dòng nâng cấp<br/>include_upgrades=true để lấy"]:::muted -.-> fts
    note -.-> vec

    classDef default fill:#f0fdf4,stroke:#16a34a,color:#14532d
    classDef agent fill:#fce7f3,stroke:#db2777,stroke-width:3px,color:#831843
    classDef muted fill:#f3f4f6,stroke:#9ca3af,color:#4b5563
```

Đo riêng công cụ bằng `make evaluate SEARCH_TOOL=1` (dùng nguyên câu hỏi làm chuỗi tìm kiếm, tức mức sàn khi agent chưa tự viết chuỗi): bộ cũ nhóm semantic 20/20, name 4/4; bộ mở rộng rare_keyword 9/9, infusion_word 7/7. Câu biến thể có trong bộ kiểm, nhưng khi chat agent có thể chọn `get_variant`. Xem thêm [kiểm tra câu hỏi gameplay](../agent/evaluation.md#kiểm-tra-tìm-kiếm-gameplay).

---

## 6. Vòng lặp agent và bộ công cụ

```mermaid
%%{init: {"flowchart": {"nodeSpacing": 45, "rankSpacing": 60, "curve": "basis"}}}%%
flowchart TD
    q(["Câu hỏi + lịch sử"]) --> turn

    subgraph agentbox["AGENT — OpenAI quyết định mỗi lượt"]
        turn{"Lượt n / 3<br/>OpenAI phải gọi ≥ 1 công cụ"}
    end

    turn -- "final_answer" --> done(["Câu trả lời cuối"])
    turn -- "công cụ khác, n < 3" --> run["Server chạy công cụ<br/>tối đa 4/lượt, mỗi công cụ trong savepoint<br/>lỗi → trả error cho agent tự sửa"]
    run --> back["Gửi lại nguyên văn step của OpenAI<br/>+ kết quả công cụ + turns_left"]
    back --> turn
    last["Lượt 3: chỉ cho phép final_answer"]:::muted -.-> turn

    classDef default fill:#f0fdf4,stroke:#16a34a,color:#14532d
    classDef agent fill:#fce7f3,stroke:#db2777,stroke-width:3px,color:#831843
    classDef muted fill:#f3f4f6,stroke:#9ca3af,color:#4b5563
    class turn agent
    style agentbox fill:#fdf2f8,stroke:#db2777,stroke-width:2px,stroke-dasharray: 6 4,color:#831843
```

| Công cụ | Agent dùng khi | Trả về |
|---|---|---|
| `search` | Câu không có tên, hoặc tìm theo mô tả / từ hiếm | Chunk rút gọn (sơ đồ 5) |
| `find_entity` | Không chắc tên: tên ngắn ("Cornyx"), gõ sai ("Claymor") | Tên + bảng + điểm (pg_trgm), bằng chứng/chỉ số của tối đa 3 ứng viên; agent lựa chọn |
| `get_entity` | Đọc thông tin một đối tượng, lọc nhóm section (location, lore, dialogue…) | Chunk của đối tượng |
| `get_variant` | Chỉ số vũ khí/khiên theo cấp, infusion | Đúng biến thể (không có thì rỗng) + các cấp có thật |
| `rank` | Xếp hạng vũ khí hoặc khiên cùng cấp, cùng infusion | Top biến thể theo một chỉ số |
| `related` | Câu nhiều bước: tạo từ gì, rơi ra gì, thuộc bộ nào | Đối tượng liên quan qua bảng `relations` |
| `final_answer` | Kết thúc | status (answer/direct/clarify/insufficient), câu trả lời, trích dẫn kèm text_vi (toàn văn dịch tiếng Việt), stat_ids |

Danh mục bảng, nhóm section và chỉ số xếp hạng được đọc từ database một lần và ghép vào cuối system prompt, không ghi cứng trong prompt. Chi tiết: [Quyết định về agent](../decisions.md#chat-agentic-rag-một-agent).

---

## 7. Kiểm trích dẫn

Server kiểm nguồn và nội dung sau mỗi lần chạy; agent vẫn tự chọn công cụ/chuỗi tìm kiếm. Nếu thiếu thông tin hoặc nguồn hợp lệ, service khởi động một agent run mới từ lượt 1 đúng một lần, cùng câu hỏi/history gốc và context bằng chứng mới. Hai lần vẫn thiếu thì chỉ trả thông báo cố định và đề nghị làm rõ; không hiển thị đáp án model chưa kiểm. Mỗi lần tối đa ba lượt, tổng tối đa sáu lượt. Lần hai thêm hướng dẫn theo loại lỗi thiếu nguồn hoặc trích dẫn sai, giữ nguyên giới hạn và lịch sử người chơi.

```mermaid
%%{init: {"flowchart": {"nodeSpacing": 60, "rankSpacing": 55, "curve": "basis"}}}%%
flowchart TD
    classDef default fill:#f0fdf4,stroke:#16a34a,color:#14532d
    final(["final_answer của agent"]):::agent --> status{"status"}
    status -- "direct" --> direct["Trả nguyên câu, không nguồn<br/>chào hỏi, giới thiệu"]:::okc
    status -- "clarify" --> ask["Trả câu hỏi lại"]:::warn
    status -- "insufficient" --> retry{"Đã bắt đầu lại<br/>một lần chưa?"}
    status -- "answer" --> each["Từng trích dẫn: chunk_id có trong bằng chứng<br/>công cụ đã trả, mỗi phần của đoạn trích có<br/>nguyên văn trong chunk hoặc dòng chỉ số"]
    each --> any{"Đủ nguồn hợp lệ cho các dấu trích<br/>và từng bên so sánh đã khai báo?"}
    any -- "Không" --> refuse2["Không xác minh được nguồn<br/>unverified=true<br/>+ cảnh báo số trích dẫn bị bỏ"]:::warn
    refuse2 --> retry
    any -- "Có" --> fmt["Bỏ ký hiệu của trích dẫn sai, đánh số lại<br/>xóa URL trong chữ, URL nguồn lấy từ DB<br/>bảng chỉ số: stat_ids agent chọn, số từ facts"]
    fmt --> content{"Còn nội dung<br/>trả lời?"}
    content -- "Có" --> ok(["Trả về web"]):::okc
    content -- "Không" --> retry
    retry -- "Chưa" --> restart["Bỏ kết quả thất bại<br/>context mới, bắt đầu từ lượt 1<br/>cộng lượt/token/HTTP của cả hai lần"]
    restart --> final
    retry -- "Rồi" --> safe["Thông báo cố định, đề nghị làm rõ<br/>insufficient_evidence=true<br/>needs_clarification=true<br/>không nguồn, stats hoặc ảnh"]:::warn
    safe --> ok

    classDef agent fill:#fce7f3,stroke:#db2777,stroke-width:3px,color:#831843
    classDef warn fill:#fef3c7,stroke:#d97706,color:#78350f
    classDef okc fill:#dcfce7,stroke:#16a34a,color:#14532d
```

Đoạn trích được so sau khi bỏ dấu câu và hoa thường, và có thể ghép nhiều chỗ bằng `;` hoặc `,` (ví dụ `physical_damage: 255 ; strength_scaling: A`), nhưng từng phần vẫn phải có thật. Độ trung thực của cả câu trả lời được chấm offline bằng `make evaluate-chat JUDGE=1` (LLM-as-judge), không chạy trong API.

---

## 8. Mô hình dữ liệu PostgreSQL

```mermaid
erDiagram
    ENTITIES ||--|| FACTS : "cùng khóa (table_name, entity_id)"
    ENTITIES ||--o{ CHUNKS : "có các đoạn văn"
    ENTITIES ||--o{ ENTITY_IMAGES : "ảnh có nguồn"
    ENTITIES ||--o{ RELATIONS : "là nguồn (from)"
    ENTITIES ||--o{ RELATIONS : "là đích (to)"
    ENTITIES |o--o{ ENTITIES : "parent / canonical"

    ENTITIES {
        text table_name PK "weapons, npcs, bosses…"
        text entity_id PK
        text name "Claymore"
        text parent_table
        text parent_entity_id
        text canonical_table
        text canonical_entity_id
        int chunk_count
        jsonb metadata
    }
    FACTS {
        text table_name PK
        text entity_id PK
        jsonb data "mọi cột CSV, gồm source_url"
    }
    CHUNKS {
        text chunk_id PK "ID vector Qdrant = uuid5 của chunk_id"
        text table_name FK
        text entity_id FK
        text section "general_information, lore, upgrade…"
        text context_group_id
        text text
        text source_url
        int token_count
        jsonb metadata "entity_name, level, infusion"
    }
    ENTITY_IMAGES {
        text image_id PK
        text table_name FK
        text entity_id FK
        text content_hash
        text local_path
        text review_status
        text source_page_url
        text mime_type
        int byte_size
        int width
        int height
    }
    RELATIONS {
        text relation_id PK
        text from_table FK
        text from_entity_id FK
        text relation "requires_input, upgrade_of…"
        text to_table FK
        text to_entity_id FK
        text group_id
        jsonb metadata
    }
```

Số dòng hiện có: entities 27.314 (39 loại bảng), facts 27.314, chunks 34.747, relations 26.258; entity_images 1.730 dòng (1.729 approved, một rejected). `pg_trgm` hỗ trợ tên gõ sai. [Schema](../../backend/app/storage/postgres/models.py), [hợp đồng ảnh](../data/answer-images.md).

---

## 9. Giao diện web

```mermaid
flowchart TB
    main["main.tsx"] --> app["App.tsx"] --> page["pages/ChatPage.tsx"]
    app --> login["pages/LoginPage.tsx"]
    page --> hook["hooks/useChat.ts<br/>giữ cuộc trò chuyện, hủy khi dừng chờ"]
    page --> side["components/Sidebar.tsx<br/>Khám phá · lịch sử phiên"]
    page --> input["components/MessageInput.tsx<br/>gửi / dừng chờ"]
    page --> list["components/MessageList.tsx<br/>câu hỏi, trả lời, bonfire khi chờ"]
    list --> statt["components/StatTable.tsx<br/>bảng Thông số theo loại"]
    list --> ans["components/AnswerBody.tsx<br/>số trích dẫn [1] [2]"]
    ans --> dlg["components/SourceDialog.tsx<br/>bấm ngoài hoặc Escape đóng"]
    list --> merged["components/SourceContent.tsx<br/>Trích nội dung đóng/mở · gộp bản dịch text_vi"]
    hook --> chatapi["api/chat.ts<br/>gửi câu hỏi, kiểm dữ liệu trả về"]
    chatapi --> client["api/client.ts<br/>gọi HTTP, mã khách, giới hạn thời gian"]
    client -->|"POST /api/chat qua proxy Vite"| backend(["Backend :28000"])
    side & dlg --> icons["ui/icons.ts<br/>icon DS3, câu hỏi mẫu"]

    classDef ui fill:#dbeafe,stroke:#2563eb,color:#1e3a8a
    classDef code fill:#dcfce7,stroke:#16a34a,color:#14532d
    class main,app,page,side,input,list,statt,ans,dlg,merged ui
    class hook,chatapi,client,icons code
```

Asset giao diện (khung menu, icon, bonfire) và nguồn của từng file: [web/public/ui/ds3/README.md](../../web/public/ui/ds3/README.md). Thứ tự đọc và kiểm tra: [frontend.md](frontend.md).

---

## 10. Kiểm thử và đánh giá

```mermaid
%%{init: {"flowchart": {"nodeSpacing": 40, "rankSpacing": 90, "curve": "basis"}}}%%
flowchart LR
    subgraph free["Không tốn hạn mức OpenAI"]
        direction TB
        unit["pytest tests/unit<br/>OpenAI giả lập"]
        integ["TEST_POSTGRES=1 pytest tests/integration<br/>PostgreSQL thật"]
        arch["test_architecture.py (trong unit)<br/>chiều import giữa các tầng"]
        evalr["make evaluate<br/>40 câu (bộ cũ)"]
        evalx["make evaluate RETRIEVAL_CASES=…extended<br/>46 câu · SEARCH_TOOL=1 đo công cụ search"]
        webt["npm test<br/>test lớp API web"]
        taste["Taste Skill khi sửa giao diện<br/>lint.mjs · inspect.mjs"]
    end
    subgraph paid["Tốn token OpenAI · tối đa 3 lượt/lần, 2 lần/câu"]
        evalc["make evaluate-chat<br/>44 câu · ONLY=A01… chạy riêng vài câu<br/>JUDGE=1: chấm riêng đáp án có nguồn"]
    end

    unit ~~~ integ ~~~ arch ~~~ evalr ~~~ evalx ~~~ webt ~~~ taste
    code(["Sửa code"]) -->|"chạy sau mỗi thay đổi"| free
    free -->|"chốt kết quả"| paid

    classDef code fill:#dcfce7,stroke:#16a34a,color:#14532d
    classDef llm fill:#ffedd5,stroke:#ea580c,color:#7c2d12
    class unit,integ,arch,evalr,evalx,webt,taste code
    class evalc llm
```

Bộ câu: [retrieval_queries.json](../../backend/tests/fixtures/retrieval_queries.json), [retrieval_queries_extended.json](../../backend/tests/fixtures/retrieval_queries_extended.json), [chat_cases.json](../../backend/tests/fixtures/chat_cases.json). Kết quả từng bước: [roadmap.md](../roadmap.md), quyết định và lý do: [decisions.md](../decisions.md).

## Chẩn đoán kết quả model không hợp lệ

`generator` cập nhật `last_model` trong ContextVar `ChatMetrics` cho từng HTTP; `rag/agent/loop` ghi `agent_output_error` khi thiếu function_call hoặc `FinalAnswer` sai schema. Trường validation đi qua allowlist schema, khóa lạ bị che, tối đa 20 lỗi; không log nội dung đầu ra. `final_answer` sai vẫn kết thúc ngay. [Runbook](../agent/performance.md#chẩn-đoán-lỗi-đầu-ra-502).

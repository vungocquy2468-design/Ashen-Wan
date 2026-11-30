# Sơ đồ kiến trúc Ashen Wan

Tài liệu này vẽ dự án bằng [Mermaid](https://mermaid.js.org/). Mở bằng Markdown Preview có hỗ trợ Mermaid (VS Code: extension Markdown Preview Mermaid Support) hoặc xem trực tiếp trên GitHub/GitLab. Sơ đồ đọc từ tổng quan xuống chi tiết; mỗi sơ đồ có vài dòng giải thích và liên kết tới tài liệu sâu hơn.

| # | Sơ đồ | Trả lời câu hỏi |
|---|---|---|
| 0 | [Luồng một câu hỏi — đọc nhanh](#0-luồng-một-câu-hỏi--đọc-nhanh) | Đọc nhanh bằng chữ: câu hỏi đi qua những bước nào, đoạn nào là agent? |
| 1 | [Tổng quan hệ thống](#1-tổng-quan-hệ-thống) | Có những dịch vụ nào, chạy ở cổng nào, nói chuyện với nhau ra sao? |
| 2 | [Kiến trúc tầng backend](#2-kiến-trúc-tầng-backend) | File nào thuộc tầng nào, tầng nào được gọi tầng nào? |
| 3 | [Nạp dữ liệu và tạo vector](#3-nạp-dữ-liệu-và-tạo-vector) | CSV đi vào PostgreSQL và Qdrant thế nào? |
| 4 | [Một câu hỏi chat đi qua đâu](#4-một-câu-hỏi-chat-đi-qua-đâu) | Từ lúc bấm gửi đến lúc có câu trả lời, gọi những gì, tốn mấy request Gemini? |
| 5 | [Tra cứu bằng chứng](#5-tra-cứu-bằng-chứng) | Bằng chứng được chọn theo quy tắc nào? |
| 6 | [Router và planner](#6-router-và-planner-câu-phức) | Câu phức được tra thêm thế nào mà không gọi LLM? |
| 7 | [Kiểm tra câu trả lời](#7-kiểm-tra-câu-trả-lời) | Nguồn, số liệu và tên được kiểm ra sao? |
| 8 | [Mô hình dữ liệu](#8-mô-hình-dữ-liệu-postgresql) | Bốn bảng PostgreSQL liên kết với nhau thế nào? |
| 9 | [Giao diện web](#9-giao-diện-web) | Component React nào gọi gì? |
| 10 | [Kiểm thử và đánh giá](#10-kiểm-thử-và-đánh-giá) | Lệnh nào đo phần nào, có tốn hạn mức Gemini không? |

Quy ước màu dùng chung: **hồng viền đậm, khung nét đứt "AGENT"** là agent, **xanh dương** là giao diện/API, **xanh lá** là xử lý bằng code không phải agent, **cam** là Gemini (tốn request), **tím** là lưu trữ, **xám** là thành phần chưa dùng hoặc tùy chọn.

### Đoạn nào là agent?

Agent ở đây là phần **tự lập kế hoạch và tự chọn công cụ tra cứu** cho từng câu hỏi. Khác với agent thông thường, bên lập kế hoạch là **code** chứ không phải LLM, nên agent không tốn request Gemini. Agent **chỉ chạy cho câu phức** (so sánh, nhiều đối tượng, xếp hạng, nhiều bước); câu đơn đi thẳng luồng thường.

| | Phần | File | Agent? |
|---|---|---|---|
| 1 | Router: phân loại câu đơn / câu phức | `agent/router.py` | **Agent** |
| 2 | Planner: chọn kế hoạch, gọi công cụ theo từng bước | `agent/planner.py` | **Agent** |
| 3 | Công cụ tra cứu planner gọi (thông tin, biến thể, xếp hạng, quan hệ…) | `agent/tools.py` | **Agent** |
| 4 | Validator: lược câu có số/tên không có nguồn | `agent/validator.py` | **Agent** (chỉ áp cho câu phức) |
| 5 | Điều phối agent: chạy planner, gộp bằng chứng, gọi validator | `evidence.py` | **Agent** (phần điều phối) |
| 6 | Tra cứu thường: tên, biến thể, vector | `retriever.py` và các file đi kèm | Không |
| 7 | Bảng chỉ số đọc từ `facts` | `stats.py` (gọi qua `evidence.py`) | Không — chạy cho mọi câu |
| 8 | Gemini viết câu trả lời, kiểm ID nguồn | `generator.py`, `citations.py` | Không |

Trong các sơ đồ, agent xuất hiện ở sơ đồ [2](#2-kiến-trúc-tầng-backend), [4](#4-một-câu-hỏi-chat-đi-qua-đâu), [6](#6-router-và-planner-câu-phức) và [7](#7-kiểm-tra-câu-trả-lời); sơ đồ 3, 5, 8, 9, 10 không có agent.

---

## 0. Luồng một câu hỏi — đọc nhanh

Bản chữ của sơ đồ 4, đọc theo trục dọc bên trái từ trên xuống. Hai hộp `[AGENT]` là phần agent, chỉ chạy cho câu phức; mọi bước khác chạy cho mọi câu.

```text
Câu hỏi
   │
   ├── "Bạn là ai?" ──────────► Trả lời cố định "Tôi là Ashen Wan…" (0 request)
   ▼
Tra cứu thường (code, không gọi LLM) — chạy cho MỌI câu
   tên đầy đủ · tên ngắn NPC · sửa tên gõ sai · cấp/infusion · tìm theo nghĩa
   │
   ▼
┌─ [AGENT] Router + Planner + Tools — code, không gọi LLM ─────────────────┐
│ Router (quy tắc, khớp tiếng Việt có dấu)                                 │
│   ├── Câu đơn ──────────► bỏ qua agent, giữ bằng chứng tra cứu           │
│   └── Câu phức: so sánh · nhiều đối tượng · xếp hạng · nhiều bước        │
│         ▼                                                                │
│       Planner + Tools: tra từng đối tượng · biến thể · xếp hạng          │
│                        đi theo quan hệ · tìm vị trí                      │
│         ├── lỗi ──► bỏ qua agent, giữ bằng chứng tra cứu                 │
│         └── đạt ──► gộp: bằng chứng agent trước, tra cứu sau, ≤ 12 đoạn  │
└──────────────────────────────────────────────────────────────────────────┘
   │
   ▼
Bảng chỉ số đọc thẳng từ facts (mọi câu, ≤ 10 dòng, mỗi dòng có nguồn)
   │
   ├── không có bằng chứng ──► "Chưa đủ bằng chứng" (0 request)
   ▼
Gemini viết câu trả lời — ĐÚNG 1 request
   ├── cần hỏi lại ──────────► hỏi lại người dùng
   ├── báo thiếu bằng chứng ─► "Chưa đủ bằng chứng"
   ▼
┌─ [AGENT] Validator — chỉ câu phức, code ─────────────────────────────────┐
│ Kiểm từng câu: số và tên phải có trong nguồn đã trích hoặc bảng chỉ số   │
│   ├── lược hết ──► "Chưa đủ bằng chứng"                                  │
│   └── còn câu ──► bỏ câu sai, thêm ghi chú "đã lược" vào cảnh báo        │
└──────────────────────────────────────────────────────────────────────────┘
   │
   ▼
Kiểm ID nguồn, chuẩn hóa ký hiệu [1] [2]
   │
   ▼
Trả về web: câu trả lời · nguồn · bảng chỉ số · cảnh báo
   mode = "agentic" (câu phức) hoặc structured / hybrid / semantic
```

**Khác gì so với thiết kế ban đầu (trước Phần B):**

| Thiết kế ban đầu | Hiện tại | Lý do |
|---|---|---|
| Vòng lặp agent tối đa 4 bước, Gemini function calling chọn tool | Planner **bằng code** chọn tool, 0 request | Mỗi câu chỉ được 1 request; function calling cần ít nhất 2 |
| Câu phức đi agent **thay** pipeline | Tra cứu thường chạy cho mọi câu, agent **bổ sung** bằng chứng | Chỉ dùng agent thì có câu pipeline trả lời đúng lại bị sai (Pharis's Hat và leather armor) |
| Câu đơn "thiếu bằng chứng" thì chuyển sang agent | Không chuyển; câu đơn chỉ qua tra cứu thường | Hàm `escalate()` trong `router.py` có sẵn nhưng chưa được nối vào luồng |
| Validator lỗi / 429 / timeout → trả kết quả pipeline cũ | Validator **lược câu** không có nguồn; Gemini lỗi 429/503 thì thử model dự phòng | Không có request thứ hai để viết lại; lược câu sai vẫn giữ phần đúng |
| Không có bảng chỉ số | Bảng chỉ số đọc thẳng từ `facts`, mỗi dòng có nguồn | Số liệu luôn đủ và đúng, không phụ thuộc Gemini chép lại |

---

## 1. Tổng quan hệ thống

```mermaid
%%{init: {"flowchart": {"nodeSpacing": 50, "rankSpacing": 120, "curve": "basis"}}}%%
flowchart LR
    subgraph client["Người dùng"]
        direction TB
        user(["Trình duyệt"])
        bot["Discord bot<br/>(khung, chưa có code)"]
    end

    subgraph app["Ứng dụng — Docker"]
        direction TB
        web["Web React + Vite<br/>:25173"]
        backend["Backend FastAPI<br/>:28000<br/>có agent cho câu phức"]
    end

    subgraph data["Lưu trữ — Docker"]
        direction TB
        pg[("PostgreSQL 18 · :25432<br/>entities · chunks · facts · relations")]
        qd[("Qdrant 1.20 · :26333<br/>34.676 vector 1.024 chiều")]
        rd[("Redis 8 · :26379")]
    end

    subgraph ai["Model AI"]
        direction TB
        qwen["Qwen3-Embedding-0.6B<br/>chạy local CPU/GPU"]
        gemini["Gemini 3.5 Flash-Lite<br/>Google API"]
    end

    user -->|"HTTP"| web
    web -->|"proxy /api"| backend
    bot -.->|"dự kiến"| backend
    backend -->|"SQL chỉ đọc"| pg
    backend -->|"tìm theo nghĩa"| qd
    backend -.->|"health check"| rd
    backend -->|"vector câu hỏi"| qwen
    backend -->|"1 request mỗi câu"| gemini

    classDef ui fill:#dbeafe,stroke:#2563eb,color:#1e3a8a
    classDef code fill:#dcfce7,stroke:#16a34a,color:#14532d
    classDef llm fill:#ffedd5,stroke:#ea580c,color:#7c2d12
    classDef store fill:#ede9fe,stroke:#7c3aed,color:#3b0764
    classDef idle fill:#f3f4f6,stroke:#9ca3af,color:#4b5563,stroke-dasharray: 4 3
    class user,web,backend ui
    class qwen code
    class gemini llm
    class pg,qd store
    class rd,bot idle
```

- Dữ liệu được nạp trước bằng `make ingest` và `make index` (sơ đồ 3), không nằm trên đường xử lý câu hỏi.
- Mọi cổng chỉ mở trên `127.0.0.1`, riêng web có thể mở LAN bằng `WEB_BIND=0.0.0.0` ([frontend.md](frontend.md)).
- Redis hiện chỉ được kiểm tra kết nối ở `/api/health/connections`; `cache.py`, `rate_limit.py` còn trống.
- `bot/` mới có khung thư mục, các file mã nguồn đang rỗng.
- Lệnh chạy: [makefile.md](makefile.md). Cấu hình cổng: [docker-compose.yml](../docker-compose.yml).

---

## 2. Kiến trúc tầng backend

Nguyên tắc **API → service → RAG → storage**: tầng trên chỉ gọi tầng dưới. [test_architecture.py](../backend/tests/unit/test_architecture.py) đọc câu lệnh import để chặn vi phạm mới.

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
        chat_svc["chat_service.py<br/>điều phối một lượt hỏi đáp"]
    end

    subgraph rag["③ Tầng RAG — app/rag"]
        direction LR
        retriever["<b>Tra cứu thường</b><br/>retriever.py<br/>search_query · entity_resolution<br/>query_intent · embeddings"]
        subgraph agentbox["AGENT — chỉ câu phức, 0 request"]
            evidence["<b>Agent</b><br/>evidence.py (điều phối)<br/>agent/router · planner<br/>agent/tools · validator"]
        end
        stats["<b>Bảng chỉ số</b><br/>stats.py<br/>mọi câu"]
        generator["<b>Viết câu trả lời</b><br/>generator.py + prompts/answer.md<br/>citations.py"]
    end

    subgraph storage["④ Tầng storage — app/storage"]
        direction LR
        repo[("postgres/<br/>repositories.py")]
        vstore[("qdrant/<br/>vector_store.py")]
        rclient[("redis/<br/>client.py")]
    end

    gemini(["Gemini API"])

    r_chat --> chat_svc
    r_search --> retriever
    r_ent --> repo
    r_health --> rclient
    chat_svc -->|"1. tra cứu"| retriever
    chat_svc -->|"2. câu phức"| evidence
    chat_svc -->|"3. bảng chỉ số"| stats
    chat_svc -->|"4. viết + kiểm nguồn"| generator
    retriever --> repo
    retriever --> vstore
    evidence --> repo
    stats --> repo
    generator -->|"1 request"| gemini

    classDef ui fill:#dbeafe,stroke:#2563eb,color:#1e3a8a
    classDef code fill:#dcfce7,stroke:#16a34a,color:#14532d
    classDef llm fill:#ffedd5,stroke:#ea580c,color:#7c2d12
    classDef store fill:#ede9fe,stroke:#7c3aed,color:#3b0764
    class r_chat,r_search,r_ent,r_health,chat_svc ui
    classDef agent fill:#fce7f3,stroke:#db2777,stroke-width:3px,color:#831843
    class retriever,stats code
    class evidence agent
    class generator,gemini llm
    class repo,vstore,rclient store
    style agentbox fill:#fdf2f8,stroke:#db2777,stroke-width:2px,stroke-dasharray: 6 4,color:#831843
```

Các khối trong tầng RAG, mỗi khối là các file sau:

| Khối | File | Việc chính |
|---|---|---|
| Tra cứu | `retriever.py`, `search_query.py`, `entity_resolution.py`, `query_intent.py`, `embeddings.py` | Tìm bằng chứng theo tên, cấp/infusion, ý định câu hỏi và vector (sơ đồ 5) |
| **Agent** | `evidence.py` (phần điều phối), `agent/router.py`, `agent/planner.py`, `agent/tools.py`, `agent/validator.py` | Chỉ câu phức: tra thêm từng đối tượng, lược câu không có nguồn (sơ đồ 6, 7) |
| Bảng chỉ số | `stats.py` (gọi qua `evidence.py`) | Mọi câu: dựng bảng chỉ số từ `facts`, không phải agent |
| Viết câu trả lời | `generator.py`, `prompts/answer.md`, `citations.py` | Gọi Gemini đúng một lần, kiểm ID nguồn |

Schema request/response (`ChatRequest`, `ChatResponse`, `StatRow`, `Source`) nằm ở `app/api/schemas/`. Hàm xử lý chữ dùng chung nằm ở `app/text.py`, không phụ thuộc module nào khác của dự án nên tầng nào cũng dùng được.

Nợ kiến trúc còn lại (theo dõi trong [roadmap.md](roadmap.md#kiến-trúc--sửa-dần)):

| # | Vi phạm | Hướng sửa |
|---|---|---|
| K2 | `storage/qdrant` import cấu hình embedding từ `rag/embeddings.py` | Tách cấu hình embedding ra module không phụ thuộc model |
| K3 | `rag/citations.py`, `services/chat_service.py` import schema tầng API | Chuyển kiểu dùng chung xuống tầng dưới |
| K4 | `rag/pipeline.py`, `rag/reranker.py` rỗng | Xóa hoặc giữ đến khi có code |

---

## 3. Nạp dữ liệu và tạo vector

```mermaid
%%{init: {"flowchart": {"nodeSpacing": 40, "rankSpacing": 80, "curve": "basis"}}}%%
flowchart LR
    subgraph src["data/categories_vs1"]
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
        t_ent[("entities<br/>27.253")]
        t_fact[("facts<br/>27.253")]
        t_chunk[("chunks<br/>34.676")]
        t_rel[("relations<br/>26.197")]
    end

    index["Tạo vector<br/>bỏ qua đoạn văn<br/>không đổi"]
    qwen["Qwen3-Embedding-0.6B<br/>1.024 chiều"]
    qd[("Qdrant<br/>ashen_chunks_qwen3_v1")]

    src --> validate
    validate -->|"make validate-data"| validate_ok(["chỉ kiểm, không ghi"])
    validate -->|"make ingest"| ingest
    ingest -->|"ghi 4 bảng"| pg
    pg -->|"make index<br/>đọc bảng chunks"| index --> qwen --> qd

    classDef code fill:#dcfce7,stroke:#16a34a,color:#14532d
    classDef store fill:#ede9fe,stroke:#7c3aed,color:#3b0764
    class validate,ingest,index,qwen,validate_ok code
    class t_ent,t_fact,t_chunk,t_rel,qd store
```

- `make migrate` tạo bảng (Alembic) và bật `pg_trgm` trước khi `make ingest`.
- `facts` lưu toàn bộ cột của từng bản ghi dạng JSONB; bảng chỉ số trong câu trả lời đọc thẳng từ đây.
- Chi tiết định dạng: [data-format.md](data-format.md). Vận hành: [operations.md](operations.md).

---

## 4. Một câu hỏi chat đi qua đâu

Ví dụ câu phức "Claymore Heavy +10 và Lothric Knight Sword Heavy +10 cái nào mạnh hơn?". Hai vùng nền hồng là **agent**; câu đơn đi cùng đường nhưng không vào hai vùng đó.

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant W as Web React
    participant S as chat_service
    participant T as Tra cứu thường
    participant E as evidence.py
    box rgb(252, 231, 243) AGENT — chỉ câu phức
        participant P as Router + Planner + Tools
        participant V as Validator
    end
    participant DB as PostgreSQL
    participant Q as Qdrant
    participant G as Gemini

    U->>W: Gõ câu hỏi, Enter
    W->>S: POST /api/chat (câu hỏi, 2 lượt trước)
    alt Hỏi "bạn là ai"
        S-->>W: "Tôi là Ashen Wan…" (0 request)
    end
    S->>T: Tìm bằng chứng (ghép câu trước nếu là câu tiếp nối)
    T->>DB: Tên, biến thể, đoạn văn theo phần
    T->>Q: Tìm theo nghĩa (bỏ dòng nâng cấp)
    T-->>S: Bằng chứng tra cứu và chế độ
    S->>E: Gom bằng chứng (AGENTIC_CHAT bật)
    rect rgb(252, 231, 243)
        Note over E,P: AGENT — router phân loại câu, câu đơn thì dừng ở đây
        E->>P: Lập kế hoạch cho câu phức (lỗi thì bỏ qua)
        P->>DB: Tra từng đối tượng, biến thể, quan hệ
        P-->>E: Lý do, các bước đã chạy, bằng chứng
        Note over E: Bằng chứng agent trước, tra cứu sau, tối đa 12 đoạn
    end
    E->>DB: Đọc chỉ số gốc → bảng Thông số (mọi câu, tối đa 10 dòng)
    E-->>S: Bằng chứng, bảng chỉ số, có phải câu phức
    alt Không có bằng chứng có URL
        S-->>W: "Chưa đủ bằng chứng" (0 request)
    else Có bằng chứng
        S->>G: Câu hỏi + bằng chứng kèm chỉ số — request duy nhất
        G-->>S: Câu trả lời, danh sách nguồn đã dùng
        rect rgb(252, 231, 243)
            S->>V: AGENT — kiểm số liệu và tên (chỉ câu phức)
            V-->>S: Lược câu có số hoặc tên không có nguồn
        end
        S->>S: Kiểm ID nguồn, chuẩn hóa ký hiệu [1] [2]
        S-->>W: Câu trả lời, nguồn, bảng chỉ số, cảnh báo
    end
    W-->>U: Câu trả lời, bảng Thông số, nguồn [1] [2]
```

Chi phí mỗi câu: **0 request** khi hỏi danh tính hoặc không có bằng chứng, **1 request** trong mọi trường hợp còn lại. Model dự phòng chỉ được gọi khi model chính trả 429/503. Chi tiết từng bước: [code-guide.md — mục 5](code-guide.md#chat), [api.md](api.md).

---

## 5. Tra cứu bằng chứng

**Không phải agent.** Đây là tra cứu thường, chạy cho mọi câu hỏi theo quy tắc cố định; agent (sơ đồ 6) chỉ bổ sung thêm cho câu phức.

```mermaid
%%{init: {"flowchart": {"nodeSpacing": 45, "rankSpacing": 60, "curve": "basis"}}}%%
flowchart TD
    classDef default fill:#f0fdf4,stroke:#16a34a,color:#14532d
    q(["Câu hỏi"]) --> names["Tìm tên đầy đủ<br/>có trong câu"]
    names --> hasname{"Có tên<br/>đầy đủ?"}
    hasname -- "Không / câu hỏi dịch vụ" --> alias["Đoán tên ngắn<br/>Andre, Rosaria"]
    alias --> many{"Nhiều đối tượng<br/>trùng tên?"}
    many -- "Có" --> amb["Bằng chứng cho tối đa 3,<br/>NPC trước"]:::out
    many -- "Không" --> fix
    hasname -- "Có" --> fix["Sửa tên gõ sai (pg_trgm)<br/>bỏ từ trùng infusion giả"]
    fix --> strict{"Có cấp +N<br/>hoặc infusion?"}
    strict -- "Có, không tìm được tên" --> empty1["Rỗng + cảnh báo"]:::warn
    strict -- "Có" --> variant["Lấy danh sách biến thể<br/>chọn đúng cấp/infusion"]
    variant --> exact{"Đúng biến thể<br/>tồn tại?"}
    exact -- "Có" --> structured["Chế độ structured<br/>đoạn văn đúng cấp/infusion"]:::out
    exact -- "Không" --> empty2["Rỗng + cảnh báo,<br/>không thay biến thể khác"]:::warn
    strict -- "Không" --> topic{"Hỏi học phép<br/>không nêu tên?"}
    topic -- "Có" --> teach["Tìm NPC dạy nhóm phép<br/>+ tìm theo nghĩa trong NPC"]
    topic -- "Không, có tên" --> named["Đoạn văn của đối tượng<br/>ưu tiên phần hợp câu hỏi"]
    topic -- "Không, không tên" --> phrase["Đoạn văn nhắc tới<br/>cụm tên trong câu"]
    teach & named & phrase --> vec["Tìm theo nghĩa trong Qdrant<br/>bỏ dòng nâng cấp vũ khí/khiên"]
    vec --> rrf["Trộn thứ hạng SQL + vector<br/>(RRF)"]
    rrf --> mode{"Có kết quả<br/>SQL?"}
    mode -- "Có" --> hybrid["Chế độ hybrid"]:::out
    mode -- "Không" --> semantic["Chế độ semantic"]:::out

    classDef out fill:#dcfce7,stroke:#16a34a,color:#14532d
    classDef warn fill:#fef3c7,stroke:#d97706,color:#78350f
```

Quy tắc an toàn: câu nêu cấp/infusion mà không có đúng biến thể thì **trả rỗng kèm cảnh báo**, không lấy biến thể khác thay. Đo bằng `make evaluate`: bộ cũ 40/40, bộ mở rộng 45/46 khi có planner ([roadmap.md](roadmap.md)).

---

## 6. Router và planner (câu phức)

Toàn bộ khung hồng là **agent**: code lên kế hoạch và chạy tool; Gemini không chọn tool vì function calling cần ít nhất 2 request. Ô "Gộp bằng chứng" (xanh lá) nằm ngoài agent.

```mermaid
%%{init: {"flowchart": {"nodeSpacing": 45, "rankSpacing": 60, "curve": "basis"}}}%%
flowchart TD
    q(["Câu hỏi"]) --> rn

    subgraph agentbox["AGENT — router + planner + tools, 0 request"]
        rn["Nhận tên trong câu<br/>tên đầy đủ + tên ngắn NPC"]
        rn --> route{"Router phân loại câu<br/>quy tắc, khớp tiếng Việt có dấu"}

        route -- "So sánh /<br/>nhiều đối tượng" --> cmp1["Chỉ số biến thể<br/>của mọi đối tượng trước"]
        cmp1 --> cmp2["Thông tin chung từng đối tượng<br/>2 đoạn khi câu nêu cấp/infusion"]

        route -- "Xếp hạng" --> rank["Xếp hạng top 5 bằng SQL<br/>chỉ số · cấp · infusion đọc từ câu"]

        route -- "Nhiều bước" --> ms{"Có tên?"}
        ms -- "Có" --> m1["Thông tin đối tượng đầu"]
        m1 --> m2["Đi theo quan hệ<br/>trong bảng relations"]
        m2 --> m3["Tìm đối tượng khác<br/>có nhắc tới tên đó"]
        m3 --> m4["Thông tin đối tượng tìm được<br/>phần vị trí nếu hỏi ở đâu"]
        ms -- "Không, hỏi người dạy" --> t1["Tìm NPC dạy nhóm phép"] --> t2["Vị trí từng người dạy"]
    end

    route -- "Câu đơn" --> none["Không qua agent<br/>chỉ dùng tra cứu thường"]:::muted
    cmp2 & rank & m4 & t2 --> merge["Gộp bằng chứng<br/>agent trước, tra cứu sau, bỏ trùng"]
    merge --> out(["Gửi Gemini — 1 request"]):::llm

    classDef agent fill:#fce7f3,stroke:#db2777,stroke-width:3px,color:#831843
    classDef code fill:#dcfce7,stroke:#16a34a,color:#14532d
    classDef muted fill:#f3f4f6,stroke:#9ca3af,color:#4b5563
    classDef llm fill:#ffedd5,stroke:#ea580c,color:#7c2d12
    class rn,route,cmp1,cmp2,rank,ms,m1,m2,m3,m4,t1,t2 agent
    class q,merge code
    style agentbox fill:#fdf2f8,stroke:#db2777,stroke-width:2px,stroke-dasharray: 6 4,color:#831843
```

| Lý do router (mã trong code) | Dấu hiệu | Ví dụ |
|---|---|---|
| Nhiều đối tượng (`multiple_entities`) | 2 tên trở lên **và** từ nối (và, and, or, vs) | Karla và Cornyx dạy những loại phép nào? |
| So sánh (`comparison`) | so sánh, hơn, better, stronger… | Claymore Heavy +10 và Lothric Knight Sword Heavy +10 cái nào mạnh hơn? |
| Xếp hạng (`ranking`) | mạnh nhất, cao nhất, top N, best… | Vũ khí Heavy +10 nào mạnh nhất? |
| Nhiều bước (`multi_step`) | rồi, người đó, boss đó, and where… | Linh hồn boss nào tạo Moonlight Greatsword và boss đó ở đâu? |

Planner **bổ sung, không thay** pipeline, nên kết quả không tệ hơn pipeline. Lỗi planner được rollback trong savepoint rồi dùng bằng chứng pipeline. Chi tiết: [roadmap.md — Phần B](roadmap.md#phần-b--agentic-rag-đúng-1-request-llm-mỗi-câu).

---

## 7. Kiểm tra câu trả lời

```mermaid
%%{init: {"flowchart": {"nodeSpacing": 60, "rankSpacing": 55, "curve": "basis"}}}%%
flowchart TD
    classDef default fill:#f0fdf4,stroke:#16a34a,color:#14532d
    draft(["Câu trả lời từ Gemini<br/>kèm nguồn đã dùng"]) --> clar{"Gemini cần<br/>hỏi lại?"}
    clar -- "Có" --> ask["Trả câu hỏi lại,<br/>không nguồn"]:::warn
    clar -- "Không" --> insuf{"Gemini báo<br/>thiếu bằng chứng?"}
    insuf -- "Có" --> refuse1["Chưa đủ bằng chứng"]:::warn
    insuf -- "Không" --> ag{"Câu phức?"}

    subgraph agentbox["AGENT — validator, chỉ câu phức"]
        drop["Kiểm từng câu: số và tên phải có<br/>trong nguồn đã trích hoặc bảng chỉ số<br/>câu sai bị lược, thêm ghi chú"]
        drop --> left{"Còn câu nào?"}
    end

    ag -- "Có" --> drop
    left -- "Không" --> refuse2["Chưa đủ bằng chứng<br/>(đã lược hết)"]:::warn
    left -- "Có" --> cite
    ag -- "Không" --> cite["Kiểm nguồn<br/>ID có thật, không URL tự bịa,<br/>ký hiệu khớp danh sách"]
    cite --> fmt["Chuẩn hóa ký hiệu nguồn<br/>[1, 2] → [1] [2]"] --> ok(["Trả về web"]):::okc

    classDef agent fill:#fce7f3,stroke:#db2777,stroke-width:3px,color:#831843
    classDef warn fill:#fef3c7,stroke:#d97706,color:#78350f
    classDef okc fill:#dcfce7,stroke:#16a34a,color:#14532d
    class drop,left agent
    style agentbox fill:#fdf2f8,stroke:#db2777,stroke-width:2px,stroke-dasharray: 6 4,color:#831843
```

Chỉ khung hồng là **agent** (validator); các bước kiểm nguồn còn lại chạy cho mọi câu. Bảng chỉ số không cần kiểm: code đọc thẳng từ `facts`, mỗi dòng mang `source_url` của bản ghi. Validator chỉ kiểm phần chữ do Gemini viết.

---

## 8. Mô hình dữ liệu PostgreSQL

```mermaid
erDiagram
    ENTITIES ||--|| FACTS : "cùng khóa (table_name, entity_id)"
    ENTITIES ||--o{ CHUNKS : "có các đoạn văn"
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

Số dòng hiện có: entities 27.253 (39 loại bảng), facts 27.253, chunks 34.676, relations 26.197. `pg_trgm` hỗ trợ khớp tên gõ sai. Định nghĩa bảng: [models.py](../backend/app/storage/postgres/models.py).

---

## 9. Giao diện web

```mermaid
flowchart TB
    main["main.tsx"] --> app["App.tsx"] --> page["pages/ChatPage.tsx"]
    page --> hook["hooks/useChat.ts<br/>giữ cuộc trò chuyện, hủy khi dừng chờ"]
    page --> side["components/Sidebar.tsx<br/>Khám phá · lịch sử phiên"]
    page --> input["components/MessageInput.tsx<br/>gửi / dừng chờ"]
    page --> list["components/MessageList.tsx<br/>câu hỏi, trả lời, bonfire khi chờ"]
    list --> statt["components/StatTable.tsx<br/>bảng Thông số theo loại"]
    list --> srcl["components/SourceList.tsx<br/>nguồn [1] [2]"]
    hook --> chatapi["api/chat.ts<br/>gửi câu hỏi, kiểm dữ liệu trả về"]
    chatapi --> client["api/client.ts<br/>gọi HTTP, mã khách, giới hạn thời gian"]
    client -->|"POST /api/chat qua proxy Vite"| backend(["Backend :28000"])
    side & srcl --> icons["ui/icons.ts<br/>icon DS3, câu hỏi mẫu"]

    classDef ui fill:#dbeafe,stroke:#2563eb,color:#1e3a8a
    classDef code fill:#dcfce7,stroke:#16a34a,color:#14532d
    class main,app,page,side,input,list,statt,srcl ui
    class hook,chatapi,client,icons code
```

Asset giao diện (khung menu, icon, bonfire) và nguồn của từng file: [web/public/ui/ds3/README.md](../web/public/ui/ds3/README.md). Thứ tự đọc và kiểm tra: [frontend.md](frontend.md).

---

## 10. Kiểm thử và đánh giá

```mermaid
%%{init: {"flowchart": {"nodeSpacing": 40, "rankSpacing": 90, "curve": "basis"}}}%%
flowchart LR
    subgraph free["Không tốn hạn mức Gemini"]
        direction TB
        unit["pytest tests/unit<br/>270 test · Gemini giả lập"]
        integ["TEST_POSTGRES=1 pytest tests/integration<br/>65 test · PostgreSQL thật"]
        arch["test_architecture.py (trong unit)<br/>chiều import giữa các tầng"]
        evalr["make evaluate<br/>40 câu (bộ cũ)"]
        evalx["make evaluate RETRIEVAL_CASES=…extended<br/>46 câu · thêm AGENTIC=1"]
        webt["npm test<br/>9 test lớp API web"]
        taste["Taste Skill khi sửa giao diện<br/>lint.mjs · inspect.mjs"]
    end
    subgraph paid["Tốn hạn mức: 1 request mỗi câu"]
        evalc["make evaluate-chat<br/>42 câu · ONLY=A01… chạy riêng vài câu"]
    end

    unit ~~~ integ ~~~ arch ~~~ evalr ~~~ evalx ~~~ webt ~~~ taste
    code(["Sửa code"]) -->|"chạy sau mỗi thay đổi"| free
    free -->|"chốt kết quả"| paid

    classDef code fill:#dcfce7,stroke:#16a34a,color:#14532d
    classDef llm fill:#ffedd5,stroke:#ea580c,color:#7c2d12
    class unit,integ,arch,evalr,evalx,webt,taste code
    class evalc llm
```

Bộ câu: [retrieval_queries.json](../backend/tests/fixtures/retrieval_queries.json), [retrieval_queries_extended.json](../backend/tests/fixtures/retrieval_queries_extended.json), [chat_cases.json](../backend/tests/fixtures/chat_cases.json). Kết quả từng bước: [roadmap.md](roadmap.md), quyết định và lý do: [decisions.md](decisions.md).

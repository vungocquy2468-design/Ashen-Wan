# Lộ trình cải tiến tra cứu và Agentic RAG

Lập ngày 30/11/2026. Nguyên tắc chung:

- **Đo trước, sửa sau.** Mỗi bước chỉ một thay đổi, chạy lại toàn bộ bộ đánh giá để biết cải thiện hay hỏng đến từ đâu.
- **Rẻ trước, phức tạp sau.** Bước có điều kiện chỉ làm khi số liệu cho thấy cần; bỏ qua cũng là kết quả tốt.
- **Không làm hỏng nhánh `structured`.** Câu biến thể chính xác (cấp/infusion) phải giữ nguyên kết quả.
- Đo bằng `make evaluate` (không gọi Gemini) là chính; `make evaluate-chat` tốn hạn mức, chỉ chạy khi chốt kết quả.

Trạng thái: ☐ chưa làm · ◐ đang làm · ☑ xong · ⊘ bỏ qua theo số liệu.

---

## Phần A — Tối ưu tra cứu

| # | Trạng thái | Việc | Cụ thể | Điều kiện hoàn thành |
|---|---|---|---|---|
| A1 | ☑ | Mở rộng bộ đánh giá | Thêm câu lỗi từ [chat-evaluation.md](chat-evaluation.md), sai chính tả/viết tắt, từ khóa hiếm, từ trùng infusion, câu nhiều bước/so sánh. Gắn nhóm từng câu, chạy baseline. | Có baseline theo nhóm |
| A2 | ☑ | Sửa nhận nhầm infusion | Chỉ coi "Dark/Fire…" là infusion khi đi kèm tên vũ khí có biến thể đó (`get_upgrade_variants`). | Ca `Karla dark sorceries` đạt; nhóm cũ không giảm |
| A3 | ☑ | Khớp tên mờ `pg_trgm` | Migration bật extension (không cần index GIN: chiều so khớp này index không hỗ trợ); chỉ dùng cho câu hỏi biến thể khi khớp chính xác thất bại; hòa điểm thì không đoán. | Nhóm sai chính tả cải thiện, nhóm khác không giảm |
| A4 | ☐ | BM25 (Postgres FTS) — *có điều kiện* | Chỉ làm khi nhóm từ khóa hiếm vẫn lỗi. Cột `tsvector` cho `chunks`, thêm làm danh sách thứ ba của RRF ở nhánh `hybrid`/`semantic`. | Nhóm từ khóa hiếm cải thiện, độ trễ tăng ít |
| A5 | ☐ | Reranker — *có điều kiện* | Chỉ làm khi còn lỗi xếp hạng. `Qwen3-Reranker-0.6B` cho top 15–20, sau cờ cấu hình. | Độ chính xác tăng rõ, độ trễ chấp nhận được |

### Kết quả theo bước

Chạy `make evaluate RETRIEVAL_CASES=retrieval_queries_extended.json`; bộ cũ (`make evaluate`) phải luôn 40/40.

| Bước | chat_regression | typo | rare_keyword | infusion_word | multi_hop | Tổng mở rộng | Bộ cũ |
|---|---|---|---|---|---|---|---|
| Baseline (A1, 30/11) | 13/13 | 5/7 | 4/5 | 4/7 | 5/8 | **31/40** | 40/40 |
| A2 — bỏ infusion giả (30/11) | 13/13 | 5/7 | 4/5 | **7/7** | 5/8 | **34/40** | 40/40 |
| A3 — khớp tên mờ (30/11) | 13/13 | **7/7** | 4/5 | 7/7 | 5/8 | **36/40** | 40/40 |

Chi tiết: [decisions.md — A1](decisions.md#30112026--a1-bộ-đánh-giá-tra-cứu-mở-rộng-và-baseline), [A2](decisions.md#30112026--a2-không-hiểu-nhầm-từ-thường-là-infusion), [A3](decisions.md#30112026--a3-khớp-tên-gõ-sai-bằng-pg_trgm).

**Còn lại sau A3 (4 câu):** 1 rare_keyword (Velka → `Halberd` thay vì `Red Hilted Halberd`) — ứng viên cho A4; 3 multi_hop (hai vũ khí có cấp bị coi là mơ hồ; Karla + Cornyx chỉ ra Karla; Moonlight Greatsword không kèm Oceiros) — thuộc cổng sang Phần B. File [retrieval-evaluation-extended.json](retrieval-evaluation-extended.json) luôn giữ kết quả của bước mới nhất.

**Cổng sang Phần B:** chạy lại toàn bộ bộ đánh giá. Nhóm câu nhiều bước/so sánh vẫn kém thì làm Phần B; nếu đã ổn thì dừng.

---

## Phần B — Agentic RAG (single-agent, có router)

Không thay pipeline hiện tại. Câu đơn vẫn đi đường cũ (1 request Gemini); agent chỉ xử lý câu phức. Không làm multi-agent vì tốn request gấp nhiều lần, dữ liệu chỉ một nguồn và càng nhiều lần chuyển tay giữa agent càng dễ sai tên/biến thể.

### Kiến trúc

```
Câu hỏi
   │
   ▼
Router (rule, không gọi LLM)
   ├── Câu đơn ──────► Pipeline hiện tại (1 request Gemini)
   │                       └── nếu "thiếu bằng chứng" ──┐
   └── Câu phức ─────────────────────────────────────────┤
                                                         ▼
                                    Vòng lặp agent (tối đa 4 bước)
                                    Gemini function calling ⇄ Tools
                                                         ▼
                                    Validator (code, không gọi LLM)
                                       ├── đạt ──► trả lời, mode="agentic"
                                       └── lỗi/429/timeout ──► kết quả pipeline cũ
```

### B1. Lớp tool

Bọc hàm sẵn có; tham số có cấu trúc, luôn trả `chunk_id` để trích dẫn. Quy tắc an toàn nằm trong code tool, không dựa vào prompt.

```python
resolve_entity(name, table=None)            # find_alias_candidates + resolve_entities (+ pg_trgm)
get_entity_info(name, aspect)               # find_named_chunks; aspect: general|lore|stats|location|dialogue
list_variants(name)                         # get_upgrade_variants
get_variant_stats(name, level, infusion)    # không tồn tại → rỗng + cảnh báo, không thay biến thể khác
find_teachers(topic)                        # find_teaching_chunks
search_text(query, table=None)              # semantic_items (+ BM25 nếu làm A4)
```

Kết quả tool lưu trong `EvidenceStore` phía server; model chỉ thấy text rút gọn kèm `chunk_id`.

### B2. Router (rule)

Câu **phức** khi có ít nhất một dấu hiệu: từ 2 thực thể trở lên; từ so sánh ("so sánh", "hơn", "khác nhau", "vs", "nên chọn"); chuỗi bước ("rồi", "sau đó", "ở đâu… ai"); lọc điều kiện ("những vũ khí nào", "tất cả"); hoặc pipeline cũ trả "thiếu bằng chứng" (nâng lên agent một lần).

### B3. Vòng lặp agent

```
evidence = EvidenceStore()
for step in range(4):
    response = gemini(agent.md + câu hỏi + evidence, tools=TOOLS)
    if response có function_calls: chạy tool song song → thêm vào evidence
    else: draft = response.text; break
else:
    draft = gemini(answer prompt + evidence)   # hết lượt: buộc trả lời với bằng chứng đang có
```

Ngân sách: câu đơn 1 request, câu phức ≤ 5 request, tổng ~20 giây. Dùng function calling của SDK Gemini sẵn có, không thêm framework.

### B4. Validator (code)

Mọi con số và tên thực thể trong câu trả lời phải có trong bằng chứng; mọi `chunk_id` trích dẫn phải có trong `EvidenceStore`. Không đạt: thử lại một lần, vẫn lỗi thì dùng kết quả pipeline cũ.

### B5. Fallback và trace

429 → model dự phòng → pipeline cũ. Ghi trace mỗi bước (tool, tham số, số kết quả, thời gian). Cấu hình: `agentic_chat=False`, `agentic_max_steps=4`, `agentic_timeout_s=20`.

### B6. API/Frontend

`mode` thêm `"agentic"`; trường tùy chọn `steps` (trace rút gọn) khi bật debug. Frontend tùy chọn hiển thị các bước.

### B7. Đánh giá

| Chỉ số | Mục tiêu |
|---|---|
| Độ chính xác nhóm câu phức | Tăng rõ |
| Nhóm câu đơn/biến thể | Không giảm |
| Request Gemini mỗi câu | Câu đơn = 1, câu phức ≤ 5 |
| Độ trễ p50/p95 | Chấp nhận được |
| Tỉ lệ fallback | Thấp |

Đạt hết mới bật `AGENTIC_CHAT=true`.

### File dự kiến

```
backend/app/rag/agent/{tools,router,loop,validator}.py
backend/app/rag/prompts/agent.md
backend/app/services/chat_service.py      # nối router, fallback
backend/app/config.py                     # cờ cấu hình
backend/app/api/schemas/chat.py           # mode "agentic", steps
backend/tests/unit/test_agent_*.py
backend/tests/integration/test_agent_tools.py
backend/scripts/evaluate_chat.py          # --agentic
```

Thứ tự: B1 → B2, B4 (không cần LLM) → B3 → B5 → B7 → B6.

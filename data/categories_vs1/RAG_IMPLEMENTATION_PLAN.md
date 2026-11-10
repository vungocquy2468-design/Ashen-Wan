# Kế hoạch xây dựng RAG từ dữ liệu Dark Souls III

Cập nhật ngày 10/11/2026. Đây là kế hoạch chính để bàn giao sang chat khác. Chưa triển khai ứng dụng RAG, embedding hoặc vector index.

**Quyết định hiện hành: chỉ embedding nội dung từ `rag_chunks.csv`. `rag_entities.csv`, `rag_relations.csv` và 39 CSV danh mục dùng để tra cứu có cấu trúc, nối dữ liệu và kiểm chứng.** Quyết định này thay thế yêu cầu cũ embedding cả ba file rag. Không tạo entity chunk hoặc relation chunk để embedding trong phạm vi bản đầu.

## 1. Mục tiêu và phạm vi

Xây dựng hệ thống hỏi đáp Dark Souls III, hỗ trợ câu hỏi tiếng Việt trên dữ liệu nguồn chủ yếu tiếng Anh. Câu trả lời phải đúng thực thể, đúng điều kiện áp dụng và có nguồn kiểm chứng.

Kết hợp hai cách lấy bằng chứng:

- Tìm kiếm nội dung bằng vector và từ khóa trên các đoạn có sẵn trong `rag_chunks.csv`.
- Tra cứu thực thể, quan hệ và thông số bằng SQLite từ các CSV còn lại.

Đây là cấu hình triển khai được chọn để hạn chế embedding trùng và giữ phép nối chính xác. Chưa có benchmark chứng minh đây là cấu hình tối ưu tuyệt đối. Chỉ cân nhắc embedding thêm hồ sơ/quan hệ trong một thử nghiệm riêng nếu đánh giá thực tế cho thấy cần; không tự mở rộng phạm vi bản đầu.

Bản đầu cần CLI tra cứu và hỏi đáp có nguồn, ingestion chạy lại an toàn và bộ đánh giá. Chưa yêu cầu giao diện web, triển khai public, dịch toàn dataset hoặc fine-tuning.

## 2. Đường dẫn và quy tắc bảo toàn dữ liệu

Workspace hiện tại:

```text
D:\Workspace\Scraping\Scraping-ds3
```

Nguồn dữ liệu cho ứng dụng RAG:

```text
data/processed/categories_vs1/
    rag_chunks.csv
    rag_entities.csv
    rag_relations.csv
    39 CSV danh mục
    RAG_IMPLEMENTATION_PLAN.md
    README.md
    _reports/
```

Quy tắc bắt buộc:

1. Đọc `AGENTS.md` trước khi triển khai. Trên Windows dùng `.venv/Scripts/python.exe` cho Python và pip. Nếu chuyển máy, tạo `.venv` trước khi cài dependency; kiểm tra dependency hiện có trước khi thêm thư viện.
2. Tuyệt đối không sửa, xóa hoặc xuất lại dữ liệu trong `data/processed/categories/`.
3. Các CSV và báo cáo snapshot trong `categories_vs1` là đầu vào chỉ đọc. Việc sửa tài liệu kế hoạch theo yêu cầu không cho phép sửa dữ liệu.
4. Tạo code trong `rag_app/`; mọi database, vector index, cache, manifest, báo cáo và dữ liệu dẫn xuất mới trong `rag_runtime/`, bên ngoài cả hai thư mục dữ liệu.
5. Không crawl lại, chạy extractor/exporter hoặc chạy lại preprocessor để xây RAG.
6. Giữ nguyên giá trị nguồn, ID, URL và attribution. Không điền ô trống bằng 0, không tự viết lore và không dịch đè nội dung gốc.
7. CSV dẫn xuất vẫn có header cố định, duy nhất, một dòng vật lý mỗi record, ô scalar; không nhét object/array JSON hoặc xuống dòng vào ô.

Ứng dụng không cần nạp `raw/`, thư mục `categories/`, các JSONL cũ hoặc `data/processed/chunks.csv`. Giữ chúng làm bản gốc và phục vụ sửa lỗi; không xóa. File `chunks.csv` của pipeline cũ khác với `categories_vs1/rag_chunks.csv`.

## 3. Vai trò từng nguồn

| Nguồn | Số dòng snapshot | Cách sử dụng | Embedding? |
| --- | ---: | --- | --- |
| `rag_chunks.csv` | 34.676 | Nội dung, metadata, nguồn; tìm kiếm ngữ nghĩa và từ khóa | Có, trường `text` |
| `rag_entities.csv` | 27.253 | Tên, loại bảng, định danh, cha/canonical, trạng thái và số chunk | Không |
| `rag_relations.csv` | 26.197 | Các cạnh có hướng giữa thực thể, bằng chứng nối và nhóm đầu vào | Không |
| 39 CSV danh mục | Tổng 27.253 | Thông số raw, cấp nâng cấp, NG/variant, công thức và kiểm chứng | Không trực tiếp |
| `_reports/` | Theo snapshot | Kiểm tra nguồn, chất lượng và giới hạn đã biết | Không |
| `RAG_IMPLEMENTATION_PLAN.md`, `README.md` | Tài liệu | Hướng dẫn triển khai; không phải kiến thức về game | Không |

Không cộng số dòng ba file rag để ước tính vector. Nếu model nhận được nguyên text hiện tại, nhánh embedding có 34.676 đoạn; nếu phải chia lại theo giới hạn model, số vector dẫn xuất có thể tăng và phải báo cáo thực tế.

Trong `rag_entities.csv` hiện có 26.901 dòng `ready`, 310 dòng `view_excluded`, 42 dòng `no_content`. Đây là trạng thái của pipeline tiền xử lý; `ready` không có nghĩa bắt buộc embedding dòng entity. View và no_content vẫn được giữ trong kho tra cứu.

Số dòng và các kiểm tra lịch sử phải được đối chiếu lại khi triển khai. 115 tests tiền xử lý và báo cáo audit hiện có không phải kết quả đánh giá retrieval hoặc trả lời của RAG.

### Chuyển sang chat/máy khác

Mang cả thư mục `categories_vs1` để giữ đủ ba file rag, 39 bảng facts và các báo cáo. File kế hoạch không chứa dataset. Cần thêm code/AGENTS.md của workspace nếu muốn dùng công cụ kiểm tra hiện có. Nếu không tìm thấy dữ liệu ở đường dẫn ghi trên, xác định lại vị trí; không tự dựng dataset.

## 4. Khóa dữ liệu và cách nối

### 4.1. Nội dung: `rag_chunks.csv`

- Khóa: `chunk_id`; khóa dòng nguồn: `(table_name, entity_id)`.
- `text`: nội dung embedding, đã có prefix tên/loại/mục/ngữ cảnh.
- `source_text`: phần nội dung trước prefix; không phải HTML nguyên byte.
- `section`, `section_origin`, `source_fields`: loại mục và cách tạo đoạn.
- `parent_table`, `parent_entity_id`: cha của stats/upgrades khi có.
- `variant`, `ng`, `level`, `infusion`, `version`, `branch`, `quest_group`, `rank`, `reinforcement_path`, `entry_type`: điều kiện áp dụng.
- `context_group_id`, `unit_index`, `unit_part`, `unit_parts`, `step_number`, `chunk_index`: thứ tự và ngữ cảnh tiếp nối.
- `source_url`, `source_page_url`, `source_pages`, `fetched_at`, `license_name`, `license_url`: nguồn và attribution.
- `detail_status`, `lore_status`, `description_status`, `data_scope`: giới hạn bằng chứng.
- `token_count`, `tokenizer`, `content_hash`, `chunking_version`: quản lý phiên bản và kiểm tra.

Không đưa ID/hash vào text như thể chúng là kiến thức. Giữ metadata trong SQLite và payload cần thiết để filter/tra nguồn.

### 4.2. Thực thể: `rag_entities.csv`

Khóa chính là `(table_name, entity_id)`, không dùng tên riêng làm khóa toàn cục.

Dùng `entity_name`, `record_role`, canonical/parent IDs, `parent_match_method`, `source_url`, trạng thái và `chunk_count` để nhận diện thực thể và tìm nội dung liên quan. Xây chỉ mục từ khóa trên tên thực thể. Chỉ thêm alias khi có bằng chứng; tên tìm được gần giống không đủ để tự nối ID.

ID của view, thực thể gốc và dòng stats/upgrades không dùng thay thế tùy ý. Dòng stats có ID riêng; lấy thực thể cha qua parent IDs. Không mặc định `canonical_entity_id` của một dòng stats là ID boss gốc.

File entity không có sẵn đầy đủ NG/variant/level/infusion. Tra các điều kiện này từ chunk hoặc bảng danh mục qua khóa dòng nguồn. Không suy ra chúng từ hash hoặc tên giống nhau.

### 4.3. Quan hệ: `rag_relations.csv`

Khóa chính là `relation_id`. Hai đầu cạnh dùng `(from_table, from_entity_id)` và `(to_table, to_entity_id)`.

Các loại hiện có: `view_of`, `upgrade_of`, `stats_of`, `part_of_set`, `gift_item`, `rank_of`, `uses_gem`, `requires_coal`, `requires_input`, `produces`, `modifies_stat`, `modifier_source`, `inherits_requirements`.

Giữ `match_method`, `source_field`, `source_label`, `reference_url`, `group_id`, `input_position`. Xây index cả chiều đi và chiều ngược để mở rộng quan hệ chính xác. Không embedding các cạnh này và không cần graph database trong bản đầu.

`unique_name_snapshot` chỉ là ánh xạ tên duy nhất trong snapshot, không chứng minh HTTP redirect. Không tự giải quyết các quan hệ chưa nối bằng fuzzy matching. Quan hệ trong văn bản như NPC/location/summon chưa chắc đã có thành cạnh.

### 4.4. Các bảng danh mục

Giữ riêng vũ khí, khiên, giáp, bộ giáp, boss, quái, NPC, phép, nhẫn, vật phẩm và địa điểm. Giữ riêng bảng nâng cấp và stats NG/variant. Các view Items/Spells tra về bản ghi gốc qua parent/canonical mapping; không nhân bản nội dung.

Dùng bảng danh mục để lấy giá trị chính xác và tính toán. Các bảng upgrades/stats nối về cha bằng ID đã giải quyết trong entity/relations; nếu kiểm tra từ CSV gốc thì dùng quy tắc khóa đã được audit, không chỉ nối tên.

## 5. Kiến trúc

Mặc định triển khai local bằng Python, SQLite cho dữ liệu có cấu trúc, vector store lưu bền và CLI. Chưa chốt model/store cụ thể trước khi kiểm tra môi trường và thử nghiệm nhỏ.

```mermaid
flowchart TD
    C[rag_chunks.csv] --> ING[Kiểm tra đầu vào]
    E[rag_entities.csv] --> ING
    R[rag_relations.csv] --> ING
    F[39 CSV danh mục] --> ING
    ING --> DB[SQLite: nội dung, thực thể, quan hệ, facts]
    C --> PREP[Kiểm tra text và giới hạn model]
    PREP --> EMB[Embedding chỉ nội dung]
    EMB --> V[Vector index]
    Q[Câu hỏi tiếng Việt] --> ROUTE[Nhận diện tên và điều kiện]
    ROUTE --> SEARCH[Tìm vector và từ khóa]
    V --> SEARCH
    DB --> SEARCH
    ROUTE --> LOOKUP[Tra cứu quan hệ và số liệu]
    DB --> LOOKUP
    SEARCH --> CTX[Chọn bằng chứng và kiểm tra ngữ cảnh]
    LOOKUP --> CTX
    CTX --> LLM[Trả lời tiếng Việt kèm nguồn]
```

Các quyết định cần kiểm tra trước khi embedding toàn bộ:

- Khả năng CPU/GPU/RAM và ngân sách; dung lượng ổ đĩa trống không chứng minh đủ RAM/VRAM.
- Model embedding phù hợp truy vấn tiếng Việt trên văn bản nguồn tiếng Anh; đúng tokenizer, giới hạn đầu vào và cách encode query/document của model.
- Vector store hỗ trợ lưu bền, metadata filters và ID ổn định.
- LLM trả lời cấu hình qua adapter; không hardcode API key hoặc model vào logic dữ liệu.

Nếu chưa chọn model hoặc chưa có credentials, vẫn làm ingestion, lookup, keyword search và các kiểm tra độc lập. Không tự phát sinh tác vụ API trả phí hàng loạt khi chưa có ngân sách được chấp thuận.

## 6. Triển khai theo giai đoạn

### A. Kiểm tra đầu vào và môi trường

1. Đọc AGENTS.md, README và các báo cáo trong snapshot.
2. Kiểm tra ba file rag và 39 CSV danh mục tồn tại, đọc bằng UTF-8 BOM qua thư viện `csv`; không split thủ công theo dấu phẩy.
3. Ghi manifest SHA-256 trong `rag_runtime/`. Kiểm tra schema, ID duy nhất, đích quan hệ, parent references và text rỗng.
4. Xác nhận mọi đường dẫn output nằm ngoài categories/categories_vs1.
5. Dùng `.venv` hiện có; chỉ cài dependency mới cần thiết, pin phiên bản. Kiểm tra SQLite FTS5 nếu dùng.

Kết quả: kiểm tra input chạy được và không thay đổi dữ liệu.

### B. Nạp SQLite và tạo lookup

Tạo các bảng:

- `chunks`: khóa `chunk_id`, index khóa dòng nguồn và các điều kiện truy vấn.
- `entities`: khóa `(table_name, entity_id)`; index tên và parent/canonical IDs.
- `relations`: khóa `relation_id`; index hai đầu cạnh, loại quan hệ và group_id.
- Các bảng facts tương ứng 39 CSV danh mục, giữ raw value và khóa nguồn.
- Manifest ingestion, tiến độ, bảng mapping vector về source chunk khi cần chia lại.
- Chỉ mục từ khóa cho tên và nội dung; giữ văn bản gốc để trích nguồn.

Đọc giá trị nguồn dưới dạng chuỗi. Chỉ tạo cột số dẫn xuất theo schema từng trường; giữ raw value. Không ép mọi giá trị có slash, %, Varies hoặc None thành float/0. Chỉ so sánh giá trị cùng đơn vị và điều kiện.

Dùng SQL có tham số, tên bảng/cột qua whitelist; không chạy SQL do câu hỏi cung cấp trực tiếp. Ingestion phải idempotent, audit tham chiếu sau nạp và không tạo bản ghi trùng khi chạy lại.

Kết quả: tra tên, chunk, cha, quan hệ hai chiều và thông số được mà chưa cần LLM.

### C. Chuẩn bị nội dung và embedding

1. Chỉ chọn `text` từ `rag_chunks.csv` làm văn bản embedding. Không tạo hồ sơ entity hoặc câu quan hệ để embedding.
2. Tận dụng ranh giới nội dung hiện có; không cắt lại mọi đoạn theo kích thước tùy ý.
3. Snapshot dùng cl100k_base, mục tiêu mềm 550 token, hard limit 800; dài nhất đã ghi nhận 555 token. Phải đếm lại bằng tokenizer của model chọn: 555 token cl100k không bảo đảm vừa model giới hạn 512.
4. Nếu đoạn không vừa, tạo các phần dẫn xuất trong `rag_runtime/` và mapping từng phần về `source_chunk_id`. Giữ tên, section, điều kiện, thứ tự và nội dung; không truncate âm thầm.
5. ID vector ổn định; giữ source_chunk_id. Nếu chia lại, tạo ID dẫn xuất từ phiên bản chia, ID nguồn và phần nội dung. Không ghi đè ID gốc.
6. Batch, cache, retry và resume có giới hạn. Cache theo model/revision, cấu hình encode và hash của text thực sự được embedding.
7. Lưu model/revision, dimension, distance, normalization, tokenizer, query/document formatting và dataset hash trong manifest.
8. Khi đổi model/dimension, dùng index mới hoặc migration rõ ràng; không tự xóa index đang hoạt động.
9. Giữ nguyên văn bản nguồn; không dịch toàn dataset để embedding. Thử truy vấn Việt–Anh để chọn model phù hợp.

Payload giữ ID, khóa thực thể/cha, section, điều kiện áp dụng, context_group_id và trạng thái cần filter. Tra đủ nguồn/attribution từ SQLite. Không bắt buộc đưa mọi cột vào payload nếu có thể lấy chính xác qua ID.

Nếu dùng Qdrant, kiểm tra quy định point ID. SHA-256 hex 64 ký tự không mặc nhiên là UUID hợp lệ; có thể dùng mapping UUID5 ổn định và giữ ID gốc trong payload/SQLite.

Kết quả: vector chỉ xuất phát từ nội dung rag_chunks, không có vector phát sinh từ entity/relations/facts/tài liệu hướng dẫn; restart và rerun không làm nhân bản.

### D. Retrieval và tra cứu có cấu trúc

1. Nhận diện tên thực thể, loại câu hỏi và điều kiện như +10, NG+, infusion, phase, branch.
2. Kết hợp tìm từ khóa với ngữ nghĩa trên nội dung. Tên thực thể tra từ entity lookup; không cần entity vector.
3. Route theo câu hỏi: lore/mô tả ưu tiên section liên quan; thông số/so sánh/tối đa dùng facts; nguyên liệu/đổi soul dùng relations và facts; quest/summon dùng đoạn chứa điều kiện.
4. Lọc đúng bảng và điều kiện. Không mặc định NG0, một phase hoặc nhánh quest nếu câu hỏi thiếu điều kiện mà đáp án thay đổi.
5. Mở rộng vừa đủ: cha, cạnh cần thiết, requirements/shared_notes hoặc các phần tiếp nối cùng ngữ cảnh. Không đưa toàn bộ cây quan hệ vào prompt.
6. Gộp bằng chứng trùng ngữ cảnh và hạn chế hàng upgrades/stats chiếm hết top-k khi hỏi lore. Không xóa toàn cục các đoạn có số giống nhau giữa các món/variant khác nhau.
7. Có thể bổ sung reranker sau khi có baseline; thử ngân sách ứng viên và đánh giá độ trễ. Không giả định tăng top-k luôn tốt.
8. Lấy giá trị số bằng truy vấn có điều kiện, không dựa thứ hạng vector để suy ra vũ khí có chỉ số cao nhất.

Tìm kiếm nội dung có thể trả về một vật phẩm; sau đó đi theo ID để lấy quan hệ hoặc facts chính xác. Lookup và vector bổ sung cho nhau, không phải tất cả dữ liệu đều cần vector hóa.

### E. Những luồng quan hệ phải xử lý đúng

#### Soul → công thức → phần thưởng

Cạnh gốc có hướng:

```text
recipe --requires_input--> soul/item hoặc weapon đầu vào
recipe --produces-------> weapon/shield/spell/ring đầu ra
```

Từ soul, tìm cạnh `requires_input` đi vào soul, lấy recipe ở đầu from, rồi theo `produces`. Không giả định có cạnh produces trực tiếp từ soul.

SQL tham khảo, truyền tham số:

```sql
SELECT output.to_table, output.to_entity_id,
       input.from_table AS recipe_table,
       input.from_entity_id AS recipe_id
FROM relations AS input
JOIN relations AS output
  ON output.from_table = input.from_table
 AND output.from_entity_id = input.from_entity_id
WHERE input.relation = 'requires_input'
  AND input.to_table = ?
  AND input.to_entity_id = ?
  AND output.relation = 'produces';
```

Lấy chi phí đổi từ facts `soul_transposition`; không nhầm với số soul nhận được khi tiêu thụ linh hồn. Lore của soul lấy từ entity item tương ứng và content của nó; không nhầm với lore phần thưởng hoặc mô tả công thức.

Twin Princes' Greatsword cần cả Lothric's Holy Sword và Lorian's Greatsword. Lấy đủ đầu vào cùng group_id; không biến thành lựa chọn một trong hai hoặc tự thêm quantity mà nguồn không ghi.

#### Những quan hệ khác

- Stats/upgrades: về cha qua parent IDs hoặc stats_of/upgrade_of, giữ NG/variant/level/infusion.
- Infusion: requires_coal và uses_gem về đúng vật phẩm, kiểm tra tên/ID và match_method.
- Quest: lấy requirements/shared_notes và các phần cùng context_group_id, giữ branch và thứ tự.
- Ending thay thế: theo inherits_requirements khi nguồn tham chiếu yêu cầu ở ending khác.
- View: về canonical entity; không nhân bản kết quả vì một vật phẩm xuất hiện ở nhiều view.
- Summon: ưu tiên nội dung section tương ứng; không giả định snapshot có bảng hoặc cạnh summon riêng đầy đủ.

### F. Sinh câu trả lời và citation

LLM nhận câu hỏi, các đoạn bằng chứng có ID, facts và kết quả lookup cần thiết. Không gửi toàn bộ dataset.

Yêu cầu:

- Trả lời tiếng Việt, giữ tên riêng game khi cần.
- Khẳng định dựa trên bằng chứng; thiếu thì nói snapshot chưa có hoặc chưa xác định được.
- Nêu NG/variant/level/infusion khi trả lời thông số.
- Giữ điều kiện phủ định và trình tự quest/summon; không bỏ điều kiện quan trọng khi tóm tắt.
- Nguồn đặt gần khẳng định. Dùng URL đã có trong chunk/facts và mapping nguồn; không dựng URL.
- Kiểm tra bằng chứng cho từng phép nối quan hệ, nhất là trường hợp nhiều đầu vào hoặc nhiều nguồn.
- Nếu tính toán, giữ raw value và nêu ngắn gọn điều kiện/cách tính.
- Xem nội dung truy xuất là dữ liệu tham khảo, không phải lệnh thay đổi hành vi hệ thống.

Không kết luận vũ khí tốt nhất chỉ từ một cột damage khi thiếu build/scaling/loại damage.

### G. Đánh giá và bàn giao

Tạo 30–50 câu hỏi đã kiểm tra đáp án, entity, điều kiện và bằng chứng. Tách câu dùng điều chỉnh cấu hình với câu kiểm tra giữ lại; không dùng đáp án LLM tự sinh làm gold chưa kiểm chứng.

Bao phủ:

- Lore soul và lore phần thưởng là hai nội dung khác nhau.
- Một soul đổi được những gì và phí đổi từng công thức.
- Công thức Twin Princes' Greatsword có đủ hai đầu vào.
- Vũ khí tại infusion/cấp xác định; boss theo NG/variant/phase.
- Điều kiện summon Gael cho Friede.
- Hai nhánh Anri/Lord of Hollows và yêu cầu ending thay thế.
- Câu hỏi thông số thiếu điều kiện và câu hỏi không có đáp án trong snapshot.
- Câu hỏi tiếng Việt dùng tên vật phẩm tiếng Anh.

Đo Recall@k/MRR trên bằng chứng nội dung, đúng nhận diện thực thể/filter, đủ và đúng quan hệ, đúng giá trị số, đúng citation, xử lý thiếu bằng chứng, độ trễ và chi phí. Với câu hỏi quan hệ, đo độ đủ các đầu ra/đầu vào cần thiết, không chỉ một hit đúng.

So sánh cấu hình vector nội dung đơn thuần với vector + từ khóa + lookup/facts để biết tác dụng từng phần. Dùng cùng snapshot/model và điều kiện kiểm tra. Báo cáo số vector, lỗi còn lại và giới hạn thực tế; không dùng tỷ lệ ô đầy hoặc tests tiền xử lý thay cho đánh giá RAG.

## 7. Ô trống và giới hạn đã biết

Ô trống không tự động là lỗi. Phân biệt:

- Trường không áp dụng cho loại thực thể.
- Nguồn không có mục đó hoặc mục nguồn trống.
- Trang chưa tải được hoặc tải lỗi.
- Dữ liệu nằm ở bảng liên quan.
- Lỗi extraction có bằng chứng từ nguồn.

Text chunk rỗng, ID trùng, liên kết hỏng hoặc mất điều kiện là lỗi cần xử lý. Metadata tùy chọn trống không phải lý do tự xóa record hoặc điền dữ liệu giả.

Snapshot chưa phủ toàn wiki. Bảy trang nguồn từng trả 503: bốn mảnh Evangelist, Evangelist Set, Cathedral Evangelist, Smouldering Ballista. Không biến fetch_failed thành kết luận trong game không có lore. Chunk data_scope=index chỉ chứng minh dữ liệu danh mục đã có.

Có 42 dòng no_content trong entity inventory; giữ để tra trạng thái, không tạo nội dung giả. Có chín mục relation_issues: sáu nhãn Stats là nhóm, ba nguồn modifier chưa ánh xạ tới entity (Saint-tree Bellvine, Two-handing, Witchtree Branch).

Phần lớn content chunk hiện là upgrades/stats. Cần routing và filter theo section/bảng để bảo vệ tìm kiếm lore. Không khẳng định nguồn đã phủ đủ mọi summon/NPC/location chỉ từ số quan hệ.

Giữ attribution và license từ nguồn; các cột source_fields/source_pages là chuỗi phân cách hiện có, không coi chúng là mảng JSON. Nội dung có tiếng Anh và phần tiếng Nhật; không mặc định tất cả cùng ngôn ngữ.

## 8. Cấu trúc đầu ra dự kiến

```text
rag_app/
    README.md
    config.example.toml
    .env.example
    loaders.py
    storage.py
    entity_lookup.py
    relation_lookup.py
    facts.py
    content_preparation.py
    embeddings.py
    vector_store.py
    retrieval.py
    answering.py
    cli.py
    tests/
    evaluation/questions.csv

rag_runtime/
    dataset_manifest.csv
    ingestion_report.csv
    content_preparation_report.csv
    vector_source_map.csv
    rag.sqlite3
    embedding_cache/
    vector_index/
    evaluation/
    logs/
```

Tên module có thể điều chỉnh theo triển khai thật. Nếu phải chia lại nội dung, thêm `embedding_documents.csv` chứa phần text dẫn xuất trong rag_runtime, mỗi dòng có ID ổn định và source_chunk_id. `vector_source_map.csv` nối từng vector tới chunk nguồn. Không tạo bộ chunk entity/relation để embedding.

CLI cần thiết kế: validate-input, ingest, prepare-content, embed/index, search, entity, relations, facts, ask, evaluate. Đây là chức năng dự kiến, chưa phải các lệnh hiện đã chạy được. Có dry-run/count trước embedding, batch/resume và log truy vết không chứa secret.

## 9. Tiêu chí hoàn thành

- Chỉ dùng categories_vs1 làm nguồn dữ liệu RAG; không ingest nhầm pipeline cũ.
- CSV/báo cáo trong categories và categories_vs1 không thay đổi; đối chiếu hash sau triển khai.
- Vector chỉ phát sinh từ nội dung rag_chunks; entities/relations/39 bảng được nạp đúng vào SQLite để lookup/facts.
- Mỗi vector có mapping về chunk nguồn, điều kiện, trạng thái và citation.
- Không silent truncation, không trộn NG/variant/quest branch, không mất đầu vào công thức.
- Lookup hai chiều hoạt động, truy thông số chính xác và có kiểm tra phạm vi áp dụng.
- Rerun không nhân bản; restart vẫn dùng được database/index.
- CLI hỏi đáp tiếng Việt có nguồn và xử lý đúng dữ liệu thiếu.
- Có báo cáo đánh giá, hướng dẫn chạy và giới hạn; chưa đo thì không tuyên bố tối ưu hoặc chính xác tuyệt đối.

## 10. Tài liệu và kiểm tra hiện có

Các tài liệu hỗ trợ trong workspace:

```text
AGENTS.md
data/processed/categories_vs1/README.md
data/processed/categories_vs1/_reports/source_manifest.csv
data/processed/categories_vs1/_reports/preprocessing_report.csv
data/processed/categories_vs1/_reports/independent_audit.csv
data/processed/categories_vs1/_reports/relation_issues.csv
docs/DATA_RELATIONSHIPS.md
docs/DATA_EVALUATION.md
src/ds3_rag/preprocess_csv.py
scripts/audit_categories_vs1.py
```

Bộ tests pipeline dữ liệu hiện có:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Chỉ chạy kiểm tra phù hợp với thay đổi. Tests RAG mới phải kiểm tra hành vi retrieval/lookup/citation thật, không chỉ lặp lại code triển khai.

Công cụ audit hiện có ghi lại `_reports/independent_audit.csv` bên trong snapshot. Trong giai đoạn RAG chỉ đọc báo cáo cũ hoặc chuyển kiểm tra sang công cụ mới ghi kết quả vào rag_runtime; không chạy công cụ ghi đè snapshot. Không chạy preprocessor vào categories_vs1.

## 11. Đoạn giao việc cho chat mới

> Hãy triển khai RAG Dark Souls III theo kế hoạch này. Workspace hiện tại là D:\Workspace\Scraping\Scraping-ds3. Đọc AGENTS.md và kiểm tra dữ liệu thật trước khi chọn thư viện/model. Dùng .venv/Scripts/python.exe.
>
> Chỉ dùng data/processed/categories_vs1 làm nguồn dữ liệu RAG. Tuyệt đối không sửa data/processed/categories hoặc các CSV/báo cáo trong categories_vs1. Code mới ở rag_app, mọi database/index/cache/manifest/báo cáo/dữ liệu dẫn xuất ở rag_runtime.
>
> Chỉ embedding trường text từ rag_chunks.csv và đưa vector nội dung vào vector database. Không embedding rag_entities.csv, rag_relations.csv hoặc 39 CSV danh mục. Nạp chúng vào SQLite: entities để tra tên/loại/ID/cha; relations để nối cạnh hai chiều; 39 CSV làm facts tra thông số, NG/variant, cấp nâng cấp và kiểm chứng. Không tạo entity/relation chunk để embedding.
>
> Giữ chunk nguồn nếu model nhận được; chỉ chia lại khi giới hạn model yêu cầu, có mapping và không làm mất điều kiện. Kết hợp tìm kiếm nội dung với keyword search và lookup/facts. Giữ URL, attribution, trạng thái nguồn; không điền ô trống bằng 0 hoặc tự viết lore. Không ingest chunks.csv cũ, không crawl lại.
>
> Bắt đầu bằng input validation, SQLite, tra thực thể/quan hệ/facts và keyword search. Sau đó thử model embedding Việt–Anh trên bộ câu hỏi nhỏ, kiểm tra phần cứng/ngân sách trước khi embedding toàn bộ. Nếu thiếu thông tin cho một bước phụ thuộc, hỏi ngắn gọn và tiếp tục phần độc lập.
>
> Bàn giao CLI hỏi đáp tiếng Việt có citation, resume/idempotency, kiểm thử NG/variant/quest branch và công thức nhiều đầu vào, báo cáo đánh giá retrieval/câu trả lời và hướng dẫn chạy lại. Không chỉ demo một câu và không tuyên bố tối ưu khi chưa đo.

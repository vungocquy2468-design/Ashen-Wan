# categories_vs1 — dữ liệu DS3 đã tiền xử lý cho RAG

Kế hoạch triển khai RAG mới nhất: [RAG_IMPLEMENTATION_PLAN.md](RAG_IMPLEMENTATION_PLAN.md). Theo quyết định hiện hành, chỉ embedding nội dung từ rag_chunks.csv; rag_entities.csv dùng tra thực thể, rag_relations.csv dùng tra quan hệ, và 39 CSV danh mục dùng tra thông số/kiểm chứng qua SQLite. Không tạo entity/relation chunk để embedding. Quyết định này thay thế phương án embedding cả ba file trước đây; hiện chưa triển khai ứng dụng RAG hoặc vector index.

Tạo ngày 10/11/2026 từ `../categories/` bằng `.venv/Scripts/python.exe -m ds3_rag.preprocess_csv`. Đây là bản xử lý riêng; thư mục categories gốc được mở để đọc, không ghi lại bằng extractor/exporter.

## File nên dùng

| File/thư mục | Nội dung |
| --- | --- |
| 39 CSV tên giống categories | Bản sao đã kiểm tra schema; giữ nguyên hàng, cột, ID và ý nghĩa giá trị nguồn |
| `rag_chunks.csv` | **34.676 chunk**, đầu vào văn bản và metadata cho embedding |
| `rag_entities.csv` | **27.253 dòng nguồn**, danh tính, cha, vai trò, số chunk và trạng thái embedding |
| `rag_relations.csv` | **26.197 quan hệ** giữa các bản ghi, có cột mô tả bằng chứng nối |
| `_reports/source_manifest.csv` | SHA-256 lúc đọc nguồn, sau sao chép, sau xử lý; kích thước/mtime nguồn và kết quả giữ nguyên |
| `_reports/preprocessing_report.csv` | Tổng hợp cấu hình phiên bản, số dòng/chunk/quan hệ và kết quả validation |
| `_reports/relation_issues.csv` | Các tham chiếu chưa ánh xạ hoặc chỉ là nhãn nhóm |
| `_reports/field_coverage.csv` | Cách xử lý từng cột theo bảng: narrative, facts, metadata, ô trống hoặc view |
| `_reports/chunk_sections.csv` | Số chunk theo bảng và mục nội dung |
| `_reports/validation_errors.csv` | Không có dòng lỗi ở lần chạy này |
| `_reports/independent_audit.csv` | Kết quả kiểm tra độc lập sau xử lý |

Các CSV dùng UTF-8 BOM, dấu phẩy, quote tất cả các ô; **một dòng vật lý mỗi bản ghi**, header riêng cố định và không trùng. Không tạo file JSON hoặc nhét object/array JSON vào ô. Chuỗi source_fields/source_pages dùng dấu phân cách văn bản, không phải cấu trúc JSON.

## Những gì đã xử lý

1. Ghi hash, kích thước, thời gian sửa của toàn bộ file gốc, sao chép cả thư mục, đối chiếu hash bản sao rồi mới xử lý.
2. Chuẩn hóa khoảng trắng và ký tự điều khiển trên bản sao; không chuyển số, dấu %, cấp +10, NG, chữ scaling, None/N/A hoặc ô trống thành giá trị khác. Lần chạy này chỉ đổi **hai ô text** của Evangelist Set và Cathedral Evangelist để bỏ dấu cách cuối.
3. Giữ cả 39 bảng. **310 dòng view Items/Spells** có vai trò `view_excluded`; không embedding lại vì nội dung đã có ở items/spells. View vẫn truy về dòng gốc bằng parent ID.
4. Tạo các quan hệ view, upgrades/stats, armor set, gift, covenant rank, gem/coal, transposition, stat modifier và tham chiếu yêu cầu ending.
5. Tách nội dung theo cột lore/effect/availability/dialogue/steps/...; giữ phần description còn lại. Chỉ bỏ các mục description trùng hoàn toàn với cột đã có, không xóa một địa danh hoặc tên NPC khỏi giữa điều kiện.
6. Nhãn `Summons:` và các nhãn mục đã biết trong description được giữ thành chunk có section tương ứng. `section_origin=description_label` cho biết ranh giới này được suy từ label trong CSV, không phải đọc lại heading HTML. Label lạ vẫn nằm trong phần mô tả giữ lại.
7. Quest có số bước liên tiếp được tách theo bước. Nhánh/variant không bị gộp. Nếu số bước không rõ, giữ nguyên nội dung để chia theo câu/token thay vì đoán lại thứ tự. Điều kiện quest ngắn có thể lặp trong prefix của các bước; shared_notes giữ riêng và có chung context_group_id để lấy cùng khi cần.
8. Mỗi hàng stats/upgrades giữ NG, variant, level, infusion và khóa cha. Nếu nhiều trường quá dài, chia giữa các trường và ghi source_fields; trường đơn dài được chia có thứ tự unit_part/unit_parts.
9. Chunk theo cl100k_base, mục tiêu 550 token, overlap văn xuôi tối đa theo đơn vị/ngân sách 80 token, hard limit 800. Token được đếm lại trên text cuối. Chunk dài nhất lần này **555 token**; 550 là mục tiêu mềm, 800 là giới hạn kiểm tra.
10. Kiểm tra tính duy nhất ID, tính hợp lệ cha/đích quan hệ, hàng/cột, hash text, token và việc giữ nội dung của từng đơn vị qua các phần chunk. Kiểm tra lại nguồn không đổi sau khi xử lý.

Không sửa thiếu sót của website bằng nội dung tự viết. Không suy ra slot/giá trị số/lore còn thiếu. Dữ liệu tải lỗi tiếp tục giữ detail_status; thông tin danh mục đã có vẫn có thể tạo chunk với data_scope=index. Hai thực thể nguồn không có nội dung chỉ có bản ghi trong rag_entities, không được tạo một câu mô tả giả để embedding. Một dòng stats chỉ có khóa ngữ cảnh nhưng không có giá trị số liệu cũng có thể không tạo chunk.

Phân bố hiện tại: **26.901 dòng ready**, **310 dòng view_excluded**, **42 dòng no_content**. Trong 42 dòng cuối có hai thực thể tải lỗi nói trên và 40 dòng stats không có giá trị ngoài khóa ngữ cảnh. Chúng vẫn còn nguyên trong các bảng bản sao và rag_entities; không điền số liệu giả để tạo chunk.

## Đọc rag_chunks.csv

Các cột chính:

- `table_name`, `entity_id`, `entity_name`: dòng nguồn của chunk.
- `parent_table`, `parent_entity_id`: thực thể cha của stats/upgrades khi có.
- `canonical_table`, `canonical_entity_id`: thực thể chuẩn của chính bản ghi; view được quy về bảng gốc trong rag_entities. Dòng stats vẫn có ID riêng, cha nằm ở parent_entity_id.
- `section`, `section_origin`, `source_fields`: mục nội dung và nguồn cột thực tế. `structured_fields` là văn bản được dựng từ label/value nguồn, không phải trích dẫn nguyên văn một đoạn.
- `variant`, `ng`, `level`, `infusion`, `version`, `branch`, `quest_group`, `rank`, `reinforcement_path`, `entry_type`: ngữ cảnh áp dụng; ô trống được giữ trống.
- `unit_index`, `unit_part`, `unit_parts`, `step_number`, `chunk_index`: vị trí/phần tiếp nối, đánh số từ 0 trừ step_number giữ số nguồn.
- `context_group_id`: nhóm các chunk của cùng dòng nguồn. Có thể lấy requirements/shared_notes cùng bước quest qua nhóm này và section.
- `text`: văn bản đã thêm tên/loại/mục/ngữ cảnh, dùng cho embedding.
- `source_text`: nội dung phần chunk trước prefix; từ các cột đã chuẩn hóa, không phải HTML nguyên byte.
- `source_url`, `source_page_url`, `source_pages`, `fetched_at`, `license_name`, `license_url`: truy vết/giấy phép. Quest có source_anchor được gắn vào source_url.
- `detail_status`, `lore_status`, `description_status`: giữ trạng thái nguồn. Không dùng chunk có detail lỗi như bằng chứng rằng trang chi tiết đã tải thành công.
- `token_count`, `tokenizer`, `content_hash`, `chunking_version`: kiểm tra và cập nhật index.

Embedding chỉ cần `text`; các cột còn lại nên lưu làm metadata để lọc, nối và trích nguồn. Dữ liệu số vẫn có thể truy vấn trực tiếp trên 39 CSV, không cần dựa hoàn toàn vào vector search cho câu hỏi đếm/so sánh/tối đa.

## Cách nối và giới hạn quan hệ

`rag_relations.csv` có from_table/from_entity_id, relation, to_table/to_entity_id và match_method. Các đích đều được kiểm tra tồn tại.

- `parent_entity_id`: quan hệ view đã có ID gốc.
- `source_url_and_name`: nâng cấp/stats tìm đúng một cha bằng cả URL và tên.
- `name_and_url`: hai bằng chứng cùng tìm ra một thực thể.
- `unique_name`: tên/alias duy nhất trong các bảng đích được chọn.
- `unique_name_snapshot`: URL thô chưa khớp, nhưng tên/alias chỉ có một ứng viên trong snapshot. Đây là ánh xạ tên trong dataset, không phải tuyên bố đã kiểm tra HTTP redirect.

Quan hệ nhiều nguyên liệu dùng chung group_id, mỗi nguyên liệu một dòng và input_position riêng; không tự điền quantity=1. Công thức Twin Princes' Greatsword có hai nguyên liệu vũ khí được giữ thành hai cạnh.

Có **9 mục lưu ý**: sáu nhãn Stats thuộc nhóm nguồn, ba nguồn modifier chưa ánh xạ tới thực thể (Saint-tree Bellvine, Two-handing, Witchtree Branch). Chúng được giữ trong relation_issues.csv, không tự chọn một entity khác để thay. Tên NPC/location trong đoạn văn chưa thành quan hệ tự động; không dùng fuzzy matching để đoán.

## Giới hạn và cách chạy lại

Đây là tiền xử lý CSV, không tải thêm wiki, chưa tạo embedding/vector index và chưa đo chất lượng trả lời. Bộ gốc vẫn có những trang chi tiết tải lỗi. CSV đã làm phẳng đoạn văn nên việc tách section dựa trên cột/label giữ được; những trường hợp không rõ vẫn được giữ dưới description_additional.

Mã xử lý: `src/ds3_rag/preprocess_csv.py`. Bộ kiểm thử dự án hiện **115 tests đạt**, gồm các test mới về nguồn bất biến, bản sao, alias, công thức hai nguyên liệu, điều kiện summon, None theo ngữ nghĩa, thứ tự bước, token và coverage.

Lệnh sau tạo một thư mục mới; chương trình từ chối ghi đè đích đã tồn tại hoặc đích chồng lên nguồn:

```powershell
.\.venv\Scripts\python.exe -m ds3_rag.preprocess_csv --source data/processed/categories --destination data/processed/categories_vs2
```

Để chạy lại kiểm tra độc lập của bản vs1:

```powershell
.\.venv\Scripts\python.exe scripts/audit_categories_vs1.py
```

Không chạy extractor/exporter với ý định ghi vào categories nếu muốn giữ snapshot gốc này. Đọc báo cáo source_manifest để đối chiếu 39 file gốc trước/sau; riêng lần chạy vs1 đã xác nhận hash, kích thước và mtime gốc giữ nguyên.

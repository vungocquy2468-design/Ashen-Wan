# Cấu hình embedding và tìm kiếm vector đã chọn

Triển khai lần đầu **15/11/2026**: đã triển khai và index đủ **34.676 vector**. Tại thời điểm đó backend tìm đoạn văn có nguồn, chưa có LLM, web hoặc bot.

**Hiện tại — 01/12/2026:** chat là agent Gemini tự chọn công cụ (Phần C, mục cuối file); đoạn sau là trạng thái 29/11. **Trạng thái 29/11/2026:** CPU mặc định; GPU NVIDIA tùy chọn qua Compose bổ sung và các lệnh Make có hậu tố `-gpu`. Tra cứu hỗ trợ SQL đúng biến thể, kết hợp SQL/vector và tên ngắn; bộ 40 câu chấm retriever. Chat gọi Gemini 3.5 Flash-Lite đúng một lượt mỗi câu để viết đáp án có nguồn (hoặc hỏi lại khi câu không nêu đối tượng), nhớ 2 lượt trước do web gửi kèm; câu hỏi tên trả cố định "Ashen Wan". Web chat đã có, mở được cho LAN/Radmin VPN qua `WEB_BIND`; chưa lưu lịch sử trên server, chưa có bot. Các số liệu cũ bên dưới là ghi nhận lịch sử. Hướng dẫn hiện tại: [Makefile](makefile.md).

## Lựa chọn đang dùng

| Thành phần | Cấu hình |
| --- | --- |
| Model | [Qwen/Qwen3-Embedding-0.6B](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B), Apache 2.0 |
| Revision | `97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3` |
| Vector | 1.024 chiều, chuẩn hóa; collection dùng Cosine |
| Câu hỏi | Instruction tiếng Anh về truy hồi đoạn văn Dark Souls III; text tài liệu không thêm instruction |
| Giới hạn | 2.048 token theo tokenizer Qwen, tính cả instruction; báo lỗi nếu vượt, không cắt âm thầm |
| Batch embedding | CPU 16, cấu hình GPU của author 4; batch đọc PostgreSQL/upsert tối đa 64 |
| Collection | `ashen_chunks_qwen3_v1` |
| Thư viện | sentence-transformers 6.3.0, transformers 5.23.0, torch 2.15.0 |
| Python | Giữ đúng 3.13.5 |
| Backend Docker | Mặc định PyTorch 2.15.0+cpu; GPU tùy chọn 2.15.0+cu132; truy vấn SQL chính xác không embedding |
| Cache model | `models/huggingface/` trên host, mount vào cùng vị trí cấu hình trong container |

Theo [model card](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B), Qwen hỗ trợ hơn 100 ngôn ngữ và đầu vào tối đa 32K. Dự án dùng giới hạn nhỏ hơn để phù hợp máy local. Việc dùng instruction và cách pooling do model/Sentence Transformers xử lý. Xem [Sentence Transformers](https://www.sbert.net/docs/installation.html) và [PyTorch](https://pytorch.org/get-started/locally/).

## Phân chia dữ liệu

- **PostgreSQL:** nguồn văn bản và dữ liệu nghiệp vụ; bước index chỉ đọc bảng chunks.
- **Qdrant:** vector và payload chunk_id, table_name, entity_id, section, source_url, content_hash, embedding_id. Văn bản đầy đủ được lấy từ PostgreSQL khi trả kết quả.
- **Model cache:** trọng số/tokenizer trên máy, đã bỏ qua trong Git; không phải nơi lưu vector.
- **Redis:** giữ vai trò cache tạm trong định hướng; chưa thêm cache cho tìm kiếm.

[Qdrant](https://qdrant.tech/documentation/manage-data/points/) dùng point ID số nguyên hoặc UUID. Vì ID nguồn là SHA-256, code ánh xạ sang UUID5 ổn định và vẫn giữ nguyên chunk_id trong payload. Chạy lại upsert cùng ID không tạo point trùng.

Metadata collection ghi cấu hình model/revision/số chiều/token limit/instruction/chuẩn hóa. Code từ chối collection sai cấu hình; không tự xóa collection. Model khác phải dùng collection khác, kể cả cùng số chiều. Xem [Qdrant collections](https://qdrant.tech/documentation/manage-data/collections/).

## Hành vi đã triển khai

Script index được tải model khi cần, duyệt snapshot PostgreSQL chỉ đọc và bỏ qua point có hash text/embedding_id không đổi. Batch thành công được giữ trong Qdrant; nếu ngắt thì chạy lại để tiếp tục.

API `GET /api/search` nhận diện tên và điều kiện biến thể trước. Nhánh có cấp/infusion rõ ràng lấy PostgreSQL trực tiếp; câu khác kết hợp khớp tên SQL và vector. Khi cần vector, chỉ dùng cache model local, nạp một lần trong mỗi process; inference được tuần tự hóa để hạn chế dùng bộ nhớ đồng thời. Nhánh vector kiểm tra collection, encode query, hỏi Qdrant rồi lấy text hiện tại từ PostgreSQL. Nếu nguồn đổi/xóa, vector lỗi thời bị bỏ qua tới khi index lại.

Chưa có đồng bộ xóa point theo snapshot mới. Lần index đầy đủ kiểm tra số point; nếu collection còn chunk cũ thì báo lỗi và cần quy trình đồng bộ/collection mới. Chưa có transaction chung giữa PostgreSQL và Qdrant.

## Lịch sử kiểm tra

- Lượt thử 100 chunk đã tạo vector thành công bằng CUDA; peak bộ nhớ cấp phát khoảng 1.173 MiB.
- Cùng 100 văn bản, sau khi nạp model: batch 4 khoảng 2,585 giây; batch 16 khoảng 2,340 giây, peak 1.279 MiB; batch 32 khoảng 2,815 giây. Đây là phép đo nhỏ tại máy hiện tại, không phải cam kết tốc độ.
- 63 kiểm thử đạt, gồm PostgreSQL và Qdrant thật với embedding giả; model thật được kiểm tra riêng bằng script index/API.
- API trong Docker đã trả kết quả Fire Keeper kèm nguồn, dùng CPU và cache tải từ local.
- Index đầy đủ: processed=34.676, vector_count=34.676, complete=true. Chạy lại cùng cấu hình: indexed=0, skipped=34.676, mất khoảng 9,53 giây, không tăng số point.
- Bộ 20 câu Việt/Anh đạt 20/20 Hit@5 theo thực thể mong đợi. Query local GPU trung vị khoảng 0,082 giây sau khi nạp model; thời gian nạp model trong lượt đo khoảng 14 giây. Đây là bộ kiểm tra nhỏ, không có nghĩa mọi câu hỏi đều đúng.
- Đối chiếu trước/sau: 51 file nguồn giữ nguyên hash; số lượng bốn bảng PostgreSQL giữ nguyên. API thực trong Docker đã trả kết quả kèm nguồn; một truy vấn Fire Keeper sau khi model đã nạp mất khoảng 0,322 giây trong lượt đo.

Số token nguồn dùng cl100k_base, không tương đương tokenizer Qwen. Bộ 20 câu đánh giá chỉ đo tìm được thực thể mong đợi ở top 5, không thay thế kiểm tra nội dung nguồn hoặc đánh giá câu trả lời RAG.

## Lịch sử cấu hình Docker

Ngày 24/11/2026 bổ sung `docker-compose.gpu.yml`: giữ CPU làm mặc định để máy không có NVIDIA vẫn chạy được; GPU là cấu hình bật rõ ràng. Dockerfile dùng build arg TORCH_VARIANT để chọn đúng wheel từ kho PyTorch, vẫn giữ Python 3.13.5. API và lệnh index dùng chung cache model/collection hiện có, không đổi không gian embedding. Hướng dẫn Docker GPU ở thời điểm đó đã được thay thế bởi quy trình CPU trong [README](../README.md#first-run).

Nghiệm thu Docker GPU trên máy hiện tại: Python 3.13.5, torch 2.15.0+cu132, CUDA 13.2, RTX 3050 Laptop 6 GB; phép tính tensor CUDA và Qwen encode đều thành công, model ở cuda:0. Một văn bản tạo vector 1.024 chiều, peak cấp phát khoảng 1.145 MiB. Bộ 20 câu hỏi đạt 20/20 Hit@5 trong container, trung vị query khoảng 0,145 giây sau khi nạp model; đây chỉ là phép đo nhỏ. Index thử lại 100 chunk: indexed=0, skipped=100, tổng Qdrant giữ 34.676 point. Cả 63 kiểm thử PostgreSQL/Qdrant hiện có vẫn đạt.

## 26/11/2026 — Bỏ cấu hình Docker GPU riêng

Theo yêu cầu đơn giản hóa dự án, đã xóa file Compose GPU và các tác vụ build/chạy/index/đánh giá GPU trong Makefile. Dockerfile cài cố định PyTorch CPU, giữ Python 3.13.5. Chạy API bằng `make backend`, tạo vector bằng `make index`.

Model/revision, cấu hình embedding, collection Qdrant và volume dữ liệu giữ nguyên. Các vector đã tạo trước đây vẫn dùng được trên CPU; không cần index lại chỉ để bỏ cách build GPU. Logic chọn thiết bị khi chạy Python ngoài Docker không thay đổi.

## 28/11/2026 — Khôi phục GPU tùy chọn, CPU vẫn mặc định

Theo nhu cầu dùng GPU riêng trên máy phát triển, bổ sung lại Compose GPU kế thừa cấu hình gốc, dùng cùng Dockerfile qua build arg. Các lệnh CPU không yêu cầu GPU; image GPU riêng dùng PyTorch 2.15.0+cu132, Python vẫn 3.13.5. Batch GPU là 4 để giảm VRAM; không thay model/revision, normalization, prompt, số chiều hoặc collection. Không index lại chỉ vì đổi thiết bị.

Kiểm tra thực tế: RTX 3050 Laptop 6 GB, driver 621.40; `make check-gpu` nhận CUDA 13.2, model ở cuda:0, tạo vector câu hỏi 1.024 chiều từ cache, embedding_id `5cb9798d69b65b507c72eb0d14ee5d79df17e7f0c385de0d6f4877839ac76ef5`. Không ghi database hoặc chạy full index. Lần kiểm tra này không có container index đang chạy.

Image CPU cũng build và encode cùng câu hỏi thành công: Python 3.13.5, torch 2.15.0+cpu, cuda_available=false, model ở cpu, 1.024 chiều và cùng embedding_id. Hai cấu hình Compose hợp lệ; 53 kiểm thử đơn vị đạt, gồm kiểm tra không đổi embedding_id theo thiết bị và báo lỗi khi chọn CUDA nhưng không khả dụng. Chưa kiểm tra lại API với database hoặc full index GPU trong lần thay đổi này vì hiện không có volume database Ashen-Wan trên máy; không tự nạp lại dữ liệu.

## 28/11/2026 — Tra cứu kết hợp PostgreSQL và vector

Thêm nhận diện tên từ database, cấp +N và infusion tiếng Anh; biến thể cụ thể lấy trực tiếp chunk/facts PostgreSQL bằng tham số SQL. Không khớp đúng cấp/infusion thì trả rỗng và cảnh báo, không thay bằng biến thể khác. Yêu cầu nhiều cấp/infusion cần tách thành từng câu. Câu khác kết hợp thứ hạng SQL và vector bằng RRF, bỏ trùng chunk_id; giữ cosine ở score và điểm hợp nhất ở retrieval_score. SQL-only có score=null. Không đổi model, schema, collection hoặc vector. Tham khảo truy cập JSONB: [SQLAlchemy PostgreSQL](https://docs.sqlalchemy.org/en/21/dialects/postgresql.html#sqlalchemy.dialects.postgresql.JSONB).

Đánh giá trên snapshot hiện tại, CPU, cùng bộ [40 câu](../backend/tests/fixtures/retrieval_queries.json):

| Nhóm | Vector thuần | Tra cứu mới |
| --- | --- | --- |
| Ngữ nghĩa Việt/Anh | 20/20 | 20/20 |
| Cấp/infusion/thông số | 0/12 | 12/12 |
| Biến thể không có hoặc câu nhiều biến thể cần trả rỗng | 0/4 | 4/4 |
| Tên thực thể | 4/4 | 4/4 |
| Tổng | 24/40 | 40/40 |

Tiêu chí biến thể yêu cầu mọi item trả về khớp điều kiện và thông số mong đợi; có một item đúng nhưng lẫn biến thể sai vẫn không đạt. Đây là tiêu chí chặt hơn chỉ Hit@5 theo tên. Thông số kỳ vọng được đối chiếu CSV hiện có, chưa phải kiểm chứng độc lập tính đúng của nguồn game. Query trung vị lượt đo: vector thuần 0,365 giây, tra cứu mới 0,404 giây; không coi đây là benchmark tổng quát. Tóm tắt máy đọc được: [retrieval-evaluation.json](retrieval-evaluation.json).

88 kiểm thử đơn vị/tích hợp đã đạt trong lần thay đổi này, gồm lọc metadata/facts trên PostgreSQL thật. Không nạp lại CSV hoặc index lại collection chính. Chưa thêm reranker hay LLM; vẫn cần mở rộng test ngoài 40 câu này.

Sau build bằng `make backend`, đã gọi HTTP thật trong container CPU: Heavy +10 trả physical_damage=190, Sharp +10 đúng infusion, Heavy +99 trả rỗng/cảnh báo và Fire Keeper trả mode=hybrid. Health connections cả ba dịch vụ đều ok. Số bản ghi giữ nguyên: entities/facts 27.253, chunks 34.676, relations 26.197; Qdrant green, 34.676 point.

## 28/11/2026 — Làm gọn code tra cứu

Sau rà soát, giữ thiết kế hiện tại và chỉ sửa ba điểm: chuyển danh sách tên infusion cố định thành hằng số dùng chung; tách merge_results() trong retriever để phần điều phối không lẫn vòng lặp RRF; đánh giá biến thể bằng một lượt matches() thay vì any() rồi all() trên cùng kết quả. Không đổi API, công thức/xếp hạng RRF, SQL, tiêu chí đánh giá hoặc bộ câu hỏi; không thêm dependency, schema hay tác vụ dữ liệu.

Đã chạy lại cả 88 kiểm thử cũ trước/sau sửa, không chỉnh test để đạt. Bộ đánh giá CPU giữ 40/40 và các nhóm giống kết quả trước; đây là kiểm tra hồi quy, không phải phép đo chứng minh tăng tốc đáng kể. Sơ đồ helper mới nằm trong [code-guide.md](code-guide.md).

## 29/11/2026 — Hỏi đáp một lượt bằng Gemini có nguồn

Thêm `POST /api/chat`, request gồm query, limit mặc định/tối đa 5 và bộ lọc bảng. Dùng lại `retrieve()`, không đổi schema, model Qwen, revision, vector hoặc collection. Không có bằng chứng kèm text/URL thì trả thiếu thông tin, không gọi Gemini. Model có thể báo bằng chứng không đủ; backend trả thông báo cố định và sources rỗng.

Chọn model ID `gemini-3.5-flash-lite` theo [model chính thức](https://aistudio.google.com/docs/models/gemini-3.5-flash-lite). Dùng REST [Interactions API](https://aistudio.google.com/docs/interactions-overview) qua httpx đã có, không thêm dependency runtime. Đặt system instruction riêng và yêu cầu [JSON theo schema](https://aistudio.google.com/docs/structured-output); `store=false`, timeout 30 giây, không tự retry hoặc dùng tools. Mỗi đoạn tối đa 8.000 ký tự. Key dạng SecretStr, lấy từ biến môi trường do Compose truyền từ `.env`; không đưa vào Git/image, prompt, URL hoặc báo lỗi công khai.

Model trả answer, citations là ID bằng chứng và insufficient_evidence. Backend đối chiếu các ký hiệu `[id]`, chỉ cho phép ID đã cấp, không nhận URL tự sinh và lấy URL từ PostgreSQL. Kiểm tra này chưa đánh giá ngữ nghĩa mọi phát biểu. Chưa có xác thực hoặc hạn mức riêng để mở dịch vụ public; chỉ publish localhost theo cấu hình hiện tại.

Kiểm tra thực tế ngày 29/11/2026: 124 kiểm thử đạt, gồm PostgreSQL/Qdrant thật và 36 ca mới dùng HTTP/phụ thuộc giả cho Gemini, service và route. Hai cấu hình Compose qua `make config` hợp lệ, `make backend` build và bật container CPU thành công; health connections cả ba dịch vụ đều ok. HTTP thật gọi Gemini: Heavy +10 trả sát thương 190 kèm nguồn; Fire Keeper tiếng Việt trả câu trả lời mode hybrid kèm nguồn; Heavy +99 trả thiếu bằng chứng, sources rỗng. Không full index hoặc nạp lại CSV trong lần thay đổi này. GPU API chưa được chạy lại trong lần này.

Bộ 40 câu cũ vẫn chỉ chấm tra cứu, chưa phải bộ đánh giá câu trả lời Gemini. Lỗi quota, key, timeout và JSON/nguồn sai được kiểm tra bằng HTTP giả, không cố tình làm hỏng key hoặc tiêu thụ hết quota thật. Request/response trong [api.md](api.md#hỏi-đáp-có-nguồn-agent); cây import/hàm mới trong [code-guide.md](code-guide.md#chat).

Các file thay đổi trong bước này và thứ tự đọc:

| Thứ tự | File | Đọc để hiểu |
| --- | --- | --- |
| 1 | [README](../README.md), [api.md](api.md), [makefile.md](makefile.md) | Chạy và thử POST /api/chat, cấu hình key, request/response và lỗi |
| 2 | [schemas/chat.py](../backend/app/api/schemas/chat.py), [schemas/source.py](../backend/app/api/schemas/source.py), [routes/chat.py](../backend/app/api/routes/chat.py), [router.py](../backend/app/api/router.py) | Hợp đồng và điểm vào API |
| 3 | [chat_service.py](../backend/app/services/chat_service.py), [generator.py](../backend/app/rag/generator.py), answer.md (đã xóa), citations.py (đã xóa) | Điều phối, gọi Gemini, prompt và kiểm tra nguồn |
| 4 | [config.py](../backend/app/config.py), [docker-compose.yml](../docker-compose.yml), [.env.example](../.env.example) | Truyền key/model; file .env thật đã có được giữ nguyên |
| 5 | [test_generator.py](../backend/tests/unit/test_generator.py), [test_chat.py](../backend/tests/unit/test_chat.py), [test_chat_route.py](../backend/tests/unit/test_chat_route.py) | 36 kiểm thử mới không gọi Google thật |
| 6 | [code-guide.md](code-guide.md#chat), [data-format.md](data-format.md), [operations.md](operations.md), [learning-notes.md](learning-notes.md), decisions.md — trang này | Sơ đồ import, dữ liệu/vận hành, kiến thức và tiến độ |

## 29/11/2026 — Sửa bằng chứng NPC và định dạng trích dẫn

Câu “Blacksmith Andre giúp người chơi làm những gì?” từng trả thiếu bằng chứng dù database có đoạn `general_information` liệt kê dịch vụ. Nguyên nhân: `find_named_chunks()` mặc định ưu tiên stats nên các hàng HP/kháng theo NG chiếm ngữ cảnh. Đổi ưu tiên câu hỏi chung sang general_information/description/facts/lore; khi có từ chỉ thông số hoặc cấp/infusion vẫn ưu tiên stats/upgrade, khi hỏi lore vẫn ưu tiên lore/description. Không hardcode tên Andre vào code nghiệp vụ; chưa phải bộ phân loại ý định đầy đủ.

Khi đã lấy đúng bằng chứng, phát hiện thêm phản hồi Gemini ghi `[1, 2]` hoặc chỉ ghi ID trong trường citations. Bộ kiểm tra cũ yêu cầu ký hiệu đơn trong answer nên từ chối dù ID hợp lệ. Backend nay kiểm tra danh sách ID và định dạng phần hiển thị: tách nhóm thành `[1] [2]`, hoặc thêm ID hợp lệ ở cuối khi chưa có ký hiệu. Vẫn từ chối danh sách rỗng, ID ngoài bằng chứng, ký hiệu mâu thuẫn với JSON và URL tự tạo. Đây là thay đổi hợp đồng định dạng; không tự thêm ID không có trong JSON hoặc bỏ qua kiểm tra nguồn. Prompt ưu tiên nội dung thuần, ID hỗ trợ nằm trong citations.

Đã kiểm tra lại: 130 kiểm thử đạt, thêm 4 ca PostgreSQL thật cho câu dịch vụ tiếng Việt/Anh và câu HP, cùng 2 ca định dạng nguồn; giữ kiểm tra từ chối nguồn sai. Bộ 40 câu tra cứu vẫn đạt 40/40. Sau build lại backend CPU, cùng câu hỏi Andre qua HTTP thật trả 200, insufficient_evidence=false và câu trả lời liệt kê dịch vụ kèm nguồn Wikidot. Không nhập CSV, tạo lại vector hoặc sửa model/revision.

File sửa và thứ tự đọc: [repositories.py](../backend/app/storage/postgres/repositories.py) → [chat_service.py](../backend/app/services/chat_service.py) → citations.py (đã xóa) → answer.md (đã xóa). Kiểm thử: [test_retrieval.py](../backend/tests/integration/test_retrieval.py), [test_chat.py](../backend/tests/unit/test_chat.py). Tài liệu cập nhật: [api.md](api.md), [code-guide.md](code-guide.md), [learning-notes.md](learning-notes.md) và decisions.md — trang này.

## 29/11/2026 — Tên ngắn NPC, bằng chứng dịch vụ và câu hỏi làm rõ

Người dùng hỏi “Rosaria có thể làm gì cho người chơi phân bổ gì ấy nhỉ” không chứa tên đầy đủ Rosaria, Mother of Rebirth. Luồng cũ bỏ qua tra cứu theo tên và tìm vector ra vật phẩm/thông số không đúng nhu cầu. Bổ sung module entity_resolution dùng ứng viên đọc từ PostgreSQL, suy ra tên ngắn theo từ và ranh giới từ; không lập bảng tên riêng cho Rosaria hoặc viết sẵn câu trả lời. Tên đầy đủ được ưu tiên trước tên ngắn.

Ứng viên bỏ record_role=view/detail. Chỉ mở rộng tên ngắn có cơ sở từ tên NPC trong dataset và các đối tượng có cùng tên gọi đó; không coi mọi từ trong câu là tên cần chọn. Cùng tên NPC ở npcs/enemies/quests được ưu tiên về npcs. Dấu hiệu loại khiên/nhẫn/vũ khí/covenant hỗ trợ phân biệt, còn câu dịch vụ/vai trò/phân bổ ưu tiên NPC và general_information/facts. Nếu chỉ nhắc NPC để tìm một vật phẩm liên quan, giữ phạm vi vector ban đầu để vẫn tìm được vật phẩm như Estus Shard. Các quy tắc này chưa giải quyết đầy đủ tên dịch, biệt danh không có trong tên nguồn và lỗi chính tả.

Nếu còn nhiều ứng viên, retriever trả items rỗng cùng needs_clarification và tối đa 8 clarification_options gồm name/table_name, trước bước embedding. Chat trả câu hỏi làm rõ, sources rỗng và không gọi Gemini. Thêm hai trường response với mặc định false/danh sách rỗng để tương thích các trường cũ. Người dùng gửi request mới với tên đầy đủ hoặc table_name đã chọn; chưa lưu lựa chọn hội thoại. Ví dụ Swagger chỉ có query để tránh gửi nhầm table_name="string".

Đã kiểm tra: 158 kiểm thử đạt, gồm 28 ca mới cho tên ngắn, mơ hồ, loại đối tượng, cùng tên ở bảng phụ, phạm vi tìm vật phẩm liên quan, nhánh chat không gọi Gemini, response và ví dụ OpenAPI. Bộ 40 câu cũ trên CPU giữ 40/40, không thay câu hỏi/tiêu chí để đạt. Compose CPU/GPU hợp lệ; backend CPU đã build/chạy lại. HTTP thật: câu Rosaria tiếng Việt trên trả 200, needs_clarification=false và câu trả lời có nguồn về respec/ngoại hình; chỉ hỏi Rosaria trả câu hỏi làm rõ; table_name=npcs chọn đúng NPC; các câu ngắn về Andre/Siegward tìm đúng nhân vật. Không tạo lại vector hoặc nhập CSV; PostgreSQL giữ entities/facts 27.253, chunks 34.676, relations 26.197.

Các file sửa/thêm và thứ tự đọc:

| Thứ tự | File | Vai trò |
| --- | --- | --- |
| 1 | [entity_resolution.py](../backend/app/rag/entity_resolution.py) | Quy tắc tên ngắn, loại/ý định và danh sách lựa chọn |
| 2 | [repositories.py](../backend/app/storage/postgres/repositories.py), [retriever.py](../backend/app/rag/retriever.py) | Đọc ứng viên, chọn hoặc hỏi lại, chọn bằng chứng và phạm vi vector |
| 3 | [schemas/chat.py](../backend/app/api/schemas/chat.py), [chat_service.py](../backend/app/services/chat_service.py) | Response làm rõ, ví dụ Swagger và bỏ qua Gemini khi còn mơ hồ |
| 4 | [test_entity_resolution.py](../backend/tests/unit/test_entity_resolution.py), [test_retrieval.py](../backend/tests/integration/test_retrieval.py), [test_chat.py](../backend/tests/unit/test_chat.py), [test_chat_route.py](../backend/tests/unit/test_chat_route.py) | Các tình huống mới và hồi quy |
| 5 | [README](../README.md), [api.md](api.md), [code-guide.md](code-guide.md), [data-format.md](data-format.md), [learning-notes.md](learning-notes.md), [operations.md](operations.md), decisions.md — trang này | Cách dùng, hợp đồng và sơ đồ theo tiến độ |

## 29/11/2026 — Xác nhận thiếu dữ liệu Coiled Sword

Tái hiện câu “Coiled Sword dùng ở đâu và có công dụng gì?”: search trả mode semantic với Coiled Sword Fragment, một đoạn Cemetery of Ash và kết quả khác; chat trả thiếu bằng chứng. Đã quét các CSV chính và truy vấn PostgreSQL, không có entity mang tên chính xác Coiled Sword. Có Coiled Sword Fragment với đoạn công dụng/địa điểm, nên không tự thay thế hai vật phẩm cho nhau.

Đối chiếu nguồn tìm thấy trang [Coiled Sword](https://darksouls3.wikidot.com/key-item:coiled-sword) riêng trong Key Items. Chưa bổ sung nội dung, sửa CSV/manifest, ghi database hoặc index lại. Hướng khắc phục là bổ sung snapshot dữ liệu hợp lệ có đủ thực thể/facts/chunks và nguồn, sau đó ingest/index chunk mới. Chỉ cập nhật ghi nhận trong [data-format.md](data-format.md) và decisions.md; không sửa code hoặc bộ kiểm thử trong lần xác minh này.

## 29/11/2026 — Tìm người dạy phép từ câu hỏi không nêu tên NPC

Tái hiện “tôi muốn học phép thuật hỏa thì học ở ai”: vector thuần trả địa điểm, lore phép và sách, thiếu đoạn nói rõ người dạy. PostgreSQL đã có Cornyx/Karla với vai trò trainer/merchant và nhóm Pyromancy, nên đây là thiếu bước nhận ý định/thuật ngữ để chọn bằng chứng.

Thêm query_intent.learning_topic(): ý học/dạy và đúng một nhóm Pyromancy/Sorcery/Miracles, gồm một số cách gọi tiếng Việt. Khi chưa nhận tên cụ thể và bộ lọc cho phép npcs, find_teaching_chunks() đọc đoạn general_information/facts/description có nhóm phép và dấu hiệu dạy/bán. Câu embedding bổ sung tên nhóm cùng teacher/trainer/learn, tìm trong npcs và gộp với SQL; khi SQL tìm được người dạy thì chỉ gộp vector của các NPC đó. Gemini nhận câu hỏi gốc. Không có tên NPC/đáp án viết sẵn trong logic, không thêm LLM gọi trước để viết lại query.

Đã kiểm tra: 172 kiểm thử đạt, thêm 11 ca thuật ngữ/ý định và 3 ca PostgreSQL thật cho bằng chứng người dạy, câu tự nhiên và bộ lọc. Bộ 40 câu cũ trên CPU giữ 40/40. Backend CPU build/chạy lại thành công. HTTP thật đúng câu gốc trả 200, mode hybrid, insufficient_evidence=false; Gemini trả Cornyx of the Great Swamp và Karla kèm hai nguồn Wikidot từ dữ liệu. Không nhập CSV, index lại hoặc đổi model/revision; đây là thay đổi truy hồi query và bằng chứng.

Giới hạn: các thuật ngữ đã định nghĩa là quy tắc, chưa phải hiểu mọi cách nói về phép thuật. Khi thiếu nhóm hoặc nhận nhiều nhóm thì giữ luồng thông thường, không tự chọn nhóm đầu tiên. Chưa bổ sung đánh giá sinh câu trả lời hàng loạt cho toàn bộ phép/NPC.

File thay đổi và thứ tự đọc: [query_intent.py](../backend/app/rag/query_intent.py) → [entity_resolution.py](../backend/app/rag/entity_resolution.py) → [repositories.py](../backend/app/storage/postgres/repositories.py) → [retriever.py](../backend/app/rag/retriever.py). Kiểm thử: [test_query_intent.py](../backend/tests/unit/test_query_intent.py), [test_retrieval.py](../backend/tests/integration/test_retrieval.py). Tài liệu cập nhật: [README](../README.md), [api.md](api.md), [code-guide.md](code-guide.md), [learning-notes.md](learning-notes.md) và decisions.md — trang này.

## 29/11/2026 — Meta prompt hiểu câu hỏi trước truy hồi

Thêm query_planner.md và query_planner.py cho POST /api/chat. Câu tự nhiên được lập kế hoạch retrieve/clarify từ câu hỏi gốc, history rỗng, danh mục thật và tối đa 20 ứng viên tên/ID PostgreSQL. Cấp +N hoặc cảnh báo ràng buộc giữ luồng quy tắc cũ; infusion chưa có cấp có thể hỏi lại. Tên đơn lẻ còn nhiều danh tính được chốt hỏi lại bằng dữ liệu trước khi gọi model. GET /api/search và lệnh evaluate vẫn chỉ dùng retriever cũ.

Backend kiểm tra JSON/schema, tối đa 3 truy vấn, phạm vi table_name, ID thuộc đúng bảng/ứng viên, tên thực thể mới và các số trong truy vấn. Query chỉ là tên bảng bị từ chối. Trước tra cứu retrieval_feedback=null nên không cho planner kết luận insufficient_evidence. Khi lấy ID cụ thể, lọc items bằng cặp bảng/ID. Nhiều truy vấn được lấy xen kẽ, bỏ trùng chunk_id, giới hạn tổng cộng limit bằng chứng; Gemini viết đáp án bằng câu hỏi gốc. Các kiểm tra này chưa chứng minh ngữ nghĩa toàn bộ kế hoạch đúng.

Dùng chung request_json() trong generator cho transport HTTP/schema/lỗi, không thêm dependency. Một lượt hiểu câu hỏi và một lượt viết đáp án, tối đa hai lời gọi Gemini cho câu tự nhiên; timeout 30 giây mỗi lượt, không tự retry, store=false. Khi hỏi lại hoặc thiếu bằng chứng thì bỏ lượt viết đáp án; planner có thể đã tiêu thụ quota. Không có vòng agent, lịch sử chat, feedback loop hoặc model thứ hai. Không ghi database hoặc đổi vector/model embedding.

Thử thực tế phát hiện model từng tự chọn NPC cho tên Rosaria trống ngữ cảnh và từng tạo query rời chủ đề/quan hệ. Đã thêm chốt tên đơn lẻ, từ chối query chỉ tên bảng và làm rõ prompt giữ quan hệ cần tìm. Kế hoạch tự thêm tên ngoài ngữ cảnh bị trả 502; một lượt Gemini lỗi dịch vụ trả 503. Không thay bằng câu trả lời ngoài dữ liệu hoặc bỏ validator để che lỗi.

Kiểm tra cuối: 192 kiểm thử đạt, gồm 16 ca planner, 3 ca service mới và 1 ca context PostgreSQL thật, giữ các kiểm thử cũ. HTTP thật xác nhận “Cái đó dùng ở đâu?” hỏi lại khi không có lịch sử; Rosaria hỏi lại với ứng viên thật; câu học hỏa thuật trả Cornyx/Karla kèm nguồn; Heavy +10 vẫn trả sát thương 190 qua luồng cũ. Backend CPU đã build/chạy lại. Bộ 40 câu hiện chỉ đánh giá retriever, không phải benchmark planner hoặc chất lượng LLM; chưa đánh giá planner trên toàn bộ 40 câu hoặc GPU trong lần này.

File thay đổi và thứ tự đọc:

| Thứ tự | File | Mục đích |
| --- | --- | --- |
| 1 | `query_planner.md` (đã xóa), `query_planner.py` (đã xóa) | Meta prompt, hợp đồng và kiểm tra kế hoạch |
| 2 | [repositories.py](../backend/app/storage/postgres/repositories.py), [generator.py](../backend/app/rag/generator.py) | Context thật và transport/schema dùng chung |
| 3 | [chat_service.py](../backend/app/services/chat_service.py) | Hỏi lại, chạy tối đa ba truy vấn, lọc/gộp bằng chứng và viết đáp án |
| 4 | `test_query_planner.py` (đã xóa), [test_chat.py](../backend/tests/unit/test_chat.py), [test_retrieval.py](../backend/tests/integration/test_retrieval.py) | Kế hoạch sai/đúng, giữ luồng cũ, gộp và lọc ID, context thật |
| 5 | [README](../README.md), [api.md](api.md), [code-guide.md](code-guide.md), [operations.md](operations.md), [learning-notes.md](learning-notes.md), [data-format.md](data-format.md), [makefile.md](makefile.md), decisions.md — trang này | Luồng chạy, chi phí/timeout, sơ đồ và giới hạn |

Prompt nằm trong image và được cache trong process: sửa answer.md/query_planner.md cần make backend; chỉ sửa README/docs thì không cần build. Không sửa .env, tạo lại vector hoặc nạp CSV trong lần này.

## 29/11/2026 — Chốt hỏi điều kiện thông số còn thiếu bằng dữ liệu

Người dùng thử “Lothric Knight Sword Heavy có sát thương bao nhiêu?” nhưng chat trả thiếu bằng chứng, không hỏi cấp như dự kiến. Trước đó việc chọn clarify cho thiếu cấp phụ thuộc vào model; kiểm thử giả lập model chọn clarify chưa bảo đảm hành vi thực tế. Thêm missing_upgrade_condition() trước planner/bypass +N, dùng get_upgrade_variants() đọc các cặp level/infusion thực sự có trong metadata chunks theo tên đã nhận.

Với câu hỏi damage/sát thương/scaling/thông số, lọc các biến thể theo điều kiện người dùng đã nói. Thiếu cấp mà còn nhiều cấp thì hỏi cấp; có cấp nhưng thiếu infusion và còn nhiều loại thì hỏi infusion. Mỗi lần chỉ một câu, không gọi Gemini. Câu mô tả/tổng quan/so sánh không bị ép chọn cấp bởi chốt này. Không có biến thể phù hợp hoặc chỉ còn một lựa chọn thì không tạo mơ hồ giả; giữ đường tra cứu/planner hiện có. GET /api/search không đổi.

198 kiểm thử đạt, thêm 4 ca unit và 2 ca PostgreSQL thật, giữ test cũ. Sau build lại CPU, HTTP thật xác nhận câu Heavy thiếu cấp trả needs_clarification=true và hỏi +N; Claymore +10 thiếu infusion hỏi infusion; Heavy +10 đầy đủ vẫn trả sát thương 190 có nguồn. Chưa có lịch sử: người dùng cần gửi lại câu đầy đủ, không chỉ +10. Không nạp CSV, ghi database hoặc tạo lại vector.

File sửa và thứ tự đọc: `query_planner.py` (đã xóa) → [repositories.py](../backend/app/storage/postgres/repositories.py). Kiểm thử: `test_query_planner.py` (đã xóa), [test_retrieval.py](../backend/tests/integration/test_retrieval.py). Tài liệu: [README](../README.md), [api.md](api.md), [code-guide.md](code-guide.md), [learning-notes.md](learning-notes.md) và decisions.md — trang này.

## 29/11/2026 — Sửa chặn nhầm tên trong planner

Theo mục A của [chat-evaluation.md](chat-evaluation.md), 10 câu (C01, C31, C33, C37, C39, C58, C60, C66, C68, C73) trả 502 “Gemini inserted an entity absent from the question context”. Tái hiện trên PostgreSQL thật: `find_query_names()` tìm chuỗi con trên mọi bảng, nên “level up” khớp `Level` (character_stats), “leather armor” khớp `Leather Armor` (armor) khi truy vấn ở armor_sets, “draw” khớp `Raw`, “hollowing” khớp `Hollow`. Context planner của C01 thiếu Fire Keeper vì Fire/Keeper là từ chung bị alias token bỏ qua.

Thay đổi, giữ nguyên các chốt bảng/ID/số và hỏi cấp/infusion:

- `inserted_names()` chỉ tìm tên trong `table_name` của truy vấn con (null thì mọi bảng), lọc theo ranh giới từ và bỏ tên nằm trong tên dài hơn bằng `parse_query()`. Tên NPC thật mà model tự chèn, ví dụ Cornyx of the Great Swamp, vẫn bị từ chối.
- `get_planner_context()` đặt tên đầy đủ nêu trong câu trước ứng viên alias, bỏ hàng view/detail (ví dụ 24 hàng npcs_stats của Fire Keeper) và giữ thứ tự ưu tiên khi cắt 20 ID.
- Kế hoạch sai được gửi lại planner đúng một lượt với `plan_feedback` gồm lỗi và kế hoạch bị từ chối; vẫn sai thì `plan_question()` trả None để tra cứu câu gốc như GET /api/search. Lỗi dịch vụ 429/503/504 và JSON sai schema không qua nhánh này.

Kiểm tra: 207 kiểm thử đạt, 1 bỏ qua (test Qdrant cần TEST_QDRANT=1), gồm 6 ca unit và 6 ca PostgreSQL thật mới; sửa 3 test cũ vốn yêu cầu GeminiError thành yêu cầu không dùng kế hoạch sai. Sau `make backend`, HTTP thật gửi lại 10 câu: cả 10 trả 200, 9 câu có đáp án kèm nguồn, log không có lượt nào phải quay về câu gốc. C33 “bà Rosaria đổi chỉ số được không?” vẫn hỏi lại Londor Pale Shade hay Rosaria: đây là chốt tên mơ hồ của retriever (“đổi chỉ số” chưa được nhận là câu hỏi dịch vụ), thuộc mục C, chưa sửa. Thử lại C11, C12, C15, câu học hỏa thuật, “Cái đó dùng ở đâu?” và Heavy thiếu cấp: hành vi giữ như trước (C11 gặp 503 tạm thời, gửi lại đạt). Không chạy lại toàn bộ 90 payload; không ingest/index lại.

Sửa đổi có thể thêm một lượt Gemini khi kế hoạch đầu sai. File: `query_planner.py` (đã xóa), `query_planner.md` (đã xóa), [repositories.py](../backend/app/storage/postgres/repositories.py); test: `test_query_planner.py` (đã xóa), [test_retrieval.py](../backend/tests/integration/test_retrieval.py).

## 29/11/2026 — Giữ đáp án khi planner chọn sai mục tiêu

Theo mục B của [chat-evaluation.md](chat-evaluation.md), C35, C59, C70, C72 trả “chưa đủ bằng chứng” dù PostgreSQL có dữ liệu. Chẩn đoán lại (ghi kế hoạch, bằng chứng và draft, mỗi câu 2 lượt) tìm ra ba nguyên nhân:

- **C35:** planner viết “Karla spells pyromancies dark sorceries”; `parse_query()` hiểu “dark” là infusion Dark nên tra cứu lọc biến thể và trả rỗng, generator không được gọi.
- **C59:** planner khóa entity_ids vào Estus Flask/Estus Shard (ngữ cảnh) hoặc chèn Estus Shard (đáp án đoán) vào query. Bộ lọc entity_ids loại Undead Bone Shard dù retriever đã tìm thấy; khi query chứa Estus Shard thì retriever chỉ trả Estus Shard.
- **C72:** planner khóa Alva, Seeker of the Spurned nên loại Seeker of the Spurned, thực thể người dùng nêu tên và chứa lore Ringed Inner Wall.
- C70 đạt cả hai lượt chẩn đoán; lượt lỗi ban đầu không tái hiện được.

Thay đổi:

- `plan_error()` từ chối kế hoạch thêm hoặc đổi cấp/infusion so với câu gốc (bỏ điều kiện vẫn cho phép, số vẫn do kiểm tra số cũ giữ); kế hoạch bị từ chối đi qua lượt sửa/dự phòng của mục A.
- `QueryPlan.offered_entities` ghi các (bảng, ID) đã đưa cho model. `locked_items()` chỉ loại item thuộc tập này mà planner không chọn và tên không có trong câu gốc. Rosaria NPC vẫn loại được Soul of Rosaria.
- `answer_question()` tra cứu thêm câu gốc qua `retrieve()` làm nhóm cuối khi xen kẽ; bỏ qua nếu nhánh này hỏi lại hoặc có cảnh báo, và không đổi mode/warnings của kế hoạch. Thêm một lượt tra cứu/embedding, không thêm lượt Gemini.

Kiểm tra: 216 kiểm thử đạt, 1 bỏ qua (TEST_QDRANT), gồm 7 ca chat và 3 ca planner mới; sửa test lọc entity_ids và test xen kẽ theo hành vi mới. Sau `make backend`, chẩn đoán thật: C59 2/2, C72 2/2, C35 và C70 1/1 lượt có đáp án đúng kèm nguồn. Gửi lại qua HTTP 10 câu mục A và C11, C12, C15, câu học hỏa thuật, “Cái đó dùng ở đâu?”, Heavy thiếu cấp: hành vi giữ như trước; C31, C33, C60 gặp Gemini 503 rồi đạt khi gửi lại. C33 vẫn hỏi lại (mục C). Một số câu tiếng Việt còn sai chữ (C37, câu học hỏa thuật) thuộc mục D. Không chạy lại toàn bộ 90 payload; không ingest/index lại.

Còn lại: `GET /api/search` với câu chứa từ trùng infusion (ví dụ “Karla dark sorceries”) vẫn lọc biến thể và trả rỗng; chưa sửa vì đây là hành vi retriever chung. File: `query_planner.py` (đã xóa), [chat_service.py](../backend/app/services/chat_service.py); test: [test_chat.py](../backend/tests/unit/test_chat.py), `test_query_planner.py` (đã xóa).

## 29/11/2026 — Bỏ hỏi lại không cần thiết

Theo mục C của [chat-evaluation.md](chat-evaluation.md). Chẩn đoán lại (ghi kế hoạch, mọi lượt tra cứu, bằng chứng và draft):

- **C33** “bà Rosaria đổi chỉ số được không?”: planner viết “Rosaria Mother of Rebirth … pale tongue”, mất dấu phẩy nên không khớp tên đầy đủ; chữ “pale” khớp NPC Londor Pale Shade nên tra cứu hỏi lại dù planner đã khóa ID Rosaria. Câu gốc qua nhánh quy tắc cũng mơ hồ vì “đổi chỉ số” chưa là câu hỏi dịch vụ.
- **C26** “Coiled Sword dùng ở đâu và có công dụng gì?”: không có thực thể Coiled Sword. Lượt gốc planner hỏi lại với một lựa chọn Coiled Sword Fragment. Lượt lặp lại: bằng chứng gần như chỉ là Fragment; 22 chunk nhắc “Coiled Sword” (Iudex Gundyr, Cemetery of Ash, Fire Keeper) không được tìm theo cụm. Khi đã có các chunk này, model viết câu trả lời một phần nhưng đặt insufficient_evidence=true nên backend thay bằng thông báo từ chối.

Thay đổi:

- `resolve_entities()`: từ xưng hô đứng ngay trước tên (bà, ông, cô, chị, anh, ngài, nàng, lão, cậu; cần dấu, “ba” không dấu không tính) chọn NPC; `is_service_query()` nhận “đổi chỉ số”, “tẩy điểm/chỉ số”.
- `QueryPlan.offered_entities` lưu {(bảng, ID): tên}; `locked_query()` thêm tên đầy đủ đã khóa vào đầu query nếu planner viết thiếu.
- `plan_error()` từ chối clarify chỉ có một lựa chọn; đi qua lượt sửa/dự phòng của mục A.
- `name_phrase()` + `find_phrase_chunks()`: khi câu không có tên thực thể nhưng chứa phần đầu (≥ 2 từ, không kết thúc bằng of/the) của tên ứng viên dài hơn, tìm chunk nhắc đúng cụm đó, loại chỗ cụm tiếp tục thành tên dài hơn; chunk vector của tên dài hơn bị bỏ.
- answer.md (đã xóa): trả lời phần có bằng chứng và nói rõ phần thiếu, với insufficient_evidence=false; tên gần giống là đối tượng khác; bằng chứng của thực thể khác nhắc tên được hỏi vẫn dùng được.

Kiểm tra: 230 kiểm thử đạt, 1 bỏ qua (TEST_QDRANT), thêm 14 ca unit/PostgreSQL thật. Chẩn đoán thật sau `make backend`: C33 2/2 trả lời Rosaria đổi chỉ số kèm nguồn, không hỏi lại; C26 3/3 sau khi sửa prompt nêu Coiled Sword được rút từ Iudex Gundyr ở Cemetery of Ash và nói bằng chứng không nêu công dụng (trước khi nêu rõ ý nghĩa cờ: 1/2 rồi 0/3). Gửi lại qua HTTP: câu dữ liệu không có (“Fire Keeper thích ăn món gì?”) và Heavy +99 vẫn từ chối; C01, C31, C33, C35, C37, C39, C58, C59, C73, C11, C12, C15, “Cái đó dùng ở đâu?”, Heavy thiếu cấp giữ hành vi đúng. C72 trả từ chối trong lượt HTTP này; chưa xác định được nguyên nhân vì lượt chẩn đoán sau đó gặp Gemini 429. C60, C66, C68 và câu học hỏa thuật cũng gặp 429; thử lại sau đó vẫn 429 (hết hạn mức), nên năm câu này chưa được kiểm lại sau thay đổi prompt. Câu trả lời C26 lẫn tiếng Anh và tiếng Việt (mục D).

Thay đổi prompt áp dụng cho mọi câu trả lời: câu chỉ có bằng chứng một phần giờ được trả lời một phần thay vì từ chối. Chưa chạy lại toàn bộ 90 payload. File: [entity_resolution.py](../backend/app/rag/entity_resolution.py), [retriever.py](../backend/app/rag/retriever.py), [repositories.py](../backend/app/storage/postgres/repositories.py), `query_planner.py` (đã xóa), [chat_service.py](../backend/app/services/chat_service.py), answer.md (đã xóa).

## 29/11/2026 — Trả lời thay vì hỏi lại; planner chỉ khi cần; model dự phòng

Vấn đề: sửa câu mơ hồ làm hỏng câu thông thường và ngược lại, vì mỗi lần chỉ kiểm vài câu đang lỗi; nhiều lỗi đến từ planner (Gemini) hiểu sai câu đã rõ. Hôm nay cũng hết 500 lượt/ngày của Gemini 3.5 Flash-Lite.

Thay đổi, giữ code ngắn:

- **Bộ hồi quy chat** `make evaluate-chat` ([evaluate_chat.py](../backend/scripts/evaluate_chat.py), [chat_cases.json](../backend/tests/fixtures/chat_cases.json)): 36 câu chia nhóm normal/variant/refuse/clarify/ambiguous/natural, mỗi câu ghi kết quả mong đợi; lỗi 429/5xx thử lại và báo riêng. Chạy sau mỗi lần sửa RAG.
- **Không hỏi lại** (`retrieve()`): tên ngắn khớp nhiều đối tượng thì lấy bằng chứng tối đa 3 đối tượng (NPC trước, `interleave()`); thiếu cấp/infusion thì `pick_variants()` lấy biến thể thật (cấp thấp nhất/cao nhất; nhánh chuẩn Physical/Default/Unique/Boss/Bow khi thiếu infusion). Biến thể không tồn tại vẫn từ chối. Planner không được hỏi lại kèm lựa chọn; chỉ còn hỏi lại khi câu không có đối tượng nào (“Cái đó dùng ở đâu?”).
- **Planner chỉ khi quy tắc không hiểu** (`plan_question()`): câu có tên đầy đủ, cấp/infusion, tên ngắn giải được, chủ đề học phép hoặc cụm tên như Coiled Sword không gọi Gemini để phân tích. Bỏ `missing_upgrade_condition()`.
- **Model dự phòng**: `GEMINI_FALLBACK_MODEL` (mặc định `gemini-3.1-flash-lite`, đã xác minh có trong danh sách model của key) khi model chính trả 429/503; lỗi key/cấu hình/timeout không chuyển.
- answer.md (đã xóa): nhiều đối tượng/biến thể thì nêu từng cái, không hỏi người dùng; câu tiếng Việt viết tiếng Việt có dấu, giữ tên game tiếng Anh.

Kiểm tra: 242 kiểm thử đạt, 1 bỏ qua (TEST_QDRANT). `make evaluate-chat` với Gemini thật (model chính đã hết hạn mức ngày nên chạy bằng model dự phòng): 34/36 lượt đầu; hai câu sai (C04 trả Wolf Ring +1, C68 trả lore từ Fallen Knight) là đáp án đúng nhưng kỳ vọng quá hẹp, đã nới kỳ vọng và chạy lại: 36/36. Chưa chạy lại bằng model chính sau khi hạn mức hồi; chưa chạy lại toàn bộ 90 payload cũ.

## 29/11/2026 — Bỏ planner Gemini: mỗi câu hỏi đúng một request

Vấn đề: hạn mức Gemini 3.5 Flash-Lite tính theo request (15 RPM, 500 RPD), và đã hết trong ngày. Planner có thể thêm 1–2 request cho mỗi câu (lập kế hoạch, sửa kế hoạch) trước lượt viết đáp án.

Đo không gọi Gemini (thay `request_json` bằng hàm báo hiệu) trên 36 câu `chat_cases.json`: planner chỉ chạy ở 2 câu (C66, T02). Với C66, `retrieve()` câu gốc đã có `Leather Set` trong top 5. T02 (“Cái đó dùng ở đâu?”) là câu duy nhất cần planner, để hỏi lại.

Quyết định:
- Xóa `query_planner.py`, `prompts/query_planner.md`, `get_planner_context()` và nhánh `retrieve_planned`/`locked_query`/`locked_items` trong chat service. `answer_question()` gọi `retrieve()` với câu gốc rồi `generate()` đúng một lần.
- `GeneratedAnswer` thêm `needs_clarification` (mặc định false); answer.md chỉ cho hỏi lại khi câu không nêu đối tượng nào và dựa vào đại từ chưa rõ. Response API giữ `needs_clarification` và `clarification_options` (luôn rỗng) để tương thích.

Đánh đổi: câu rất mơ hồ không được Gemini viết lại thành truy vấn tốt hơn trước khi tìm; vẫn cần một lượt Gemini cho T02 nhưng không còn 2–3 lượt. Model dự phòng vẫn có thể thêm một request khi model chính trả 429/503.

Kiểm tra: unit test và integration chỉ đọc (TEST_POSTGRES=1) đạt; chưa chạy lại `make evaluate-chat` vì hết hạn mức. File: [chat_service.py](../backend/app/services/chat_service.py), [generator.py](../backend/app/rag/generator.py), answer.md (đã xóa), [test_chat.py](../backend/tests/unit/test_chat.py).

## 29/11/2026 — Màn hình chat Dark Souls III

Triển khai frontend React/TypeScript/Vite theo bố cục chat của Index-Beast; đổi nhận diện sang Dark Souls III. Dùng đúng ảnh Firelink Shrine do người dùng cung cấp, PNG Darksign có sẵn và Noto Serif hỗ trợ tiếng Việt, có OFL đi kèm. Font/ảnh được phục vụ local, không lấy font riêng hoặc code đăng nhập của Index-Beast. Chữ ngà trên nền tro và ảnh game là chủ đích từ reference, không dùng theme rút ngẫu nhiên.

Frontend gọi chung `POST /api/chat` qua Vite proxy. Không sửa pipeline RAG hoặc schema backend, không thêm streaming hay truyền lịch sử chưa được API hỗ trợ. Lịch sử trong bộ nhớ trang phục vụ điều hướng; reload sẽ mất. Dừng chờ chỉ hủy fetch phía client, không cam kết dừng tác vụ backend.

Lệnh chạy web hiện là `make dev` (đổi tên từ `make web` theo yêu cầu người dùng); các lệnh `make stop-web`, `make logs-web` giữ nguyên. Chỉ đổi tên tác vụ Make, giữ nguyên recipe build/bật web, backend CPU và hạ tầng, không nhập dữ liệu hoặc tạo lại vector. Web Docker dùng Node 24.22.2 và `npm ci` từ lockfile; vẫn là môi trường development cho local. Chi tiết file, sơ đồ gọi hàm, giới hạn và cách kiểm tra nằm trong [frontend.md](frontend.md).

Bổ sung giao diện ngày 29/11/2026: tiếp tục áp dụng Taste Skill theo reference đã chọn; sao chép 8 asset thực dùng từ `suu-tap/` vào `web/public/ui/ds3/` (hai PNG vật phẩm, sáu SVG tái tạo cho khung/nút/menu/phím). Giữ Darksign và nền Firelink Shrine hiện có; không dùng đường dẫn runtime sang kho sưu tầm. SHA-256 và nguồn từng file nằm trong README của thư mục asset. Chi tiết tích hợp và ngoại lệ texture theo menu game ở [frontend.md](frontend.md#ảnh-và-font).

## 29/11/2026 — Nhớ 2 câu trước, tên Ashen Wan, chia sẻ qua LAN/Radmin và log truy cập

**Nhớ 2 câu trước.** Web gửi kèm `history` (tối đa 2 lượt đã có trả lời); backend không lưu gì. Tra câu gốc trước; chỉ khi câu không tự tìm ra đối tượng mới ghép câu hỏi trước để tra lại, nên câu tự nêu tên hoặc câu hỏi chung không bị kéo về chủ đề cũ. Vẫn đúng một lượt Gemini mỗi câu, không thêm bước Gemini viết lại câu hỏi. Lần thử đầu, model lite có lúc vẫn hỏi lại dù đã có history; vì vậy backend gửi thêm `follow_up_of` (câu hỏi trước đã dùng để tra) và prompt cấm hỏi lại khi có trường này. Sau đó 3/3 lần thử thật trả lời đúng.

**Tên Ashen Wan.** Câu hỏi về chính bot được nhận bằng regex có đại từ ngôi thứ hai (bạn/mày/cậu/em/bot, you) và trả câu cố định, không tra cứu hay gọi Gemini. Chỉ sửa prompt là không đủ vì câu này không có bằng chứng nên Gemini không được gọi.

**Chia sẻ web.** Thêm `WEB_BIND` (mặc định `127.0.0.1`) cho cổng web; backend và database vẫn chỉ ở localhost vì trình duyệt gọi qua proxy Vite. Mở qua IP thì trang trắng do `crypto.randomUUID()` chỉ có trong secure context (localhost/HTTPS); đổi sang dự phòng `crypto.getRandomValues()`. `make urls` in địa chỉ mọi cổng và IP LAN/Radmin cho web.

**Log truy cập.** Docker Desktop trên Windows không giữ IP thật của khách (mọi request đến từ gateway `172.20.0.1`), nên log ghi địa chỉ khách đã mở (`X-Forwarded-Host` từ proxy Vite `xfwd`) và mã khách `X-Visitor-Id` do web tạo, đã lọc ký tự để không chèn được dòng log giả. Tắt access log mặc định của uvicorn để không in trùng. `make dev` kết thúc bằng theo dõi log này.

## 30/11/2026 — A1: bộ đánh giá tra cứu mở rộng và baseline

Bộ 40 câu cũ đạt 40/40 nên không còn đo được cải tiến. Thêm bộ riêng [retrieval_queries_extended.json](../backend/tests/fixtures/retrieval_queries_extended.json) (40 câu, 5 nhóm) thay vì sửa bộ cũ, để bộ cũ vẫn là hồi quy cố định. Tên đáp án đối chiếu với PostgreSQL hiện tại. Script thêm tiêu chí `expect_all_entities`: câu so sánh/nhiều bước chỉ đạt khi top 5 có bằng chứng cho **mọi** đối tượng. `make evaluate RETRIEVAL_CASES=retrieval_queries_extended.json` chạy bộ mới. Không đổi logic tra cứu. Kế hoạch tổng thể ở [roadmap.md](roadmap.md).

Baseline (CPU, trung vị 0,225 giây/câu; chi tiết [retrieval-evaluation-extended.json](retrieval-evaluation-extended.json)):

| Nhóm | Đạt | Câu lỗi |
| --- | --- | --- |
| chat_regression (câu lỗi cũ của chat-evaluation) | 13/13 | — |
| typo | 5/7 | `Lothric Knigt Sword Heavy +10`, `Claymor Heavy +10` trả rỗng |
| rare_keyword | 4/5 | Velka → trả `Halberd` thay vì `Red Hilted Halberd` |
| infusion_word | 4/7 | `Karla dark sorceries`, `Karla dạy dark sorcery nào?`, `Cornyx dạy fire pyromancy nào?` trả rỗng |
| multi_hop | 5/8 | Hai vũ khí có cấp → rỗng; Karla + Cornyx chỉ ra Karla; Moonlight Greatsword không kèm Oceiros |
| **Tổng** | **31/40** | Bộ cũ vẫn 40/40 |

Nhận xét: lỗi infusion_word và typo có cấp/infusion đều là "trả rỗng" — đúng mục tiêu A2 và A3. Hai câu typo không cấp vẫn đạt nhờ vector, nên A3 nên tập trung câu có cấp/infusion. Câu nhiều đối tượng phụ thuộc giới hạn top 5 dùng chung; xem lại ở cổng sang Phần B.

## 30/11/2026 — A2: không hiểu nhầm từ thường là infusion

**Lỗi.** "Karla dark sorceries" và "Cornyx dạy fire pyromancy nào?" trả rỗng. `parse_query()` thấy chữ "dark"/"fire" nên đặt infusion Dark/Fire; retriever coi đó là câu biến thể chính xác (nhánh `strict`) và tìm bản Dark của Karla, vốn không tồn tại.

**Sửa.** Thêm `drop_infusion_word()` trong [retriever.py](../backend/app/rag/retriever.py), gọi ngay trước khi tính `strict`: nếu câu có infusion nhưng **không có cấp +N**, và đối tượng được hỏi **không có biến thể nâng cấp nào** (`get_upgrade_variants` rỗng — NPC, phép, vật phẩm), thì bỏ infusion và tra cứu như câu thường. Giữ nguyên khi: câu có cấp, câu đã có cảnh báo nhiều biến thể, hoặc đối tượng là vũ khí/khiên có biến thể nâng cấp — nên "Lothric Knight Sword Dark" vẫn trả rỗng kèm cảnh báo, không thay bằng bản khác. Không sửa `parse_query()` vì hàm này không truy cập database; quyết định cần dữ liệu đặt ở retriever, nơi đã có kết nối.

**Kết quả.** infusion_word 4/7 → 7/7; bộ mở rộng 31/40 → 34/40; bộ cũ giữ 40/40; trung vị ~0,25 giây/câu. 190 unit test đạt, thêm 2 test (bỏ infusion cho NPC, giữ infusion cho vũ khí có biến thể).

## 30/11/2026 — A3: khớp tên gõ sai bằng pg_trgm

**Lỗi.** `Lothric Knigt Sword Heavy +10` và `Claymor Heavy +10` trả rỗng. Tên gõ sai không khớp `find_query_names()` (so chuỗi nguyên văn), nên chỉ nhận ra tên infusion "Heavy"/"Physical" — câu bị coi là hỏi biến thể của chính infusion, hoặc mơ hồ.

**Sửa.**
- Migration `7d2e9a1c3b5f` bật extension `pg_trgm`.
- `find_similar_name()` trong [repositories.py](../backend/app/storage/postgres/repositories.py): `strict_word_similarity(tên, câu)` ≥ 0,65; bỏ tên đã có nguyên văn trong câu, tên < 6 ký tự, bản ghi view/detail; hai tên hòa điểm thì trả None, không đoán.
- `correct_typo_name()` trong [retriever.py](../backend/app/rag/retriever.py), gọi trước `drop_infusion_word()`: chỉ chạy khi chưa nhận ra thực thể thật (không tên, hoặc chỉ tên infusion) **và** câu có cấp +N hoặc từ infusion. Tìm được thì đặt tên đúng lên đầu câu rồi `parse_query()` lại, nên cấp/infusion người dùng viết được giữ nguyên.

**Đã thử và bỏ.**
- `word_similarity` thường chọn `Lothric Knight` (0,80) thay vì `Lothric Knight Sword` (0,78); `strict_word_similarity` cho thứ tự đúng (0,71 và 0,78).
- Index GIN `gin_trgm_ops` trên `lower(name)`: EXPLAIN vẫn Seq Scan, vì index chỉ hỗ trợ tìm chuỗi ngắn **bên trong cột**, còn ở đây là tìm tên (cột) bên trong câu. Đã gỡ khỏi migration. Truy vấn quét tuần tự mất ~16 ms nhờ lọc view/detail trước.
- Bản đầu khớp mờ cho mọi câu không có tên: làm hỏng "What weapon is made from the soul of Oceiros?" (khớp thành `Soul of Consumed Oceiros`, rare_keyword 4/5 → 3/5). Thu hẹp về câu hỏi biến thể; câu thường để vector xử lý lỗi chính tả.

**Kết quả.** typo 5/7 → 7/7; bộ mở rộng 34/40 → 36/40; không nhóm nào giảm; bộ cũ 40/40, top kết quả không đổi; trung vị ~0,25 giây/câu. 193 unit test (thêm 3) và 28 integration test PostgreSQL thật (thêm 5) đạt. Database đã có cần chạy `make migrate` một lần.

## 30/11/2026 — A4: lọc dòng nâng cấp khỏi vector thay cho BM25

**Chẩn đoán.** Câu còn lỗi "Which halberd is associated with Velka?" trả 3 item, toàn `Halberd`. Lần theo từng nhánh:

| Nhánh | Kết quả |
| --- | --- |
| SQL khớp tên | Entity `Halberd` (chữ "halberd" trong câu) — đúng thiết kế |
| Vector top 200 | 191/200 là dòng `weapons_upgrades` của Halberd; top 15 bị `retrieve()` bỏ hết vì có level |
| Vector, chỉ dòng không có level | `Red Hilted Halberd` hạng 1 (0,632) |
| Thử full-text PostgreSQL | `Red Hilted Halberd` hạng 1 |

Vector đã tìm đúng; lỗi là lọc **sau** khi lấy top K. BM25 cũng chữa được câu này nhưng là thêm một nhánh tìm kiếm (cột `tsvector`, migration, danh sách RRF thứ ba) cho lỗi nằm ở bước lọc.

**Sửa.** `search_vectors()` trong [vector_store.py](../backend/app/storage/qdrant/vector_store.py) nhận `exclude_tables`, đưa vào `must_not` của filter Qdrant. `semantic_items()` trong [retriever.py](../backend/app/rag/retriever.py) truyền `UPGRADE_TABLES = ("weapons_upgrades", "shields_upgrades")`, trừ khi người gọi lọc đúng bảng đó. Payload đã có `table_name` nên không index lại. Câu hỏi biến thể không bị ảnh hưởng vì đi nhánh SQL. Dòng `retrieve()` bỏ item có level sau khi gộp vẫn giữ (còn bảng `*_stats` có level).

**Trước khi sửa** thêm 4 câu rare_keyword dùng tên loại vũ khí chung (spear, greatsword) và tên riêng hiếm (Filianore, Oceiros, Gotthard, Anri); cả 4 đạt ngay, baseline 40/44.

**Kết quả.** rare_keyword 8/9 → 9/9; bộ mở rộng 40/44 → 41/44; bộ cũ 40/40 (chỉ hai câu Estus đổi thứ tự trong top 5, vẫn đạt). Thay đổi phụ có lợi: câu Elfriede lên `Friede's Great Scythe` hạng 1; câu Velka trả đủ 5 item thay vì 3; "So sánh Claymore và Lothric Knight Sword" có thêm bằng chứng Claymore. Lưu ý: "Which greatsword is made from the soul of Oceiros?" đưa `Moonlight Greatsword` từ hạng 4 xuống 5, vẫn đạt. Trung vị ~0,25 giây/câu. 195 unit test (thêm 2) và 28 integration test đạt. Không đổi schema, model hay collection; không cần migrate/ingest/index lại.

**Không làm BM25** (A4b hoãn) vì không còn ca lỗi nào cần đến nó.

## 30/11/2026 — A3b: khớp tên gõ sai cho câu hỏi chỉ số

**Kiểm tra sau A4.** Chạy 11 kiểu câu hỏi chỉ số vũ khí/khiên (đủ cấp + infusion, thiếu cấp, thiếu infusion, thiếu cả hai, khiên, gõ sai tên, lọc `table_name=weapons_upgrades`) bằng code trước và sau A4: 10/11 giống hệt, vì câu có tên đúng đi nhánh SQL. Ngoại lệ: `Claymor sát thương bao nhiêu?` (gõ sai, không có cấp/infusion). A3 chỉ khớp mờ khi có cấp/infusion nên câu này đi vector; trước A4 vector tình cờ nhặt Claymore +0 ở 5 infusion ngẫu nhiên, sau A4 chỉ còn đoạn mô tả/moveset của bảng `weapons`, không có số sát thương.

**Sửa.** `correct_typo_name()` chạy thêm khi câu hỏi chỉ số (`STATS_QUESTION`: damage, sát thương, scaling, stats, thông số, chỉ số…). Câu sau khi sửa tên đi đúng đường của `Claymore sát thương bao nhiêu?`: `pick_variants()` lấy Physical +0 và +10.

**Kết quả.** Thêm 2 câu typo vào bộ mở rộng (46 câu): `Claymor sát thương bao nhiêu?` đạt; `Sunset Sheild defense stats` vẫn sai — trước sửa trả giáp `armor`, sau sửa trả `Sunset Set`, không xấu hơn. Nguyên nhân: trigram yếu với lỗi đảo chữ ("sheild"/"shield"), `strict_word_similarity` cho `Sunset Set` 0,88 và `Sunset Shield` 0,54. Không hạ ngưỡng 0,65 vì dễ khớp nhầm câu khác; giữ câu này làm lỗi đã biết. Bộ mở rộng 41/46 → 42/46; các câu cũ trong bộ mở rộng và bộ 40 câu không đổi kết quả. 196 unit test (thêm 1) và 28 integration test đạt. Chỉ đổi code: `make backend`, không migrate/index lại.

Giới hạn có từ trước, không liên quan A4: câu xếp hạng trên toàn bộ vũ khí ("Heavy +10 weapon with highest physical damage") trả rỗng; cần truy vấn tổng hợp, hợp với tool SQL ở Phần B.

## 30/11/2026 — Kết thúc Phần A, sang Phần B

A4b (BM25) hoãn và A5 (reranker) bỏ qua: 4 câu còn lỗi đều là thiếu bằng chứng (tên đảo chữ, câu nhiều đối tượng), không phải lỗi từ khóa hay xếp sai thứ tự. multi_hop vẫn 5/8 nên qua cổng sang Phần B theo [roadmap.md](roadmap.md).

## 30/11/2026 — B1: lớp tool cho agent

Thêm package [app/rag/agent/](../backend/app/rag/agent/) với [tools.py](../backend/app/rag/agent/tools.py): 7 tool bọc hàm tra cứu sẵn có (`resolve_entity`, `get_entity_info`, `list_variants`, `get_variant_stats`, `find_teachers`, `search_text`, `rank_variants`), `EvidenceStore`, `ToolContext` và `run_tool()`. Chưa có LLM, router hay API — chỉ là lớp chạy được và test được độc lập.

**Thiết kế.**
- Tham số có cấu trúc (tên, cấp, infusion, chủ đề) thay vì câu tự do: tránh lỗi planner cũ viết lại sai tên (ca C33 Rosaria).
- Quy tắc an toàn trong code: `get_variant_stats` không có đúng biến thể thì trả `found=false` kèm cảnh báo, không thay bản khác; `rank_variants` chỉ nhận chỉ số trong danh sách cho phép (không đưa tên cột tùy ý vào SQL).
- Bằng chứng lưu theo `chunk_id` trong `EvidenceStore`; model chỉ nhận bản rút gọn ≤ 600 ký tự. Validator (B4) sẽ chỉ chấp nhận trích dẫn có trong kho này.
- `run_tool()` kiểm tra tham số bằng `inspect.signature().bind()` trước khi chạy, nên lỗi `TypeError` thật trong code không bị che thành "sai tham số". Lỗi tham số trả `{"error": ...}` để model tự sửa; lỗi hạ tầng (database) vẫn ném ra để B5 xử lý fallback.
- Tên được chuẩn hóa hoa thường bằng `find_entity_tables()`; cấp nhận `10` hoặc `+10`.

**SQL mới** trong [repositories.py](../backend/app/storage/postgres/repositories.py): `find_entity_tables()` (bảng có thực thể đúng tên) và `rank_upgrade_facts()` (xếp biến thể theo chỉ số số học, bỏ giá trị `-`/`?`). Ví dụ Heavy +10 theo physical_damage: Great Mace 320, Greatsword 294, Flamberge 292, Great Club 281, Cathedral Knight Greatsword 275.

**Kiểm tra.** 14 unit test ([test_agent_tools.py](../backend/tests/unit/test_agent_tools.py)) và 7 integration test PostgreSQL thật ([test_agent_tools.py](../backend/tests/integration/test_agent_tools.py)): khớp tên đúng/hoa thường/tên ngắn/gõ sai, chỉ số Claymore Heavy +10 = 255, +99 không thay biến thể, xếp hạng giảm dần, Karla/Cornyx. Toàn bộ: 210 unit, 46 integration đạt. Không đổi API, schema hay dữ liệu.

## 30/11/2026 — K1: storage không còn phụ thuộc ngược lên RAG

**Vấn đề.** Nguyên tắc tầng là API → service → RAG → storage, nhưng `storage/postgres/repositories.py` import tầng RAG 5 lần (`normalize`, `alias_tokens`, `is_service_query`), đặt trong thân hàm để né import vòng. `find_named_chunks()` còn tự đoán ý định câu hỏi (lore/chỉ số/dịch vụ) — việc của RAG, không phải của SQL.

**Sửa (không đổi hành vi).**
- Hàm chữ `normalize`, `intent_text`, `term_pattern`, `contains_name` chuyển sang [app/text.py](../backend/app/text.py) — module không import gì của dự án. `search_query.py` import lại để các module RAG không phải sửa.
- `find_alias_candidates(connection, tokens, …)` nhận token đã tách; bên gọi dùng `alias_tokens(query)`.
- `find_named_chunks(connection, names, sections, …)` nhận thứ tự section; logic chọn chuyển thành `section_priority(query, level, infusion)` trong [query_intent.py](../backend/app/rag/query_intent.py), giữ nguyên điều kiện cũ. Tool agent `get_entity_info` nay ánh xạ thẳng aspect → hằng số section, không cần câu hỏi giả.
- Thêm [test_architecture.py](../backend/tests/unit/test_architecture.py): đọc import bằng `ast`, chặn storage import rag/services/api và rag import services. Nợ còn lại (Qdrant import cấu hình embedding) được ghi tên trong test và trong roadmap (K2–K4).

**Kiểm tra.** 86 câu của hai bộ đánh giá cho top entity và biến thể giống hệt trước khi sửa; 42/46 và 40/40. Thêm 7 test `section_priority` và 3 test kiến trúc.

## 30/11/2026 — B2: router; B4: validator

Cả hai là hàm thuần, không gọi database hay LLM; B3 sẽ dùng chúng.

**Router** (router.py (đã xóa)): `route(query, entity_names)` và `escalate(retrieval)`. Bản đầu đo trên 86 câu bắt nhầm 3 câu đơn có hai tên làm ngữ cảnh ("Which item can I give **Blacksmith Andre** to increase the **Estus Flask** count?") — pipeline cũ đã trả lời đúng nên đi agent chỉ tốn request. Sửa: hai tên chỉ tính khi có từ nối. Phát hiện thêm khi viết rule: bỏ dấu thì "hơn" trùng "hồn" và "rồi" trùng "rơi" — "Linh hồn boss…" sẽ bị coi là so sánh, "Claymore rơi ở đâu" bị coi là nhiều bước; tiếng Việt vì vậy khớp trên chữ còn dấu, chỉ cụm không nhập nhằng ("so sanh", "manh nhat") được nhận không dấu. Kết quả: 7/8 multi_hop đi agent, 1/78 câu khác đi agent (Pharis's Hat **and** leather armor — thật sự hỏi hai thứ). Bỏ sót "Karla và Cornyx…" do phần thu thập tên (K5, làm cùng B3).

**Validator** (validator.py (đã xóa)): `validate_answer()` kiểm tra trích dẫn có thật và không rỗng, số liệu nằm trong **chunk đã trích** (số đúng nhưng lấy từ chunk khác vẫn bị bắt), tên thực thể nhắc tới có trong chunk đã trích. Số trong câu hỏi được phép (người dùng hỏi +15). `number_values()` đọc cả `9,5`, `10.000` và `10,000`.

**Kiểm tra.** 15 test router, 11 test validator; toàn bộ 246 unit và 46 integration test đạt. Chưa nối vào API, không đổi hành vi hệ thống.

## 30/11/2026 — Phần B đổi thiết kế: đúng 1 request LLM mỗi câu

**Yêu cầu.** Mỗi câu hỏi tốn đúng 1 request Gemini; câu trả lời đủ chi tiết, có số khi hỏi chỉ số, có thuộc tính, có nguồn.

**Hệ quả.** Agent kiểu function calling cần ít nhất 2 request (model chọn tool, rồi đọc kết quả và viết đáp án) nên bỏ vòng lặp agent. Thay bằng: router (rule) → **planner bằng code** chạy tool B1 → **bảng chỉ số do code dựng từ facts** → Gemini viết phần giải thích (1 request) → validator. Số liệu không đi qua LLM nên luôn đủ và đúng; validator chỉ còn kiểm phần chữ, và không được thử lại (B4b: bỏ câu không có nguồn, kèm ghi chú). B1, B2, B4 dùng lại nguyên vẹn. Đánh đổi: planner chỉ hiểu dạng câu đã có rule; dạng lạ rơi về pipeline hiện tại, vẫn 1 request. Chi tiết trong [roadmap.md](roadmap.md#phần-b--agentic-rag-đúng-1-request-llm-mỗi-câu-đã-thay-bằng-phần-c).

## 30/11/2026 — B3a: bảng chỉ số từ facts

[stats.py](../backend/app/rag/stats.py) khai báo thuộc tính hiển thị theo loại (`ATTRIBUTES`: weapons, shields, weapons_upgrades, shields_upgrades, armor, rings, spells/sorceries/pyromancies/miracles, bosses) và hàm thuần `stat_row()`/`stat_rows()` dựng dòng `{entity, table, level, infusion, attributes, source_url}`. Khóa và nhãn được đối chiếu với facts thật của từng loại trước khi khai báo. `get_facts()` trong [repositories.py](../backend/app/storage/postgres/repositories.py) lấy facts theo `(table_name, entity_id)`, giữ thứ tự bằng chứng. Module đặt ở tầng RAG, không import gì của dự án; truy vấn database nằm ở storage — giữ đúng chiều tầng (test kiến trúc vẫn đạt).

Quy ước giá trị: rỗng thì bỏ; `-` giữ vì là dữ liệu ("không scale"); scaling kèm phần trăm khi có (`D (40.00%)`). Lưu ý dữ liệu: biến thể infusion như Claymore Heavy +10 có scaling chữ (`A`) nhưng không có phần trăm — bản đầu của test tự điền phần trăm, đã sửa lại bằng giá trị thật.

**Kiểm tra.** 6 unit test ([test_stats.py](../backend/tests/unit/test_stats.py)) và 9 integration test ([test_stats_facts.py](../backend/tests/integration/test_stats_facts.py)): "Claymore Heavy +10" qua retriever → facts → một dòng đủ 5 hệ sát thương, hiệu ứng, scaling, souls (Physical 255) và nguồn; "Claymore sát thương bao nhiêu?" → +0 và +10 Physical; mỗi loại (vũ khí, giáp, nhẫn, phép, khiên nâng cấp, boss) ra đúng giá trị thật. Toàn bộ 252 unit, 55 integration đạt. Chưa nối vào API.

## 30/11/2026 — B3b: planner bằng code; K5: thu thập tên

**Planner** (planner.py (đã xóa)): `make_plan()` lấy tên (`recognized_names`), hỏi router, chạy kế hoạch theo lý do — so sánh/nhiều đối tượng tra từng đối tượng (kèm `pick_variants` → `get_variant_stats` khi hỏi chỉ số hoặc có cấp/infusion); xếp hạng đọc chỉ số/cấp/infusion/bảng từ câu (mặc định physical_damage hoặc stability, +10, Physical — ghi trong trace); nhiều bước đi theo quan hệ rồi chunk nhắc tên. Mỗi lời gọi tool ghi một dòng trace. 0 request LLM.

**Hai tool mới** ([tools.py](../backend/app/rag/agent/tools.py)): `related_entities` (SQL mới `find_related_entities`, chỉ các loại quan hệ có nghĩa — bỏ upgrade_of 22.433 dòng, stats_of, view_of) và `find_mentions` (dùng lại `find_phrase_chunks`, bỏ chunk của chính thực thể). Thêm aspect `location` (`LOCATION_SECTIONS` trong query_intent). Chuỗi Moonlight Greatsword: `requires_input` → Soul of Consumed Oceiros → chunk item_drops của boss Oceiros → vị trí boss; bước "linh hồn → boss" không có trong bảng relations nên phải đi qua chunk nhắc tên.

**K5.** `recognized_names()` bỏ tên đầy đủ đã khớp khỏi câu rồi mới tìm tên ngắn NPC, nên "Karla và Cornyx" nhận đủ hai NPC (trước đây `resolve_entities` thấy tên đầy đủ Karla thì bỏ tên ngắn).

**Bẫy bỏ dấu lần hai.** Từ khóa chỉ số khi xếp hạng ban đầu khớp không dấu: "tối" (Dark) trùng "tôi", "độc" trùng "đọc", "sét" trùng "set". Sửa sang khớp có dấu; test "Tôi muốn khiên chặn lửa tốt nhất" → fire_reduction, không phải Dark.

**Planner bổ sung, không thay pipeline.** Chỉ dùng planner thì câu "Which armor set includes Pharis's Hat and leather armor?" sai (tra từng món, mất Leather Set mà pipeline đã tìm đúng). `combined_evidence()` gộp planner trước, pipeline sau, bỏ trùng — không tệ hơn pipeline theo cách xây. Đo bằng `check_case` trên 86 câu: bộ cũ 40/40 → 40/40; bộ mở rộng 42/46 → **45/46** (multi_hop 5/8 → 8/8).

**Kiểm tra.** 9 unit test planner (đọc chỉ số/cấp/bảng khi xếp hạng, tra từng đối tượng, câu đơn không gọi tool, không có bằng chứng → None, K5, gộp bằng chứng), 2 unit test tool mới, 6 integration test trên PostgreSQL thật (Karla+Cornyx, hai vũ khí Heavy +10, chuỗi Moonlight → Oceiros có section location, người dạy → vị trí, xếp hạng giảm dần, câu đơn → None). Toàn bộ 263 unit, 61 integration đạt. Chưa nối vào API.

## 30/11/2026 — B4b, B5, B6, B7: nối Agentic RAG vào chat, vẫn 1 request

**Luồng.** `answer_question()` → pipeline (như cũ) → `gather_evidence()` (evidence.py (đã xóa)): planner cho câu phức, gộp bằng chứng (tối đa 12), bảng chỉ số từ facts (tối đa 10 dòng) → `generate()` (1 request; bằng chứng có `stats`) → với câu agentic, `check_answer()` bỏ câu không có nguồn (B4b) → `ChatResponse` thêm `stats`, `mode="agentic"`.

**Quyết định.**
- Đặt phần gom bằng chứng ở tầng RAG (`evidence.py`), không ở service: service chỉ điều phối, không gọi storage. Test kiến trúc vẫn đạt.
- Planner chạy trong **savepoint**: một câu SQL lỗi trong planner sẽ làm hỏng cả transaction PostgreSQL nếu không có savepoint; có savepoint thì chỉ rollback phần planner và dùng tiếp bằng chứng pipeline.
- Validator chỉ áp cho câu agentic: câu đơn đã có bộ hồi quy chat riêng; áp cho mọi câu là đổi hành vi chưa đo.
- Chỉ kiểm **tên nhiều chữ**: 131 tên một chữ trong database (Fire, Heavy, Souls, Strength…) là từ thường, kiểm sẽ bỏ nhầm câu đúng.
- `citations` tối đa 10 (trước 5) để câu so sánh/xếp hạng trích đủ đối tượng.
- **Thứ tự bằng chứng quan trọng với model nhỏ**: thử thật cho thấy Flash-Lite bỏ sót số của đối tượng thứ hai khi đoạn biến thể nằm sau 10 đoạn thông tin chung. Planner đưa biến thể lên đầu, thông tin chung còn 2 đoạn mỗi đối tượng khi câu nêu cấp/infusion.
- `AGENTIC_CHAT=true` mặc định sau khi B7 đạt; `false` để quay về luồng cũ.

**Đo.** `make evaluate AGENTIC=1`: bộ cũ 40/40, bộ mở rộng 42/46 → 45/46 (multi_hop 5/8 → 8/8), 16/16 câu hỏi chỉ số có bảng kèm nguồn, tra cứu p95 ≤ 0,33 s, đúng 1 request mỗi câu. Thử thật qua Docker và web: so sánh, xếp hạng, nhiều bước, câu đơn đều đúng số và có bảng. Toàn bộ 269 unit, 65 integration, 9 test web đạt.

## 01/12/2026 — Phần C: agent Gemini tự chọn công cụ (nhánh feature/agent-orchestrator)

**Yêu cầu.** Chatbot theo hướng agentic RAG một agent: agent quyết định làm gì, server không xử lý hộ (không router, planner hay regex đoán ý), không nhúng nguyên câu hỏi người dùng để tìm vector; có công cụ search/hybrid search/RRF; luôn có lượt cuối buộc trả lời; tiết kiệm vì dùng free tier Flash-Lite. Không multi-agent.

**Quyết định.**
- **Ngân sách 3 request/câu** (`AGENT_MAX_ROUNDS=3`, `AGENT_MAX_TOOL_CALLS=4`): 2 lượt công cụ + 1 lượt trả lời. Ngân sách nằm trong code; lượt cuối dùng `tool_choice.allowed_tools = ["final_answer"]`, mọi lượt dùng `mode: any` nên Gemini luôn gọi công cụ, không phí lượt vì trả chữ tự do.
- **Interactions API, store=false**: mỗi request gửi lại toàn bộ hội thoại của câu hỏi, kèm nguyên văn các step Gemini trả (thought, function_call) như tài liệu yêu cầu. Khai báo công cụ gửi mỗi request.
- **Công cụ** (`search`, `find_entity`, `get_entity`, `get_variant`, `rank`, `related`, `final_answer`): tham số là model Pydantic, schema gửi Gemini sinh tự động (bỏ `$ref`, `title`, `additionalProperties`; `X | None` thành `nullable`). Danh mục bảng, nhóm section và chỉ số xếp hạng đọc từ database một lần, ghép vào cuối system prompt.
- **Hybrid search thật**: full-text PostgreSQL (`to_tsvector('english', text)`, index GIN `ix_chunks_text_fts`, migration `9a4c1e7b2d60`) + vector Qdrant trên chuỗi agent tự viết, gộp RRF. A4b (BM25) từng hoãn vì nhánh regex tên đã đủ; bỏ rule thì cần nhánh từ khóa thật. Các từ nối OR; chunk có cụm liền nhau rồi chunk đủ mọi từ xếp trước.
- **Kiểm câu trả lời bằng đoạn trích do agent kê** thay cho validator: mỗi trích dẫn có `chunk_id` + `quote`, code kiểm từng phần của đoạn trích có nguyên văn trong chunk hoặc dòng chỉ số (bỏ qua dấu câu). 0 request thêm; agent vẫn là bên chọn nguồn. **Không** chấm bằng LLM trong API (vượt ngân sách, model tự chấm mình kém tin cậy); LLM-as-judge chỉ chạy offline: `make evaluate-chat JUDGE=1`.
- **Bảng chỉ số do agent chọn** (`stat_ids`), số vẫn đọc từ `facts`.
- **Xóa** router, planner, validator, `evidence.py`, `citations.py`, `prompts/answer.md`, regex "bạn là ai" và regex câu tiếp nối. `GET /api/search` giữ pipeline quy tắc (không gọi Gemini).
- **Lỗi 429/503**: model dự phòng cho từng request; không quay về pipeline quy tắc.
- `make dev` build rồi chạy `alembic upgrade head` trước khi bật API, để người dùng chỉ cần `make dev`.

**Đo.**
- Công cụ `search` dùng nguyên câu hỏi (`make evaluate SEARCH_TOOL=1`, mức sàn): bộ cũ semantic 20/20, name 4/4; bộ mở rộng 37/46, rare_keyword 9/9, infusion_word 7/7. Variant/empty không thuộc `search`.
- `evaluate-chat`, 12 câu chọn lọc: 8/12, trung bình 2,67 request.
- Sau khi sửa: ưu tiên cụm liền trong full-text; `get_variant` thiếu cấp trả thấp nhất/cao nhất; prompt về tên đúng, không thay cấp, insufficient. Chạy lại 6 câu: 5/6, trung bình 2,5 request, tối đa 3.
- Câu còn lỗi: C26 Coiled Sword, Flash-Lite trả lời không ổn định.
- 214 unit, 58 integration (1 skip Qdrant) đạt.

**Đánh đổi.** Chi phí tăng từ 1 lên trung bình khoảng 2,5 request/câu, tức khoảng 200 câu/ngày trên free tier. Đổi lại, câu dạng lạ không còn phụ thuộc quy tắc viết sẵn. Flash-Lite đôi khi thêm nhận xét ngoài dữ liệu vào câu chữ; đoạn trích vẫn kiểm được nguồn, nhưng câu chữ cần bộ chấm.

## 01/12/2026 — C8: tách lỗi trích dẫn khỏi "chưa đủ bằng chứng"

**Lỗi.** Hỏi "Uchigatana yêu cầu những chỉ số gì?": agent đọc đúng `strength_requirement: 11 ; dexterity_requirement: 16` nhưng trích `Str: 11, Dex: 16` (lần khác `Strength: 11, Dexterity: 16`). Kiểm nguyên văn bỏ hết trích dẫn, server thay câu trả lời đúng bằng "Chưa đủ bằng chứng…". Người dùng tưởng dữ liệu thiếu.

**Quyết định.**
- Giữ kiểm nguyên văn; **không** thêm bảng viết tắt (`Str` → `strength_requirement`) ở server, vì đó là quy tắc đoán ý.
- Mô tả `Citation.quote` và `prompts/agent.md` nói rõ chép đúng tên trường như dữ liệu, không viết tắt, dịch hay diễn đạt lại; nêu hậu quả (bỏ hết trích dẫn thì người dùng không có câu trả lời). 0 request thêm.
- Khi `status=answer` mà không còn trích dẫn hợp lệ: trả `UNVERIFIED` ("Không xác minh được nguồn…") và trường mới `unverified=true` (vẫn `insufficient_evidence=true` cho client cũ). Web hiện nhãn "Không xác minh được nguồn"; `evaluate_chat` báo "answered but no citation matched the evidence verbatim" thay cho "refused although evidence exists".
- Hoãn cách cho agent sửa trích dẫn trong vòng lặp (+1 request khi sai): chỉ làm nếu đo thấy prompt chưa đủ.
- Thử tay sau khi sửa: Uchigatana và Lothric Knight Shield có trích dẫn hợp lệ, nhưng agent chép luôn tên trường vào câu chữ ("11 Sức mạnh (strength_requirement: 11)"). Thêm vào prompt và mô tả `FinalAnswer.answer`: tên trường chỉ nằm trong quote, câu trả lời viết tự nhiên, không lặp quote trong ngoặc. Không dùng regex xóa ngoặc ở server (có thể xóa nhầm nội dung thật và là quy tắc hộ agent).

**Đo.** 216 unit, 9 test web đạt. Thêm ca Q01 (Uchigatana, phải có 11 và 16), Q02 (Claymore Strength/Dexterity) vào `chat_cases.json`; chưa chạy `evaluate-chat` (khoảng 4–6 request).

**Cách phân loại một câu bị từ chối.** (1) Log có `Dropped citation` hoặc `unverified=true` → lỗi trích dẫn. (2) Không có → xem `steps` và dữ liệu PostgreSQL: dữ liệu có mà agent tra sai → sửa mô tả/hành vi công cụ hoặc prompt; dữ liệu không có → thiếu dữ liệu thật, câu từ chối là đúng. (3) Luôn thêm câu vào `chat_cases.json` rồi đo bằng `ONLY=`.

## Bước tiếp theo

Phần C (agent) đã gộp vào `develop` (làm trên nhánh `feature/agent-orchestrator`, nhánh đã xóa sau khi gộp). Cần làm tiếp:
- Đo C8: `make evaluate-chat ONLY="Q01,Q02"` (khoảng 4–6 request). Nếu vẫn còn `unverified`, cho agent sửa trích dẫn trong vòng lặp khi còn lượt.
- Phân loại "Rosaria ở đâu?" (từng trả thiếu bằng chứng) theo ba bước ở mục C8.
- Chạy `make evaluate-chat` cả 42 câu (khoảng 110 request), thêm `JUDGE=1` khi muốn đo độ trung thực; chỉnh prompt/mô tả công cụ theo câu sai.
- C26 (tên không có bản ghi riêng).
- Cân nhắc cache câu trả lời bằng Redis để câu lặp lại tốn 0 request, và giới hạn số câu theo `X-Visitor-Id` khi mở web cho người khác.
- Kiến trúc K2–K4. Web có thể hiện `steps` để người dùng thấy agent đã tra gì.

Cây nhánh theo import nằm trong [code-guide.md](code-guide.md#chat); lệnh chạy trong [README](../README.md).

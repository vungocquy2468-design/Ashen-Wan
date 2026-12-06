# Cấu hình embedding và tìm kiếm vector đã chọn

Triển khai lần đầu **15/11/2026**: đã triển khai và index đủ **34.676 vector**. Tại thời điểm đó backend tìm đoạn văn có nguồn, chưa có LLM, web hoặc bot.

**Hiện tại — 01/12/2026:** chat là agent nhà cung cấp cũ tự chọn công cụ (Phần C, mục cuối file); đoạn sau là trạng thái 29/11. **Trạng thái 29/11/2026:** CPU mặc định; GPU NVIDIA tùy chọn qua Compose bổ sung và các lệnh Make có hậu tố `-gpu`. Tra cứu hỗ trợ SQL đúng biến thể, kết hợp SQL/vector và tên ngắn; bộ 40 câu chấm retriever. Chat gọi nhà cung cấp cũ 3.5 lightweight-model đúng một lượt mỗi câu để viết đáp án có nguồn (hoặc hỏi lại khi câu không nêu đối tượng), nhớ 2 lượt trước do web gửi kèm; câu hỏi tên trả cố định "Ashen Wan". Web chat đã có, mở được cho LAN/Radmin VPN qua `WEB_BIND`; chưa lưu lịch sử trên server, chưa có bot. Các số liệu cũ bên dưới là ghi nhận lịch sử. Hướng dẫn hiện tại: [Makefile](makefile.md).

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

## 29/11/2026 — Hỏi đáp một lượt bằng nhà cung cấp cũ có nguồn

Thêm `POST /api/chat`, request gồm query, limit mặc định/tối đa 5 và bộ lọc bảng. Dùng lại `retrieve()`, không đổi schema, model Qwen, revision, vector hoặc collection. Không có bằng chứng kèm text/URL thì trả thiếu thông tin, không gọi nhà cung cấp cũ. Model có thể báo bằng chứng không đủ; backend trả thông báo cố định và sources rỗng.

Chọn model ID `legacy-3.5-lightweight-model` theo model chính thức (tham chiếu cũ đã gỡ). Dùng REST Interactions API (tham chiếu cũ đã gỡ) qua httpx đã có, không thêm dependency runtime. Đặt system instruction riêng và yêu cầu JSON theo schema (tham chiếu cũ đã gỡ); `store=false`, timeout 30 giây, không tự retry hoặc dùng tools. Mỗi đoạn tối đa 8.000 ký tự. Key dạng SecretStr, lấy từ biến môi trường do Compose truyền từ `.env`; không đưa vào Git/image, prompt, URL hoặc báo lỗi công khai.

Model trả answer, citations là ID bằng chứng và insufficient_evidence. Backend đối chiếu các ký hiệu `[id]`, chỉ cho phép ID đã cấp, không nhận URL tự sinh và lấy URL từ PostgreSQL. Kiểm tra này chưa đánh giá ngữ nghĩa mọi phát biểu. Chưa có xác thực hoặc hạn mức riêng để mở dịch vụ public; chỉ publish localhost theo cấu hình hiện tại.

Kiểm tra thực tế ngày 29/11/2026: 124 kiểm thử đạt, gồm PostgreSQL/Qdrant thật và 36 ca mới dùng HTTP/phụ thuộc giả cho nhà cung cấp cũ, service và route. Hai cấu hình Compose qua `make config` hợp lệ, `make backend` build và bật container CPU thành công; health connections cả ba dịch vụ đều ok. HTTP thật gọi nhà cung cấp cũ: Heavy +10 trả sát thương 190 kèm nguồn; Fire Keeper tiếng Việt trả câu trả lời mode hybrid kèm nguồn; Heavy +99 trả thiếu bằng chứng, sources rỗng. Không full index hoặc nạp lại CSV trong lần thay đổi này. GPU API chưa được chạy lại trong lần này.

Bộ 40 câu cũ vẫn chỉ chấm tra cứu, chưa phải bộ đánh giá câu trả lời nhà cung cấp cũ. Lỗi quota, key, timeout và JSON/nguồn sai được kiểm tra bằng HTTP giả, không cố tình làm hỏng key hoặc tiêu thụ hết quota thật. Request/response trong [api.md](api.md#hỏi-đáp-có-nguồn-agent); cây import/hàm mới trong [code-guide.md](code-guide.md#chat).

Các file thay đổi trong bước này và thứ tự đọc:

| Thứ tự | File | Đọc để hiểu |
| --- | --- | --- |
| 1 | [README](../README.md), [api.md](api.md), [makefile.md](makefile.md) | Chạy và thử POST /api/chat, cấu hình key, request/response và lỗi |
| 2 | [schemas/chat.py](../backend/app/api/schemas/chat.py), [schemas/source.py](../backend/app/api/schemas/source.py), [routes/chat.py](../backend/app/api/routes/chat.py), [router.py](../backend/app/api/router.py) | Hợp đồng và điểm vào API |
| 3 | [chat_service.py](../backend/app/services/chat_service.py), [generator.py](../backend/app/rag/generator.py), answer.md (đã xóa), citations.py (đã xóa) | Điều phối, gọi nhà cung cấp cũ, prompt và kiểm tra nguồn |
| 4 | [config.py](../backend/app/config.py), [docker-compose.yml](../docker-compose.yml), [.env.example](../.env.example) | Truyền key/model; file .env thật đã có được giữ nguyên |
| 5 | [test_generator.py](../backend/tests/unit/test_generator.py), [test_chat.py](../backend/tests/unit/test_chat.py), [test_chat_route.py](../backend/tests/unit/test_chat_route.py) | 36 kiểm thử mới không gọi Google thật |
| 6 | [code-guide.md](code-guide.md#chat), [data-format.md](data-format.md), [operations.md](operations.md), [learning-notes.md](learning-notes.md), decisions.md — trang này | Sơ đồ import, dữ liệu/vận hành, kiến thức và tiến độ |

## 29/11/2026 — Sửa bằng chứng NPC và định dạng trích dẫn

Câu “Blacksmith Andre giúp người chơi làm những gì?” từng trả thiếu bằng chứng dù database có đoạn `general_information` liệt kê dịch vụ. Nguyên nhân: `find_named_chunks()` mặc định ưu tiên stats nên các hàng HP/kháng theo NG chiếm ngữ cảnh. Đổi ưu tiên câu hỏi chung sang general_information/description/facts/lore; khi có từ chỉ thông số hoặc cấp/infusion vẫn ưu tiên stats/upgrade, khi hỏi lore vẫn ưu tiên lore/description. Không hardcode tên Andre vào code nghiệp vụ; chưa phải bộ phân loại ý định đầy đủ.

Khi đã lấy đúng bằng chứng, phát hiện thêm phản hồi nhà cung cấp cũ ghi `[1, 2]` hoặc chỉ ghi ID trong trường citations. Bộ kiểm tra cũ yêu cầu ký hiệu đơn trong answer nên từ chối dù ID hợp lệ. Backend nay kiểm tra danh sách ID và định dạng phần hiển thị: tách nhóm thành `[1] [2]`, hoặc thêm ID hợp lệ ở cuối khi chưa có ký hiệu. Vẫn từ chối danh sách rỗng, ID ngoài bằng chứng, ký hiệu mâu thuẫn với JSON và URL tự tạo. Đây là thay đổi hợp đồng định dạng; không tự thêm ID không có trong JSON hoặc bỏ qua kiểm tra nguồn. Prompt ưu tiên nội dung thuần, ID hỗ trợ nằm trong citations.

Đã kiểm tra lại: 130 kiểm thử đạt, thêm 4 ca PostgreSQL thật cho câu dịch vụ tiếng Việt/Anh và câu HP, cùng 2 ca định dạng nguồn; giữ kiểm tra từ chối nguồn sai. Bộ 40 câu tra cứu vẫn đạt 40/40. Sau build lại backend CPU, cùng câu hỏi Andre qua HTTP thật trả 200, insufficient_evidence=false và câu trả lời liệt kê dịch vụ kèm nguồn Wikidot. Không nhập CSV, tạo lại vector hoặc sửa model/revision.

File sửa và thứ tự đọc: [repositories.py](../backend/app/storage/postgres/repositories.py) → [chat_service.py](../backend/app/services/chat_service.py) → citations.py (đã xóa) → answer.md (đã xóa). Kiểm thử: [test_retrieval.py](../backend/tests/integration/test_retrieval.py), [test_chat.py](../backend/tests/unit/test_chat.py). Tài liệu cập nhật: [api.md](api.md), [code-guide.md](code-guide.md), [learning-notes.md](learning-notes.md) và decisions.md — trang này.

## 29/11/2026 — Tên ngắn NPC, bằng chứng dịch vụ và câu hỏi làm rõ

Người dùng hỏi “Rosaria có thể làm gì cho người chơi phân bổ gì ấy nhỉ” không chứa tên đầy đủ Rosaria, Mother of Rebirth. Luồng cũ bỏ qua tra cứu theo tên và tìm vector ra vật phẩm/thông số không đúng nhu cầu. Bổ sung module entity_resolution dùng ứng viên đọc từ PostgreSQL, suy ra tên ngắn theo từ và ranh giới từ; không lập bảng tên riêng cho Rosaria hoặc viết sẵn câu trả lời. Tên đầy đủ được ưu tiên trước tên ngắn.

Ứng viên bỏ record_role=view/detail. Chỉ mở rộng tên ngắn có cơ sở từ tên NPC trong dataset và các đối tượng có cùng tên gọi đó; không coi mọi từ trong câu là tên cần chọn. Cùng tên NPC ở npcs/enemies/quests được ưu tiên về npcs. Dấu hiệu loại khiên/nhẫn/vũ khí/covenant hỗ trợ phân biệt, còn câu dịch vụ/vai trò/phân bổ ưu tiên NPC và general_information/facts. Nếu chỉ nhắc NPC để tìm một vật phẩm liên quan, giữ phạm vi vector ban đầu để vẫn tìm được vật phẩm như Estus Shard. Các quy tắc này chưa giải quyết đầy đủ tên dịch, biệt danh không có trong tên nguồn và lỗi chính tả.

Nếu còn nhiều ứng viên, retriever trả items rỗng cùng needs_clarification và tối đa 8 clarification_options gồm name/table_name, trước bước embedding. Chat trả câu hỏi làm rõ, sources rỗng và không gọi nhà cung cấp cũ. Thêm hai trường response với mặc định false/danh sách rỗng để tương thích các trường cũ. Người dùng gửi request mới với tên đầy đủ hoặc table_name đã chọn; chưa lưu lựa chọn hội thoại. Ví dụ Swagger chỉ có query để tránh gửi nhầm table_name="string".

Đã kiểm tra: 158 kiểm thử đạt, gồm 28 ca mới cho tên ngắn, mơ hồ, loại đối tượng, cùng tên ở bảng phụ, phạm vi tìm vật phẩm liên quan, nhánh chat không gọi nhà cung cấp cũ, response và ví dụ OpenAPI. Bộ 40 câu cũ trên CPU giữ 40/40, không thay câu hỏi/tiêu chí để đạt. Compose CPU/GPU hợp lệ; backend CPU đã build/chạy lại. HTTP thật: câu Rosaria tiếng Việt trên trả 200, needs_clarification=false và câu trả lời có nguồn về respec/ngoại hình; chỉ hỏi Rosaria trả câu hỏi làm rõ; table_name=npcs chọn đúng NPC; các câu ngắn về Andre/Siegward tìm đúng nhân vật. Không tạo lại vector hoặc nhập CSV; PostgreSQL giữ entities/facts 27.253, chunks 34.676, relations 26.197.

Các file sửa/thêm và thứ tự đọc:

| Thứ tự | File | Vai trò |
| --- | --- | --- |
| 1 | [entity_resolution.py](../backend/app/rag/entity_resolution.py) | Quy tắc tên ngắn, loại/ý định và danh sách lựa chọn |
| 2 | [repositories.py](../backend/app/storage/postgres/repositories.py), [retriever.py](../backend/app/rag/retriever.py) | Đọc ứng viên, chọn hoặc hỏi lại, chọn bằng chứng và phạm vi vector |
| 3 | [schemas/chat.py](../backend/app/api/schemas/chat.py), [chat_service.py](../backend/app/services/chat_service.py) | Response làm rõ, ví dụ Swagger và bỏ qua nhà cung cấp cũ khi còn mơ hồ |
| 4 | [test_entity_resolution.py](../backend/tests/unit/test_entity_resolution.py), [test_retrieval.py](../backend/tests/integration/test_retrieval.py), [test_chat.py](../backend/tests/unit/test_chat.py), [test_chat_route.py](../backend/tests/unit/test_chat_route.py) | Các tình huống mới và hồi quy |
| 5 | [README](../README.md), [api.md](api.md), [code-guide.md](code-guide.md), [data-format.md](data-format.md), [learning-notes.md](learning-notes.md), [operations.md](operations.md), decisions.md — trang này | Cách dùng, hợp đồng và sơ đồ theo tiến độ |

## 29/11/2026 — Xác nhận thiếu dữ liệu Coiled Sword

Tái hiện câu “Coiled Sword dùng ở đâu và có công dụng gì?”: search trả mode semantic với Coiled Sword Fragment, một đoạn Cemetery of Ash và kết quả khác; chat trả thiếu bằng chứng. Đã quét các CSV chính và truy vấn PostgreSQL, không có entity mang tên chính xác Coiled Sword. Có Coiled Sword Fragment với đoạn công dụng/địa điểm, nên không tự thay thế hai vật phẩm cho nhau.

Đối chiếu nguồn tìm thấy trang [Coiled Sword](https://darksouls3.wikidot.com/key-item:coiled-sword) riêng trong Key Items. Chưa bổ sung nội dung, sửa CSV/manifest, ghi database hoặc index lại. Hướng khắc phục là bổ sung snapshot dữ liệu hợp lệ có đủ thực thể/facts/chunks và nguồn, sau đó ingest/index chunk mới. Chỉ cập nhật ghi nhận trong [data-format.md](data-format.md) và decisions.md; không sửa code hoặc bộ kiểm thử trong lần xác minh này.

## 29/11/2026 — Tìm người dạy phép từ câu hỏi không nêu tên NPC

Tái hiện “tôi muốn học phép thuật hỏa thì học ở ai”: vector thuần trả địa điểm, lore phép và sách, thiếu đoạn nói rõ người dạy. PostgreSQL đã có Cornyx/Karla với vai trò trainer/merchant và nhóm Pyromancy, nên đây là thiếu bước nhận ý định/thuật ngữ để chọn bằng chứng.

Thêm query_intent.learning_topic(): ý học/dạy và đúng một nhóm Pyromancy/Sorcery/Miracles, gồm một số cách gọi tiếng Việt. Khi chưa nhận tên cụ thể và bộ lọc cho phép npcs, find_teaching_chunks() đọc đoạn general_information/facts/description có nhóm phép và dấu hiệu dạy/bán. Câu embedding bổ sung tên nhóm cùng teacher/trainer/learn, tìm trong npcs và gộp với SQL; khi SQL tìm được người dạy thì chỉ gộp vector của các NPC đó. nhà cung cấp cũ nhận câu hỏi gốc. Không có tên NPC/đáp án viết sẵn trong logic, không thêm LLM gọi trước để viết lại query.

Đã kiểm tra: 172 kiểm thử đạt, thêm 11 ca thuật ngữ/ý định và 3 ca PostgreSQL thật cho bằng chứng người dạy, câu tự nhiên và bộ lọc. Bộ 40 câu cũ trên CPU giữ 40/40. Backend CPU build/chạy lại thành công. HTTP thật đúng câu gốc trả 200, mode hybrid, insufficient_evidence=false; nhà cung cấp cũ trả Cornyx of the Great Swamp và Karla kèm hai nguồn Wikidot từ dữ liệu. Không nhập CSV, index lại hoặc đổi model/revision; đây là thay đổi truy hồi query và bằng chứng.

Giới hạn: các thuật ngữ đã định nghĩa là quy tắc, chưa phải hiểu mọi cách nói về phép thuật. Khi thiếu nhóm hoặc nhận nhiều nhóm thì giữ luồng thông thường, không tự chọn nhóm đầu tiên. Chưa bổ sung đánh giá sinh câu trả lời hàng loạt cho toàn bộ phép/NPC.

File thay đổi và thứ tự đọc: [query_intent.py](../backend/app/rag/query_intent.py) → [entity_resolution.py](../backend/app/rag/entity_resolution.py) → [repositories.py](../backend/app/storage/postgres/repositories.py) → [retriever.py](../backend/app/rag/retriever.py). Kiểm thử: [test_query_intent.py](../backend/tests/unit/test_query_intent.py), [test_retrieval.py](../backend/tests/integration/test_retrieval.py). Tài liệu cập nhật: [README](../README.md), [api.md](api.md), [code-guide.md](code-guide.md), [learning-notes.md](learning-notes.md) và decisions.md — trang này.

## 29/11/2026 — Meta prompt hiểu câu hỏi trước truy hồi

Thêm query_planner.md và query_planner.py cho POST /api/chat. Câu tự nhiên được lập kế hoạch retrieve/clarify từ câu hỏi gốc, history rỗng, danh mục thật và tối đa 20 ứng viên tên/ID PostgreSQL. Cấp +N hoặc cảnh báo ràng buộc giữ luồng quy tắc cũ; infusion chưa có cấp có thể hỏi lại. Tên đơn lẻ còn nhiều danh tính được chốt hỏi lại bằng dữ liệu trước khi gọi model. GET /api/search và lệnh evaluate vẫn chỉ dùng retriever cũ.

Backend kiểm tra JSON/schema, tối đa 3 truy vấn, phạm vi table_name, ID thuộc đúng bảng/ứng viên, tên thực thể mới và các số trong truy vấn. Query chỉ là tên bảng bị từ chối. Trước tra cứu retrieval_feedback=null nên không cho planner kết luận insufficient_evidence. Khi lấy ID cụ thể, lọc items bằng cặp bảng/ID. Nhiều truy vấn được lấy xen kẽ, bỏ trùng chunk_id, giới hạn tổng cộng limit bằng chứng; nhà cung cấp cũ viết đáp án bằng câu hỏi gốc. Các kiểm tra này chưa chứng minh ngữ nghĩa toàn bộ kế hoạch đúng.

Dùng chung request_json() trong generator cho transport HTTP/schema/lỗi, không thêm dependency. Một lượt hiểu câu hỏi và một lượt viết đáp án, tối đa hai lời gọi nhà cung cấp cũ cho câu tự nhiên; timeout 30 giây mỗi lượt, không tự retry, store=false. Khi hỏi lại hoặc thiếu bằng chứng thì bỏ lượt viết đáp án; planner có thể đã tiêu thụ quota. Không có vòng agent, lịch sử chat, feedback loop hoặc model thứ hai. Không ghi database hoặc đổi vector/model embedding.

Thử thực tế phát hiện model từng tự chọn NPC cho tên Rosaria trống ngữ cảnh và từng tạo query rời chủ đề/quan hệ. Đã thêm chốt tên đơn lẻ, từ chối query chỉ tên bảng và làm rõ prompt giữ quan hệ cần tìm. Kế hoạch tự thêm tên ngoài ngữ cảnh bị trả 502; một lượt nhà cung cấp cũ lỗi dịch vụ trả 503. Không thay bằng câu trả lời ngoài dữ liệu hoặc bỏ validator để che lỗi.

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

Với câu hỏi damage/sát thương/scaling/thông số, lọc các biến thể theo điều kiện người dùng đã nói. Thiếu cấp mà còn nhiều cấp thì hỏi cấp; có cấp nhưng thiếu infusion và còn nhiều loại thì hỏi infusion. Mỗi lần chỉ một câu, không gọi nhà cung cấp cũ. Câu mô tả/tổng quan/so sánh không bị ép chọn cấp bởi chốt này. Không có biến thể phù hợp hoặc chỉ còn một lựa chọn thì không tạo mơ hồ giả; giữ đường tra cứu/planner hiện có. GET /api/search không đổi.

198 kiểm thử đạt, thêm 4 ca unit và 2 ca PostgreSQL thật, giữ test cũ. Sau build lại CPU, HTTP thật xác nhận câu Heavy thiếu cấp trả needs_clarification=true và hỏi +N; Claymore +10 thiếu infusion hỏi infusion; Heavy +10 đầy đủ vẫn trả sát thương 190 có nguồn. Chưa có lịch sử: người dùng cần gửi lại câu đầy đủ, không chỉ +10. Không nạp CSV, ghi database hoặc tạo lại vector.

File sửa và thứ tự đọc: `query_planner.py` (đã xóa) → [repositories.py](../backend/app/storage/postgres/repositories.py). Kiểm thử: `test_query_planner.py` (đã xóa), [test_retrieval.py](../backend/tests/integration/test_retrieval.py). Tài liệu: [README](../README.md), [api.md](api.md), [code-guide.md](code-guide.md), [learning-notes.md](learning-notes.md) và decisions.md — trang này.

## 29/11/2026 — Sửa chặn nhầm tên trong planner

Theo mục A của [chat-evaluation.md](chat-evaluation.md), 10 câu (C01, C31, C33, C37, C39, C58, C60, C66, C68, C73) trả 502 “nhà cung cấp cũ inserted an entity absent from the question context”. Tái hiện trên PostgreSQL thật: `find_query_names()` tìm chuỗi con trên mọi bảng, nên “level up” khớp `Level` (character_stats), “leather armor” khớp `Leather Armor` (armor) khi truy vấn ở armor_sets, “draw” khớp `Raw`, “hollowing” khớp `Hollow`. Context planner của C01 thiếu Fire Keeper vì Fire/Keeper là từ chung bị alias token bỏ qua.

Thay đổi, giữ nguyên các chốt bảng/ID/số và hỏi cấp/infusion:

- `inserted_names()` chỉ tìm tên trong `table_name` của truy vấn con (null thì mọi bảng), lọc theo ranh giới từ và bỏ tên nằm trong tên dài hơn bằng `parse_query()`. Tên NPC thật mà model tự chèn, ví dụ Cornyx of the Great Swamp, vẫn bị từ chối.
- `get_planner_context()` đặt tên đầy đủ nêu trong câu trước ứng viên alias, bỏ hàng view/detail (ví dụ 24 hàng npcs_stats của Fire Keeper) và giữ thứ tự ưu tiên khi cắt 20 ID.
- Kế hoạch sai được gửi lại planner đúng một lượt với `plan_feedback` gồm lỗi và kế hoạch bị từ chối; vẫn sai thì `plan_question()` trả None để tra cứu câu gốc như GET /api/search. Lỗi dịch vụ 429/503/504 và JSON sai schema không qua nhánh này.

Kiểm tra: 207 kiểm thử đạt, 1 bỏ qua (test Qdrant cần TEST_QDRANT=1), gồm 6 ca unit và 6 ca PostgreSQL thật mới; sửa 3 test cũ vốn yêu cầu LegacyModelError thành yêu cầu không dùng kế hoạch sai. Sau `make backend`, HTTP thật gửi lại 10 câu: cả 10 trả 200, 9 câu có đáp án kèm nguồn, log không có lượt nào phải quay về câu gốc. C33 “bà Rosaria đổi chỉ số được không?” vẫn hỏi lại Londor Pale Shade hay Rosaria: đây là chốt tên mơ hồ của retriever (“đổi chỉ số” chưa được nhận là câu hỏi dịch vụ), thuộc mục C, chưa sửa. Thử lại C11, C12, C15, câu học hỏa thuật, “Cái đó dùng ở đâu?” và Heavy thiếu cấp: hành vi giữ như trước (C11 gặp 503 tạm thời, gửi lại đạt). Không chạy lại toàn bộ 90 payload; không ingest/index lại.

Sửa đổi có thể thêm một lượt nhà cung cấp cũ khi kế hoạch đầu sai. File: `query_planner.py` (đã xóa), `query_planner.md` (đã xóa), [repositories.py](../backend/app/storage/postgres/repositories.py); test: `test_query_planner.py` (đã xóa), [test_retrieval.py](../backend/tests/integration/test_retrieval.py).

## 29/11/2026 — Giữ đáp án khi planner chọn sai mục tiêu

Theo mục B của [chat-evaluation.md](chat-evaluation.md), C35, C59, C70, C72 trả “chưa đủ bằng chứng” dù PostgreSQL có dữ liệu. Chẩn đoán lại (ghi kế hoạch, bằng chứng và draft, mỗi câu 2 lượt) tìm ra ba nguyên nhân:

- **C35:** planner viết “Karla spells pyromancies dark sorceries”; `parse_query()` hiểu “dark” là infusion Dark nên tra cứu lọc biến thể và trả rỗng, generator không được gọi.
- **C59:** planner khóa entity_ids vào Estus Flask/Estus Shard (ngữ cảnh) hoặc chèn Estus Shard (đáp án đoán) vào query. Bộ lọc entity_ids loại Undead Bone Shard dù retriever đã tìm thấy; khi query chứa Estus Shard thì retriever chỉ trả Estus Shard.
- **C72:** planner khóa Alva, Seeker of the Spurned nên loại Seeker of the Spurned, thực thể người dùng nêu tên và chứa lore Ringed Inner Wall.
- C70 đạt cả hai lượt chẩn đoán; lượt lỗi ban đầu không tái hiện được.

Thay đổi:

- `plan_error()` từ chối kế hoạch thêm hoặc đổi cấp/infusion so với câu gốc (bỏ điều kiện vẫn cho phép, số vẫn do kiểm tra số cũ giữ); kế hoạch bị từ chối đi qua lượt sửa/dự phòng của mục A.
- `QueryPlan.offered_entities` ghi các (bảng, ID) đã đưa cho model. `locked_items()` chỉ loại item thuộc tập này mà planner không chọn và tên không có trong câu gốc. Rosaria NPC vẫn loại được Soul of Rosaria.
- `answer_question()` tra cứu thêm câu gốc qua `retrieve()` làm nhóm cuối khi xen kẽ; bỏ qua nếu nhánh này hỏi lại hoặc có cảnh báo, và không đổi mode/warnings của kế hoạch. Thêm một lượt tra cứu/embedding, không thêm lượt nhà cung cấp cũ.

Kiểm tra: 216 kiểm thử đạt, 1 bỏ qua (TEST_QDRANT), gồm 7 ca chat và 3 ca planner mới; sửa test lọc entity_ids và test xen kẽ theo hành vi mới. Sau `make backend`, chẩn đoán thật: C59 2/2, C72 2/2, C35 và C70 1/1 lượt có đáp án đúng kèm nguồn. Gửi lại qua HTTP 10 câu mục A và C11, C12, C15, câu học hỏa thuật, “Cái đó dùng ở đâu?”, Heavy thiếu cấp: hành vi giữ như trước; C31, C33, C60 gặp nhà cung cấp cũ 503 rồi đạt khi gửi lại. C33 vẫn hỏi lại (mục C). Một số câu tiếng Việt còn sai chữ (C37, câu học hỏa thuật) thuộc mục D. Không chạy lại toàn bộ 90 payload; không ingest/index lại.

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

Kiểm tra: 230 kiểm thử đạt, 1 bỏ qua (TEST_QDRANT), thêm 14 ca unit/PostgreSQL thật. Chẩn đoán thật sau `make backend`: C33 2/2 trả lời Rosaria đổi chỉ số kèm nguồn, không hỏi lại; C26 3/3 sau khi sửa prompt nêu Coiled Sword được rút từ Iudex Gundyr ở Cemetery of Ash và nói bằng chứng không nêu công dụng (trước khi nêu rõ ý nghĩa cờ: 1/2 rồi 0/3). Gửi lại qua HTTP: câu dữ liệu không có (“Fire Keeper thích ăn món gì?”) và Heavy +99 vẫn từ chối; C01, C31, C33, C35, C37, C39, C58, C59, C73, C11, C12, C15, “Cái đó dùng ở đâu?”, Heavy thiếu cấp giữ hành vi đúng. C72 trả từ chối trong lượt HTTP này; chưa xác định được nguyên nhân vì lượt chẩn đoán sau đó gặp nhà cung cấp cũ 429. C60, C66, C68 và câu học hỏa thuật cũng gặp 429; thử lại sau đó vẫn 429 (hết hạn mức), nên năm câu này chưa được kiểm lại sau thay đổi prompt. Câu trả lời C26 lẫn tiếng Anh và tiếng Việt (mục D).

Thay đổi prompt áp dụng cho mọi câu trả lời: câu chỉ có bằng chứng một phần giờ được trả lời một phần thay vì từ chối. Chưa chạy lại toàn bộ 90 payload. File: [entity_resolution.py](../backend/app/rag/entity_resolution.py), [retriever.py](../backend/app/rag/retriever.py), [repositories.py](../backend/app/storage/postgres/repositories.py), `query_planner.py` (đã xóa), [chat_service.py](../backend/app/services/chat_service.py), answer.md (đã xóa).

## 29/11/2026 — Trả lời thay vì hỏi lại; planner chỉ khi cần; model dự phòng

Vấn đề: sửa câu mơ hồ làm hỏng câu thông thường và ngược lại, vì mỗi lần chỉ kiểm vài câu đang lỗi; nhiều lỗi đến từ planner (nhà cung cấp cũ) hiểu sai câu đã rõ. Hôm nay cũng hết 500 lượt/ngày của nhà cung cấp cũ 3.5 lightweight-model.

Thay đổi, giữ code ngắn:

- **Bộ hồi quy chat** `make evaluate-chat` ([evaluate_chat.py](../backend/scripts/evaluate_chat.py), [chat_cases.json](../backend/tests/fixtures/chat_cases.json)): 36 câu chia nhóm normal/variant/refuse/clarify/ambiguous/natural, mỗi câu ghi kết quả mong đợi; lỗi 429/5xx thử lại và báo riêng. Chạy sau mỗi lần sửa RAG.
- **Không hỏi lại** (`retrieve()`): tên ngắn khớp nhiều đối tượng thì lấy bằng chứng tối đa 3 đối tượng (NPC trước, `interleave()`); thiếu cấp/infusion thì `pick_variants()` lấy biến thể thật (cấp thấp nhất/cao nhất; nhánh chuẩn Physical/Default/Unique/Boss/Bow khi thiếu infusion). Biến thể không tồn tại vẫn từ chối. Planner không được hỏi lại kèm lựa chọn; chỉ còn hỏi lại khi câu không có đối tượng nào (“Cái đó dùng ở đâu?”).
- **Planner chỉ khi quy tắc không hiểu** (`plan_question()`): câu có tên đầy đủ, cấp/infusion, tên ngắn giải được, chủ đề học phép hoặc cụm tên như Coiled Sword không gọi nhà cung cấp cũ để phân tích. Bỏ `missing_upgrade_condition()`.
- **Model dự phòng**: `LEGACY_LLM_FALLBACK_MODEL` (mặc định `legacy-3.1-lightweight-model`, đã xác minh có trong danh sách model của key) khi model chính trả 429/503; lỗi key/cấu hình/timeout không chuyển.
- answer.md (đã xóa): nhiều đối tượng/biến thể thì nêu từng cái, không hỏi người dùng; câu tiếng Việt viết tiếng Việt có dấu, giữ tên game tiếng Anh.

Kiểm tra: 242 kiểm thử đạt, 1 bỏ qua (TEST_QDRANT). `make evaluate-chat` với nhà cung cấp cũ thật (model chính đã hết hạn mức ngày nên chạy bằng model dự phòng): 34/36 lượt đầu; hai câu sai (C04 trả Wolf Ring +1, C68 trả lore từ Fallen Knight) là đáp án đúng nhưng kỳ vọng quá hẹp, đã nới kỳ vọng và chạy lại: 36/36. Chưa chạy lại bằng model chính sau khi hạn mức hồi; chưa chạy lại toàn bộ 90 payload cũ.

## 29/11/2026 — Bỏ planner nhà cung cấp cũ: mỗi câu hỏi đúng một request

Vấn đề: hạn mức nhà cung cấp cũ 3.5 lightweight-model tính theo request (15 RPM, 500 RPD), và đã hết trong ngày. Planner có thể thêm 1–2 request cho mỗi câu (lập kế hoạch, sửa kế hoạch) trước lượt viết đáp án.

Đo không gọi nhà cung cấp cũ (thay `request_json` bằng hàm báo hiệu) trên 36 câu `chat_cases.json`: planner chỉ chạy ở 2 câu (C66, T02). Với C66, `retrieve()` câu gốc đã có `Leather Set` trong top 5. T02 (“Cái đó dùng ở đâu?”) là câu duy nhất cần planner, để hỏi lại.

Quyết định:
- Xóa `query_planner.py`, `prompts/query_planner.md`, `get_planner_context()` và nhánh `retrieve_planned`/`locked_query`/`locked_items` trong chat service. `answer_question()` gọi `retrieve()` với câu gốc rồi `generate()` đúng một lần.
- `GeneratedAnswer` thêm `needs_clarification` (mặc định false); answer.md chỉ cho hỏi lại khi câu không nêu đối tượng nào và dựa vào đại từ chưa rõ. Response API giữ `needs_clarification` và `clarification_options` (luôn rỗng) để tương thích.

Đánh đổi: câu rất mơ hồ không được nhà cung cấp cũ viết lại thành truy vấn tốt hơn trước khi tìm; vẫn cần một lượt nhà cung cấp cũ cho T02 nhưng không còn 2–3 lượt. Model dự phòng vẫn có thể thêm một request khi model chính trả 429/503.

Kiểm tra: unit test và integration chỉ đọc (TEST_POSTGRES=1) đạt; chưa chạy lại `make evaluate-chat` vì hết hạn mức. File: [chat_service.py](../backend/app/services/chat_service.py), [generator.py](../backend/app/rag/generator.py), answer.md (đã xóa), [test_chat.py](../backend/tests/unit/test_chat.py).

## 29/11/2026 — Màn hình chat Dark Souls III

Triển khai frontend React/TypeScript/Vite theo bố cục chat của Index-Beast; đổi nhận diện sang Dark Souls III. Dùng đúng ảnh Firelink Shrine do người dùng cung cấp, PNG Darksign có sẵn và Noto Serif hỗ trợ tiếng Việt, có OFL đi kèm. Font/ảnh được phục vụ local, không lấy font riêng hoặc code đăng nhập của Index-Beast. Chữ ngà trên nền tro và ảnh game là chủ đích từ reference, không dùng theme rút ngẫu nhiên.

Frontend gọi chung `POST /api/chat` qua Vite proxy. Không sửa pipeline RAG hoặc schema backend, không thêm streaming hay truyền lịch sử chưa được API hỗ trợ. Lịch sử trong bộ nhớ trang phục vụ điều hướng; reload sẽ mất. Dừng chờ chỉ hủy fetch phía client, không cam kết dừng tác vụ backend.

Lệnh chạy web hiện là `make dev` (đổi tên từ `make web` theo yêu cầu người dùng); các lệnh `make stop-web`, `make logs-web` giữ nguyên. Chỉ đổi tên tác vụ Make, giữ nguyên recipe build/bật web, backend CPU và hạ tầng, không nhập dữ liệu hoặc tạo lại vector. Web Docker dùng Node 24.22.2 và `npm ci` từ lockfile; vẫn là môi trường development cho local. Chi tiết file, sơ đồ gọi hàm, giới hạn và cách kiểm tra nằm trong [frontend.md](frontend.md).

Bổ sung giao diện ngày 29/11/2026: tiếp tục áp dụng Taste Skill theo reference đã chọn; sao chép 8 asset thực dùng từ `suu-tap/` vào `web/public/ui/ds3/` (hai PNG vật phẩm, sáu SVG tái tạo cho khung/nút/menu/phím). Giữ Darksign và nền Firelink Shrine hiện có; không dùng đường dẫn runtime sang kho sưu tầm. SHA-256 và nguồn từng file nằm trong README của thư mục asset. Chi tiết tích hợp và ngoại lệ texture theo menu game ở [frontend.md](frontend.md#ảnh-và-font).

## 29/11/2026 — Nhớ 2 câu trước, tên Ashen Wan, chia sẻ qua LAN/Radmin và log truy cập

**Nhớ 2 câu trước.** Web gửi kèm `history` (tối đa 2 lượt đã có trả lời); backend không lưu gì. Tra câu gốc trước; chỉ khi câu không tự tìm ra đối tượng mới ghép câu hỏi trước để tra lại, nên câu tự nêu tên hoặc câu hỏi chung không bị kéo về chủ đề cũ. Vẫn đúng một lượt nhà cung cấp cũ mỗi câu, không thêm bước nhà cung cấp cũ viết lại câu hỏi. Lần thử đầu, model lite có lúc vẫn hỏi lại dù đã có history; vì vậy backend gửi thêm `follow_up_of` (câu hỏi trước đã dùng để tra) và prompt cấm hỏi lại khi có trường này. Sau đó 3/3 lần thử thật trả lời đúng.

**Tên Ashen Wan.** Câu hỏi về chính bot được nhận bằng regex có đại từ ngôi thứ hai (bạn/mày/cậu/em/bot, you) và trả câu cố định, không tra cứu hay gọi nhà cung cấp cũ. Chỉ sửa prompt là không đủ vì câu này không có bằng chứng nên nhà cung cấp cũ không được gọi.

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

**Yêu cầu.** Mỗi câu hỏi tốn đúng 1 request nhà cung cấp cũ; câu trả lời đủ chi tiết, có số khi hỏi chỉ số, có thuộc tính, có nguồn.

**Hệ quả.** Agent kiểu function calling cần ít nhất 2 request (model chọn tool, rồi đọc kết quả và viết đáp án) nên bỏ vòng lặp agent. Thay bằng: router (rule) → **planner bằng code** chạy tool B1 → **bảng chỉ số do code dựng từ facts** → nhà cung cấp cũ viết phần giải thích (1 request) → validator. Số liệu không đi qua LLM nên luôn đủ và đúng; validator chỉ còn kiểm phần chữ, và không được thử lại (B4b: bỏ câu không có nguồn, kèm ghi chú). B1, B2, B4 dùng lại nguyên vẹn. Đánh đổi: planner chỉ hiểu dạng câu đã có rule; dạng lạ rơi về pipeline hiện tại, vẫn 1 request. Chi tiết trong [roadmap.md](roadmap.md#phần-b--agentic-rag-đúng-1-request-llm-mỗi-câu-đã-thay-bằng-phần-c).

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
- **Thứ tự bằng chứng quan trọng với model nhỏ**: thử thật cho thấy lightweight-model bỏ sót số của đối tượng thứ hai khi đoạn biến thể nằm sau 10 đoạn thông tin chung. Planner đưa biến thể lên đầu, thông tin chung còn 2 đoạn mỗi đối tượng khi câu nêu cấp/infusion.
- `AGENTIC_CHAT=true` mặc định sau khi B7 đạt; `false` để quay về luồng cũ.

**Đo.** `make evaluate AGENTIC=1`: bộ cũ 40/40, bộ mở rộng 42/46 → 45/46 (multi_hop 5/8 → 8/8), 16/16 câu hỏi chỉ số có bảng kèm nguồn, tra cứu p95 ≤ 0,33 s, đúng 1 request mỗi câu. Thử thật qua Docker và web: so sánh, xếp hạng, nhiều bước, câu đơn đều đúng số và có bảng. Toàn bộ 269 unit, 65 integration, 9 test web đạt.

## 01/12/2026 — Phần C: agent nhà cung cấp cũ tự chọn công cụ (nhánh feature/agent-orchestrator)

**Yêu cầu.** Chatbot theo hướng agentic RAG một agent: agent quyết định làm gì, server không xử lý hộ (không router, planner hay regex đoán ý), không nhúng nguyên câu hỏi người dùng để tìm vector; có công cụ search/hybrid search/RRF; luôn có lượt cuối buộc trả lời; tiết kiệm vì dùng free tier lightweight-model. Không multi-agent.

**Quyết định.**
- **Ngân sách 3 request/câu** (`AGENT_MAX_ROUNDS=3`, `AGENT_MAX_TOOL_CALLS=4`): 2 lượt công cụ + 1 lượt trả lời. Ngân sách nằm trong code; lượt cuối dùng `tool_choice.allowed_tools = ["final_answer"]`, mọi lượt dùng `mode: any` nên nhà cung cấp cũ luôn gọi công cụ, không phí lượt vì trả chữ tự do.
- **Interactions API, store=false**: mỗi request gửi lại toàn bộ hội thoại của câu hỏi, kèm nguyên văn các step nhà cung cấp cũ trả (thought, function_call) như tài liệu yêu cầu. Khai báo công cụ gửi mỗi request.
- **Công cụ** (`search`, `find_entity`, `get_entity`, `get_variant`, `rank`, `related`, `final_answer`): tham số là model Pydantic, schema gửi nhà cung cấp cũ sinh tự động (bỏ `$ref`, `title`, `additionalProperties`; `X | None` thành `nullable`). Danh mục bảng, nhóm section và chỉ số xếp hạng đọc từ database một lần, ghép vào cuối system prompt.
- **Hybrid search thật**: full-text PostgreSQL (`to_tsvector('english', text)`, index GIN `ix_chunks_text_fts`, migration `9a4c1e7b2d60`) + vector Qdrant trên chuỗi agent tự viết, gộp RRF. A4b (BM25) từng hoãn vì nhánh regex tên đã đủ; bỏ rule thì cần nhánh từ khóa thật. Các từ nối OR; chunk có cụm liền nhau rồi chunk đủ mọi từ xếp trước.
- **Kiểm câu trả lời bằng đoạn trích do agent kê** thay cho validator: mỗi trích dẫn có `chunk_id` + `quote`, code kiểm từng phần của đoạn trích có nguyên văn trong chunk hoặc dòng chỉ số (bỏ qua dấu câu). 0 request thêm; agent vẫn là bên chọn nguồn. **Không** chấm bằng LLM trong API (vượt ngân sách, model tự chấm mình kém tin cậy); LLM-as-judge chỉ chạy offline: `make evaluate-chat JUDGE=1`.
- **Bảng chỉ số do agent chọn** (`stat_ids`), số vẫn đọc từ `facts`.
- **Xóa** router, planner, validator, `evidence.py`, `citations.py`, `prompts/answer.md`, regex "bạn là ai" và regex câu tiếp nối. `GET /api/search` giữ pipeline quy tắc (không gọi nhà cung cấp cũ).
- **Lỗi 429/503**: model dự phòng cho từng request; không quay về pipeline quy tắc.
- `make dev` build rồi chạy `alembic upgrade head` trước khi bật API, để người dùng chỉ cần `make dev`.

**Đo.**
- Công cụ `search` dùng nguyên câu hỏi (`make evaluate SEARCH_TOOL=1`, mức sàn): bộ cũ semantic 20/20, name 4/4; bộ mở rộng 37/46, rare_keyword 9/9, infusion_word 7/7. Variant/empty không thuộc `search`.
- `evaluate-chat`, 12 câu chọn lọc: 8/12, trung bình 2,67 request.
- Sau khi sửa: ưu tiên cụm liền trong full-text; `get_variant` thiếu cấp trả thấp nhất/cao nhất; prompt về tên đúng, không thay cấp, insufficient. Chạy lại 6 câu: 5/6, trung bình 2,5 request, tối đa 3.
- Câu còn lỗi: C26 Coiled Sword, lightweight-model trả lời không ổn định.
- 214 unit, 58 integration (1 skip Qdrant) đạt.

**Đánh đổi.** Chi phí tăng từ 1 lên trung bình khoảng 2,5 request/câu, tức khoảng 200 câu/ngày trên free tier. Đổi lại, câu dạng lạ không còn phụ thuộc quy tắc viết sẵn. lightweight-model đôi khi thêm nhận xét ngoài dữ liệu vào câu chữ; đoạn trích vẫn kiểm được nguồn, nhưng câu chữ cần bộ chấm.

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

## 01/12/2026 — Ưu tiên 2 lượt, giữ trần cứng 3

**Yêu cầu.** Phần lớn câu hỏi cần lấy bằng chứng ở lượt 1 và trả lời ở lượt 2. Lượt 3 vẫn có để bổ sung thông tin thực sự thiếu, không tăng trần và không ép trả lời khi thiếu nguồn.

**Thay đổi.** `AGENT_MAX_ROUNDS` nhận 1–3 và `run_agent` cũng chặn ngân sách vượt 3. `find_entity` đọc bằng chứng/chỉ số tối đa 3 ứng viên, ưu tiên các tên khớp chính xác; `get_entity` đọc chỉ số gốc và dùng cùng cơ chế tên gần đúng nếu không có chunk. `search` nhận `read_sections` do agent chọn, đọc một chunk mỗi nhóm cho tối đa 3 đối tượng; bỏ trùng chunk. Vòng lặp nhắc dùng bằng chứng đã có ở lượt 2, vẫn cho phép gọi công cụ khi thiếu. Nhãn chỉ số như `STR req`/`DEX req` được trích đúng như công cụ trả, tránh tìm lại chỉ để đổi tên trường. `evaluate-chat` giữ `results` của cả câu đạt, phân bố `by_rounds` và trace để đo được tiến bộ.

**Đánh đổi.** Trả nhiều bằng chứng hơn trong một công cụ để giảm lượt nhà cung cấp cũ; không khẳng định giảm token vì chưa đo. Tìm tên đọc tối đa 3 × 8 chunk; đọc thêm ngữ cảnh tối đa 3 nhóm × 3 đối tượng. Đây là tra cứu dữ liệu được agent yêu cầu, không thêm router hoặc planner ở server. Công cụ vẫn thi hành tuần tự trên cùng connection.

**Đo.** Cùng 8 câu, từ 1/8 lên 7/8 câu kết thúc trong 2 lượt, tổng lượt từ 23 xuống 17 (trung bình 2,875 → 2,125), số câu đạt bộ chấm từ 6/8 lên 8/8. A03 lấy đủ nguồn boss ở lượt 3; A06 có thể lấy vị trí cùng lần tìm đầu để kết thúc ở lượt 2. Tìm ngữ cảnh mở pool lên 4 × limit (tối đa 32), chỉ tính đối tượng có nhóm section đầu vào giới hạn 3; `get_entity` trả overview của đúng tên kèm `requested_sections_missing` khi section thiếu. Có biến động giữa các vòng; báo cáo giữ toàn bộ kết quả ở [chat-two-turn-evaluation.json](chat-two-turn-evaluation.json). Chưa thể kết luận cho bộ 42 câu. Chưa chạy judge; còn thấy ký hiệu trích dẫn là chunk ID trong một số lượt, bộ chấm hiện chưa bắt lỗi định dạng này. Tổng đo 114 lượt agent; C02 ở vòng cuối có một lần 503 chuyển sang model dự phòng, nên HTTP request thực tế nhiều hơn số lượt và không dùng số đo này để khẳng định tốc độ nhanh hơn.

**Kiểm tra.** 239 unit, 14 test công cụ PostgreSQL thật đạt; build Docker backend đạt. Test trần cấu hình phát hiện đột biến nâng lên 6; file được khôi phục nguyên trạng. Không nhập lại dữ liệu hoặc tạo vector trong lượt này.

## 01/12/2026 — Hiện số lượt agent trên dòng log terminal

**Yêu cầu.** Mỗi câu hỏi cần hiện số lượt ngay trên dòng terminal đang theo dõi API trong `make dev`/`make logs-api`.

**Thay đổi.** Route chat ghi `answer.requests` vào state của đúng HTTP request. Middleware thêm `requests=N` trước nội dung câu hỏi; endpoint khác không nhận nhầm số của câu trước. Câu hỏi lỗi trước khi có kết quả đếm hiện `requests=?`, không ghi 0 thay cho số chưa biết. Đây là số lượt agent, chưa cộng riêng HTTP request do fallback; trần 3 giữ nguyên.

**Kiểm tra.** Thêm test thất bại trước khi sửa, kiểm tra cả 1/2/3 lượt, không rò sang health endpoint và lỗi nhà cung cấp cũ. 243 unit test đạt; image backend build thành công. TestClient trong container in đúng `POST /api/chat → 200 (0.0s) requests=2`, dùng đáp án giả lập nên không tốn quota. Backend đang chạy được tạo lại bằng image mới.

## 01/12/2026 — Không hiển thị mã chunk dài trong phần chữ

**Lỗi.** nhà cung cấp cũ đôi khi chèn `[chunk_id]` hoặc nhóm nhiều mã SHA-256 vào câu trả lời. Bộ kiểm trích dẫn chỉ nhận ký hiệu số nên mã dài lọt ra giao diện, như ảnh câu trả lời Abyss Watchers người dùng gửi.

**Sửa.** Sau khi kiểm quote và lập danh sách nguồn hợp lệ, `agent/answer.py` nhận cả số lẫn mã SHA-256 trong ngoặc, ánh xạ sang `[1]`, `[2]` và gộp ký hiệu trùng. Mã không có nguồn đã kiểm bị bỏ; mã chỉ xuất hiện trong bằng chứng tra cứu không tự tạo nguồn mới. Không viết lại nội dung, không gọi thêm nhà cung cấp cũ; giữ trần 3 lượt. Metadata `sources[].chunk_id` vẫn phục vụ đối chiếu, phần Nguồn tham khảo vẫn hoạt động.

**Kiểm tra.** Test tái hiện thất bại trước sửa; 251 unit test đạt sau sửa. Có ca mã toàn chữ số, nhóm trộn số/mã, xuống dòng, quote sai, mã chưa được trích hợp lệ và bảo toàn văn bản trong ngoặc thông thường. Kiểm tra đột biến dùng toàn bộ Evidence thay cho nguồn đã kiểm làm 3 ca bảo vệ nguồn thất bại, sau đó khôi phục nguyên file. Image backend build thành công; TestClient trong image dùng PostgreSQL thật và vòng lặp giả lập, trả `Abyss Watchers [1][2].` kèm 2 nguồn hợp lệ, không gọi nhà cung cấp cũ.

**Áp dụng.** Backend đang chạy được tạo lại bằng image mới. Câu cũ trong bộ nhớ trang chưa tự đổi định dạng; gửi lại câu hỏi để nhận câu trả lời đã chuẩn hóa.

## 01/12/2026 — Khung Nội dung gộp bản sao các nguồn

**Yêu cầu đã làm rõ.** Câu trả lời chính của AI vẫn ở đầu. Sau đó là Thông số (nếu có), Nguồn tham khảo giữ nguyên cách mở từng nguồn, rồi một khung Nội dung chứa bản sao gộp phần chữ bên trong các nguồn.

**Thay đổi.** `SourceContent.tsx` nhận đúng mảng `sources` hiện có, ghép nguyên văn `text` theo thứ tự bằng một dòng trống và hiển thị trong một khung chung. Không dùng `answer`, không dịch hoặc viết lại tư liệu, không gọi API/nhà cung cấp cũ. Câu không có nguồn không tạo khung rỗng. CSS dùng màu, font và đường phân cách sẵn có của giao diện DS3; text giữ xuống dòng và tự ngắt khi màn hẹp.

**Kiểm tra.** 9 test web đạt, TypeScript và Vite build đạt, Docker web build thành công. Kiểm tra trình duyệt với dữ liệu đọc từ PostgreSQL: Abyss Watchers có 2 nguồn cùng tên được gộp đầy đủ, Claymore có thứ tự Thông số → Nguồn tham khảo → Nội dung, câu không có nguồn không hiện khung. Đối chiếu DOM cho thấy bản sao khớp hoàn toàn các đoạn nguồn; nguồn vẫn mở được riêng. Không tràn ngang ở 390px/768px, không có lỗi console. Không gọi nhà cung cấp cũ. Web đang chạy được tạo lại bằng image mới.

## 01/12/2026 — Trích nội dung dịch toàn bộ nguồn sang tiếng Việt

**Yêu cầu.** Người dùng chọn dịch toàn bộ nội dung các nguồn đang được gộp, đổi tiêu đề thành Trích nội dung. Câu trả lời AI ở đầu, Thông số và Nguồn tham khảo giữ bố cục; nguồn tham khảo vẫn chứa bản gốc.

**Thiết kế.** Công cụ giữ preview 400 ký tự, bổ sung `source_text` tối đa 8.000 ký tự bằng đúng giới hạn văn bản nguồn hiển thị, một lần/chunk vào lịch sử. `final_answer.source_translations` nhận `{chunk_id, text_vi}` cho mỗi chunk được trích. Dịch cả phần không trực tiếp trả lời câu hỏi, không tóm tắt hoặc dịch mỗi quote. Không có lượt dịch riêng, không tăng trần 3 lượt, không gọi lại để sửa bản dịch. `check_answer` chỉ gắn bản dịch vào nguồn qua kiểm quote, giữ nguyên Evidence/text gốc; chuẩn hóa dấu nháy bị model escape thêm. API bổ sung `sources[].text_vi`; web gộp đúng thứ tự, thiếu bản dịch thì báo rõ. Văn bản render thuần, không thực thi HTML/Markdown nguồn.

**Ngân sách.** Trần đầu ra agent tăng từ 2.048 lên 65.536 token để có chỗ cho toàn văn dịch, timeout HTTP agent 120 giây; bộ chấm offline giữ 2.048 token/30 giây. Metadata Google trả 200 và xác nhận cả hai model mặc định hỗ trợ đầu ra 65.536 token (chỉ GET metadata, không generation). Web timeout 400 giây và vẫn hủy được. Đây là mức trần, không bắt model dùng hết; dịch toàn văn tăng lượng token/thời gian thực tế. Phạm vi là nguồn đang hiển thị, không phải toàn trang wiki.

**Kiểm chứng.** Test thêm trước sửa thất bại; sau sửa 256 unit backend và 10 test web đạt, TypeScript/Vite và Docker backend/web build đạt. Hai câu thật (Abyss Watchers, Uchigatana) ban đầu cùng kết thúc lượt 2 nhưng model sao chép tiếng Anh và có đoạn bị cắt preview. Sau khi làm rõ bằng tiếng Việt, thêm ví dụ trong prompt và mô tả trường, hai câu thử lại có đủ bản dịch, lần lượt 5,32 giây/2,98 giây, cùng 2 lượt, không cảnh báo trích dẫn. Nguồn lore 638 ký tự được dịch đến phần cuối (699 ký tự bản dịch trước chuẩn hóa nháy), không dừng ở 400. Tổng 8 lượt agent cho 4 lần thử; không khẳng định đây là phép đo số HTTP fallback. Dữ liệu đầy đủ và kết quả trước/sau lưu ở [chat-source-translation-evaluation.json](chat-source-translation-evaluation.json). Sửa dấu nháy sau đó chỉ chạy test, không gọi thêm nhà cung cấp cũ.

**Giao diện.** Kiểm tra component thật với response nhà cung cấp cũ vừa thu: AI → Thông số (Uchigatana) → Nguồn tham khảo → Trích nội dung. Một khung gộp đủ 3 nguồn Abyss Watchers, accordion vẫn mở nguyên văn tiếng Anh; có thông báo khi thiếu bản dịch, không tạo khung khi không có nguồn. Desktop/390px không tràn ngang, console không lỗi. Backend và web đang chạy đã nạp image mới.

**Giới hạn.** Kiểm quote chứng minh nguồn gốc của citation, chưa chứng minh bản dịch đúng/đủ ở mọi trường hợp. Đã xem đủ nội dung 2 ca này; chưa chạy 42 câu, chưa chạy judge hoặc đo độ ổn định/quota token trên nguồn dài gần 8.000 ký tự. Bộ đo C9 là lịch sử trước thay đổi dịch toàn văn.

## 01/12/2026 — Đóng/mở hai khối nguồn và bản dịch

**Yêu cầu.** Bấm vào Nguồn tham khảo hoặc Trích nội dung để hiện nội dung, bấm lần nữa để đóng.

**Thay đổi.** Hai component dùng `details/summary` có sẵn của trình duyệt, mặc định đóng và hoạt động độc lập. Giữ kiểu chữ/màu/đường phân cách DS3, thêm mũi tên theo trạng thái và vùng bấm cao tối thiểu 44px. Mỗi nguồn con vẫn có accordion riêng. `AnswerBody` mở khối cha trước khi mở nguồn con khi bấm số citation; không để citation trỏ vào vùng đang ẩn. Không thêm thư viện/state/request, không thay đổi backend hoặc trần 3 lượt nhà cung cấp cũ.

**Kiểm tra.** Trước sửa, hai tiêu đề chưa có thao tác đóng mở. Sau sửa, browser với component thật và response đã lưu: mặc định cả hai đóng; chuột mở rồi đóng được từng khối; mở cả hai độc lập; Enter đóng Trích nội dung, Space mở được ở 390px; bấm [2] khi danh sách đóng tự mở danh sách và đúng nguồn 2. Câu không nguồn không hiện hai khối. Desktop/390px không tràn ngang, console không lỗi. 10 test web và TypeScript/Vite build đạt. Không gọi nhà cung cấp cũ; không thêm test chỉ để kiểm hành vi chuẩn của thẻ HTML.

## 01/12/2026 — Tự thử lại lỗi tạm thời trong cùng lượt agent

**Ủy quyền.** Người dùng cho phép phần gặp lỗi được tự thử lại. Giữ trần 3 lượt điều phối; retry là gửi lại HTTP của lượt đang lỗi, không khởi động lại toàn câu hoặc dùng lượt thứ 4.

**Chính sách.** `_with_fallback` ưu tiên model dự phòng khi Google trả HTTP 429/5xx. Mạng/timeout/HTTP 5xx hoặc JSON/vỏ response hỏng/không hoàn tất được retry một lần, chờ 1 giây. Allowance dùng chung giữa hai model: tối đa 3 HTTP/lượt (primary + fallback + một retry), hoặc 2 nếu tắt dự phòng. Nếu lỗi mạng dùng retry ở primary rồi primary báo 5xx, vẫn có thể chuyển fallback nhưng không có retry thứ hai. Không retry cùng model khi 429; hết quota cả hai dừng ngay. Key/quyền/cấu hình sai, response function_call/final_answer sai schema, sai quote/thiếu bản dịch không được thêm retry ngữ nghĩa/lượt để sửa. Web không tự gửi lại cả câu và vẫn giữ nút Thử lại khi đã hết cơ hội tự phục hồi.

**Thời gian.** Timeout ban đầu 120 giây, cửa sổ chung 150 giây cho mọi lần thử trong một lượt; lần sau nhận min(timeout ban đầu, thời gian còn lại), không bắt đầu retry khi không đủ 1 giây chờ. Đây là giới hạn bắt đầu lần thử và timeout I/O; không có bộ hủy cưỡng bức tác vụ khi client ngắt. `request_json` dùng cùng transport: timeout đầu 30 giây, cửa sổ 60 giây, đầu ra vẫn 2.048 token. Web tăng chờ lên 500 giây để đủ 3 cửa sổ cùng tra cứu; hủy ở client vẫn không bảo đảm dừng backend. Script đánh giá có retry toàn ca riêng nên tổng quota qua nhiều lần thử có thể cao hơn; không dùng requests để khẳng định HTTP thực tế.

**Quan sát.** Log `event=legacy_llm_retry`/`legacy_llm_fallback` có call_id chung trong một lần gọi transport, model, status, retry=1/1 và delay_s=1; không ghi key, nội dung prompt hoặc lỗi thô. Thành công lần đầu không phát sinh retry/chờ. Log terminal câu hỏi vẫn dùng requests=N là lượt agent.

**Kiểm chứng.** Thêm test trước sửa: 13 ca thất bại do chưa retry; sau sửa toàn bộ 269 unit backend và 10 test web đạt, TypeScript/Vite và Docker backend/web build đạt. MockTransport kiểm lỗi ConnectError/ReadError/ReadTimeout/RemoteProtocolError, HTTP 5xx, JSON hỏng, incomplete, chuyển model, dùng chung allowance, hết thời gian, timeout còn lại 29 giây sau một timeout 120 giây + chờ 1 giây; key/config/429 không retry và log không rò secret. Test tích hợp loop+transport giả lập từng lượt lỗi một lần: 2 lượt tạo 4 HTTP, 3 lượt tạo 6 HTTP, công cụ chỉ chạy rounds−1 lần, lượt cuối chỉ final_answer.

**Runtime.** Nạp lại backend/web. TestClient chạy trong image thật, giả lập một ConnectError rồi tiếp tục luồng API đầy đủ: HTTP 200 sau 1 giây chờ, requests=2, 3 HTTP giả lập, get_entity chạy đúng một lần, giữ text gốc và text_vi. Terminal có event retry và dòng chat requests=2. Không gọi Google/tốn quota, không chạy bộ 42 câu; không cố gây lỗi thật ở provider. Script smoke tạm nằm trong .pytest_cache được Git bỏ qua. Thay đổi không đổi tra cứu/prompt/nội dung đáp án, nên bộ đo C9/C13 vẫn là kết quả lịch sử.

## 01/12/2026 — Người hỏi mang vai Ashen One

**Yêu cầu.** Đổi nhãn Bạn trong tin nhắn người hỏi thành Ashen One. Khi hỏi về nhân vật chính, giải thích rằng Ashen One chính là bạn/nhân vật người chơi điều khiển. Tên trợ lý vẫn Ashen Wan.

**Thay đổi.** Sửa nhãn ở MessageList và thêm quy ước vai tin cậy trong system prompt, đồng bộ mô tả FinalAnswer.status. Câu chỉ nhận diện vai người chơi có thể direct trong lượt 1, không dựng citation cho quy ước ứng dụng. Câu hỏi cốt truyện, nguồn gốc, nhiệm vụ, chỉ số, ending… vẫn cần công cụ và nguồn; không biến mọi câu hỏi nhân vật chính thành direct. Không thêm router/regex/server viết đáp án hoặc thay thế hàng loạt đại từ “bạn”. Không suy ra danh tính người dùng ngoài đời. Trần 3 lượt giữ nguyên.

**Dữ liệu.** Kho hiện không có tên thực thể Ashen One khớp chính xác (tra tên trả Ashen Estus Flask/Ring gần đúng). Vì vậy chỉ phần định danh vai được đặt trong ngữ cảnh ứng dụng theo yêu cầu người dùng; không ghép nguồn NPC/vật phẩm thành bằng chứng giả cho định danh này.

**Kiểm chứng.** 269 unit backend, 10 test web, TypeScript/Vite và Docker backend/web build đạt. Kiểm tra API nhà cung cấp cũ thật 4 câu: Nhân vật chính… và Ashen One là ai đều trả “Nhân vật chính là Ashen One — chính là bạn, nhân vật mà bạn điều khiển trong Dark Souls III”, mỗi câu 1 lượt, khoảng 1,49/1,35 giây. “Bạn là ai?” vẫn giới thiệu Ashen Wan, 1 lượt/1,52 giây. Uchigatana giữ 11 Strength/16 Dexterity [1], 2 lượt/2,89 giây, một nguồn, không chèn giải thích vai vào câu không liên quan. Tổng 5 lượt điều phối; không đếm riêng HTTP retry/fallback. Kết quả lưu ở [chat-ashen-one-evaluation.json](chat-ashen-one-evaluation.json), không chạy full bộ hoặc judge. Đây là bộ nhỏ, chưa đo ổn định trên mọi cách hỏi hoặc lore phức tạp.

**Giao diện.** Browser render component thật với response vừa thu, thấy nhãn Ashen One và câu giải thích đúng, không tràn ngang ở desktop hoặc lỗi console. Nạp backend/web mới; câu trả lời cũ không tự viết lại, cần hỏi câu mới. Preview tạm trong .vite được Git bỏ qua, đóng tab và dừng server sau kiểm tra.

## 01/12/2026 — Cách xưng hô trong bản dịch Fire Keeper

**Yêu cầu.** Fire Keeper không gọi người chơi là “ngươi”; bản dịch phải dùng “người”.

**Thay đổi.** Thêm quy ước tiếng Việt vào prompts/agent.md và SourceTranslation.text_vi trong tools.py: lời Fire Keeper nói với Ashen One dùng người; thee/thy là người/của người theo ngữ cảnh. Áp dụng cho answer và text_vi. Ví dụ dùng câu thật trong dữ liệu “To this end, I am at thy side.” → “Vì lẽ đó, ta ở bên người.” Không thay từ toàn cục hoặc sửa nguồn/quote gốc; không thêm lượt, giữ trần 3. Đã build và nạp lại backend.

**Kiểm tra.** 40 unit công cụ/vòng lặp/ngân sách đạt, Docker backend build đạt. Thử một câu hỏi về lời chào/mong muốn: model dùng 3 lượt, câu chính không có ngươi nhưng text_vi vẫn tiếng Anh nên chưa đạt kiểm tra dịch. Sau khi làm rõ thee/thy và yêu cầu không để nguyên tiếng Anh, hỏi lời thoại gặp lần đầu đúng dữ liệu: 2 lượt, 4,96 giây, một nguồn, không cảnh báo citation. Cả answer và text_vi có “Ta chăm sóc ngọn lửa và chăm sóc người… Vì lẽ đó, ta ở bên người”, không có từ ngươi. Tổng 5 lượt cho hai lần thử, không đếm riêng HTTP retry/fallback. Lưu cả lần chưa đạt và lần đạt ở [chat-fire-keeper-address-evaluation.json](chat-fire-keeper-address-evaluation.json).

**Giới hạn.** Chỉ kiểm lời thoại gặp lần đầu; chưa đo mọi lời thoại Fire Keeper hoặc chạy cả bộ/judge. Đây là hướng dẫn model dịch, chưa phải bộ bảo đảm xác định mọi bản dịch trong tương lai. Không chạy lại web tests vì không đổi frontend; không thêm test chỉ so khớp chuỗi prompt.

## 01/12/2026 — Độ trong suốt khung tin nhắn Ashen One

Theo ảnh người dùng cung cấp, đổi nền `.user-message` từ `#2a241ff2` (alpha khoảng 95%) sang `rgb(23 21 19 / var(--panel-alpha))`, cùng nền 60% của khung trả lời. Giữ nguyên chữ, viền và bố cục. Không đặt opacity lên toàn khung để tránh làm mờ chữ.

TypeScript/Vite build và Docker web build đạt; đã nạp lại riêng web. Chrome headless dùng profile riêng trên bản build tại 1440/768/390/320px xác nhận hai nền đều `rgba(23, 21, 19, 0.6)`, opacity khung là 1, không tràn ngang hoặc lỗi JavaScript. Dùng response đã lưu để chặn request chat trong trình duyệt, không gọi nhà cung cấp cũ. Không chạy unit/backend vì chỉ đổi một giá trị CSS.

## 01/12/2026 — Viền hộp nhập giống khung trả lời

Ảnh người dùng cho thấy hộp nhập có viền dày và khác hình góc so với khung trả lời. Hai hộp đã dùng chung ảnh và nền; nguyên nhân là ảnh góc cao 240px (170px trên điện thoại) chồng lên nhau trong hộp nhập chỉ cao 158px/146px khi trống.

Riêng `.composer.menu-frame` giữ nền chung và chuyển ảnh trang trí sang `::before`/`::after`, mỗi lớp chiếm nửa chiều cao, ghim đúng hai góc tương ứng và dùng mask mờ về giữa. Giữ nguyên kích thước hoa văn, không kéo méo ảnh; `pointer-events: none` để không cản ô nhập/nút gửi. Khung trả lời giữ nguyên.

TypeScript/Vite production build và Docker web build/nạp lại đạt. Chrome profile riêng trên bản build ở 1440/768/390/320px xác nhận nền hai hộp cùng alpha 60%, hai lớp viền không chồng nhau, không bắt chuột, không tràn ngang/lỗi JavaScript; đã xem screenshot cả bốn. Dùng response đã lưu, không gọi nhà cung cấp cũ. Không chạy unit/backend hoặc toàn bộ Taste inspector cho chỉnh sửa CSS này.

## 01/12/2026 — Hoàn tác thử nghiệm viền bao quanh

Sau khi trao đổi và được đồng ý, đã thử ghép hoa văn thành viền kín cho khung trả lời/ô nhập. Người dùng yêu cầu dừng khi đang kiểm tra, rồi yêu cầu trả code cũ. Đã khôi phục toàn bộ CSS của lần thử và xóa asset `continuous.svg`; giữ các chỉnh sửa đã chấp nhận trước đó. Thiết kế viền kín chưa được nạp vào web Docker.

SHA-256 CSS local sau hoàn tác trùng nguyên file trong web Docker đang chạy: `e0d72bd56f934ef027e619493bca89a5734a4fb784c52bed2ed74d99e1ce9969`. TypeScript/Vite build và diff check đạt; không còn tham chiếu asset/biến viền kín. Không chạy lại trình duyệt, unit/backend hoặc gọi nhà cung cấp cũ. Các chỉnh giao diện mới cần trao đổi và được người dùng đồng ý trước.

## 01/12/2026 — Đồng bộ ánh vàng cho Trích nội dung

Sau khi giải thích nguyên nhân selector chỉ chọn `.sources summary`, người dùng đồng ý triển khai. Bổ sung lớp chung `.source-section-toggle` vào nhóm tạo pseudo-element và nhóm hover/focus của hiệu ứng `ds-glow`, kể cả quy tắc giảm chuyển động. Hai tiêu đề dùng chung nền sáng vàng; hàng nguồn bên trong giữ hành vi cũ. Chỉ sửa CSS, không đổi khung hoặc logic đóng/mở.

TypeScript/Vite build và Docker web build/nạp lại đạt. Chrome profile riêng trên production preview ở 1440/390px xác nhận nền hiệu ứng hai tiêu đề giống nhau, hover/focus chạy `ds-glow`, Enter mở và Space đóng Trích nội dung, reduced-motion không animation và opacity 0.8; không tràn ngang hoặc lỗi JavaScript. Request chat được chặn bằng response đã lưu, không gọi nhà cung cấp cũ. Không chạy unit/backend hoặc toàn bộ inspector vì chỉnh sửa chỉ ở selector CSS.

## 01/12/2026 — Thử băng nhận vật phẩm cho tin nhắn Ashen One

Sau khi xem hai ảnh tham khảo DS3, người dùng cho phép thử và sẽ yêu cầu hoàn tác nếu không ưng. Chọn hướng băng nhận vật phẩm đã đề xuất: hai nét ngang mảnh mờ ở đầu, nền giữa giữ alpha 60% và mờ ở hai mép, bỏ viền dọc. CSS tự tái tạo theo ảnh tham khảo, không dùng texture game chưa xác minh; chỉ sửa `.user-message` và padding mobile, giữ phần khung trả lời/ô nhập/hiệu ứng tiêu đề nguồn.

Trước khi sửa, lưu nguyên CSS vào `.taste-skill/user-banner/before-index.css`, SHA-256 `7e82a6db6be2dfecba32b5c9fd1726b2c45b01fa248f914a5d016b5f91b9a3e8`. Khi được yêu cầu, hoàn tác riêng block user-message và padding mobile hoặc đối chiếu bản lưu nếu có thay đổi mới sau đó; không git restore cả file vì có nhiều thay đổi đã chấp nhận.

TypeScript/Vite build đạt. Chrome trên production preview ở 1440/768/390/320px kiểm câu hỏi thường, dài, xuống dòng và chuỗi không có khoảng trắng đạt, không tràn ngang/lỗi JavaScript. Có ảnh cắt khung trước/sau để người dùng xem; dữ liệu trả lời chỉ là fixture trong trình duyệt, không đưa vào app hoặc gọi nhà cung cấp cũ. Inspector bản build 1440/768/390px: 0 FAIL, 0 WARN. Bản thử đã build/nạp lại riêng web Docker; chờ người dùng đánh giá hình thức, chưa coi là đã chốt thiết kế.

## 01/12/2026 — Viền khung loading giống ô nhập

Người dùng đồng ý đồng bộ viền sau khi xem hai ảnh. Loading trước đó dùng bốn ảnh góc trực tiếp và bị chồng trong hộp thấp; ô nhập đã có hai lớp cao 50% mờ về giữa. Mở rộng đúng các selector CSS của hai lớp này bằng `:is(.composer, .assistant-message:has(> .thinking))`. Không cần đổi component hoặc logic: khi loading kết thúc, `.thinking` biến mất và khung trả lời dùng lại viền hiện có. Giữ bonfire, chữ và alpha 60%.

Tái hiện trên Chrome trước sửa: kiểm tra so sánh với viền composer thất bại do loading còn bốn background, không có lớp/mask. Sau sửa, TypeScript/Vite build và Chrome production preview 1440/768/390/320px đạt: ảnh/mask hai lớp giống ô nhập, mỗi lớp bằng nửa chiều cao, không bắt chuột; lửa vẫn flicker và tắt khi reduced-motion; nhận response thì lớp loading biến mất, đáp án/khung cũ hiện đúng. Không tràn ngang/lỗi JavaScript. Request API được giữ rồi fulfill bằng response đã lưu, không gọi nhà cung cấp cũ. Docker web đã build/nạp lại. Không chạy unit/backend hoặc toàn bộ inspector vì chỉ đổi selector CSS.

## 01/12/2026 — Thử nền mờ dần bốn mép cho khung trả lời, ô nhập và loading

Người dùng yêu cầu áp dụng mép mờ như tin nhắn Ashen One cho hai khung trong ảnh và loading, rồi bổ sung cả mép trên/dưới; cho phép thử và sẽ yêu cầu quay lại nếu không ưng. Áp dụng riêng lớp nền để giữ chữ/hoa văn rõ: thêm span `.frame-backdrop` ẩn với assistive technology, không bắt chuột, vào MessageInput/MessageList. Hai mask ngang/dọc kết hợp `intersect`, mép 24px desktop và 16px mobile; nền giữa vẫn dùng `--panel-alpha` 60%.

Khung có stacking context riêng: nền z-index -2, hoa văn z-index -1, nội dung ở trên. Đưa bốn ảnh góc khung trả lời sang pseudo-element qua biến `--frame-corners`; loading/ô nhập tiếp tục dùng hai nửa như trước. Không mask cả container để tránh làm nhạt chữ hoặc icon.

Trước thay đổi đã lưu `index.css`, `MessageList.tsx`, `MessageInput.tsx` dưới `.taste-skill/frame-feather/before-*`. Nếu yêu cầu hoàn tác, đối chiếu/khôi phục đúng phần lần thử này, giữ các thay đổi đã chấp nhận ở các lượt trước; không git restore toàn bộ working tree.

TypeScript/Vite build đạt; Chrome production preview 1440/768/390/320px kiểm loading/response, mask chỉ trên nền, thứ tự lớp, mở Trích nội dung bằng chuột và không tràn ngang/lỗi JavaScript đạt. Có ảnh trước/sau; response kiểm tra lấy từ file đã lưu, chặn API trong trình duyệt, không gọi nhà cung cấp cũ. Inspector 1440/768/390px: 0 FAIL, 0 WARN. Đã build/nạp lại web Docker; đang chờ người dùng xem thử, chưa chốt thiết kế này. Không chạy unit/backend vì không thay logic.

## 01/12/2026 — Đo hiệu năng chat và cache đáp án Redis

**Yêu cầu.** Triển khai hai ưu tiên: đo thời gian từng bước/số HTTP nhà cung cấp cũ và cache đáp án. Giữ một agent, trần 3 lượt, prompt/công cụ/kiểm nguồn hiện có.

**Thiết kế.** Telemetry theo request bằng ContextVar; JSON có trace_id, thời gian từng lượt model/công cụ/cache và tổng route/service. Đếm lần thử HTTP ở ngay client.post, kể cả retry/fallback/lỗi kết nối, không suy ra từ số lượt hoặc xem là số quota Google đã tính. API thêm http_requests/cache_hit, giữ requests là số lượt agent. Cache hit có hai bộ đếm 0 và steps rỗng.

**Cache.** Chỉ lưu response đã kiểm quote, không cảnh báo/từ chối/hỏi lại, có nguồn và bản dịch đầy đủ về mặt trường dữ liệu. TTL 600 giây, payload tối đa 1 MB; Redis 64 MB và allkeys-lru, không lưu bền. Khóa băm xét query/history/bộ lọc/limit/cấu hình, mã nguồn/prompt và CHAT_CACHE_VERSION. Đổi dữ liệu phải tăng version rồi tạo lại backend; nếu không, chấp nhận khả năng cũ đến hết TTL. Không chia sẻ theo tài khoản vì hiện chưa có tài khoản; phải bổ sung phạm vi quyền trước khi có dữ liệu riêng. Gộp miss cùng khóa trong một tiến trình; chưa gộp nhiều replica. Redis lỗi thì chat bình thường, timeout I/O ngắn và không retry Redis. use_cache=false bỏ qua cả đọc/ghi, evaluate-chat luôn sử dụng để không che lỗi model.

**Kiểm chứng.** 298 unit backend, 15 integration Redis/PostgreSQL, Compose CPU/GPU config và Docker backend build đạt. Smoke trong image thật dùng PostgreSQL/Redis thật và HTTP Google giả: lỗi kết nối rồi phục hồi, 2 lượt/3 HTTP; cùng payload hit có 0 lượt/0 HTTP, giữ nguồn và bản dịch, đổi history gây miss, use_cache=false xử lý mới. Kiểm đột biến điều kiện cache làm test hồi quy thất bại đúng dự kiến, rồi khôi phục nguyên byte. Mỗi vòng so sánh có 10 mẫu/mode sau warm-up: vòng đầu median bypass 12,307 ms/hit 7,898 ms; vòng cuối 10,036 ms/6,877 ms. Model là giả nên không suy ra độ tăng tốc với nhà cung cấp cũ thật hoặc dùng ca cold có chờ retry 1 giây làm baseline. [Bằng chứng](chat-cache-performance-evaluation.json) giữ cả hai vòng. Dọn khóa smoke theo namespace riêng, không gọi Google. Backend/Redis đã build/nạp lại, hash code trong image khớp local, health storage/API/web và proxy web đạt. Chưa chạy bộ chat nhà cung cấp cũ/judge hoặc đo tải thực tế; không sửa thuật toán tra cứu. Đọc [chat-performance.md](chat-performance.md) về hợp đồng, giới hạn và vận hành.

## 01/12/2026 — Cải thiện độ phủ section ở lượt tra đầu

**Yêu cầu.** Làm ưu tiên 3: cải thiện truy xuất và dữ liệu công cụ để lấy đủ bằng chứng sớm, giữ nguồn và trần 3 lượt; báo riêng các file sửa/thêm. Tạo nhánh codex/first-turn-evidence, lưu trạng thái trước bước này để tách khỏi thay đổi cũ.

**Bằng chứng trước sửa.** C37 yêu cầu find_entity với dialogue/facts/notes/steps nhưng limit 5 chỉ lấy dialogue, facts bị bỏ. facts của Yoel chỉ có thông tin vai trò, còn điều kiện tăng cấp nằm ở general_information; vì vậy vừa cần cân bằng nhóm, vừa cần hướng dẫn agent chọn đúng nhóm. Vòng chỉ sửa SQL chưa giảm tổng lượt (14); A06 chọn location/availability rồi phải tra thêm về dạy phép.

**Thay đổi.** find_entity_chunks dùng row_number theo nhóm section rồi xếp theo lượt trong nhóm/thứ tự nhóm yêu cầu trước LIMIT, vẫn một SELECT, không tăng số chunk, không đoán ý câu hỏi. Không lọc/một nhóm giữ thứ tự cũ. Prompt hướng dẫn dịch vụ/giảng dạy/điều kiện NPC lấy general_information từ lượt đầu; không giả định dialogue/facts đủ. Không thêm công cụ, agent con, router hoặc lượt nhà cung cấp cũ. Cache tự đổi khóa theo hash code/prompt sau build; không thay dữ liệu và không cần ingest/index.

**Kiểm chứng.** 4 test mới thất bại trước sửa, sau đó 18 test công cụ PostgreSQL đạt; bộ cuối gồm Redis là 19 integration đạt. 298 unit đạt; kiểm đột biến tắt nhánh cân bằng bị test bắt, khôi phục nguyên byte. Phát lại đúng lời gọi đầu C37: cùng 5 chunk, từ 1 nhóm thành 2 nhóm, văn bản nguồn 2.300→2.155 ký tự. Probe SQL 20 mẫu mỗi bản: median 4,630→5,521 ms, khoảng giá trị chồng nhau; không coi đây là tăng tốc SQL.

**Chat nhà cung cấp cũ thật.** Cùng 6 ca, cache tắt, không retry toàn ca hoặc judge: baseline 5/6 đạt check_case, 14 lượt/15 lần thử HTTP, 4/6 câu kết thúc lượt 2; chỉ sửa SQL 6/6, 14/14, vẫn 4/6; bản SQL+prompt cuối 6/6, 13/13, 5/6 kết thúc lượt 2. A03 vẫn cần 3 lượt, được phép vì phải tìm boss sau khi đọc nguồn vũ khí. Tổng 3 vòng là 41 lượt agent, 42 lần thử HTTP nhà cung cấp cũ; không suy ra quota đã tính từ hai số này. Toàn bộ nguồn ở các ca có bản dịch không rỗng, nhưng chưa chấm đầy đủ ngữ nghĩa bản dịch.

**Giới hạn chất lượng.** Bộ kiểm hiện có không chứng minh toàn bộ ý trả lời trung thực. A01 trước và sau đều có lời bình tốc độ/tầm với/bộ chiêu thức không được nguồn đi kèm hỗ trợ; đây là lỗi nội dung có sẵn, chưa được sửa trong thay đổi truy xuất này. Các tham số/công cụ nhà cung cấp cũ chọn cũng khác nhau giữa vòng, nên không quy toàn bộ thay đổi số lượt cho SQL hoặc suy rộng tỷ lệ từ 6 ca. C8/C9 và đánh giá độ trung thực vẫn còn việc.

**Hồi quy và vận hành.** Bộ search-tool 40 câu giữ 24/40, bộ mở rộng 46 câu giữ 37/46; từng kết quả giống hệt trước/sau. Đây là mức sàn search đơn lẻ (không phải tỷ lệ đúng của chat, không thay get_variant cho câu nâng cấp); test PostgreSQL/phát lại kiểm đường đọc thực thể thay đổi. Docker backend build/nạp lại, hash code khớp local, web/proxy/storage health đạt. Không sửa web hoặc chạy lại frontend. [Báo cáo](chat-section-coverage-evaluation.json) giữ cả 3 vòng chat, 2 bộ hồi quy, replay và danh sách file sửa/thêm.

## Bước tiếp theo

### 03/12/2026 — Đóng hộp nguồn bằng bấm ngoài, bỏ mục nguồn lặp

- Người dùng muốn xóa × trong hộp, bấm ngoài để đóng; ảnh thứ hai chỉ mục Nguồn tham khảo thu gọn, nên MessageList bỏ import/render SourceList. Trích nội dung và ảnh game vẫn giữ. File SourceList.tsx cũ không còn được mount, không xóa dữ liệu nguồn hoặc API.
- SourceDialog ghi nhận pointer-down ngoài bounds rồi chỉ đóng nếu click cũng ở ngoài; bấm trong/kéo chọn từ trong ra ngoài không đóng nhầm. Escape và trả focus giữ nguyên; focus đầu chuyển sang tiêu đề, có hint sr-only, vòng Tab gồm excerpt/link và xử lý cả nguồn không link. Xóa CSS nút ×.
- Browser red bắt nút đóng còn hiển thị trước sửa. 13 test web/0 skip, TypeScript/build đạt; production preview/Docker bốn bề rộng kiểm không ×/không mục nguồn cũ, bản dịch còn, đúng nguồn, bấm ngoài/drag/keyboard/focus, nguồn 8.000 ký tự/URL lỗi và không console/overflow. Web Docker build/tạo lại, 0 Google HTTP. [Báo cáo](citation-outside-evaluation.json).
- Yêu cầu UI đã xong, chưa stage/commit/push. Backend/cache/data/ảnh không đổi. Bước 2 xử lý đầu ra 502 vẫn chờ đồng ý và log thực tế mới.

### 03/12/2026 — Bấm trích dẫn để mở hộp nguồn

- Người dùng yêu cầu bấm [1]/các số khác mở một ô cho đúng nguồn và có × để tắt; tiếp tục sau khi phiên được ngắt. Thay hành vi nhảy/cuộn xuống danh sách bằng button mở SourceDialog theo Source.id trong chính lượt, hỗ trợ đoạn văn/danh sách/heading/định dạng inline/bảng. Số thiếu nguồn/inline code vẫn là chữ; SourceList/SourceContent giữ chức năng cũ.
- Dialog native có tên/số nguồn, icon, text gốc và link đã kiểm HTTP/HTTPS; ×/Escape, vòng Tab/Shift+Tab, autofocus và trả focus. MarkdownAnswer memo tránh dựng lại nút khi state modal đổi; dialog nằm ngoài .answer-body để CSS margin Markdown không làm hộp lệch tâm. Không đổi Source/ChatResponse/backend/cache/ảnh hay thêm lượt nhà cung cấp cũ.
- Browser red trước triển khai không có popup; kiểm tiếp bắt lỗi mất focus, Tab và căn giữa rồi sửa. Bản cuối 13 test web/0 skip, TypeScript/build đạt; browser production preview/Docker ở 320/390/768/1440px kiểm nguồn đúng/cùng số khác lượt, bold/table, số lạ/code, URL lỗi, đóng/mở/focus, không tràn/console. Kiểm riêng source 8.000 ký tự ở 320px cuộn được. 0 Google HTTP; [báo cáo](citation-dialog-evaluation.json).
- Web image đã build/tạo lại; một lỗi TLS Docker Hub tạm thời đã qua khi retry build nguyên lệnh. Không stage/commit/push. Yêu cầu popup đã hoàn tất; bước 2 xử lý đầu ra 502 vẫn chờ người dùng đồng ý và log thực tế mới.

### 02/12/2026 — Ẩn dòng ghi công dưới ảnh theo yêu cầu

- Người dùng muốn bỏ phần chữ giữa “Ảnh nhận diện …” và “Nguồn ảnh”. Bỏ hai phần render credit trong AnswerImages (thẻ/dialog) và CSS image-credit đã hết chỗ dùng. Credit vẫn có trong manifest/DB/API/cache, parser vẫn kiểm, caption/source/ảnh gốc không thay đổi.
- Chỉ hai file code frontend, không thêm test unit cho thay đổi trình bày nhỏ; chạy lại 13 test API web và TypeScript/build đạt. Browser headless CDP bằng profile tạm (Chrome DevTools MCP không có trong phiên) kiểm production preview và Docker ở 320/390/768/1440px: thẻ có đúng caption/link, dialog không credit, media thật tải được, 4→9→4, bàn phím/focus, không tràn/lỗi console. Response chat fixture giữ credit đầy đủ, không gọi Google. [Báo cáo](image-credit-display-evaluation.json).
- Web Docker đã build/tạo lại riêng web, backend/data/.env/cache version không đổi; không stage/commit/push. Yêu cầu UI này đã xong, chưa bắt đầu bước 2 sửa đầu ra 502 (vẫn cần người dùng đồng ý và log lỗi mới).

### 02/12/2026 — Bước 1 log chẩn đoán lỗi đầu ra nhà cung cấp cũ 502

- Người dùng đồng ý triển khai bước log sau khi xem đề xuất ba bước. Tiếp tục nhánh codex/answer-images, giữ toàn bộ thay đổi ảnh/FrontEnd đang dở và không stage/commit/push.
- ChatMetrics có last_model request-local; _post cập nhật từng lần thử để phản ánh fallback. Loop thêm event agent_output_error: no_tool_call hoặc invalid_final_answer; cùng trace_id, round, model, status=error. Với validation ghi tổng error_count, tối đa 20 field/type, chỉ tên trường schema và chỉ số list; khóa lạ là <extra>, không log input/msg/ctx hoặc nội dung trả lời/trích dẫn/bản dịch.
- Viết test trước: bảy ca đỏ vì thiếu event/model context. Sau sửa 56 tập trung/423 unit đạt, 0 skip; kiểm final sai ở lượt 1/2/3 dừng ngay, không chạy tool còn lại cùng response, trường lạ root/nested không lọt log, chặn log quá dài, request sau không giữ model cũ. Không đổi schema/prompt/API/UI/kiểm nguồn/retry/trần ba lượt hoặc nạp lỗi vào cache.
- Build/tạo lại backend, ba source hash LF-normalized local/runtime khớp, năm service healthy; health ba kho qua web proxy 200. Bốn ca TestClient trong Docker giữ API/loop/find_entity/PostgreSQL thật, chỉ transport HTTP giả lập; thiếu tool/sai final/fallback sai final 502, hợp lệ 200. Chín HTTP giả lập, 0 Google HTTP, hai lượt/ca, đúng model/lượt/trace/error details. [Báo cáo](agent-output-diagnostics-evaluation.json), [runbook](chat-performance.md#chẩn-đoán-lỗi-đầu-ra-502--bước-1-02122026).
- **Bước tiếp theo:** chờ người dùng đồng ý bước 2 và log thực tế mới để sửa đúng schema/mô tả công cụ/prompt/bộ đọc; hai lỗi Hollow Soldier cũ thiếu dữ liệu nên chưa xác định field sai. Chưa chạy model thật, chưa thực hiện phần UI/retry của các đề xuất trước. Code tự đổi source_revision; không đổi .env/cache version hoặc dữ liệu.


### 02/12/2026 — Bước 7 toàn bộ tám nhóm và khảo sát vị trí

- Người dùng chọn toàn bộ đối tượng tám nhóm. targets lấy 1.211 canonical gốc không parent từ chín bảng (Giáp gồm armor/armor_sets). Thêm collector batch/resume/checkpoint/report và helper duyệt danh sách image_id đã xem; không tự duyệt bằng tên/marker. Chỉ một collector, không approve/import đồng thời.
- Mở parser ảnh bộ giáp trong table.armorset-image-table/span.master-image; alias file first-party giữ đường dẫn sang HTTPS CDN sau khi đối chiếu redirect nguồn. Không mở host mới/HTTP thường hoặc giảm validator. Khảo sát trang một lần cho nhiều candidate; URL cùng byte giữ một ID và nguồn đầu tiên.
- Xem 1.333 ảnh mới qua 28 bảng ảnh, duyệt 1.332/loại một Fist trắng, giữ nguyên sáu approved cũ. 1.204/1.211 đích có ảnh; manifest/DB 1.339 ánh xạ (1.338 approved, một rejected), 1.280 file approved/130.916.662 byte. Bảy ngoại lệ: Fist, Armor Page Template, Fire Link Helm, Sellsword Gauntlets, Sunless Gauntlets, Spears of the Church Sigil, Londor Pale Shade. Không tự sửa dữ liệu/đoán ảnh cho các trường hợp này.
- Import hai lần idempotent; entities/facts/chunks/relations giữ 27.253/27.253/34.676/26.197, 49 CSV nguồn giữ hash. Tăng CHAT_CACHE_VERSION sang answer-images-catalog-v1-20261202, build/nạp lại backend; không flush Redis hoặc đổi phần khác .env.
- 415 unit/11 integration PostgreSQL+Redis, web 13 test/build đạt. Runtime API/agent loop/tools/DB/Redis/file thật với transport model giả lập kiểm 16 ca/10 alias; tám nhóm chín ảnh trong ba lượt, nguồn bị loại/khử lặp/câu khu vực/cache miss-hit-bypass đúng. Hit 0 lượt/0 HTTP; tổng 0 Google HTTP, chưa chấm lựa chọn/trả lời/bản dịch nhà cung cấp cũ thật. Không đổi schema chat/kind=entity/nguồn/trần lượt hoặc thêm embedding/model.
- Browser production preview/Docker ở 320/390/768/1440px kiểm 4→9→4, tải bốn ảnh đầu, caption/credit/source, dialog/Escape/Enter/focus, không tràn/lỗi console. HTTP mẫu 12 ảnh đúng byte/hash/MIME/304; rejected/unknown 404. Đo local 30,3–127,8ms, không đại diện Internet/nhà cung cấp cũ. [Báo cáo](image-catalog-evaluation.json), [coverage/quy trình](image-catalog.md).
- Khảo sát chín trang Coal/Shard/khu vực chưa xác minh ảnh chỗ nhặt; bản đồ kouryakubo ngoài host chưa truy cập/kiểm được. Không đưa ảnh phong cảnh vào kind=location/map. **Việc còn lại:** chỉ triển khai ảnh vị trí khi xác minh được nguồn và chốt hợp đồng chunk/section/địa điểm; cần người dùng đồng ý phạm vi tiếp theo. **Không stage/commit/push theo yêu cầu.**


### 02/12/2026 — Bước 6 bộ sáu ảnh nhận diện

- Người dùng cho tiếp tục bước 6, đồng thời đã chỉ dẫn **chỉ commit khi được yêu cầu rõ ràng**. Giữ codex/answer-images và toàn bộ thay đổi trong working tree, không stage/commit/push; bước 7 vẫn cần hỏi trước.
- Dùng collector hiện có, lấy main-image từ đúng trang canonical của Farron Coal, Sage's Coal, Giant's Coal, Profaned Coal và Undead Bone Shard. Xem từng ảnh/title/nguồn rồi mới approve; giữ nguyên file và dòng Estus. Sáu ảnh JPEG 512×512, tổng 166.336 byte. Rights-note giữ giới hạn cũ, approved chỉ xác nhận danh tính/metadata.
- Nhập manifest hai lần giữ sáu dòng entity_images; entities/facts 27.253, chunks 34.676, relations 26.197 không đổi, toàn bộ CSV nguồn khớp hash trước. PostgreSQL giữ metadata, file local qua mount ro; không thêm BLOB, embedding ảnh, sửa truy xuất, công cụ, prompt hoặc UI.
- Tăng riêng CHAT_CACHE_VERSION và tạo lại backend. Kiểm payload cũ dưới khóa phiên bản trước không được đọc ở phiên bản mới; miss/hit/bypass giữ sáu ảnh, hit 0 lượt/0 HTTP; khóa test riêng đã xóa, không flush Redis chung.
- 400 unit/11 integration PostgreSQL+Redis, web 13 test/build đạt. Thêm sáu test asset thật: trước thu có năm ca thiếu ảnh thất bại, sau duyệt tất cả đạt. Runtime 14 ca, sáu alias thật: ảnh đúng ID/source_ids, nhiều chunk cùng ảnh gộp nguồn, citation bị bỏ không góp ảnh, Claymore không nhận ảnh Coal/Shard. Model transport/translation giả lập; sáu đối tượng 3 lượt với final_answer ở lượt 3, không tăng trần/calls mỗi lượt; 0 HTTP Google, không đánh giá chất lượng model thật.
- Browser production preview và Docker ở 320/390/768/1440px đạt, 4→6→4 và phóng to/Escape/Enter/focus về nút mở; metadata từ API smoke, media không chặn mà tải proxy/file thật. Chỉ có bốn request media trước xem thêm; bốn Coal có bốn ảnh, không cần nút xem thêm. Không tràn hoặc lỗi console.
- 5 GET/ảnh qua proxy local đúng byte/hash/MIME, conditional 304, ID lạ 404. Median mỗi file khoảng 24,8–43,2ms khi server/filesystem nóng; không suy ra độ trễ Internet/nhà cung cấp cũ. [Báo cáo](answer-images-six-evaluation.json), [nguồn/duyệt ảnh](../data/media/README.md).
- Bước tiếp theo: **chờ đồng ý bước 7**, mở rộng theo nhóm và khảo sát nguồn ảnh vị trí/bản đồ. Ảnh hiện tại chỉ nhận diện, chưa có bản đồ/vị trí nhặt. Không commit cho đến khi người dùng bảo commit.

### 02/12/2026 — Bước 5 gallery ảnh trong câu trả lời

- Người dùng yêu cầu tiếp tục bước 5 trên codex/answer-images. Web thêm AnswerImage và kiểm images tại ranh giới API: trường vắng thành [], metadata sai bị từ chối; ID/local URL/source_ids/giới hạn theo backend. Không cho Markdown tải ảnh tùy ý.
- MessageList hiển thị AnswerImages dưới phần trả lời, trước Thông số/Nguồn. Giữ màu/khung DS3, ảnh gốc không sửa; 4 ảnh đầu, xem thêm/thu gọn, chú thích/ghi công và link nguồn. Lỗi ảnh giữ chữ/nguồn, không tự gọi lại chat.
- Dùng dialog native thay vì thêm thư viện: focus Đóng, mở bằng Enter/Space/chuột; đóng bằng Escape/nút/bấm nền ngoài và trả focus. Ảnh nhỏ giữ chỗ 160px; sửa sizing sau khi browser phát hiện ảnh tràn chú thích. Lỗi tái mở bằng Enter trong harness do thiếu text của sự kiện CDP; sửa harness, không thêm handler bàn phím trùng hành vi native.
- 13 test web đạt sau hai test mới thất bại trước sửa; 24 payload ảnh sai bị chặn, TypeScript/build đạt. Browser production preview và web Docker ở 4 bề rộng kiểm ảnh thật/metadata/nguồn, không tràn, focus/bàn phím và không lỗi console. Kiểm 4→6→4 bằng ID giả dùng cùng ảnh, cuối bị hỏng; không phải sáu ảnh thật đã thu.
- Web Docker đã build/nạp lại, source hash local/runtime khớp; media qua proxy đúng 17.296 byte/SHA-256 manifest, năm service healthy. Không thay backend/data/cache version/trần 3 lượt và không gọi Google; chất lượng model thật chưa đo. [Báo cáo](chat-gallery-evaluation.json).
- Bước tiếp theo: **chờ người dùng đồng ý bước 6**, thu/duyệt thêm bốn Coal và Undead Bone Shard, kiểm nhiều đối tượng/cache/tải trang. Chưa làm bước 6–7.

### 02/12/2026 — Bước 4 gắn ảnh vào ChatResponse

- Người dùng đồng ý bước 4. Thêm AnswerImage và images mặc định rỗng vào ChatResponse, kiểm URL local đúng image_id, nguồn HTTPS Wikidot, kích thước và source_ids trỏ nguồn hợp lệ/đúng thứ tự, không ảnh trùng. Không đổi final_answer/công cụ/prompt hoặc trần 3 lượt.
- Service ghép ảnh sau check_answer và đánh số nguồn; lookup canonical/parent theo danh tính nguồn, gộp chunk/view cùng ảnh và hợp nhất source_ids. Chỉ metadata approved có file/hash hợp lệ, tối đa 10 ảnh. Không suy ảnh từ tên trong văn bản; thiếu/hỏng ảnh vẫn giữ chữ, lỗi database không bị che.
- Redis serialize/validate metadata bằng schema; cache hit giữ ảnh và 0 lượt/0 HTTP, không query ảnh lại. Payload cũ thiếu images tương thích; URL/source_ids hỏng làm miss. Dữ liệu ảnh/DB không đổi bước này; source_revision mới tự tách khóa cache, khi thay dữ liệu vẫn phải tăng CHAT_CACHE_VERSION.
- 394 unit/10 integration đạt. Smoke image Docker thật + DB/Redis/file thật, call_agent giả lập và chặn generator._post: miss 2 lượt/0 HTTP Google, hit 0/0 giữ ảnh, bypass tạo mới; file ảnh 200. Khóa test riêng đã xóa; không đo chất lượng Google/bản dịch từ fixture. Kiểm đột biến source_ids bị test bắt và khôi phục nguyên byte.
- Backend đã build/nạp lại, local/runtime hash khớp, API/schema/proxy/file và năm dịch vụ healthy. [Báo cáo](chat-images-evaluation.json).
- Bước tiếp theo: **chờ đồng ý bước 5**, thêm parser/types và gallery trong giao diện. Chưa sửa frontend hoặc gọi nhà cung cấp cũ thật trong bước 4.

### 02/12/2026 — Bước 3 lưu và phục vụ ảnh local

- Người dùng đồng ý bước 3. Migration c6f2b9a4d831 tạo entity_images với FK/index/checks; collector/importer dùng chung validator, import một transaction, chỉ cho cập nhật caption/credit/rights_note/review_status và không xóa ảnh vắng trong manifest. Có lookup canonical/parent, chặn chu kỳ; không sửa truy xuất RAG hoặc prompt.
- GET /api/media/{image_id} qua API → service → storage chỉ trả ảnh approved có path/hash/byte đúng. Response có MIME, nosniff, inline, ETag và private max-age=600 must-revalidate; 304 vẫn kiểm DB/file, miss 404/no-store, ID sai 422. Không fetch nguồn hoặc cần Pillow trong request.
- Đã import thật hai lần giữ đúng một dòng Estus Shard; bốn bảng game giữ số dòng cũ. Tăng riêng CHAT_CACHE_VERSION trong cấu hình local và kiểm các giá trị còn lại không đổi; không ghi bí mật vào lịch sử. Build/nạp lại backend với media mount read-only, giữ web/storage.
- 366 unit/9 integration đạt; thử upgrade/downgrade trong schema test riêng và rollback. Kiểm đột biến bộ lọc approved bị test bắt, khôi phục nguyên byte. API thật qua backend/proxy đúng 200/304/404/422/hash; code local/runtime khớp. [Báo cáo](media-storage-evaluation.json).
- Bước tiếp theo: **chờ đồng ý bước 4**, bổ sung images vào ChatResponse theo nguồn đã kiểm. Chưa gắn ảnh vào chat hoặc làm gallery, không gọi nhà cung cấp cũ trong bước 3.

### 02/12/2026 — Bước 2 thu và duyệt Estus Shard

- Người dùng đã đồng ý bước 2. Giữ nhánh `codex/answer-images`; collector Python chạy offline đối với chat, extra media/dev có Pillow 13.0.0, không thêm vào runtime Docker.
- Chỉ lấy main-image trong page-content của trang đã nối entity; người vận hành chọn URL ứng viên, tải pending rồi xem/đối chiếu trước khi approve. URL/DNS/redirect được kiểm, kết nối pin IP và giữ Host/SNI. Manifest atomic, hash/ID ổn định, không ghi qua symlink/junction ra ngoài kho.
- Đã duyệt một JPEG Estus Shard 512×512, 17.296 byte; [ảnh, manifest và lệnh](../data/media/README.md). Giữ nguồn/ghi công/ghi chú quyền riêng, không suy giấy phép ảnh từ giấy phép nội dung wiki. Chạy lại giữ manifest/hash/approved.
- 34 test collector và toàn bộ 332 unit đạt; kiểm đột biến HTTPS bị test bắt và đã khôi phục nguyên byte. Validate-only dataset nguồn đạt 27.253 entities/facts, 34.676 chunks, 26.197 relations. Không gọi nhà cung cấp cũ/DB hoặc build/restart dịch vụ.
- Bước tiếp theo: **chờ người dùng đồng ý bước 3** rồi làm migration/import ảnh và phục vụ file local. Trường images/gallery thuộc các bước sau, chưa chạy trong chat.

### 02/12/2026 — Bước 1 ảnh trong câu trả lời

- Người dùng yêu cầu tạo nhánh trước khi làm và hỏi sau mỗi bước. Đã tạo `codex/answer-images` từ develop, bảo toàn hash của 8 file có thay đổi sẵn.
- Chốt [hợp đồng ảnh](answer-images.md): manifest riêng, ảnh raster local đã duyệt, nối bằng thực thể/canonical/parent, bổ sung ảnh sau kiểm nguồn; API images và route media sẽ làm ở bước 3–4. Không để model tạo URL ảnh, không thêm lượt nhà cung cấp cũ; giữ trần 3.
- Bộ thử sáu đối tượng dùng items làm thực thể chuẩn, view dùng lại ảnh; ảnh vị trí/bản đồ làm sau. Hợp đồng có 14 ca nghiệm thu, chưa chạy runtime. Đây là hoàn thành thiết kế bước 1, chưa triển khai toàn tính năng.
- Bước tiếp theo: **chờ người dùng đồng ý bước 2**, rồi thu và duyệt ảnh Estus Shard. Không tự chuyển bước dù đã cho phép triển khai cả hướng tính năng.

- Khám phá (02/12/2026) đã thêm 3 câu hỏi vị trí/cách lấy vào mỗi nhóm, giữ toàn bộ câu cũ: 50 câu, trong đó Vật phẩm có bốn Coal, Estus Shard và Undead Bone Shard. Đây là bổ sung nội dung gợi ý; khả năng trả lời đầy đủ từng câu vẫn phụ thuộc bằng chứng và trần 3 lượt hiện có.
- C20 đã triển khai: theo dõi độ ổn định chọn section và lượt 2 trên bộ rộng hơn; A03 còn cần lượt 3. A01 còn lời bình ngoài nguồn ở cả baseline/bản mới, cần xử lý cùng C8; không xem check_case đạt là mọi ý đã được nguồn hỗ trợ.

**Đổi chữ loading (01/12/2026):** người dùng yêu cầu `Đang nhen lửa....` thay dòng cũ. Đã sửa đúng bốn dấu chấm trong MessageList, đồng bộ tài liệu frontend/asset, build và nạp lại web; không đổi logic hoặc hiệu ứng. Không chạy lại browser/unit/backend và không gọi nhà cung cấp cũ cho thay đổi văn bản.

**Chốt giao diện 01/12/2026:** người dùng đã xem bản thử và xác nhận “ổn”; giữ mẫu băng nhận vật phẩm DS3 cho tin nhắn Ashen One. Không thay đổi code thêm sau xác nhận.

Phần C (agent) đã gộp vào `develop` (làm trên nhánh `feature/agent-orchestrator`, nhánh đã xóa sau khi gộp). Cần làm tiếp:
- Nền ba khung đang thử mờ dần cả bốn mép; tải lại web và xem hình thức. Có bản lưu để hoàn tác nếu người dùng yêu cầu.
- Viền khung loading đã đồng bộ với ô nhập; tải lại web để nhận CSS mới.
- Khung câu hỏi kiểu băng nhận vật phẩm DS3 đã được người dùng chấp nhận và giữ làm giao diện hiện tại.
- Hiệu ứng Trích nội dung đã đồng bộ với Nguồn tham khảo; tải lại web để nhận CSS mới.
- Khung Ashen One đã đồng bộ độ trong suốt với khung trả lời; tải lại web để nhận CSS mới.
- Viền hộp nhập đã tách lớp để giống khung trả lời, tránh chồng hoa văn; tải lại web để nhận bản cập nhật.
- Số lượt từng câu đã hiện trên terminal; nếu terminal theo dõi container cũ kết thúc sau khi tạo lại backend, chạy lại `make logs-api`.
- C11 đã chuẩn hóa mã chunk trong câu trả lời mới; tiếp tục đo độ trung thực của nội dung và độ ổn định trên bộ câu hỏi rộng hơn.
- C13 đã đổi khung thành Trích nội dung và dịch toàn bộ nguồn hiển thị sang tiếng Việt trong cùng final_answer. Tải lại web và hỏi câu mới; response cũ không tự có bản dịch. Theo dõi độ đầy đủ bản dịch và latency khi nguồn dài; không gọi lượt thứ 4 để sửa.
- C14 bổ sung đóng/mở cả hai khối bằng tiêu đề; tải lại web để nhận giao diện mới. Citation vẫn tự mở nguồn đang ẩn.
- C15 tự retry lỗi tạm thời trong cùng lượt đã nạp vào backend; xem `event=legacy_llm_retry`/`legacy_llm_fallback` khi có lỗi. Theo dõi HTTP/quota và thời gian thực tế; retry không miễn phí và timeout có thể đã tiêu thụ quota.
- C16 đã đổi nhãn Ashen One và thêm giải thích vai nhân vật chính; hỏi câu mới để nhận cách diễn đạt mới. Khi đo rộng hơn, kiểm tra câu trộn định danh với lore vẫn có nguồn và không nhầm tên trợ lý.
- C17 đã đổi quy ước Fire Keeper dùng “người” trong bản dịch mới. Câu cũ không tự dịch lại; theo dõi các lời thoại khác khi hỏi tiếp, không tăng trần 3 lượt để sửa dịch.
- Q01/Q02 đã đạt trong bộ đo C9; chạy lại cùng các ca nhiều bước khi chỉnh prompt/công cụ. Giữ trần 3 lượt.
- C9: đo rộng hơn tỷ lệ kết thúc ở lượt 2; A03 đã đạt vòng cuối nhưng cần kiểm tra độ ổn định. Kiểm tra cả độ trung thực và ký hiệu trích dẫn, không chỉ số lượt.
- Phân loại "Rosaria ở đâu?" (từng trả thiếu bằng chứng) theo ba bước ở mục C8.
- Chạy `make evaluate-chat` cả 42 câu (khoảng 110 request), thêm `JUDGE=1` khi muốn đo độ trung thực; chỉnh prompt/mô tả công cụ theo câu sai.
- C26 (tên không có bản ghi riêng).
- Cache đáp án Redis đã triển khai (C18/C19): theo dõi hit/miss, độ trễ từng bước và số HTTP transport; tăng CHAT_CACHE_VERSION khi thay dữ liệu, dùng use_cache=false khi đo chất lượng. Giới hạn tốc độ/quota chưa triển khai; X-Visitor-Id do client gửi không đủ làm ranh giới chống lạm dụng.
- Kiến trúc K2–K4. Web có thể hiện `steps` để người dùng thấy agent đã tra gì.

Cây nhánh theo import nằm trong [code-guide.md](code-guide.md#chat); lệnh chạy trong [README](../README.md).

## 03/12/2026 — Fire Keeper tự xưng tôi và ảnh toàn bộ nhóm còn lại

**Yêu cầu.** Đổi tự xưng ta thành tôi. Lấy ảnh ngoài tám ô; sau câu hỏi làm rõ, người dùng chọn toàn bộ nhóm còn lại, không chỉ năm nhóm ví dụ. Giữ nhánh codex/answer-images, không commit khi chưa được yêu cầu.

**Thực hiện.** Prompt và SourceTranslation.text_vi hướng dẫn I/me→tôi, my/mine→của tôi, vẫn thee/thy→người/của người cho answer/text_vi mới. Không thay text/quote Anh hoặc thay từ toàn cục. Collector mặc định phủ 24 bảng gốc; 371 đích thêm trong 15 bảng dùng ảnh main-image hoặc đúng bố cục nguồn khu vực/infobox/icon/hàng ending. Chỉ nâng redirect HTTP đúng host trang thành request HTTPS; giữ các ràng buộc DNS/host/size/hash/quyền duyệt. Không thêm router, tool/model/embedding ảnh, không tăng ba lượt.

**Dữ liệu.** Thu 391 ánh xạ, xem tám sheet và duyệt ID tường minh cho 246/371 đích. Covenant rank dùng huy hiệu covenant, ending là biểu tượng minh hoạ từ đúng hàng nguồn. 125 đích mới thiếu ảnh được liệt kê, giữ nguyên bảy ngoại lệ cũ. Tổng 1.450/1.582 đích có ảnh, manifest/DB 1.730 dòng gồm 1.729 approved/một rejected. 1.612 file riêng/297.412.112 byte. Bốn bảng kiến thức, 49 CSV và 1.339 ánh xạ trước giữ nguyên; không reindex.

**Kiểm chứng.** Test đỏ trước sửa ở các capability mới; bản cuối 455 unit/11 integration không skip. Import hai lần không trùng. 24 ca Docker API/loop/tools/DB/Redis/media thật và HTTP model giả kiểm source_ids, đúng hash/304, khử lặp/citation bị loại, thiếu ảnh giữ chữ, tối đa ba lượt/10 ảnh và hit 0/0. Payload model chứa quy ước Fire Keeper, nguồn Anh còn nguyên. Fixture đầu cắt quote giữa từ nên bị validator loại đúng; sửa fixture lấy từ trọn, không đổi kiểm nguồn. Một wrapper in log gặp encoding cp1252, đã dùng JSON ASCII, không ảnh hưởng app. Browser Docker 1440/390px 4→10→4/phóng to/focus/không tràn/lỗi console đạt; không sửa UI hoặc chạy lại web unit/build. 0 Google HTTP nên không suy chất lượng dịch/model thật hoặc latency từ mock.

**Triển khai.** CHAT_CACHE_VERSION=answer-images-extra-v1-20261203, chỉ thay dòng version; không xóa cache người dùng. Backend build/tạo lại, năm source file local/runtime khớp và năm service healthy. [Báo cáo](extra-image-catalog-evaluation.json), [coverage/ngoại lệ](image-catalog.md).

## Bước tiếp theo — cập nhật 03/12/2026

- Hai yêu cầu hiện tại đã hoàn tất phần quy ước dịch và thu/duyệt toàn bộ nhóm còn lại với danh sách thiếu rõ ràng; hỏi câu mới để nhận version mới, response cũ không tự dịch lại.
- Nếu bổ sung tiếp 125 đích mới/bảy ngoại lệ cũ hoặc vị trí nhặt, cần ảnh nguồn có thể đối chiếu danh tính/địa điểm; không gán ảnh của bản ghi khác hoặc mở host theo suy đoán. Ảnh khu vực hiện là phong cảnh, không phải bản đồ nhặt đồ.
- Theo dõi cách dịch Fire Keeper trong câu hỏi thật, chỉ đo nhà cung cấp cũ khi có hạn mức và báo riêng số lượt/HTTP; giữ trần ba lượt, không có lượt sửa dịch riêng.
- Bước 2 xử lý đầu ra 502 vẫn chờ người dùng đồng ý và log mới; không tự mở rộng nhiệm vụ hiện tại. Chưa stage/commit/push.

## 03/12/2026 — Commit và gộp vào develop theo yêu cầu

Người dùng đã cho phép commit và merge, thay thế yêu cầu giữ uncommitted trước đó. Đã tách bảy commit theo nội dung và fast-forward develop 22811ac→1f0d5c7, gồm đủ năm commit ảnh trước đó và bảy commit mới; không xung đột, giữ nhánh tính năng, chưa push. Rà soát trước merge sửa test phụ thuộc CSV đang ignore bằng snapshot versioned của đủ 1.582 khóa; vẫn kiểm nguồn thực khi hiện diện, không skip/hạ coverage. 455 unit/11 integration/13 web và build đạt, mutation phát hiện sai hàng ending, snapshot không CSV bảy test đạt. Hash 49 CSV và file của 1.730 ánh xạ giữ đúng sau merge, tree hai nhánh khớp. Tạo commit tài liệu cuối trên develop để ghi kết quả. [Bằng chứng Git](commit-merge-evaluation.json).

## Bước tiếp theo — sau merge 03/12/2026

- Yêu cầu commit/gộp đã hoàn tất ở local develop; chưa push remote. Tiếp tục làm trên develop hoặc tạo nhánh mới cho yêu cầu tiếp theo.
- Những giới hạn ảnh (125 đích mới/bảy ngoại lệ cũ, chưa có bản đồ vị trí nhặt) và đánh giá dịch/model thật giữ nguyên. Bước 2 sửa đầu ra 502 chưa triển khai, vẫn cần yêu cầu và bằng chứng log mới; không tăng trần ba lượt.

## 03/12/2026 — Hiển thị toàn bộ ảnh trong câu trả lời

Người dùng yêu cầu bỏ Xem thêm/Thu gọn, thay bằng hiện tất cả ảnh. Tạo nhánh codex/show-all-answer-images từ develop e5317f5, giữ nguyên lịch sử tư vấn/xóa nhánh đang chưa commit. AnswerImages bỏ state expanded, slice bốn ảnh và button; CSS xóa image-more. Không thêm cấu hình hoặc đổi schema/API/metadata/nguồn/giới hạn 10 ảnh. Giữ lazy loading, lỗi ảnh và dialog/focus hiện có.

Browser red trên Docker cũ: cần 10 thẻ nhưng chỉ có 4. Bản mới 13 web test/0 skip và typecheck/build đạt; production preview/Docker kiểm 320/390/768/1024/1440px, đủ 6/10 thẻ không cần bấm, không toggle/tràn/console; đúng caption/link, phóng to/Escape/Enter/focus, thiếu ảnh không gallery. 0 Google HTTP, chỉ mock response chat từ fixture API trước, file ảnh thật qua proxy. Hai source web local/container hash LF-normalized khớp; web Docker build/tạo lại. Không chạy backend test vì không sửa backend, không đổi cache/version. [Báo cáo](all-answer-images-evaluation.json).

## Bước tiếp theo — sau UI toàn bộ ảnh 03/12/2026

- Yêu cầu hiện toàn bộ ảnh đã hoàn tất trên nhánh codex/show-all-answer-images; tải lại trang để nhận bản web mới. Chưa commit/gộp nhánh mới hoặc push; giữ các commit develop đã có.
- Native lazy loading vẫn hoạt động theo viewport; không còn ràng buộc chỉ tải bốn file ban đầu. Số đo 4→N→4 trong báo cáo cũ là lịch sử, chưa có A/B hiệu năng Internet mới.
- Những giới hạn ảnh/dịch và xử lý đầu ra 502 bước 2 giữ nguyên; chưa đổi API model theo phần tư vấn.

## 03/12/2026 — Gộp nhánh UI và dọn nhánh local

Người dùng yêu cầu gộp các nhánh còn lại vào develop rồi chỉ giữ main/develop. Lưu UI/tài liệu ở 6cf04a7 và lịch sử ở c9d5c6e; fast-forward develop e5317f5→c9d5c6e, không xung đột. Đối chiếu tree/quan hệ tổ tiên rồi xóa codex/show-all-answer-images bằng -d. main giữ nguyên 651475f. 13 web test/0 skip và typecheck/build chạy mới đạt; hai source hash khớp bản đã kiểm browser trước đó. Không chạy lại browser/Backend/Docker/nhà cung cấp cũ.

## Bước tiếp theo — sau dọn nhánh 03/12/2026

- Đã hoàn tất yêu cầu gộp/xóa nhánh local; hiện làm trên develop, chỉ còn main/develop. Chưa push hoặc thay đổi remote.
- Các giới hạn ảnh/dịch và bước 2 xử lý đầu ra 502 giữ nguyên; không mở thêm công việc trong thao tác Git này.

## 03/12/2026 — Màn vào trước chat và hiệu ứng thắp lửa

Đổi quyết định cũ “không thêm màn hình đăng nhập”: người dùng muốn màn vào giống Index-Beast, cho làm trên nhánh `feature/login-bonfire` để bỏ được nếu không ưng. Đăng nhập thật (user, OAuth, cookie, lịch sử theo người) để sau; nút Google/Discord hiện nhưng khóa. Hiệu ứng thắp lửa chỉ chạy trong khung chat, sau Dùng thử, một lần mỗi phiên; nhịp lấy từ cảnh game thật thay cho chớp sáng trắng ở bản demo đầu. Video nền là trailer DS3 do người dùng cung cấp file vì YouTube giới hạn tuổi, không nhúng được; chưa có file thì dùng ảnh Firelink Shrine. Không tách gói riêng cho màn vào vì đây là màn đầu tiên hiện ra. Chi tiết [frontend.md](frontend.md#màn-vào--03122026). Cập nhật cùng ngày: người dùng bỏ hẳn hiệu ứng thắp lửa (xóa `BonfireLit.tsx`, `bonfire.css`); khung video đổi sang đúng 16:9, `object-fit: contain` để hiện đủ khung hình. Tiếng: có lúc bỏ nút để luôn mở tiếng, sau đó người dùng muốn có lại nút bật/tắt; mặc định vẫn có tiếng. Thêm phụ đề tiếng Anh gốc cho lời Fire Keeper (WebVTT); mốc thời gian lấy từ whisper.cpp nên lệch khoảng nửa giây, một cụm hai từ trước câu “Those who would link the fire” nghe không chắc nên bỏ.

## Bước tiếp theo — sau màn vào 03/12/2026

- Đang ở nhánh `feature/login-bonfire`, chưa commit. Người dùng duyệt giao diện; không ưng thì xóa nhánh.
- Video đã có, mặc định có tiếng, có nút loa để tắt/bật. Chính sách tự phát của trình duyệt có thể chặn tiếng tới thao tác đầu tiên; trang tự mở tiếng ngay lúc đó. Hai file video ~36 MB giữ trên máy (`.gitignore`), chỉ commit README nguồn/lệnh tạo lại; máy khác cần tạo lại video theo README.

## 03/12/2026 — Đăng nhập thật: bảng tài khoản có vai trò

Người dùng chọn thứ tự: (1) đăng nhập thật, có vai trò ngay từ đầu; (2) giới hạn số câu theo tài khoản để giữ hạn mức nhà cung cấp cũ free tier (15 request/phút chỉ đủ khoảng một người hỏi 5 câu/phút); (3) trang admin khi đã có người dùng thật. Người dùng đọc code để học nên làm từng bước nhỏ, báo sau mỗi bước.

Bước 1a: migration `e3a7d5c2f108` thêm `users` và `sessions`. Một hệ đăng nhập chung, phân quyền bằng cột `role` (`user`/`admin`, CHECK ở database), không tách hai trang đăng nhập; quyền admin sẽ kiểm ở server, nâng quyền bằng lệnh trên máy chủ chứ không qua web. Nhận ra người dùng bằng (provider, provider_user_id) vì mã này không đổi khi đổi tên; chưa gộp Google và Discord của cùng một người thành một tài khoản (cần thì thêm bảng liên kết sau). Không lưu email vì app không liên lạc với người dùng. Phiên lưu ở PostgreSQL, không ở Redis vì Redis của dự án không ghi đĩa và tự xóa khóa khi đầy (người dùng sẽ bị đăng xuất); cookie giữ chuỗi ngẫu nhiên, bảng chỉ giữ SHA-256 để lộ database không giả được phiên. OAuth sẽ chạy phía server (authorization code, kèm state chống giả mạo) bằng `httpx` có sẵn, không thêm thư viện. Đã chạy upgrade/downgrade/upgrade trên database local, so `models.py` với bảng thật không lệch; 4 integration test ràng buộc và 455 unit test đạt.

## Bước tiếp theo — sau bước 1a đăng nhập 03/12/2026

- Bước 1b: route `/api/auth/{google,discord}/login|callback`, `/api/auth/me`, `/api/auth/logout`; kết nối database được ghi (kết nối hiện tại của API là chỉ đọc). Người dùng cần tạo OAuth Client ID/Secret của Google và Discord rồi tự đặt vào `.env` (không gửi key qua chat).
- Sau đó 1c (nối màn vào), 2 (giới hạn số câu), 3 (admin). Vẫn trên nhánh `feature/login-bonfire`, chưa commit.

## 04/12/2026 — Nền động cả trang cho màn vào

Người dùng gửi GIF 256×256 cảnh Fire Keeper trao lửa cho Ashen One, muốn bản nét làm nền phía sau màn vào. Tìm được bản gốc là hình nền Wallpaper Engine “Fire Keeper's Blessing” (Steam Workshop `1730392576`); Steam không tải được trực tiếp nên lấy bản xem trước 1920×1080, 10 giây lặp, từ wallpaperengine.space. Đặt làm video nền cố định cả trang, không tiếng, lớp tối phủ lên; giữ trailer ở cột phải vì người dùng chỉ yêu cầu thêm nền. Nén còn 0,8 MB (WebM) và 1,6 MB (MP4), giữ ngoài git như video trailer; poster JPG 120 KB đi cùng. Chi tiết [frontend.md](frontend.md#màn-vào--03122026).

## Bước tiếp theo — sau nền động màn vào 04/12/2026

- Menu đặt trên áo choàng Fire Keeper, ngang hàng bàn tay sáng (`calc(34vw - 4cm)`, `calc(57% - 2cm)`: người dùng chọn bằng ảnh chụp rồi yêu cầu lùi trái 4cm, nâng 2cm), trailer đặc, mép mờ rộng trộn vào nền, giữa thân Ashen One, rộng 44vw. Nền giờ là ảnh tĩnh + canvas (`LoginBackdrop.tsx`); người dùng duyệt độ dày đốm lửa, nhịp thở ánh sáng (4 giây) và độ tối lớp phủ. Chưa commit.
- Bước 1b đăng nhập (OAuth Google/Discord) vẫn chờ người dùng tạo Client ID/Secret.

Cập nhật cùng ngày: người dùng không thấy nền động. Nguyên nhân: lớp phủ tối 45–78% cả trang và bản 1080p gần như tĩnh ở bàn tay, trong khi GIF họ gửi nhấp nháy mạnh ở đó. Đã giảm lớp phủ (chỉ tối sau cột menu) và thêm đốm sáng nhấp nháy vào video bằng ffmpeg. Ở màn rộng trailer vẫn che bàn tay; người dùng chọn thu nhỏ trailer xuống góc dưới phải (màn hẹp: nằm dưới menu). Sau đó người dùng thấy cả khung nền trôi (bản gốc là scene có parallax) và chỉ cần hiệu ứng như GIF: dựng lại thành ảnh tĩnh + đốm lửa/nến tách từ video bằng mặt nạ màu + đốm sáng nhấp nháy ở tay; không dùng ảnh tĩnh kèm hiệu ứng vẽ bằng canvas vì phải tính lại vị trí bàn tay theo `object-fit: cover` ở mọi khổ màn.

Cập nhật tiếp: người dùng muốn đốm lửa và ánh sáng trắng chuyển động mượt, đều, thêm đốm lửa li ti. Video ghép không đạt vì đốm lửa tách bằng mặt nạ màu bật/tắt theo ngưỡng (lóe đột ngột) và chỉ 30 khung/giây. Đổi sang ảnh tĩnh + canvas vẽ trên trình duyệt (đảo lại lựa chọn ở trên): vị trí bàn tay tính theo cùng khung cover với ảnh, một công thức cho mọi khổ màn. Chuyển động là hàm của thời gian (tàn lửa vận tốc đều, đốm li ti sin chậm, ánh sáng thở chu kỳ 4 giây) nên đều và không phụ thuộc tốc độ khung; bỏ hai file `login-bg.webm/mp4`. Đo 144 khung/giây ở 1600×900, không lỗi console.

Cập nhật tiếp: người dùng hỏi trailer góc có trong suốt được không; chọn `mix-blend-mode: screen` (phần đen biến mất, phụ đề trắng vẫn rõ) thay vì `opacity` (làm nhạt cả phụ đề và nút loa). Sau khi hòa vào nền, phóng trailer lên `clamp(300px, 30vw, 560px)`, phụ đề 14px; giữ góc dưới phải vì đó là vùng tối nhất tranh, không che bàn tay sáng.

Cập nhật tiếp: với screen, phần tối xám xanh của trailer vẫn sáng hơn tranh nên lộ khối chữ nhật. Tăng tương phản trên video (vùng gần đen về đen thì trong suốt hẳn) và mở rộng mép mờ, thay vì đổi sang opacity; cỡ `clamp(320px, 34vw, 640px)`, lùi 1,5vw. Kiểm 1600×900 và 1280×720: không còn thấy cạnh khung, không che bàn tay.

Cập nhật tiếp: người dùng muốn trailer ở giữa thân Ashen One và to hơn. Đặt tâm theo toạ độ thân trên ảnh nền cover (75vw, 51%), rộng `clamp(360px, 44vw, 900px)`; mép trái gần bàn tay nhưng nằm trong dải mờ nên bàn tay sáng vẫn rõ. Màn hẹp giữ trailer dưới menu.

Cập nhật tiếp: người dùng muốn menu ra giữa thân Fire Keeper. Đặt menu cố định theo toạ độ tâm áo choàng trên ảnh nền cover (31vw, 57%); 34vw thử trước thì chữ “sắp có” đè cánh tay bà đang đưa ra. Lớp tối đổi thành quầng elip sau menu thay cho dải tối bên trái (dải trái giờ phủ vùng trống). Màn hẹp giữ bố cục dọc.

Cập nhật tiếp: menu ở 31vw/57% vẫn quá gần bàn tay sáng; dời lên tay trái Fire Keeper đặt trước ngực (29vw, 42%), quầng tối theo cùng tâm.

Cập nhật tiếp: 42% quá cao; hạ menu xuống 57% cho ngang hàng ánh sáng trắng, giữ 29vw.

Cập nhật tiếp: người dùng gửi ảnh cắt chỉ vị trí muốn; dò khớp với ảnh nền ra đúng bản 34vw/57% đầu tiên, nên đặt lại ở đó. Lần dời 31vw → 29vw/42% trước là do tôi tự tránh chữ “sắp có” chạm cánh tay, người dùng không cần.

Cập nhật tiếp: người dùng muốn menu xa ánh sáng trắng khoảng 4cm; dùng thẳng đơn vị `cm` của CSS (`calc(34vw - 4cm)`, 151px) để khớp đúng con số người dùng nói.

Cập nhật tiếp: nâng menu thêm 2cm (`top: calc(57% - 2cm)`), quầng tối cùng tâm.

Cập nhật tiếp: trailer trong suốt quá đà. Screen luôn cộng sáng tranh phía sau, nên thay vì bỏ blend (sẽ lộ khung chữ nhật), làm tối tranh ngay sau trailer bằng quầng elip trong `.login-page::before` và tăng sáng video (`brightness(1.1)`): giữa khung đậm như video thường, mép vẫn tan vào nền.

Cập nhật tiếp: người dùng muốn trailer đậm khoảng 75%. Blend screen không cho độ đậm cố định (phụ thuộc độ sáng tranh từng chỗ), nên đổi sang `opacity: .75` trên video, bỏ screen, filter và quầng tối; mask mép mờ giữ nguyên nên vẫn không lộ khung.

Cập nhật tiếp: người dùng muốn trailer đậm 90% và không cần tránh che bàn tay sáng nữa; `opacity: .9`.

Cập nhật tiếp: người dùng muốn trailer đậm 100%; bỏ `opacity`, giữ mask mép mờ.

Cập nhật tiếp: người dùng nghĩ lại, không muốn video hòa vào nền; bỏ mask mép mờ, trailer là khung đặc cạnh rõ.

Cập nhật tiếp: người dùng muốn khung vẫn mờ dần nhưng video không lẫn vào nền; đặt lại mask với dải hẹp 8% ngang, 10% dọc.

Cập nhật tiếp: người dùng đổi ý, muốn trailer trộn với nền; trở lại mép mờ rộng 20%/22%/12%, video đặc 100%.

Cập nhật tiếp: trailer to thêm 40% (61,6vw, tối đa 1260px), được phép che bàn tay sáng; neo mép phải thay vì tâm 75vw để không tràn màn.

Cập nhật tiếp: người dùng thấy để bàn tay sáng hiện vẫn hay hơn; trailer trả về 44vw, tâm 75vw/51%.

## 04/12/2026 — Gộp login-bonfire vào develop

Theo yêu cầu người dùng, lưu phần đang làm trên `feature/login-bonfire` thành các commit: `472eb02` (schema tài khoản/phiên, integration test, tài liệu dữ liệu), `a5539a5` (màn vào, nền canvas, Dùng thử, tài liệu), `c711167` (các bản ghi tư vấn có sẵn). Gộp fast-forward `develop` từ `1599ccf` đến `c711167`, không xung đột. Giữ nhánh tính năng local, chưa push. Hai video trailer vẫn bị ignore và còn trên máy; Git giữ ảnh nền, phụ đề và README tạo lại video.

455 unit backend, 4 integration mới trên PostgreSQL 18.6 tạm, 13 test web/build đạt. Migration upgrade/downgrade/upgrade đạt. So sánh schema hiện tại và metadata develop trên schema nền xác nhận `alembic check` chỉ lệch index cũ `ix_chunks_text_fts`, không do users/sessions. Thử bỏ CHECK role trên database tạm khiến test từ chối role sai thất bại đúng dự kiến; khôi phục CHECK rồi 4 test đạt lại. Browser production preview kiểm màn vào, Dùng thử, reload giữ chat; không lỗi/cảnh báo console. Không gọi nhà cung cấp cũ hoặc thay database ứng dụng.

## Bước tiếp theo — sau gộp login-bonfire 04/12/2026

- Tiếp tục trên `develop`; OAuth Google/Discord (1b), nối UI (1c), giới hạn câu hỏi (2) và admin (3) vẫn chưa triển khai. Cần OAuth Client ID/Secret trong `.env` khi làm bước 1b.
- Chưa push; chỉ đẩy GitHub khi người dùng yêu cầu. Nhánh `feature/login-bonfire` vẫn giữ local.
- Lệch metadata của index `ix_chunks_text_fts` có sẵn, cần xử lý trong công việc riêng nếu muốn `alembic check` đạt; không xóa index tra cứu trong thao tác gộp.

## 04/12/2026 — Thay nhà cung cấp cũ bằng OpenAI Responses, giữ nguyên prompt

Người dùng yêu cầu chuyển provider và cung cấp key để tự lưu vào .env; không sửa prompt. Thực hiện trên codex/openai-provider từ develop e000c8c, giữ các thay đổi lịch sử có sẵn, không commit/push. OpenAI Responses REST dùng httpx có sẵn, model gpt-6-luna, reasoning low, trần output 16.384 mỗi lượt; không model dự phòng nhà cung cấp cũ. Đây là trần, không phải token mặc định phải tiêu thụ. Bảng chi phí theo ngày trong tư vấn vẫn là giả định token, không được biến thành cam kết giá mỗi câu.

Giữ prompt agent/judge nguyên SHA-256 và cả 27 Field descriptions/bảy Tool descriptions nguyên nội dung. Chỉ đổi schema sang strict JSON Schema và envelope Responses: developer/user input, function_call arguments JSON, call_id/function_call_output và replay reasoning mã hóa. API response, kiểm quote/stat, toàn văn bản dịch, ảnh theo nguồn và cache giữ hợp đồng. Config/vòng lặp giữ cứng ba lượt, lượt cuối chỉ final_answer và không thực thi thêm lookup; final sai dừng ngay.

Một retry HTTP cùng model trong lượt lỗi, tôn trọng Retry-After/retry-after-ms trong deadline; hết credit/auth/config/incomplete không retry. Không còn chạy lại toàn câu trong evaluate-chat. Token usage cộng cả response incomplete; judge offline có measurement context riêng. Log chỉ model/status/counter/field-type đã lọc, không payload/key. Cache key loại secret OpenAI; cấu hình/code mới tách cache provider cũ.

474 unit/29 integration đạt; mutation bỏ guard cuối làm test đỏ, khôi phục đạt. Chín ca Docker có PostgreSQL/Redis/media thật và OpenAI HTTP giả đạt (15 HTTP giả, 0 thật), kiểm cache hit 0/0, media/hash/ETag, retry/ba lượt/final/lỗi nguồn và incomplete. Một câu thật Estus Shard trả 200 trong hai lượt/hai HTTP, một nguồn/bản dịch/ảnh, không warning; 8.589 input/234 output, cache-write 8.287, cached/reasoning 0, host 8,77 giây. Đây là một mẫu, chưa benchmark so sánh hoặc tải 50 người. Chi tiết [hợp đồng](openai-migration.md), [báo cáo](openai-migration-evaluation.json).

Đã validate Compose CPU/GPU, build và tạo lại backend bản cuối; năm service healthy. Secret lưu riêng trong .env bị ignore, không vào image/diff/tài liệu; không ghi lại key trong lịch sử. Key đã xuất hiện trong chat nên đã khuyên người dùng thay key sau đợt này. Chỉ cấu hình local, không thao tác tài khoản hoặc nạp tiền.

## Bước tiếp theo — sau chuyển OpenAI 04/12/2026

- Backend đã dùng OpenAI; người dùng có thể thử trên web. Khi cần đánh giá rộng, dùng bộ 44 câu và ca nhiều nguồn/dịch dài với use_cache=false, báo dự kiến phí trước; chưa chạy judge thật hoặc load test 50 người.
- Giới hạn input/output động, quota người dùng, hàng chờ, budget ledger và auth/admin chưa triển khai trong thay provider. OAuth vẫn theo kế hoạch trước; không tự mở rộng phạm vi.
- Thay OPENAI_API_KEY riêng trong .env nếu rotate, rồi tạo lại backend; không gửi secret qua chat. Chưa commit/push hoặc gộp nhánh.

## 04/12/2026 — Dọn dấu vết provider trước đây

Theo yêu cầu mới, dọn tên/endpoint/header cũ khỏi code, test, comment web, cấu hình và hướng dẫn local; đổi tên tài liệu thành agent-turns-and-tools.md và sửa liên kết. Tài liệu/báo cáo/phiên cũ dùng nhãn trung tính, giữ số liệu và phân biệt các phép đo lịch sử với OpenAI. Các script/log thử nghiệm thừa được dọn; cache bằng chứng giữ file nhưng đổi nhãn, không viết lại lịch sử commit. Prompt agent/judge giữ nguyên SHA-256, CSV game giữ nguyên.

474 unit backend (26,69 giây), 13 web test và build đạt. Build/nạp lại backend/web; 86 file source backend và 22 file source web trong container khớp host, không còn định danh provider trước đây. Health qua web trả 200, PostgreSQL/Qdrant/Redis ok; không gọi model trong đợt dọn. Báo cáo [kiểm chứng](provider-cleanup-evaluation.json).

## Bước tiếp theo — sau dọn workspace 04/12/2026

Công việc dọn workspace/runtime hiện tại hoàn tất; lịch sử Git và các image/layer Docker cũ không bị viết lại hoặc prune. Chưa commit/push. Bộ 44 câu trả phí, judge thật, tải 50 người và quota/hàng chờ vẫn chưa triển khai hoặc kiểm trong đợt này.

## 04/12/2026 — Chạy lại từ lượt 1 đúng một lần khi thiếu bằng chứng

Người dùng yêu cầu không in đáp án khi thiếu thông tin/nguồn, rồi làm rõ hai lần rằng muốn bắt đầu lại từ lượt 1 đúng một lần. Yêu cầu mới thay trần ba lượt cho toàn câu trong hướng dẫn trước: mỗi agent run vẫn tối đa ba lượt, mỗi câu tối đa hai run, tổng sáu lượt. Cập nhật AGENTS.md/CLAUDE.md local theo yêu cầu này, không sửa prompt hoặc mô tả công cụ, không tự tăng cấu hình vòng lặp lên sáu.

Service bọc hai lần chạy với ToolContext mới và câu hỏi/history/bộ lọc gốc. Status insufficient, không còn nguồn qua kiểm quote hoặc phần chữ trống sau chuẩn hóa kích hoạt một lần bắt đầu lại. Lần hai vẫn thiếu thì trả thông báo cố định với needs_clarification/insufficient_evidence, không nguồn/stats/ảnh hoặc nội dung model bị chặn. Direct/clarify trả ngay; lỗi API/schema/database không khởi động lại. Model vẫn tự chọn công cụ, không thêm router/regex/planner.

Cộng response requests/steps và measurement agent_rounds/token/HTTP của cả hai lần; thêm agent_attempts/agent_restart để quan sát. Cache chỉ nhận đáp án hợp lệ sau cùng; hit 0 lượt/0 HTTP, source revision tự phân vùng phiên bản code mới. Không flush Redis chung hoặc sửa dữ liệu game.

TDD: bảy ca đỏ/bảy ca xanh trước sửa; cuối cùng 493 unit backend (28,12 giây), 13 web test/build đạt. Runtime Docker 13 ca với PostgreSQL/Redis/media/tools/loop/transport thật và HTTP model giả, 39 HTTP giả/0 thật đạt. Kiểm cả sáu lượt, context mới, thiếu nguồn hai lần, quote sai, nội dung rỗng, cache hit, direct/clarify và bốn dạng lỗi không chạy lại. Hai prompt nguyên hash; 86 file source backend và comment type web khớp container, health 200 với ba kho dữ liệu ok.

Kiểm runtime đầu bị chặn vì ba service dữ liệu đang dừng; bật lại các container hiện có, giữ volume và kiểm health thành công. Harness ban đầu nhầm input transport có một item; xác nhận developer + user, sửa phép kiểm trong harness, không sửa app để qua kiểm. Chỉ xóa cache fixture đã tạo theo key riêng. [Hợp đồng](chat-restart.md), [báo cáo](chat-restart-evaluation.json).

## Bước tiếp theo — sau bắt đầu lại một lần 04/12/2026

Chức năng đã triển khai và nạp backend/web; chưa commit/push. Không gọi model thật/judge, chạy bộ trả phí 44 câu, toàn bộ integration, browser hoặc tải 50 người trong thay đổi này. Câu bắt đầu lại có thể dùng thời gian/token của hai lần; không coi giả lập là số đo chất lượng/chi phí/độ trễ thật.

## 04/12/2026 — Lưu vào develop và chỉ giữ hai nhánh local

Theo yêu cầu người dùng, lưu code/config/test/comment vào afdb41c, hướng dẫn/báo cáo/lịch sử vào 65d6af2. Gộp fast-forward develop từ e000c8c đến 65d6af2, không xung đột; xóa codex/openai-provider và feature/login-bonfire bằng git branch -d sau khi kiểm cả hai đã nằm trong develop. Local chỉ còn develop/main, đang ở develop; main giữ nguyên 651475f. Không push hoặc xóa nhánh remote; remote refs vốn chỉ main/develop.

Review và pre-commit: mutation điều kiện dừng bị bốn ca test bắt đúng, khôi phục nguyên byte rồi 16 ca restart đạt. Giữ bằng chứng 493 unit/13 web/build và 13 runtime mock trước đó; không chạy lại toàn bộ trên cùng code. Staged không có secret thật, .env ignore/untracked, prompt không đổi. Một dòng trắng EOF trong bản ghi 2026-12-04-03 có sẵn được bỏ trước commit. Sau gộp, SHA-256 của 54 file bảo vệ (hai prompt, .env, hai hướng dẫn local và 49 CSV game) không đổi. Working tree sạch trước khi ghi kết quả thao tác này.

## Bước tiếp theo — sau dọn nhánh 04/12/2026

Yêu cầu giữ công việc trên develop và chỉ còn develop/main đã hoàn thành. Commit tài liệu cuối ghi kết quả dọn nhánh; chưa push. Khi có yêu cầu mới thì tiếp tục từ develop. Các đánh giá chất lượng/chi phí/tải thật và auth/quota/hàng chờ vẫn theo kế hoạch, chưa được thực hiện thêm trong thao tác Git này.

## 05/12/2026 — Dùng SDK Python chính thức của OpenAI

Người dùng yêu cầu chuyển từ HTTP REST tự viết sang `from openai import OpenAI`. Chọn openai 3.63.0 và HTTPX2 2.16.0 phù hợp Python 3.13.5. Giữ ranh giới generator trả dict/list: gọi Responses qua raw response của SDK rồi kiểm dữ liệu như trước, để reasoning mã hóa/trường mở rộng không bị biến đổi. Không đổi prompt, mô tả công cụ, schema, model Luna/low, trần token, ba lượt/run hay một lần bắt đầu lại khi thiếu bằng chứng.

SDK tắt retry mặc định; _with_retry của dự án tiếp tục giữ deadline và một retry HTTP trong lượt. Cố định base URL, không dùng proxy môi trường hoặc theo redirect; tắt debug payload của logger SDK. Giữ httpx 0.28.1 cho các module khác, chỉ đổi fixture của generator/metrics sang HTTPX2, không bỏ assertion nghiệp vụ.

Build mới chọn OpenTelemetry API 1.46.0 gây lỗi HTTP tại middleware FastAPI 0.162.2 vì chữ ký get_logger đã thay đổi. Đối chiếu local 1.45.2 và container 1.46.0 xác định nguyên nhân; pin 1.45.2 trong requirements, khôi phục ngay container rồi build lại image với pin. Không tắt telemetry hoặc sửa FastAPI để né lỗi. Harness thử đầu cũng có hai giả định sai: trích đoạn cắt giữa từ và context chỉ có một item. Sửa fixture dùng từ nguyên văn và kiểm chính xác developer + user khi restart, không sửa app để qua kiểm.

493 unit trước sửa; bốn test SDK đỏ; sau sửa 497 unit đạt và pip check đạt. Mutation retry SDK=1 bị ba test bắt; đã khôi phục. Runtime 12 ca API/SDK/DB/cache/media thật với 24 HTTP model giả, 0 HTTP OpenAI thật đạt. [Báo cáo](openai-sdk-evaluation.json). Không chạy model thật/judge/evaluate-chat hoặc kiểm tải; không sửa frontend hoặc schema dữ liệu. Chưa commit/push, giữ thay đổi OAuth/tài liệu có sẵn.

## Bước tiếp theo — sau SDK OpenAI 05/12/2026

Image cuối đã build/recreate và kiểm lại 12 ca runtime đạt; health qua web ok, 70 file source/prompt khớp host, kết quả đã lưu. Tiếp tục Google OAuth khi có yêu cầu; credentials local đã chuẩn bị nhưng secret đã chia sẻ trong chat cần thay trước login thật. Quota/admin/hàng chờ, benchmark chất lượng/chi phí/tải thật vẫn chưa triển khai/đo trong thay đổi SDK. Không tự gọi API trả phí hoặc commit/push.

## 05/12/2026 — Gộp SDK vào develop và xóa nhánh

Theo yêu cầu người dùng, commit 8eb10bd lưu SDK/dependency/test/tài liệu kỹ thuật; a5166af lưu kế hoạch OAuth, placeholder .env.example và lịch sử (gồm bổ sung session 04 có sẵn). Kiểm 21 file trước commit không có credential thật; .env vẫn ignore và không tracked. Fast-forward develop 5ac4439→a5166af, không xung đột; kiểm a5166af là ancestor rồi xóa codex/openai-sdk bằng git branch -d. Local chỉ develop/main, main giữ nguyên 651475f. .env/hướng dẫn local/prompt/tools giữ nguyên hash; không push hoặc thao tác nhánh remote.

## Bước tiếp theo — sau gộp SDK 05/12/2026

Công việc đã nằm trên develop; nhánh SDK đã xóa. Commit tài liệu cuối ghi kết quả gộp, không thay code sau bộ kiểm 497 unit/12 runtime mock đã đạt. Chưa push; chưa gọi OpenAI thật trong đợt SDK hoặc Git này. Google OAuth, hạn mức/admin và kiểm tải/chi phí thật vẫn là bước riêng theo kế hoạch.

## 05/12/2026 — Triển khai Google OAuth theo yêu cầu

Thực hiện năm bước đã được người dùng yêu cầu, làm trên codex/google-login từ develop d2e8ad0. Giữ schema users/sessions và migration cũ, không đổi connection READ ONLY cho tra cứu. Dùng Authlib 1.9.11/HTTPX2 và joserfc 1.8.0 để xác thực Authorization Code/OIDC với PKCE S256, RS256/JWKS cố định, issuer/audience/expiry/iat/nonce/sub/azp. Scope không email; chỉ allowlist sub/tên/ảnh, không persist provider tokens. Không giữ DB connection khi chờ Google. Redis lưu state 5 phút, gắn cookie browser và consume nguyên tử; lỗi Redis/DB thì fail closed.

Cookie giữ 32 byte ngẫu nhiên, PostgreSQL chỉ SHA-256, TTL mặc định 7 ngày; tạo cookie sau commit, rotate khi login lại, logout xóa DB/cookie. Origin/callback từ config; localhost HTTP chỉ development, production HTTPS + Secure và __Host- cookie. me đọc role DB, ID trả chuỗi; logout POST Origin/CSRF; không auto-admin. UI đọc phiên server, Discord khóa, reset/hủy chat khi đổi tài khoản/logout; phản hồi kiểm phiên cũ không khôi phục tài khoản sau logout. Quota/admin theo yêu cầu làm sau, guest/API chat giữ nguyên.

555 backend test đạt (546 unit + 9 integration PostgreSQL/Redis thật), 18 web/build, pip check host/container, npm audit production 0 vulnerability. Trình duyệt CUA thay Chrome DevTools MCP không có sẵn, Google giả HTTP/DB thật; login/reload/logout, khách và 390px đạt. Một selector kiểm lại giả định menu luôn đóng đã sửa thao tác theo AX thực tế trên viewport desktop, không sửa app. Test log chạy riêng phát hiện fixture gắn cả handler trực tiếp và root; sửa propagate của fixture cho giống cấu hình app, giữ assertion; toàn bộ sau đó đạt.

Docker lúc đầu tắt, bật lại từ Docker Desktop đã cài, build/recreate backend/web và migration head; 5 service healthy. User xác nhận đã thay secret local chưa gửi chat và Google thật trên Edge login/reload/logout được. Log runtime xác nhận callback303, me200 hai lần, logout204; DB 1 user và 0 phiên hoạt động sau logout, schema không email. Secret scan trên file thay đổi/bundle/log đạt, không in giá trị. Không gọi OpenAI/model/judge hoặc bật Google billing/mua tài nguyên. [Báo cáo và toàn bộ file](google-login.md).

## Bước tiếp theo — sau Google login 05/12/2026

Luồng đăng nhập localhost đã hoàn tất và người dùng xác nhận thật. Chưa commit/push, còn trên codex/google-login. Tiếp theo triển khai hạn mức/usage/admin theo bảng đã chốt khi có yêu cầu; đăng nhập hiện chưa chặn chi phí chat khách. Trước mở Internet cần HTTPS/deploy thực tế và ngân sách/quota/hàng chờ; chưa kiểm tải hoặc production. Không tự gọi API model trả phí.


## 05/12/2026 — Bổ sung Discord OAuth theo yêu cầu

Giữ đăng nhập Google đã hoạt động, mở Discord bằng Authorization Code/PKCE S256 scope identify. Theo tài liệu Discord hiện tại, bắt buộc iss=https://discord.com trước trao đổi code. Redis tách namespace provider, browser-bound/consume nguyên tử; Authlib dùng client_secret_basic rồi users/@me, bỏ email/provider token/role ngoài allowlist. Dùng chung cookie ngẫu nhiên/DB SHA-256/me/logout, upsert theo provider+ID và giữ role; chưa liên kết hai tài khoản. Không đổi models/migration/dependency/RAG/prompt.

User xác nhận secret Discord mới lưu local chưa gửi chat; đợt code không sửa .env. Backend/Compose đọc thêm ba biến, UI bật từng provider độc lập, nhãn Tài khoản chung. User xác nhận Discord thật/login/reload/logout đạt. 575 unit + 13 integration = 588, 19 web/build, browser CUA giả provider/DB thật desktop và 390px; mutation issuer bị test bắt và source khôi phục. Runtime nạp lại backend/web, không gọi OpenAI hoặc mua tài nguyên. [Chi tiết và 34 file](discord-login.md).

## Bước tiếp theo — sau Discord login 05/12/2026

Google và Discord localhost đều đã được người dùng xác nhận thật. Chưa commit/gộp/push, vẫn codex/google-login; lưu Git khi được yêu cầu. Hạn mức/usage/admin/hàng chờ và điều kiện mở Internet là việc tiếp theo theo yêu cầu riêng. Guest chat vẫn mở nên auth chưa chặn chi phí model. Không tự chạy kiểm thử model trả phí.

## 05/12/2026 — Bảng tài khoản từ biểu tượng cài đặt

Theo ảnh và yêu cầu bổ sung của người dùng, đặt bánh răng bên phải tên ở chân sidebar, mở bảng tài khoản phía trên. Giữ palette/type DS3 hiện tại; chỉ hiển thị danh tính/role và đăng nhập hoặc đăng xuất đã hoạt động, không dựng mục admin/quota chưa có chức năng. Tách AccountMenu dùng native details/summary, đóng khi click ngoài/blur/Escape, trả focus khi Escape và giữ vòng Tab mobile trong ChatPage. Không thêm dependency/backend/API hoặc đọc secret.

19 web test và TypeScript/Vite build đạt; CUA kiểm Docker khách + fixture user/admin/tên dài/busy/error, click/keyboard/focus và 390/320px; không tràn. Fixture module ảo ban đầu tạo root React lặp, đã sửa harness sang file tạm Vite thường và kiểm console sạch trước dọn. Web Docker đã nạp lại, 5 service healthy. Không gọi OpenAI; chưa commit/push. [Chi tiết/file](frontend.md#bảng-tài-khoản-từ-nút-cài-đặt--05122026).

## Bước tiếp theo — sau bảng tài khoản 05/12/2026

Giao diện bảng nhỏ từ bánh răng đã hoàn tất. Google/Discord giữ luồng hiện có; quota/usage/trang admin và bảo vệ chi phí chat khách vẫn là công việc riêng chưa triển khai. Chưa commit/gộp/push; không tự chạy API model trả phí.

## 05/12/2026 — Gộp tất cả nhánh vào develop, trừ main

Theo yêu cầu người dùng, fetch origin rồi kiểm tra toàn bộ nhánh local/remote. Chỉ codex/google-login có hai commit chưa nằm trong develop: 3db602d (Google/Discord OAuth và bảng tài khoản), ca2d486 (rút gọn lịch sử). Develop không có commit riêng so với nhánh nguồn nên gộp fast-forward d2e8ad0 → ca2d486, không xung đột. Các nhánh còn lại trừ main đều đã nằm trong develop; giữ nhánh nguồn, không xóa hoặc push nhánh remote. Main local và origin/main cùng giữ 651475f.

Trước gộp, 575 unit backend và 19 test web đạt, TypeScript/Vite build đạt. Review luồng OAuth/phiên, phân tách provider, role, CSRF và UI; mutation đảo điều kiện issuer Discord bị ba test bắt, khôi phục source nguyên byte rồi 77 test auth đạt. Không chạy lại integration hoặc browser; Docker Compose không có service đang chạy. Không gọi OpenAI/model/judge, không thay logic hay thêm quyền admin.

Thay đổi có sẵn trong .env.example được giữ ngoài commit và mang sang develop; SHA-256 của file này và .env không đổi sau gộp. Ghi kết quả trong roadmap và [session](history-session/2026-12-05-02-gop-cac-nhanh-vao-develop.md).

## Bước tiếp theo — sau gộp nhánh 05/12/2026

Tiếp tục từ develop; OAuth, bảng tài khoản và rút gọn lịch sử đã commit/gộp, chưa push. .env.example vẫn có thay đổi local chưa commit của người dùng. Hạn mức/usage/admin/hàng chờ còn theo yêu cầu riêng; trao đổi về Discord ID chưa phải triển khai cấp quyền. Không tự gọi API model trả phí.

## 05/12/2026 — Admin theo Discord ID trong environment

Người dùng báo đã đặt ADMIN_DISCORD_IDS trong .env và xác nhận triển khai quyền admin. Chọn allowlist backend làm nguồn quyền hiệu lực: provider/ID lấy từ DB của phiên đã xác thực, chỉ Discord khớp được admin; Google hoặc ID khác luôn user dù cột role cũ là admin. Không ghi đè role DB, không đổi schema/migration; bỏ ID rồi nạp lại environment thu hồi cả phiên đang mở. Không tự nâng người dùng đầu tiên, không tin role hoặc ID tự khai từ client. Settings kiểm chuỗi ID ASCII uint64, danh sách dấu phẩy, mặc định rỗng không admin; fail closed cả khi dữ liệu cũ có ID trống. [Thiết kế, cấu hình và phạm vi](discord-admin.md).

API dependencies gom get_auth_engine/get_current_user/require_admin; me giữ hợp đồng công khai, loại provider/ID, 401 khách/403 user/503 DB lỗi và no-store. Helper quản trị không thay Origin/CSRF cho thao tác ghi. Không thêm trang/API quản trị, không sửa frontend, quota/usage/khóa chat/hàng chờ vẫn riêng. Sidebar đã dùng role server nên hiển thị Quản trị viên khi tải lại.

TDD cấu hình và allowlist rỗng đỏ trước sửa; kết quả cuối 596 unit + 16 integration PostgreSQL/Redis = 612 đạt. Mutation bỏ ranh giới provider bị test Google bắt, source khôi phục nguyên byte. Docker backend build/recreate, HTTP me thật của tài khoản khớp cấu hình trả admin; guard với DB thật 200 → 403 khi bỏ ID trong tiến trình kiểm, khách 401, phiên tạm đã xóa. Không chạy lại OAuth thật/browser/web build trong đợt admin; web giữ kết quả 19 test/build ở bước gộp cùng phiên. Không sửa .env hoặc prompt, không gọi OpenAI.

## Bước tiếp theo — sau quyền admin Discord 05/12/2026

Tiếp tục từ develop với nền cấp/thu hồi admin theo .env đã hoạt động. Người dùng tải lại trang để thấy role mới; đổi danh sách về sau cần tạo lại backend. Chưa push. Trang/API danh sách tài khoản, quota/usage, khóa chat/thu hồi phiên người khác và log quản trị vẫn là yêu cầu tiếp theo riêng, theo bảng quyền trong oauth-login-plan.md. Không tự gọi API model trả phí.

## 05/12/2026 — Hủy nhánh quản trị và dùng thử theo yêu cầu

Người dùng yêu cầu xóa nhánh hiện tại sau khi tạm hoãn thống kê và muốn bàn lại chức năng admin đơn giản. Đã bỏ hai thay đổi tracked generator/telemetry và bốn file untracked của phần thống kê dở; chuyển về develop cfe78c2 rồi xóa codex/admin-console-guest-trial (đầu nhánh 4492312). Bốn commit riêng của nhánh (kế hoạch, backend trial, web trial, tài liệu) không được gộp develop hoặc push. Giữ nhánh codex/google-login đã có và main.

Runtime lúc đầu còn chạy bản trial nên dừng backend/web trước rollback. Kiểm hai bảng guest_trials/guest_trial_requests đều có 0 dòng ngay trước downgrade f4b8e6d3a209 → e3a7d5c2f108; không cần tạo archive, không xóa dữ liệu người dùng. Users/sessions giữ nguyên. Build/recreate backend/web từ develop; 5 service healthy. HTTP /api/trial và /api/admin/usage 404, auth/me khách 401, auth/config đúng hợp đồng và màn vào không còn nhãn 3 lượt. Hash ba file runtime trọng yếu khớp host develop; .env/main nguyên hash. Không gọi OpenAI hoặc chạy lại bộ test trên source cfe78c2 đã kiểm ở đợt admin; đây là thao tác Git/rollback về code có sẵn.

## Bước tiếp theo — sau xóa nhánh thử nghiệm 05/12/2026

Làm việc từ develop; dùng thử trở về bản không giới hạn ba lượt, quyền admin Discord có sẵn vẫn hoạt động. Nhánh trial/thống kê và phần dở đã hủy, không tiếp tục hoặc khôi phục tự động. Chờ yêu cầu mới về chức năng admin; chưa push. Không gọi API model trả phí nếu chưa có yêu cầu phù hợp.

## 05/12/2026 — Bỏ dùng thử, admin chỉ quản lý tài khoản và quyền chat

Yêu cầu mới thay trial/bảy quyền quản trị cũ: tạo codex/admin-account-access từ develop 1b5fdc3, giữ nguyên ref develop; bỏ nút Dùng thử/bypass sessionStorage và chặn POST /api/chat khi chưa login. Admin chỉ có danh sách tài khoản và khóa/mở chat. Quyền admin vẫn từ provider/Discord ID đã xác thực + ADMIN_DISCORD_IDS; cột role cũ không cấp quyền. [Hợp đồng và toàn bộ kiểm chứng](admin-account-access.md).

Thêm migration b6d9a2f83104 (down e3a7d5c2f108) cho users.chat_blocked mặc định false; login upsert không cập nhật cột này. Mỗi request đọc trạng thái mới từ DB, kiểm trước retrieval/model. Khóa chỉ cấm chat, không cấm login/logout/quản lý; admin tự khóa vẫn mở lại được. Request được cấp phép trước khóa có thể hoàn tất. API admin danh sách 20 hàng/trang, chỉ trường công khai; PUT boolean đích idempotent có Origin/CSRF, ID bigint và body strict, lỗi DB an toàn. Không thống kê, quota, thu hồi phiên hoặc đổi role.

Web giữ nhận diện DS3, menu quản lý chỉ admin; list phân trang, loading/rỗng/lỗi/đang lưu, khóa composer/gợi ý/retry khi blocked. ChatPage giữ mounted khi xem admin để không mất hội thoại, reset khi đổi user/logout. Server là nơi quyết định quyền; gặp chat 401/403 hoặc admin 401/403 thì đọc lại phiên.

615 unit backend, 19 integration PostgreSQL/Redis và 25 web/typecheck/build đạt; mutation điều kiện khóa bị test bắt, source khôi phục. CUA model giả/DB thật kiểm admin/user/khóa/mở/reload/phân trang/rỗng/lỗi/giữ chat/logout, 1280/390/320px. Migration lên/xuống/lên schema riêng giữ users/sessions, sau đó nạp runtime head, build/recreate backend/web, 5 service healthy. HTTP runtime list admin 200, khách 401, user 403, chat khóa 403/mở 200; account/session kiểm tạm đã dọn. Không gọi OpenAI/OAuth thật. .env/main/prompt/RAG và giới hạn lượt giữ nguyên.

## Bước tiếp theo — sau quản lý tài khoản 05/12/2026

Dùng bản local trên codex/admin-account-access: tài khoản Discord admin → bánh răng → Quản lý tài khoản. Hai chức năng đã hoàn tất; develop giữ 1b5fdc3, chưa merge/push. Chờ yêu cầu người dùng trước khi gộp develop hoặc thêm chức năng khác. Bản này không hạn mức tự động; hai provider chưa liên kết, tài khoản là từng provider riêng; chưa kiểm production HTTPS/tải thật. Không tự gọi model trả phí.

## 05/12/2026 — Không khóa chat admin, xác nhận trước khi khóa

Sau khi gộp codex/admin-account-access vào develop (fast-forward 2a463c9, xóa nhánh), người dùng chọn hai đề xuất: admin không tự khóa hoặc khóa admin khác, và cần bước xác nhận khi khóa. Làm trên codex/admin-block-guard. Service đọc hàng đích FOR UPDATE, tính role hiệu lực từ ADMIN_DISCORD_IDS; khóa admin → AdminProtected → 409. Không chặn mở, vì admin có thể đã bị khóa trước bản này. Chọn 409 thay 403 vì client coi 401/403 là mất quyền quản trị. Web ẩn nút ở hàng admin chưa khóa, xác nhận khóa ngay trong hàng (không dùng window.confirm để giữ giao diện DS3). [Chi tiết và kiểm chứng](admin-account-access.md).

## Bước tiếp theo — sau chặn khóa admin 05/12/2026

Bản local đã build lại với codex/admin-block-guard; develop giữ 2a463c9 (chưa push, đi trước origin/develop 17 commit). Chờ người dùng quyết định gộp develop. Các đề xuất còn lại chưa làm: log thao tác quản trị, số câu hỏi theo tài khoản, tìm kiếm/lọc, thu hồi phiên, dọn cột role. Không tự gọi model trả phí.

## 05/12/2026 — Log thao tác admin, đếm câu hỏi, lọc tài khoản, bỏ cột role

Người dùng chọn đề xuất 3, 4, 5, 7 và yêu cầu làm trên nhánh khác develop: codex/admin-audit-usage từ 31a8c21. Log chỉ ghi thay đổi thật để PUT vẫn idempotent; FK SET NULL giữ log khi xóa tài khoản. Đếm câu hỏi theo ngày giờ Việt Nam vì người dùng ở Việt Nam; đếm trong route sau khi body hợp lệ (dependency chạy cả khi body sai), tính cả cache hit/lỗi vì đó là lượt người dùng hỏi; lỗi đếm không chặn chat. Không lưu nội dung câu hỏi, không tính token/chi phí (chưa có yêu cầu). Bỏ users.role vì chưa từng cấp quyền và dễ nhầm; DB local trước migration chỉ có role=user. [Chi tiết và kiểm chứng](admin-account-access.md#log-thao-tác-số-câu-hỏi-lọc-và-bỏ-cột-role--05122026).

## Bước tiếp theo — sau log/số câu hỏi/lọc 05/12/2026

DB local đã ở d4f8a1c6e295, backend/web đã build từ codex/admin-audit-usage; develop giữ 31a8c21 nhưng DB đã migrate, nên chạy code develop cũ với DB này sẽ thiếu bảng/cột như mong đợi của nó (cột role) — gộp nhánh trước khi chạy lại develop, hoặc downgrade về b6d9a2f83104. Chờ người dùng quyết định commit/gộp. Còn lại từ đề xuất: thu hồi phiên (mục 6). Không tự gọi model trả phí.

## 05/12/2026 — Thêm lại chế độ khách cho máy vào bằng IP

Sau khi chat bắt buộc đăng nhập, máy vào bằng IP Wi-Fi/Radmin không chat được vì Google/Discord chỉ nhận redirect `localhost` hoặc tên miền HTTPS. Đã thử: Cloudflare Tunnel (cần tên miền, người dùng chưa có; commit b8a1042 đã xóa khỏi develop) và đăng nhập Discord qua `http://IP` (Discord Portal báo "invalid redirect URI"; bỏ, không commit). Người dùng chọn giữ phần admin và thêm lại khách thay vì quay develop về 1b5fdc3. Chế độ khách bật bằng cờ `GUEST_CHAT_ENABLED` (mặc định tắt) chứ không suy từ địa chỉ IP, vì Host do client gửi và mọi khách như nhau. Tài khoản bị khóa vẫn bị chặn khi đăng nhập, dù có thể đăng xuất để vào như khách; đó là giới hạn đã báo. Không thêm hạn mức cho khách vì người dùng đã bỏ bản dùng thử 3 lượt trước đó. Chi tiết: [admin-account-access.md](admin-account-access.md#chế-độ-khách).

## Bước tiếp theo — sau chế độ khách 05/12/2026

Nhánh codex/guest-chat chờ commit/gộp; backend/web Docker đang chạy code nhánh này với `GUEST_CHAT_ENABLED=true` trong `.env`. Discord Portal cần redirect `http://localhost:25173/api/auth/discord/callback` (Redirects đang trống); nếu đã Reset Secret thì cập nhật `DISCORD_CLIENT_SECRET`. Muốn máy khác đăng nhập bằng tài khoản thì cần tên miền HTTPS (ngrok/Tailscale Funnel/tên miền + tunnel). Trước khi chia sẻ rộng nên có hạn mức cho khách. Còn lại từ đề xuất admin: thu hồi phiên (mục 6). Không tự gọi model trả phí.

## 05/12/2026 — Thiết kế hạn mức khách

Chế độ khách (227b29b, đã gộp develop) cho mọi khách tiêu chung key OpenAI. Người dùng sẽ đưa lên VPS nên thiết kế phải dùng được cả local lẫn VPS. Chọn: nhận diện theo IP với `TRUSTED_PROXY_HOPS` lấy phần tử tính từ **cuối** `X-Forwarded-For` (phần đầu do khách tự gửi được, kế hoạch trước định lấy phần đầu là sai), `CLIENT_IP_HEADER` cho Cloudflare, IPv6 gom /64; `GUEST_CLIENT_KEY=visitor` làm dự phòng nếu Docker Desktop che IP. Ba giới hạn (phút, ngày theo khách, tổng ngày) trong một script Lua để kiểm-và-tăng nguyên tử; tính cả cache hit cho đơn giản, giống `chat_usage`. Redis lỗi thì khách bị 503 (đóng an toàn), tài khoản không ảnh hưởng. Không dùng cookie/fingerprint làm khóa chính vì xóa được. Ngân sách tuyệt đối đặt ở OpenAI Platform. [Thiết kế](guest-quota.md).

## 05/12/2026 — Làm hạn mức khách

Người dùng duyệt thiết kế và nhờ làm. Bước 0 không cần máy khác: log cũ (`decisions` mục log truy cập) và đo lại hôm nay cùng cho thấy Docker Desktop đưa mọi request về `172.20.0.1`, nên `.env` local dùng `GUEST_CLIENT_KEY=visitor`; mã trình duyệt giả được (6 hex do client gửi), nên trần tổng mới là chốt chặn chi phí. Số lượt còn lại trả trong body (`guest_remaining`) thay cho header như thiết kế ban đầu, vì web đọc body sẵn và không cần thêm đường đọc header. Bộ đếm dùng file `storage/redis/rate_limit.py` vốn trống từ commit đầu. [Chi tiết và kiểm chứng](guest-quota.md#kiểm-chứng--05122026).

## Bước tiếp theo — sau hạn mức khách 05/12/2026

Nhánh codex/guest-quota chờ commit/gộp develop; backend/web Docker đang chạy code nhánh này (`GUEST_CHAT_ENABLED=true`, `GUEST_CLIENT_KEY=visitor` trong `.env`). Khi lên VPS: `GUEST_CLIENT_KEY=ip`, `TRUSTED_PROXY_HOPS` theo số lớp proxy (kiểm cột ip trong log), cân nhắc hạ hạn mức hoặc tắt khách khi đã có tên miền HTTPS, đặt budget ở OpenAI Platform. develop đi trước origin 20 commit, chưa push. Còn lại từ đề xuất admin: thu hồi phiên (mục 6). Không tự gọi model trả phí.

## 05/12/2026 — Cấu hình triển khai VPS

Người dùng sẽ đưa lên VPS và nhờ chuẩn bị trước phần cài đặt. Chọn Caddy vì tự lấy/gia hạn chứng chỉ Let's Encrypt, cấu hình ngắn; Caddy vừa phục vụ file tĩnh vừa chuyển `/api` thẳng tới backend, nên chỉ một proxy và `TRUSTED_PROXY_HOPS=1` (Caddy ghi lại X-Forwarded-For, đã kiểm header giả bị bỏ) — thiết kế hạn mức khách trước đó giả định Caddy → web → backend = 2, đã sửa tài liệu. Ghép file `docker-compose.prod.yml` thay vì file compose mới để không lặp cấu hình; image web production đặt tên riêng để thử trên máy không đè image dev. Chuyển dữ liệu bằng pg_dump + snapshot Qdrant thay vì ingest/index lại trên CPU VPS. Đo RAM: Qwen3-Embedding-0.6B float32 trên CPU giữ ~2,4 GB, đỉnh ~3,5 GB, giới hạn 2,5 GB ban đầu chạm trần → 4 GB, nên khuyên VPS 8 GB (4 GB chỉ khi có swap). Không đổi sang bfloat16 để tiết kiệm RAM vì có thể đổi vector truy vấn; muốn thì đo lại bằng `make evaluate` trước. [Chi tiết và kiểm chứng](deploy.md#kiểm-chứng--05122026).

## 06/12/2026 — Caddyfile vào docker-compose.prod.yml

Người dùng muốn cấu hình Caddy nằm trong `.yml`. Đã nói lý do giữ file riêng (phải viết `$$`, dễ đọc hơn, đã kiểm chứng) nhưng người dùng chọn gom. Dùng `configs.content` của Compose (≥ 2.23; VPS có v5.8.1, máy v5.6.0) thay vì caddy-docker-proxy (image bên thứ ba, cấu hình bằng label). Đo: sửa nội dung configs rồi `up -d` thì web **không** được tạo lại (header cũ vẫn trả về); `--force-recreate web` thì có. Nên `make prod-up` thêm bước tạo lại web mỗi lần (Caddy tắt vài giây, chứng chỉ trong volume `caddy_data` nên không xin lại Let's Encrypt). Kiểm lại stack production trên máy 8443 sau khi đổi: header bảo mật, SPA, asset immutable, 308, `/api/health`, `/docs` không lộ, Discord redirect https + cookie `__Host-` đều như 05/12.

## 06/12/2026 — Bỏ ghi chú ở màn đăng nhập

Người dùng muốn bỏ dòng "Đăng nhập Google hoặc Discord không lưu email. Lịch sử trò chuyện hiện chỉ giữ trong bộ nhớ trang." Chỉ xóa đoạn văn và `aria-describedby`; hành vi không lưu email ở backend giữ nguyên (README vẫn ghi). Kiểm: 32 test web, build, browser.

## 06/12/2026 — Caddyfile về lại file riêng

Người dùng xem cách của IndexBeast (Caddyfile là file riêng, chép vào image Caddy lúc build) và chọn quay lại vì phổ biến, dễ đọc: VS Code tô màu được (với extension Caddyfile), viết `$` bình thường. Nội dung `deploy/Caddyfile` giống hệt khối `configs` trước đó. Bỏ `configs` khỏi `docker-compose.prod.yml` và bước `--force-recreate web` trong `make prod-up`: Caddyfile nằm trong image nên đổi file thì `build` tạo image mới và `up -d` tự tạo lại web. Thay mục 06/12 "Caddyfile vào docker-compose.prod.yml".

## 06/12/2026 — Câu chuyện dự án trong Về Ashen Wan

Người dùng muốn hộp thoại Về Ashen Wan nói lý do làm dự án và ghi công Index-Beast (nhóm 4 Hollows, trợ lý RAG Elden Ring mà Ashen Wan học theo). Giữ giọng ngôi thứ nhất của người dùng, chỉ sửa chính tả/câu; "4hollow" viết đúng tên nhóm trong README Index-Beast là "4 Hollows". Liên kết dùng repo người dùng đưa (`vungocquy2468-design/Index-Beast`).

## 06/12/2026 — Bỏ AbortSignal.any/timeout cho iPhone cũ

Người dùng chat từ trình duyệt Messenger trên iPhone gặp `AbortSignal.any is not a function` (API có từ Safari 17.4). Tự viết `timeoutSignal()` bằng `AbortController` + `setTimeout` thay vì polyfill: vài dòng, không phụ thuộc thêm, giữ hành vi cũ (nút Dừng, hết giờ báo `TimeoutError`). Đổi luôn `AbortSignal.timeout` ở auth/admin (Safari 16) để màn đăng nhập không hỏng trên máy cũ hơn. [Chi tiết](frontend.md#lỗi-abortsignalany-is-not-a-function-trên-iphone--06122026).

## Bước tiếp theo — sau cấu hình triển khai 05/12/2026

06/12: **https://ashenwan.io.vn đã chạy.** develop = main = origin ở d1f39d9 (Caddyfile về `deploy/Caddyfile`). VPS vpssieutoc (KVM, 2 vCPU, 7,8 GB, Ubuntu 24.04.1): SSH key, Docker 29.10.1 / Compose v5.8.1, ufw 22/80/443, swap 4 GB, `make` đã cài. Tên miền `ashenwan.io.vn` (Tenten, hết hạn 06/12/2027, tự động gia hạn tắt) có bản ghi A → 157.66.218.59. `.env` soạn ở máy (`.env.vps`, bị Git bỏ qua, người dùng muốn giữ) rồi scp lên, mật khẩu PostgreSQL sinh bằng `openssl rand`. Đã thử ingest + index trên VPS: validate 34.676 chunk khớp, nhưng index CPU ~0,6 vector/giây (~15–18 giờ) nên dừng; `make backup` ở máy (backups/20261206-103453, 224 MB) → scp (sha256 khớp) → `make restore`: 34.676 chunk + 34.676 vector. `make prod-up`: 5 container healthy, chứng chỉ Let's Encrypt, HTTPS 200, HTTP 308, `/api/health` ok, Google/Discord chuyển đúng callback https. Video nền chép riêng lên `web/public/videos/` rồi `make prod-up` (đang phát, có phụ đề). Người dùng báo chạy tốt; log có đăng nhập Google thật và cột ip hiện IP công cộng đã che. 06/12 sau đó: sửa lỗi chat trên iPhone cũ (`AbortSignal.any`) ở nhánh codex/safari-abort, chờ người dùng đồng ý gộp/push rồi `git pull` + `make prod-up` trên VPS. Tiếp: làm eKYC tên miền; xóa phiên tmux `index` và `~/upload/data.tgz` trên VPS nếu muốn. Tùy chọn: tắt SSH bằng mật khẩu, sao lưu định kỳ trên VPS (cron `make backup`), GitHub Actions deploy. Còn lại từ đề xuất admin: thu hồi phiên (mục 6). Không tự gọi model trả phí.

## 07/12/2026 — make backup/restore gọi bash của Git trên Windows

Sau khi cài lại Windows, `make restore` chạy từ PowerShell lỗi `execvpe(/bin/bash) failed`: `bash` trong PATH là bash của WSL (`System32`/`WindowsApps`), đứng trước Git. Không đưa Git `usr/bin` lên đầu PATH vì sẽ che `find`/`sort` của Windows. Makefile chọn `BASH_CMD := /usr/bin/bash` khi `OS=Windows_NT` (recipe chạy trong `sh.exe` của Git nên đường dẫn này là bash của Git); Linux/VPS vẫn dùng `bash`. Máy local: khôi phục backups/20261206-103453 → 34.676 chunk + 34.676 vector, `make dev` chạy.

## Bước tiếp theo — sau cài lại Windows 07/12/2026

Máy local chạy lại: Make 4.4.1 (winget ezwinports.make), Git `usr/bin` ở cuối PATH người dùng, dữ liệu từ backups/20261206-103453. Chưa chạy `make backup` thật sau khi sửa (chỉ kiểm `make restore` tới bước kiểm tra file). Còn lại như mục trước: gộp/push sửa iPhone cũ rồi `git pull` + `make prod-up` trên VPS, eKYC tên miền. Không tự gọi model trả phí.

## 07/12/2026 — get_entity không section phải thấy cả bảng chỉ số

Câu "Pontiff Sulyvahn rơi ra bao nhiêu souls" trả thông báo cần làm rõ sau hai lần chạy (trace `ce678e3cb59b4e35`, 4 request). Dữ liệu có đủ (`bosses_stats`: NG 28.000 souls). Chạy lại công cụ trong container: `get_entity` không section trả 5 chunk đều thuộc `bosses` vì truy vấn xếp theo tên bảng rồi mới LIMIT, Pontiff có 11 section ở `bosses`; `sections=["item_drops"]` chỉ có "Soul of Pontiff Sulyvahn"; `sections=["stats"]` có souls nhưng NG lộn xộn (unit_index đều 0, rồi theo chunk_id).

**Thay đổi.** Theo quy tắc một chunk mỗi nhóm đã có: không/một section thì nhóm theo bảng (bosses, bosses_stats, bosses…); nhiều section giữ nhóm theo section. Khóa sắp trong nhóm thêm `ng` và `variant`. Mô tả `sections` của `get_entity`/`find_entity` nêu souls/HP/poise theo NG ở nhóm `stats`, `item_drops` chỉ là vật phẩm. Không thêm router hay đoán ý; prompt giữ nguyên.

**Đánh đổi.** Với limit 5, thực thể có bảng chỉ số đi kèm nhận 3 chunk mô tả thay vì 5 (mất ví dụ item_drops/moveset ở lượt không chọn section); agent vẫn chọn section cụ thể khi cần.

**Đo.** Unit 648 passed; integration 92 passed, 10 skip; hai test mới (Pontiff) trượt trên code cũ. Hỏi lại một lần qua web: trả 28.000 souls ở NG có nguồn, 3 request, 1 lần chạy. Một lần chạy model không đủ kết luận về số lượt. `make evaluate` không đo `get_entity` nên không chạy; `make evaluate-chat` (44 câu, tốn phí) chưa chạy.

## Bước tiếp theo — sau souls/chỉ số boss 07/12/2026

Nhánh codex/entity-stats chờ người dùng xem và đồng ý gộp vào develop. Nên chạy `make evaluate-chat` (tốn phí, 44 câu) trước khi gộp để chắc không làm hỏng ca khác. Chưa đăng nhập GitHub trên máy mới (cần `gh auth login` để push). Bản sửa Makefile backup/restore (cài lại Windows) nằm chung trong thay đổi chưa commit. Chưa tăng `CHAT_CACHE_VERSION` (dữ liệu không đổi; câu trả lời cũ trong cache vẫn có thể dùng lại). Không tự gọi model trả phí.

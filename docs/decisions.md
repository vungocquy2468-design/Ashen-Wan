# Cấu hình embedding và tìm kiếm vector đã chọn

Triển khai lần đầu **15/11/2026**: đã triển khai và index đủ **34.676 vector**. Backend tìm đoạn văn có nguồn; LLM trả lời, web và bot chưa triển khai.

**Hiện tại — 26/11/2026:** đã bỏ cấu hình build/chạy GPU riêng trong Docker; backend và index bằng Docker dùng CPU. Các số liệu GPU bên dưới là ghi nhận lịch sử, không phải hướng dẫn chạy hiện tại.

## Lựa chọn đang dùng

| Thành phần | Cấu hình |
| --- | --- |
| Model | [Qwen/Qwen3-Embedding-0.6B](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B), Apache 2.0 |
| Revision | `97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3` |
| Vector | 1.024 chiều, chuẩn hóa; collection dùng Cosine |
| Câu hỏi | Instruction tiếng Anh về truy hồi đoạn văn Dark Souls III; text tài liệu không thêm instruction |
| Giới hạn | 2.048 token theo tokenizer Qwen, tính cả instruction; báo lỗi nếu vượt, không cắt âm thầm |
| Batch embedding | 16; batch đọc PostgreSQL/upsert tối đa 64 |
| Collection | `ashen_chunks_qwen3_v1` |
| Thư viện | sentence-transformers 6.3.0, transformers 5.23.0, torch 2.15.0 |
| Python | Giữ đúng 3.13.5 |
| Backend Docker | PyTorch 2.15.0+cpu; embedding trên CPU |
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

API `GET /api/search` chỉ dùng cache model local, nạp một lần trong mỗi process. Inference được tuần tự hóa trong process để hạn chế dùng bộ nhớ đồng thời. API kiểm tra collection, encode query, hỏi Qdrant rồi lấy text hiện tại từ PostgreSQL. Nếu nguồn đổi/xóa, vector lỗi thời bị bỏ qua tới khi index lại.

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

## Bước tiếp theo

Đánh giá trên tập câu hỏi rộng hơn, kết hợp tra tên/thông số chính xác với vector, rồi thêm LLM trả lời có nguồn. Web và bot sử dụng chung backend. Cây nhánh theo import nằm trong [code-guide.md](code-guide.md#vectors); lệnh chạy trong [README — Tạo vector](../README.md#vectors).

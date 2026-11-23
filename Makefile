# Chạy tại gốc dự án. Các tác vụ dùng container, không cần Python/.venv local.
# Chạy từng lệnh theo thứ tự; không dùng make -j cho migration, nhập CSV và index.
# Thứ tự gợi ý: build -> migrate -> validate-data -> ingest -> index -> backend.
# Với GPU: build thêm build-gpu, rồi dùng index-gpu và gpu.

# Gõ make không kèm tên lệnh sẽ hiển thị hướng dẫn.
.DEFAULT_GOAL := help

# Compose gốc dùng CPU; GPU ghép thêm file override cấp GPU và chọn image CUDA.
COMPOSE := docker compose -f docker-compose.yml
GPU := $(COMPOSE) -f docker-compose.gpu.yml

# CURDIR là thư mục đang chạy make. ?= cho phép ghi đè từ dòng lệnh.
# DATA_DIR phải chứa categories_vs1/; CASES_DIR chứa semantic_queries.json.
# Ví dụ: make validate-data DATA_DIR="D:/DuLieu/data"
DATA_DIR ?= $(CURDIR)/data
CASES_DIR ?= $(CURDIR)/backend/tests/fixtures

# Không truyền LIMIT: index toàn bộ. Ví dụ thử nhỏ: make index-gpu LIMIT=100.
# INDEX_ARGS sinh --limit khi LIMIT có giá trị; script kiểm tra số nguyên dương.
LIMIT ?=
INDEX_ARGS = $(if $(LIMIT),--limit "$(LIMIT)")

# Các tên dưới đây là tác vụ, không phải file; luôn chạy dù có file trùng tên.
.PHONY: help config up down stop stop-backend ps logs logs-backend build build-backend build-gpu backend gpu migrate validate-data ingest index index-gpu evaluate evaluate-gpu check-gpu

# Liệt kê lệnh ra terminal; không khởi động hoặc thay đổi container.
help:
	@echo "Run from project root. All tasks use Docker; no local Python required."
	@echo "make config           - Validate CPU and GPU Compose configurations"
	@echo "make up               - Start PostgreSQL, Qdrant and Redis"
	@echo "make build            - Build backend CPU image (alias: build-backend)"
	@echo "make build-gpu        - Build backend NVIDIA CUDA image"
	@echo "make backend          - Build and start backend CPU with storage"
	@echo "make gpu              - Build and start backend GPU with storage"
	@echo "make migrate          - Create/update PostgreSQL tables"
	@echo "make validate-data    - Check CSV files without importing"
	@echo "make ingest           - Import CSV into PostgreSQL"
	@echo "make index            - Index PostgreSQL chunks using CPU"
	@echo "make index-gpu        - Index PostgreSQL chunks using GPU"
	@echo "make index-gpu LIMIT=100 - Try only 100 chunks"
	@echo "make evaluate         - Evaluate the 20 queries using CPU"
	@echo "make evaluate-gpu     - Evaluate the 20 queries using GPU"
	@echo "make check-gpu        - Verify PyTorch CUDA inside a task container"
	@echo "make ps               - Show project containers"
	@echo "make logs             - Follow storage logs (Ctrl+C to exit)"
	@echo "make logs-backend     - Follow API logs (Ctrl+C to exit)"
	@echo "make stop-backend     - Stop API before long GPU tasks"
	@echo "make stop             - Stop project containers, keep data"
	@echo "make down             - Remove project containers/networks, keep volumes"

# Kiểm tra cú pháp/cấu hình của cả CPU và GPU, gồm profile web/bot; chưa chạy dịch vụ.
config:
	$(COMPOSE) --profile app --profile discord config --quiet
	$(GPU) --profile app --profile discord config --quiet

# Chỉ bật PostgreSQL, Qdrant và Redis; --wait chờ healthcheck đạt.
# Chưa bật API, tạo bảng, nhập CSV hoặc tạo vector.
up:
	$(COMPOSE) up -d --wait

# Dừng và gỡ container/network của mọi profile; giữ named volume và thư mục host.
# Không thêm --volumes nếu muốn giữ dữ liệu PostgreSQL/Qdrant.
down:
	$(COMPOSE) --profile app --profile discord down

# Chỉ dừng container, không gỡ chúng và không xóa dữ liệu.
stop:
	$(COMPOSE) --profile app --profile discord stop

# Dừng riêng API để giải phóng model/VRAM trước khi index hoặc evaluate bằng GPU.
# Khi tác vụ xong, dùng make gpu hoặc make backend để bật API trở lại.
stop-backend:
	$(COMPOSE) stop backend

# Xem trạng thái các container dự án đang chạy, không thay đổi dịch vụ.
ps:
	$(COMPOSE) --profile app --profile discord ps

# In 100 dòng gần nhất rồi theo dõi log hạ tầng; Ctrl+C chỉ thoát xem log.
logs:
	$(COMPOSE) logs --tail=100 -f postgres qdrant redis

# Theo dõi log API, gồm request người dùng và lỗi ứng dụng.
logs-backend:
	$(COMPOSE) logs --tail=100 -f backend

# Tên ngắn cho build-backend; không build web/bot vì chưa triển khai chức năng.
build: build-backend

# Build image CPU từ Dockerfile; chưa bật container hoặc nhập dữ liệu.
build-backend:
	$(COMPOSE) build backend

# Build image CUDA riêng; cần trước khi dùng check-gpu, index-gpu hoặc evaluate-gpu.
build-gpu:
	$(GPU) build backend

# up sau dấu : là tác vụ cần hoàn thành trước khi chạy phần lệnh bên dưới.
# Bật hạ tầng, build lại nếu cần và tạo/chạy API CPU; không tự nhập dữ liệu.
backend: up
	$(COMPOSE) up -d --build --wait backend

# Bật hạ tầng và API GPU. Cùng service backend, thay cấu hình CPU nếu đang chạy.
# Cần GPU NVIDIA, driver và Docker được cấu hình hỗ trợ GPU.
gpu: up
	$(GPU) up -d --build --wait backend

# Cần image CPU đã build. Alembic chỉ áp dụng revision chưa chạy, không nạp CSV.
# run --rm xóa container tác vụ khi xong, không xóa volume; -T không cấp terminal TTY.
migrate: up
	$(COMPOSE) run --rm -T backend python -m alembic upgrade head

# Cần image CPU và dataset, không cần kết nối database.
# Mount DATA_DIR vào /data:ro để chỉ đọc; --validate-only kiểm tra mà chưa ghi dữ liệu.
validate-data:
	$(COMPOSE) run --rm -T -v "$(DATA_DIR):/data:ro" backend python -m scripts.ingest --data-dir /data/categories_vs1 --validate-only

# Chạy sau migrate và validate-data. Nhập CSV vào PostgreSQL bằng upsert theo ID.
# Cùng snapshot chạy lại không nhân bản; lỗi trong transaction thì rollback.
# Không sửa CSV nguồn, không tạo vector Qdrant trong lệnh này.
ingest: up
	$(COMPOSE) run --rm -T -v "$(DATA_DIR):/data:ro" backend python -m scripts.ingest --data-dir /data/categories_vs1

# Cần image CPU và dữ liệu đã nhập PostgreSQL; đọc chunks.text, tạo vector vào Qdrant.
# Lần đầu có thể tải model; chunk có nội dung/cấu hình không đổi được bỏ qua.
index: up
	$(COMPOSE) run --rm -T backend python -m scripts.index_vectors $(INDEX_ARGS)

# Như index nhưng dùng image CUDA; cần make build-gpu trước.
# Nên make stop-backend trước nếu API GPU đang giữ VRAM; lệnh này không tự dừng API.
index-gpu: up
	$(GPU) run --rm -T backend python -m scripts.index_vectors $(INDEX_ARGS)

# Cần image CPU, model cache và vector đã index. Đọc bộ câu hỏi từ /cases chỉ đọc.
# Đo Hit@5 và thời gian; không sửa PostgreSQL hoặc Qdrant.
evaluate: up
	$(COMPOSE) run --rm -T -v "$(CASES_DIR):/cases:ro" backend python -m scripts.evaluate --cases /cases/semantic_queries.json

# Đánh giá bằng GPU; cần image CUDA và nên dừng API GPU để tránh giữ hai bản model.
evaluate-gpu: up
	$(GPU) run --rm -T -v "$(CASES_DIR):/cases:ro" backend python -m scripts.evaluate --cases /cases/semantic_queries.json

# Cần image CUDA đã build. Kiểm tra nhận GPU và tính tensor thực trong container.
# Không tải model hoặc ghi database; lỗi nếu CUDA không khả dụng.
check-gpu:
	$(GPU) run --rm -T backend python -c "import torch; assert torch.cuda.is_available(), 'CUDA unavailable'; print(torch.__version__, torch.version.cuda, torch.cuda.get_device_name(0)); x = torch.ones(2, device='cuda'); assert (x + x).tolist() == [2, 2]"

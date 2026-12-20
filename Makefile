# Chạy tại gốc dự án. Nhóm data-* dùng môi trường của bộ tiền xử lý Scraping-ds3.
# Chạy từng lệnh theo thứ tự; không dùng make -j cho migration, nhập CSV và index.
# Máy mới: xem docs/getting-started/installation.md trước khi chọn CSV hoặc backup.

# Gõ make không kèm tên lệnh sẽ hiển thị hướng dẫn.
.DEFAULT_GOAL := help

# Dùng cấu hình Docker CPU cho backend và các dịch vụ lưu trữ.
COMPOSE := docker compose -f docker-compose.yml
COMPOSE_GPU := $(COMPOSE) -f docker-compose.gpu.yml

# CURDIR là thư mục đang chạy make. ?= cho phép ghi đè từ dòng lệnh.
# DATA_DIR phải chứa categories_vs2/; CASES_DIR chứa retrieval_queries.json.
DATA_DIR ?= $(CURDIR)/data
DATASET ?= categories_vs2
# The reviewed catalog belongs to v2. Older snapshots can opt in with a matching catalog.
INGEST_MEDIA ?= $(if $(filter categories_vs2,$(DATASET)),1,0)
MEDIA_ARGS = $(if $(filter 1,$(INGEST_MEDIA)),--media-dir "/media")
SCRAPER_DIR ?= $(abspath $(CURDIR)/../Scraping/Scraping-ds3)
QUALITY_PYTHON ?= $(SCRAPER_DIR)/.venv/$(if $(filter Windows_NT,$(OS)),Scripts/python.exe,bin/python)
QUALITY = TIKTOKEN_CACHE_DIR="$(SCRAPER_DIR)/.cache/tiktoken" "$(QUALITY_PYTHON)" scripts/data_quality.py --data-dir "$(DATA_DIR)"
CASES_DIR ?= $(CURDIR)/backend/tests/fixtures
# Bộ câu cho make evaluate; RETRIEVAL_CASES=retrieval_queries_extended.json để chạy bộ mở rộng.
RETRIEVAL_CASES ?= retrieval_queries.json
CHAT_CASES ?= chat_cases.json
PLAYER_CASES ?= player_cases.json
PLAYER_RUN = MSYS_NO_PATHCONV=1 $(COMPOSE) run --rm -T --no-deps \
    -v "$(CASES_DIR):/cases:ro" -v "$(DATA_DIR)/$(DATASET):/dataset:ro" backend python -m scripts.player_cases \
    --cases /cases/$(PLAYER_CASES) --chunks /dataset/rag_chunks.csv $(if $(GROUP),--group "$(GROUP)") $(if $(ONLY),--only $(ONLY))

# Không truyền LIMIT: index toàn bộ.
# INDEX_ARGS sinh --limit khi LIMIT có giá trị; script kiểm tra số nguyên dương.
LIMIT ?=
INDEX_ARGS = $(if $(LIMIT),--limit "$(LIMIT)")

# Các tên dưới đây là tác vụ, không phải file; luôn chạy dù có file trùng tên.
.PHONY: help config up down clean reset stop stop-backend ps logs logs-backend build build-backend backend migrate validate-data ingest index evaluate evaluate-chat
.PHONY: build-gpu backend-gpu index-gpu check-gpu
.PHONY: dev urls logs-api stop-web logs-web
.PHONY: prod-config prod-model prod-up prod-ps prod-logs prod-down backup restore
.PHONY: data-audit data-clean data-validate
.PHONY: bot-build bot-register bot bot-logs stop-bot
.PHONY: docs-check setup-check model
DOCS_PYTHON ?= $(if $(filter Windows_NT,$(OS)),python,python3)
SETUP_PYTHON ?= $(DOCS_PYTHON)

# Liệt kê lệnh ra terminal; không khởi động hoặc thay đổi container.
help:
	@echo "Run from project root. The data-* tasks use the Scraping-ds3 Python environment."
	@echo "make docs-check       - Check Markdown links and Make targets offline (Python 3.10+, Git)"
	@echo "make setup-check      - Check local setup with CSV or BACKUP=backups/<ts> (Python 3.10+)"
	@echo "make model            - Prepare local embedding model after build, without indexing"
	@echo "make data-audit       - Audit v2 and compare with archived v1 if available"
	@echo "make data-clean       - Build categories_vs2 from the archived v1 source"
	@echo "make data-validate    - Verify lore, sources and ingest checks for v2"
	@echo "make config           - Validate Compose configuration"
	@echo "make up               - Start PostgreSQL, Qdrant and Redis"
	@echo "make build            - Build backend CPU image (alias: build-backend)"
	@echo "make backend          - Build and start backend CPU with storage"
	@echo "make dev              - Start web, backend and storage only; follow API logs"
	@echo "make bot-register     - Register commands in the configured Discord test server"
	@echo "make bot              - Start backend and storage, register commands and start Discord bot"
	@echo "make bot-logs         - Follow Discord bot logs"
	@echo "make stop-bot         - Stop the Discord bot"
	@echo "make urls             - Show addresses of all open ports (incl. LAN/VPN for web)"
	@echo "make logs-api         - Watch API calls: time, visitor IP, request, status, chat question"
	@echo "make stop-web         - Stop web only, keep backend and data"
	@echo "make logs-web         - Follow web logs"
	@echo "make migrate          - Create/update PostgreSQL tables"
	@echo "make validate-data    - Check CSV and optional v2 image catalog without importing"
	@echo "make ingest           - Import CSV and optional v2 image catalog into PostgreSQL"
	@echo "make index            - Index PostgreSQL chunks using CPU"
	@echo "make evaluate         - Evaluate names, variants, facts and semantic retrieval using CPU"
	@echo "make check-player     - Validate player questions against local CSV sources (no chat)"
	@echo "make evaluate-player  - Measure local top-5 search on standalone player questions (no chat)"
	@echo "make evaluate-holdout - Measure local top-5 search on the independent suite (no chat)"
	@echo "make evaluate-chat    - Regression-test /api/chat answers with real OpenAI (uses paid tokens)"
	@echo "make build-gpu        - Build optional NVIDIA GPU image"
	@echo "make check-gpu        - Check CUDA and cached model without database writes"
	@echo "make index-gpu        - Index using GPU (do not run alongside make index)"
	@echo "make backend-gpu      - Build and start API using GPU"
	@echo "make ps               - Show project containers"
	@echo "make logs             - Follow storage logs (Ctrl+C to exit)"
	@echo "make logs-backend     - Follow API logs (Ctrl+C to exit)"
	@echo "make stop-backend     - Stop backend API"
	@echo "make stop             - Stop project containers, keep data"
	@echo "make down             - Remove project containers/networks, keep volumes"
	@echo "make clean            - Remove project containers/networks/service images, keep volumes"
	@echo "make reset            - DELETE project containers/images AND database volumes"
	@echo "make prod-up          - VPS: build, migrate and start production (Caddy HTTPS)"
	@echo "make prod-model       - VPS: download embedding model into ./models once"
	@echo "make prod-ps/prod-logs/prod-down - VPS: status, logs, stop production"
	@echo "make backup           - Back up PostgreSQL and Qdrant into backups/ (keeps 7)"
	@echo "make restore BACKUP=backups/<ts> - OVERWRITE database from a backup"

docs-check:
	@"$(DOCS_PYTHON)" -X utf8 scripts/check_docs.py

setup-check:
	@"$(SETUP_PYTHON)" -X utf8 scripts/check_setup.py --data-dir "$(DATA_DIR)" --dataset "$(DATASET)" --media "$(INGEST_MEDIA)" --backup "$(BACKUP)"

# Kiểm tra cấu hình, gồm profile web/bot; chưa chạy dịch vụ.
config:
	$(COMPOSE) --profile app --profile discord config --quiet
	$(COMPOSE_GPU) --profile app --profile discord config --quiet
	$(COMPOSE_PROD) --profile app --profile discord config --quiet

# Chỉ bật PostgreSQL, Qdrant và Redis; --wait chờ healthcheck đạt.
# Chưa bật API, tạo bảng, nhập CSV hoặc tạo vector.
up:
	$(COMPOSE) up -d --wait postgres qdrant redis

# Dừng và gỡ container/network của mọi profile; giữ named volume và thư mục host.
# Không thêm --volumes nếu muốn giữ dữ liệu PostgreSQL/Qdrant.
down:
	$(COMPOSE) --profile app --profile discord down

# Gỡ container/network và image của các service trong Compose; giữ volume dữ liệu.
# Không xóa CSV, cache model hoặc tài nguyên của dự án khác bằng lệnh prune.
clean:
	$(COMPOSE) --profile app --profile discord down --rmi all

# Xóa vĩnh viễn dữ liệu PostgreSQL, vector/snapshot Qdrant cùng container và image.
# Chỉ xóa volume của dự án Compose; giữ CSV nguồn và cache model trên máy.
reset:
	$(COMPOSE) --profile app --profile discord down --volumes --rmi all

# Chỉ dừng container, không gỡ chúng và không xóa dữ liệu.
stop:
	$(COMPOSE) --profile app --profile discord stop

# Dừng riêng API. Dùng make backend để bật trở lại.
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

# Tên ngắn cho build-backend.
build: build-backend

# Build image CPU từ Dockerfile; chưa bật container hoặc nhập dữ liệu.
build-backend:
	$(COMPOSE) build backend

# Ưu tiên cache khi chuyển máy. Chỉ tải model nếu không nạp được bản local.
model:
	$(COMPOSE) run --rm -T --no-deps backend python -m scripts.prepare_model

# up sau dấu : là tác vụ cần hoàn thành trước khi chạy phần lệnh bên dưới.
# Bật hạ tầng, build lại nếu cần và tạo/chạy API CPU; không tự nhập dữ liệu.
backend: up
	$(COMPOSE) up -d --build --wait backend
	@$(COMPOSE) exec -T backend python -c "from app.config import settings; print('API docs: ' + settings.api_public_url.rstrip('/') + '/docs')"

# Chỉ bật web và API. Bot Discord có lệnh khởi động riêng.
# Ctrl+C chỉ thoát xem log; các container vẫn chạy.
dev: up
	$(COMPOSE) build backend web
	$(COMPOSE) run --rm -T backend python -m alembic upgrade head
	$(COMPOSE) up -d --wait backend web
	@$(MAKE) --no-print-directory urls
	@$(MAKE) --no-print-directory logs-api

bot-build:
	$(COMPOSE) --profile discord build bot

# Kiểm tra trước khi khởi động Docker. Chỉ in tên biến còn thiếu.
bot-register:
	@$(COMPOSE) --profile discord config --environment | awk -F= '\
		BEGIN { n = split("DISCORD_TOKEN DISCORD_CLIENT_ID DISCORD_GUILD_ID DISCORD_BOT_API_KEY", keys, " ") } \
		/^DISCORD_[A-Z_]+=[^[:space:]]/ { present[$$1] = 1 } \
		END { for (i = 1; i <= n; i++) if (!present[keys[i]]) { print "Missing " keys[i] " in .env"; failed = 1 } exit failed }'
	$(COMPOSE) --profile discord build backend bot
	@$(MAKE) --no-print-directory migrate
	$(COMPOSE) up -d --wait backend
	$(COMPOSE) --profile discord run --rm -T --no-deps bot npm run register

bot: bot-register
	$(COMPOSE) --profile discord up -d --wait --no-deps bot

bot-logs:
	$(COMPOSE) --profile discord logs -f bot

stop-bot:
	$(COMPOSE) --profile discord stop bot

# Mỗi lượt API một dòng: giờ, địa chỉ khách, HTTP, trạng thái, thời gian, số lượt agent, câu hỏi.
logs-api:
	@echo API calls - Ctrl+C stops watching, services keep running:
	@$(COMPOSE) logs -f --tail=0 --no-log-prefix backend

# In địa chỉ mọi cổng đang mở; Windows in thêm IP LAN/Radmin khi WEB_BIND=0.0.0.0.
urls:
ifeq ($(OS),Windows_NT)
	@powershell -NoProfile -ExecutionPolicy Bypass -File scripts/urls.ps1
else
	@$(COMPOSE) --profile app --profile discord ps --format "table {{.Service}}\t{{.Ports}}"
endif

stop-web:
	$(COMPOSE) stop web

logs-web:
	$(COMPOSE) logs --tail=100 -f web

# Cần image CPU đã build. Alembic chỉ áp dụng revision chưa chạy, không nạp CSV.
# run --rm xóa container tác vụ khi xong, không xóa volume; -T không cấp terminal TTY.
migrate: up
	$(COMPOSE) run --rm -T backend python -m alembic upgrade head

# Dựng v2 riêng trên máy có Scraping-ds3. Không ghi vào bản nguồn.
data-audit:
	$(QUALITY) audit --raw-dir "$(SCRAPER_DIR)/data/raw"

data-clean:
	$(QUALITY) clean

data-validate:
	$(QUALITY) validate
	$(MAKE) validate-data DATASET=categories_vs2

# Mount DATA_DIR chỉ đọc để kiểm tra bằng image backend.
validate-data:
	MSYS_NO_PATHCONV=1 $(COMPOSE) run --rm -T -v "$(DATA_DIR):/data:ro" backend python -m scripts.ingest --data-dir "/data/$(DATASET)" $(MEDIA_ARGS) --validate-only

# Chạy sau migrate; nhập CSV và danh mục ảnh v2 nếu có, trong cùng transaction.
# Cùng snapshot chạy lại không nhân bản; lỗi trong transaction thì rollback.
# Không sửa CSV nguồn, không tạo vector Qdrant trong lệnh này.
ingest: up
	MSYS_NO_PATHCONV=1 $(COMPOSE) run --rm -T -v "$(DATA_DIR):/data:ro" backend python -m scripts.ingest --data-dir "/data/$(DATASET)" $(MEDIA_ARGS)

# Cần image CPU và dữ liệu đã nhập PostgreSQL; đọc chunks.text, tạo vector vào Qdrant.
# Lần đầu có thể tải model; chunk có nội dung/cấu hình không đổi được bỏ qua.
index: up
	$(COMPOSE) run --rm -T backend python -m scripts.index_vectors $(INDEX_ARGS)

# Cần image CPU, model cache và vector đã index. Đọc bộ câu hỏi từ /cases chỉ đọc.
# Đo điều kiện đạt ở top 5, đúng biến thể/thông số và thời gian; chỉ đọc dữ liệu.
# SEARCH_TOOL=1: chấm công cụ search của agent (full-text + vector, RRF) thay cho pipeline /api/search.
SEARCH_TOOL ?=
evaluate: up
	MSYS_NO_PATHCONV=1 $(COMPOSE) run --rm -T -v "$(CASES_DIR):/cases:ro" backend python -m scripts.evaluate --cases /cases/$(RETRIEVAL_CASES) $(if $(SEARCH_TOOL),--search-tool)

.PHONY: check-player evaluate-player check-holdout evaluate-holdout
check-holdout evaluate-holdout: PLAYER_CASES = holdout_cases.json
check-holdout check-player:
	$(PLAYER_RUN)

evaluate-holdout evaluate-player: up
	$(PLAYER_RUN) --search

# Chạy toàn bộ câu hỏi chat thật sau mỗi lần sửa RAG; gọi OpenAI nên tốn hạn mức.
# Cần make build sau khi sửa code. ONLY="C26 C33" để chạy riêng vài case.
# JUDGE=1: thêm 1 request mỗi câu để OpenAI chấm độ trung thực so với nguồn.
ONLY ?=
JUDGE ?=
evaluate-chat: up
	MSYS_NO_PATHCONV=1 $(COMPOSE) run --rm -T -v "$(CASES_DIR):/cases:ro" backend python -m scripts.evaluate_chat --cases /cases/$(CHAT_CASES) $(if $(ONLY),--only $(ONLY)) $(if $(JUDGE),--judge)

# Hai image riêng, cùng code/cache/collection; không đổi image CPU khi build GPU.
build-gpu:
	$(COMPOSE_GPU) build backend

backend-gpu: up
	$(COMPOSE_GPU) up -d --build --wait backend
	@$(COMPOSE_GPU) exec -T backend python -c "from app.config import settings; print('API docs: ' + settings.api_public_url.rstrip('/') + '/docs')"

# Dừng API trước khi index GPU để dành VRAM; không chạy hai lượt index cùng lúc.
index-gpu: up
	$(COMPOSE_GPU) run --rm -T backend python -m scripts.index_vectors $(INDEX_ARGS)

# Chỉ tính toán thử với cache đã có, không kết nối hoặc ghi database.
check-gpu:
	$(COMPOSE_GPU) run --rm -T --no-deps backend python -m scripts.check_gpu

# --- Production (VPS), xem docs/deployment/deploy.md ---
# Ghép compose production: web thành Caddy (HTTPS, file tĩnh), mọi service tự bật lại, có giới hạn RAM.
COMPOSE_PROD := $(COMPOSE) -f docker-compose.prod.yml
BACKUP ?=

prod-config:
	$(COMPOSE_PROD) --profile app config --quiet

# Tải model embedding vào ./models một lần (backend chỉ đọc cache, không tự tải khi chạy).
prod-model: up
	$(COMPOSE_PROD) build backend
	$(COMPOSE_PROD) run --rm -T backend python -c "from app.rag.embeddings import get_model; get_model(allow_download=True); print('Model ready')"

# Build, migrate rồi bật hoặc cập nhật toàn bộ; chạy lại sau mỗi lần git pull.
prod-up: up
	$(COMPOSE_PROD) --profile app build backend web
	$(COMPOSE_PROD) run --rm -T backend python -m alembic upgrade head
	$(COMPOSE_PROD) --profile app up -d --wait

prod-ps:
	$(COMPOSE_PROD) --profile app ps

# Log API (IP đã che) và log Caddy.
prod-logs:
	$(COMPOSE_PROD) --profile app logs --tail=100 -f backend web

prod-down:
	$(COMPOSE_PROD) --profile app down

# Windows: "bash" trong PATH có thể là bash của WSL (System32/WindowsApps), không thấy Docker/curl của máy.
# Recipe chạy trong sh của Git nên /usr/bin/bash là bash của Git for Windows.
ifeq ($(OS),Windows_NT)
BASH_CMD := /usr/bin/bash
else
BASH_CMD := bash
endif

# Sao lưu PostgreSQL + Qdrant vào backups/<thời điểm>, giữ 7 bản mới nhất.
backup:
	$(BASH_CMD) scripts/backup.sh

# GHI ĐÈ dữ liệu: make restore BACKUP=backups/<thời điểm>.
restore:
	@test -n "$(BACKUP)" || (echo "Usage: make restore BACKUP=backups/<timestamp>" && exit 1)
	$(BASH_CMD) scripts/restore.sh "$(BACKUP)"

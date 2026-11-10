.PHONY: config up down ps logs build

config:
	docker compose --profile app --profile discord config --quiet

# Chỉ chạy PostgreSQL, Qdrant và Redis.
up:
	docker compose up -d --wait

# Giữ dữ liệu trong named volume.
down:
	docker compose --profile app --profile discord down

ps:
	docker compose --profile app --profile discord ps

logs:
	docker compose logs --tail=100 -f postgres qdrant redis

build:
	docker compose --profile app --profile discord build backend web bot

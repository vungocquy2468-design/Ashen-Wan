#!/usr/bin/env bash
# Khôi phục một bản do backup.sh tạo: make restore BACKUP=backups/<thời điểm>.
# GHI ĐÈ dữ liệu PostgreSQL và các collection Qdrant có trong bản sao lưu.
# Dừng backend trước để không ai đọc/ghi giữa chừng; chạy migrate sau nếu code mới hơn bản sao lưu.
set -euo pipefail
cd "$(dirname "$0")/.."

dir="${1:?Usage: scripts/restore.sh backups/<timestamp>}"
[ -f "$dir/postgres.dump" ] || { echo "Missing $dir/postgres.dump" >&2; exit 1; }
compose=(docker compose -f docker-compose.yml)

echo "PostgreSQL <- $dir/postgres.dump"
"${compose[@]}" exec -T postgres sh -c \
  'pg_restore -h 127.0.0.1 -p "$PGPORT" -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner --single-transaction' \
  < "$dir/postgres.dump"

qdrant="http://$("${compose[@]}" port qdrant 16333)"
for file in "$dir"/qdrant-*.snapshot; do
  [ -e "$file" ] || continue
  name=$(basename "$file" .snapshot); name=${name#qdrant-}
  echo "Qdrant $name <- $file"
  # priority=snapshot: thay toàn bộ collection bằng nội dung bản sao lưu.
  curl -fsS -X POST "$qdrant/collections/$name/snapshots/upload?priority=snapshot&wait=true" \
    -F "snapshot=@$file" > /dev/null
done
echo "Done. Bump CHAT_CACHE_VERSION if the data differs from what was cached, then restart backend."

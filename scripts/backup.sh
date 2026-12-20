#!/usr/bin/env bash
# Sao lưu PostgreSQL (pg_dump dạng custom) và mọi collection Qdrant (snapshot) vào backups/<thời điểm>/.
# Chạy ở gốc dự án khi postgres/qdrant đang chạy: make backup. Redis là cache tạm, không sao lưu.
# KEEP=7 (mặc định): chỉ xoay vòng 7 bản có SHA256SUMS.
set -euo pipefail
export LC_ALL=C
cd "$(dirname "$0")/.."

compose=(docker compose -f docker-compose.yml)
keep="${KEEP:-7}"
[[ "$keep" =~ ^[1-9][0-9]*$ ]] || { echo "KEEP must be a positive integer" >&2; exit 1; }
out="backups/$(date +%Y%m%d-%H%M%S)"
mkdir -p backups
mkdir "$out"

echo "PostgreSQL -> $out/postgres.dump"
"${compose[@]}" exec -T postgres sh -c \
  'pg_dump -h 127.0.0.1 -p "$PGPORT" -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc --no-owner' > "$out/postgres.dump"

qdrant="http://$("${compose[@]}" port qdrant 16333)"
collections=$(curl -fsS "$qdrant/collections" | grep -o '"name":"[^"]*"' | cut -d'"' -f4)
for name in $collections; do
  snapshot=$(curl -fsS -X POST "$qdrant/collections/$name/snapshots?wait=true" | grep -o '"name":"[^"]*"' | head -1 | cut -d'"' -f4)
  echo "Qdrant $name -> $out/qdrant-$name.snapshot"
  curl -fsS "$qdrant/collections/$name/snapshots/$snapshot" -o "$out/qdrant-$name.snapshot"
  # Bản trong volume chỉ là bản trung gian; giữ lại sẽ đầy đĩa.
  curl -fsS -X DELETE "$qdrant/collections/$name/snapshots/$snapshot?wait=true" > /dev/null
done

(cd "$out" && sha256sum -b postgres.dump qdrant-*.snapshot > SHA256SUMS.tmp && mv SHA256SUMS.tmp SHA256SUMS)

# Chỉ xoay vòng các bản sao lưu hoàn tất, không động đến reports hoặc thư mục khác.
shopt -s nullglob
completed=()
for dir in backups/[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]-[0-9][0-9][0-9][0-9][0-9][0-9]; do
  if [[ -d "$dir" && ! -L "$dir" && -s "$dir/SHA256SUMS" ]]; then
    completed+=("$dir")
  fi
done
for ((i=0; i<${#completed[@]}-keep; i++)); do
  rm -rf -- "${completed[i]}"
done
du -sh "$out"

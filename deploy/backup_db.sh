#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if [ ! -f ".env.docker" ]; then
  echo "ERROR: No existe .env.docker en $ROOT_DIR."
  exit 1
fi

while IFS= read -r line || [ -n "$line" ]; do
  line="${line%$'\r'}"
  case "$line" in
    ''|\#*) continue ;;
  esac
  if [[ "$line" == *=* ]]; then
    key="${line%%=*}"
    val="${line#*=}"
    key="${key//[[:space:]]/}"
    val="${val#\"}"
    val="${val%\"}"
    export "$key=$val"
  fi
done < .env.docker

BACKUP_DIR="$ROOT_DIR/backups"
mkdir -p "$BACKUP_DIR"

STAMP="$(date +%Y%m%d_%H%M%S)"
DB_NAME="${POSTGRES_DB:-NLAP_db}"
DB_USER="${POSTGRES_USER:-northline}"
DB_FILE="$BACKUP_DIR/nlap_db_${STAMP}.sql.gz"
MEDIA_FILE="$BACKUP_DIR/nlap_media_${STAMP}.tar.gz"

echo "==> Respaldando PostgreSQL (${DB_NAME})..."
docker compose --env-file .env.docker exec -T db \
  pg_dump -U "$DB_USER" -d "$DB_NAME" --no-owner --no-privileges \
  | gzip > "$DB_FILE"

echo "==> Respaldando imágenes / media..."
docker compose --env-file .env.docker exec -T backend \
  tar -czf - -C /app media > "$MEDIA_FILE"

# Conserva únicamente los últimos 14 respaldos
ls -1t "$BACKUP_DIR"/nlap_db_*.sql.gz 2>/dev/null | tail -n +15 | xargs -r rm -f
ls -1t "$BACKUP_DIR"/nlap_media_*.tar.gz 2>/dev/null | tail -n +15 | xargs -r rm -f

echo "Respaldo completado:"
echo "  BD:    $DB_FILE"
echo "  Media: $MEDIA_FILE"

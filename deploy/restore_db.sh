#!/usr/bin/env bash
set -euo pipefail

if [ $# -lt 1 ]; then
  echo "Uso: $0 <ruta/al/respaldo.sql | respaldo.sql.gz>"
  exit 1
fi

BACKUP_PATH="$1"
if [ ! -f "$BACKUP_PATH" ]; then
  echo "ERROR: Archivo no encontrado: $BACKUP_PATH"
  exit 1
fi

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

DB_NAME="${POSTGRES_DB:-NLAP_db}"
DB_USER="${POSTGRES_USER:-northline}"

echo "ATENCIÓN: Esto restaurará '$BACKUP_PATH' sobre la base '$DB_NAME'."
read -r -p "Escribe SI para continuar: " CONFIRM
if [ "$CONFIRM" != "SI" ]; then
  echo "Operación cancelada."
  exit 0
fi

if [[ "$BACKUP_PATH" == *.gz ]]; then
  gunzip -c "$BACKUP_PATH" | docker compose --env-file .env.docker exec -T db psql -U "$DB_USER" -d "$DB_NAME"
else
  docker compose --env-file .env.docker exec -T db psql -U "$DB_USER" -d "$DB_NAME" < "$BACKUP_PATH"
fi

docker compose --env-file .env.docker exec -T backend python manage.py migrate --noinput
echo "Restauración completada exitosamente."

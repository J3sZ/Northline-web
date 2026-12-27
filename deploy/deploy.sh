#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if [ ! -f ".env.docker" ]; then
  echo "ERROR: No existe .env.docker en $ROOT_DIR."
  echo "Ejecuta primero: cp .env.docker.example .env.docker && nano .env.docker"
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

if [[ "${POSTGRES_PASSWORD:-}" == *"CAMBIA_ESTA"* ]] || [[ "${DJANGO_SECRET_KEY:-}" == *"CAMBIA_ESTA"* ]]; then
  echo "ERROR: Aún hay claves de ejemplo en .env.docker (POSTGRES_PASSWORD o DJANGO_SECRET_KEY)."
  echo "Edita .env.docker y coloca contraseñas reales antes de desplegar."
  exit 1
fi

if [ -d ".git" ]; then
  echo "==> Actualizando repositorio..."
  git pull --ff-only
fi

COMPOSE_CMD=(docker compose --env-file .env.docker)
if [ -n "${CLOUDFLARE_TUNNEL_TOKEN:-}" ]; then
  echo "==> Cloudflare Tunnel detectado: activando perfil tunnel..."
  COMPOSE_CMD+=(--profile tunnel)
fi

echo "==> Construyendo e iniciando contenedores..."
"${COMPOSE_CMD[@]}" up -d --build --remove-orphans

echo "==> Esperando que el backend esté saludable..."
for i in $(seq 1 30); do
  if curl -fsS "http://127.0.0.1:${APP_PORT:-8080}/api/health/" >/dev/null 2>&1; then
    echo "OK: Northline Auto Parts activo en http://127.0.0.1:${APP_PORT:-8080}"
    docker compose --env-file .env.docker ps
    exit 0
  fi
  sleep 2
done

echo "AVISO: El servidor tardó más de lo esperado en responder. Revisa los logs:"
echo "  docker compose --env-file .env.docker logs --tail=60 backend web"
exit 1

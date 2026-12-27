#!/bin/sh
set -e

if [ -n "$POSTGRES_HOST" ]; then
  echo "Esperando a PostgreSQL en ${POSTGRES_HOST}:${POSTGRES_PORT:-5432}..."
  python -c "
import os, socket, time
host = os.environ['POSTGRES_HOST']
port = int(os.environ.get('POSTGRES_PORT', '5432'))
for attempt in range(60):
    try:
        with socket.create_connection((host, port), timeout=2):
            break
    except OSError:
        time.sleep(1)
else:
    raise SystemExit('PostgreSQL no respondió a tiempo')
"
fi

echo "Aplicando migraciones de base de datos..."
python manage.py migrate --noinput

if [ "${DJANGO_BOOTSTRAP_BASE:-True}" = "True" ] || [ "${DJANGO_BOOTSTRAP_BASE:-true}" = "true" ]; then
  python manage.py bootstrap_base
fi

if [ "${DJANGO_AUTO_SEED:-False}" = "True" ] || [ "${DJANGO_AUTO_SEED:-false}" = "true" ]; then
  python manage.py seed_northline
fi

echo "Recopilando archivos estáticos..."
python manage.py collectstatic --noinput

echo "Iniciando Gunicorn para Northline Auto Parts..."
exec gunicorn northline_core.wsgi:application \
  --bind 0.0.0.0:8000 \
  --workers "${GUNICORN_WORKERS:-3}" \
  --timeout 120 \
  --access-logfile - \
  --error-logfile -

#!/bin/sh
set -e

if [ -n "$DATABASE_HOST" ]; then
  echo "In attesa del database su ${DATABASE_HOST}:${DATABASE_PORT:-5432}..."
  while ! python -c "import socket,os,sys; s=socket.socket(); s.settimeout(1); sys.exit(0) if s.connect_ex((os.environ['DATABASE_HOST'], int(os.environ.get('DATABASE_PORT', 5432))))==0 else sys.exit(1)"; do
    sleep 1
  done
  echo "Database raggiungibile."
fi

python manage.py migrate --noinput
python manage.py collectstatic --noinput

exec gunicorn erp.wsgi:application --bind 0.0.0.0:8000 --workers "${GUNICORN_WORKERS:-3}"

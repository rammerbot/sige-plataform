#!/bin/sh
set -e

echo "==> SIGE backend entrypoint"

# Esperar a Postgres
if [ -n "$POSTGRES_HOST" ]; then
  echo "==> Esperando a Postgres en ${POSTGRES_HOST}:${POSTGRES_PORT:-5432}..."
  i=0
  until python -c "
import socket, sys, os
host = os.environ.get('POSTGRES_HOST', 'db')
port = int(os.environ.get('POSTGRES_PORT', '5432'))
s = socket.socket()
s.settimeout(2)
try:
    s.connect((host, port))
    s.close()
    sys.exit(0)
except Exception:
    sys.exit(1)
" 2>/dev/null; do
    i=$((i + 1))
    if [ "$i" -ge 60 ]; then
      echo "ERROR: Postgres no respondió a tiempo"
      exit 1
    fi
    sleep 1
  done
  echo "==> Postgres disponible"
fi

echo "==> Aplicando migraciones..."
python manage.py migrate --noinput

echo "==> Arrancando: $*"
exec "$@"

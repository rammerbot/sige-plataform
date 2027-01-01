#!/usr/bin/env bash
# Restauración de PostgreSQL. CUIDADO: sobrescribe la BD.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [ $# -lt 1 ]; then
  echo "Uso: $0 <archivo.sql.gz|archivo.sql> [--yes]"
  exit 1
fi

FILE="$1"
YES="${2:-}"
COMPOSE_FILE="${COMPOSE_FILE:-docker-compose.yml}"

if [ ! -f "$FILE" ]; then
  echo "No existe: $FILE"
  exit 1
fi

if [ "$YES" != "--yes" ]; then
  echo "==> ADVERTENCIA: se restaurará la base desde $FILE"
  read -r -p "Escribe RESTORE para continuar: " CONFIRM
  if [ "$CONFIRM" != "RESTORE" ]; then
    echo "Cancelado."
    exit 1
  fi
fi

echo "==> Restaurando $FILE …"
if [[ "$FILE" == *.gz ]]; then
  gunzip -c "$FILE" | docker compose -f "$COMPOSE_FILE" exec -T db \
    sh -c 'psql -U "${POSTGRES_USER:-sige}" -d "${POSTGRES_DB:-sige}" -v ON_ERROR_STOP=1'
else
  cat "$FILE" | docker compose -f "$COMPOSE_FILE" exec -T db \
    sh -c 'psql -U "${POSTGRES_USER:-sige}" -d "${POSTGRES_DB:-sige}" -v ON_ERROR_STOP=1'
fi
echo "==> Restauración completada."
echo "    Reinicie backend: docker compose restart backend"

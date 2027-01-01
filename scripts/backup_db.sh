#!/usr/bin/env bash
# Respaldo de PostgreSQL (CA-17). Uso en host o dentro de la red Docker.
set -euo pipefail

COMPOSE_FILE="${COMPOSE_FILE:-docker-compose.prod.yml}"
ENV_FILE="${ENV_FILE:-.env.prod}"
BACKUP_DIR="${BACKUP_DIR:-./scripts/backups}"
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
OUT="${BACKUP_DIR}/sige_db_${STAMP}.sql.gz"

mkdir -p "$BACKUP_DIR"

echo "==> Backup Postgres → $OUT"
if docker compose -f "$COMPOSE_FILE" --env-file "$ENV_FILE" ps db 2>/dev/null | grep -q Up; then
  docker compose -f "$COMPOSE_FILE" --env-file "$ENV_FILE" exec -T db \
    sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB"' | gzip > "$OUT"
else
  # Fallback: contenedor one-shot si se pasa POSTGRES_* por env
  : "${POSTGRES_USER:?}"; : "${POSTGRES_DB:?}"; : "${POSTGRES_PASSWORD:?}"
  PGPASSWORD="$POSTGRES_PASSWORD" pg_dump -h "${POSTGRES_HOST:-db}" -U "$POSTGRES_USER" -d "$POSTGRES_DB" | gzip > "$OUT"
fi

# Retener últimos N días
RETENTION_DAYS="${RETENTION_DAYS:-14}"
find "$BACKUP_DIR" -name 'sige_db_*.sql.gz' -mtime +"$RETENTION_DAYS" -delete 2>/dev/null || true
echo "==> OK: $OUT ($(du -h "$OUT" | cut -f1))"

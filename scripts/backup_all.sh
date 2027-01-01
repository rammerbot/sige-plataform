#!/usr/bin/env bash
# Respaldo completo: DB + media + manifest. Funciona con compose dev o prod.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

COMPOSE_FILE="${COMPOSE_FILE:-docker-compose.yml}"
ENV_FILE="${ENV_FILE:-.env}"
BACKUP_DIR="${BACKUP_DIR:-$ROOT/scripts/backups}"
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
mkdir -p "$BACKUP_DIR"

echo "==> SIGE backup completo @ $STAMP"

# 1) Base de datos vía contenedor db (pg_dump)
OUT_DB="$BACKUP_DIR/sige_db_${STAMP}.sql.gz"
if docker compose -f "$COMPOSE_FILE" ps db 2>/dev/null | grep -qiE 'up|running|healthy'; then
  echo "==> DB dump → $OUT_DB"
  docker compose -f "$COMPOSE_FILE" exec -T db \
    sh -c 'pg_dump -U "${POSTGRES_USER:-sige}" -d "${POSTGRES_DB:-sige}" --no-owner --no-acl --clean --if-exists' \
    | gzip > "$OUT_DB"
else
  echo "ERROR: contenedor db no está arriba. docker compose up -d db"
  exit 1
fi

# 2) Media (best effort)
OUT_MEDIA="$BACKUP_DIR/sige_media_${STAMP}.tar.gz"
if [ -d "$ROOT/backend/media" ] && [ "$(ls -A "$ROOT/backend/media" 2>/dev/null)" ]; then
  tar czf "$OUT_MEDIA" -C "$ROOT/backend" media
  echo "==> Media → $OUT_MEDIA"
else
  echo "==> Media: vacío o no local (omitido)"
fi

# 3) Manifest
MANIFEST="$BACKUP_DIR/sige_full_${STAMP}.manifest.txt"
{
  echo "stamp=$STAMP"
  echo "db_file=$(basename "$OUT_DB")"
  echo "db_bytes=$(wc -c < "$OUT_DB" | tr -d ' ')"
  echo "compose=$COMPOSE_FILE"
  echo "hostname=$(hostname 2>/dev/null || echo unknown)"
  [ -f "$OUT_MEDIA" ] && echo "media_file=$(basename "$OUT_MEDIA")"
} > "$MANIFEST"

# 4) Verify gzip + SQL header
python3 - << PY || true
import gzip, sys
p = "$OUT_DB"
with gzip.open(p, "rb") as f:
    head = f.read(512).decode("utf-8", "replace")
ok = any(x in head for x in ("PostgreSQL", "pg_dump", "CREATE", "SET"))
print("==> verify:", "OK" if ok else "FAIL", p)
sys.exit(0 if ok else 1)
PY

# Retención
RETENTION_DAYS="${RETENTION_DAYS:-14}"
find "$BACKUP_DIR" -name 'sige_db_*.sql.gz' -mtime +"$RETENTION_DAYS" -delete 2>/dev/null || true
find "$BACKUP_DIR" -name 'sige_media_*.tar.gz' -mtime +"$RETENTION_DAYS" -delete 2>/dev/null || true
find "$BACKUP_DIR" -name 'sige_*.manifest.txt' -mtime +"$RETENTION_DAYS" -delete 2>/dev/null || true

echo "==> Backup completo OK"
echo "    DB:       $OUT_DB"
echo "    Manifest: $MANIFEST"
ls -lh "$OUT_DB"

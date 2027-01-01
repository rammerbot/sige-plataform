#!/usr/bin/env bash
# Respaldo de archivos media (adjuntos). Si USE_S3=1, usar herramientas del bucket.
set -euo pipefail

COMPOSE_FILE="${COMPOSE_FILE:-docker-compose.prod.yml}"
ENV_FILE="${ENV_FILE:-.env.prod}"
BACKUP_DIR="${BACKUP_DIR:-./scripts/backups}"
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
OUT="${BACKUP_DIR}/sige_media_${STAMP}.tar.gz"

mkdir -p "$BACKUP_DIR"
echo "==> Backup media → $OUT"
docker compose -f "$COMPOSE_FILE" --env-file "$ENV_FILE" run --rm --no-deps \
  -v "$(pwd)/$BACKUP_DIR:/backups" backend \
  tar czf "/backups/sige_media_${STAMP}.tar.gz" -C /app media 2>/dev/null || \
  tar czf "$OUT" -C ./backend media 2>/dev/null || echo "Sin media local (¿S3?)"
echo "==> OK"

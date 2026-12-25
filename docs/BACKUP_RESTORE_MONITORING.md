# Backup, Restore y Monitoreo (Bloque A – punto 10)

## Backup completo (recomendado)

```bash
# Linux / macOS / Git Bash
chmod +x scripts/backup_all.sh
./scripts/backup_all.sh

# Windows PowerShell (Git Bash o WSL preferible para gzip)
bash scripts/backup_all.sh
```

Variables opcionales:

| Variable | Default | Descripción |
|----------|---------|-------------|
| `COMPOSE_FILE` | `docker-compose.yml` | Compose a usar |
| `BACKUP_DIR` | `scripts/backups` | Destino |
| `RETENTION_DAYS` | `14` | Días a conservar |

Salida típica:

```
scripts/backups/sige_db_20261225T220000Z.sql.gz
scripts/backups/sige_full_20261225T220000Z.manifest.txt
```

### Desde Django (si `pg_dump` está en el contenedor backend)

```bash
docker compose exec backend python manage.py backup_db --dir /app/scripts/backups
docker compose exec backend python manage.py backup_verify /app/scripts/backups/sige_db_XXX.sql.gz
```

> La imagen backend slim puede no incluir `pg_dump`. Preferir `scripts/backup_all.sh` (usa el contenedor `db`).

## Restore

```bash
# Interactivo
bash scripts/restore_db.sh scripts/backups/sige_db_XXX.sql.gz

# No interactivo
bash scripts/restore_db.sh scripts/backups/sige_db_XXX.sql.gz --yes

docker compose restart backend
```

O vía Django:

```bash
docker compose exec backend python manage.py restore_db /path/to/file.sql.gz --confirm RESTORE
```

## Prueba de backup → restore (checklist)

1. `docker compose up -d`
2. `python manage.py seed_demo && seed_block_a` (o exec en backend)
3. `./scripts/backup_all.sh`
4. Anotar un dato (ej. producto PROD-OK)
5. (Opcional) borrar dato de prueba
6. `bash scripts/restore_db.sh scripts/backups/sige_db_….sql.gz --yes`
7. `docker compose restart backend`
8. Verificar que el dato sigue / volvió

## Monitoreo – Sentry

1. Crear proyecto en [sentry.io](https://sentry.io)
2. En `.env`:

```env
SENTRY_DSN=https://<key>@o<org>.ingest.sentry.io/<project>
SENTRY_ENVIRONMENT=production
SENTRY_TRACES_SAMPLE_RATE=0.1
SENTRY_RELEASE=sige@0.22.10
```

3. Reiniciar backend / celery. Los errores no capturados y fallos de tareas Celery se reportan automáticamente.

## Healthchecks

```bash
curl -s http://localhost:8000/api/v1/health/
curl -s http://localhost:8000/api/v1/health/?deep=1   # incluye SELECT 1 a Postgres
```

Usar `?deep=1` en probes de Kubernetes / Uptime (intervalo ≥ 30s).

## Cron sugerido (servidor)

```cron
# Diario 02:30 UTC
30 2 * * * cd /opt/sige-platform && COMPOSE_FILE=docker-compose.prod.yml ENV_FILE=.env.prod ./scripts/backup_all.sh >> /var/log/sige-backup.log 2>&1
```

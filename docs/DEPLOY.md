# Manual de despliegue – SIGE (Fase 10 / Bloque D)

## Requisitos

- Ubuntu Server LTS (o similar)
- Docker Engine + Docker Compose v2
- Dominio apuntando al servidor
- (Opcional) Certificados Let's Encrypt

## 1. Preparar entorno

```bash
cp .env.prod.example .env.prod
# Editar SECRET_KEY, POSTGRES_PASSWORD, ALLOWED_HOSTS, CORS, dominio
```

## 2. Arranque

```bash
docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build
docker compose -f docker-compose.prod.yml --env-file .env.prod ps
curl -f http://localhost/api/v1/health/
```

## 3. Datos iniciales

```bash
docker compose -f docker-compose.prod.yml --env-file .env.prod exec backend \
  python manage.py seed_demo
```

## 4. TLS (Let's Encrypt)

1. Instalar certbot en el host o usar contenedor.
2. Obtener `fullchain.pem` y `privkey.pem`.
3. Copiar a `docker/nginx/certs/`.
4. Descomentar el bloque `server` 443 en `docker/nginx/conf.d/sige.conf`.
5. Recargar nginx:  
   `docker compose -f docker-compose.prod.yml exec nginx nginx -s reload`

## 5. Respaldo y restauración (CA-17)

```bash
./scripts/backup_db.sh
./scripts/backup_media.sh
./scripts/restore_db.sh scripts/backups/sige_db_YYYYMMDD.sql.gz
```

Programar cron diario, por ejemplo:

```cron
0 3 * * * cd /opt/sige && ./scripts/backup_db.sh >> /var/log/sige-backup.log 2>&1
```

## 6. S3

En `.env.prod`:

```
USE_S3=1
AWS_ACCESS_KEY_ID=...
AWS_SECRET_ACCESS_KEY=...
AWS_STORAGE_BUCKET_NAME=...
AWS_S3_REGION_NAME=...
```

## 7. Monitoreo

- Logs: `docker compose -f docker-compose.prod.yml logs -f backend nginx`
- Health: `GET /api/v1/health/`
- Integrar con Prometheus/Grafana o el stack de logs del proveedor (stdout JSON/line).

## 8. Actualización

```bash
git pull   # o desplegar artefacto
docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build
```

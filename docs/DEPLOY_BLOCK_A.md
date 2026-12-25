# Despliegue, Backup, Recovery y Monitoreo – Bloque A Punto 8

## 1. Despliegue (Producción)

### Requisitos
- Ubuntu Server 22.04/24.04 LTS
- Docker + Docker Compose v2
- Dominio + certificados (Let's Encrypt)
- PostgreSQL 15+ (puede ser el del compose o managed)
- Redis 7+

### Pasos recomendados

```bash
# 1. Clonar / copiar release
git clone <repo> sige-platform && cd sige-platform

# 2. Variables de entorno
cp .env.prod.example .env.prod
# Editar: SECRET_KEY, DATABASE_URL, REDIS_URL, ALLOWED_HOSTS,
#         SENTRY_DSN, EMAIL_*, STORAGE_*, etc.

# 3. Build y up
docker compose -f docker-compose.prod.yml build
docker compose -f docker-compose.prod.yml up -d

# 4. Migraciones y collectstatic
docker compose -f docker-compose.prod.yml exec backend python manage.py migrate
docker compose -f docker-compose.prod.yml exec backend python manage.py collectstatic --noinput

# 5. Superusuario / seed inicial (solo primera vez)
docker compose -f docker-compose.prod.yml exec backend python manage.py createsuperuser
docker compose -f docker-compose.prod.yml exec backend python manage.py seed_demo  # opcional
```

### Healthchecks
- `GET /api/v1/health/` → 200
- `GET /api/v1/health/ready/` → DB + Redis OK

---

## 2. Backup

### PostgreSQL (diario)
```bash
#!/bin/bash
# scripts/backup_db.sh
set -e
STAMP=$(date +%Y%m%d_%H%M%S)
BACKUP_DIR=/var/backups/sige
mkdir -p $BACKUP_DIR

docker compose -f docker-compose.prod.yml exec -T db \
  pg_dump -U sige -Fc sige > $BACKUP_DIR/sige_$STAMP.dump

# Retener 14 días
find $BACKUP_DIR -name "sige_*.dump" -mtime +14 -delete
```

Cron:
```
0 2 * * * /opt/sige/scripts/backup_db.sh >> /var/log/sige_backup.log 2>&1
```

### Archivos (media / S3)
- Si se usa S3-compatible: versionado + lifecycle policy.
- Si local: `rsync` diario a almacenamiento secundario.

---

## 3. Recovery

```bash
# Restaurar dump
docker compose -f docker-compose.prod.yml exec -T db \
  pg_restore -U sige -d sige --clean --if-exists < /var/backups/sige/sige_YYYYMMDD_HHMMSS.dump

# Verificar
docker compose -f docker-compose.prod.yml exec backend python manage.py check
```

Documentar RPO/RTO objetivo (recomendado: RPO ≤ 24h, RTO ≤ 4h para MVP).

---

## 4. Monitoreo

### Sentry
```python
# settings/production.py
import sentry_sdk
from sentry_sdk.integrations.django import DjangoIntegration
from sentry_sdk.integrations.celery import CeleryIntegration

sentry_sdk.init(
    dsn=env("SENTRY_DSN"),
    integrations=[DjangoIntegration(), CeleryIntegration()],
    traces_sample_rate=0.1,
    environment="production",
)
```

### Logs centralizados
- stdout/stderr de contenedores → driver `json-file` o `loki` / CloudWatch / ELK.
- Nivel: INFO en producción, DEBUG solo en staging.

### Alertas mínimas
- Error rate > umbral (Sentry)
- Disco > 85%
- PostgreSQL connections
- Celery queue length
- Healthcheck fallando 2 veces seguidas

### Comandos útiles
```bash
docker compose -f docker-compose.prod.yml logs -f backend
docker compose -f docker-compose.prod.yml exec backend celery -A config inspect active
```

---

## 5. Checklist pre-producción

- [ ] SECRET_KEY distinto de desarrollo
- [ ] DEBUG=False
- [ ] ALLOWED_HOSTS correcto
- [ ] HTTPS forzado
- [ ] Backups automáticos verificados (restore de prueba)
- [ ] Sentry recibiendo eventos de prueba
- [ ] Rate limiting activo
- [ ] Permisos fail-closed
- [ ] Plan enforcement activo
- [ ] Documentación de runbook de incidentes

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


---

## Estado del proyecto (actualizado)

| Campo | Valor |
|-------|-------|
| **Versión** | `0.22.66.1` |
| **Versión API** | `0.22.66` |
| **Fase / bloque** | V10 – Estabilización (núcleo operativo completo) |
| **Fecha** | 2026-12-27 |
| **Stack** | Django 5.1 + DRF · Next.js 14 · PostgreSQL · Redis · Celery · Docker |

### Bloques operativos (cerrados en esta versión)

| Bloque | Alcance |
|--------|---------|
| V1 | POS / ventas (USD+Bs, multipago, caja, devoluciones, ticket) |
| V2 | Proveedores, OC, recepción→stock, factura proveedor, CxP |
| V3 | Existencias, kardex, transferencias, conteo físico, alertas |
| V4 | Caja, CxC, gastos, tesorería, CxP |
| V5 | Documentos fiscales desde venta, emisión, NC, PDF, series, impuestos |
| V6–V9 | Producción (BOM), notificaciones, marketing, imports, integraciones |
| **V10** | Comisiones, config empresa, menú por permisos, estabilización |

### Credenciales de desarrollo

No se publican contraseñas en la documentación. En entorno local:

```bash
docker compose exec backend python manage.py seed_demo
```

El comando imprime las credenciales de demo y del administrador de plataforma. **Nunca** reutilizar esas cuentas en producción.



### Ejecución local

```bash
cp .env.example .env
docker compose up -d --build
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py seed_demo
# API  http://localhost:8000/api/v1/health/
# Front http://localhost:3000
# Docs  http://localhost:8000/api/docs/
```

**Desarrollo:** ejecutar `python manage.py seed_demo` (credenciales impresas en consola).  
**Admin plataforma:** solo disponible tras `seed_demo` en entorno local (no usar en producción).

### Dual moneda (USD + Bs)

- **POS / ventas:** tasa BCV o manual; montos en ambas monedas.
- **Fiscal (V5):** listado y detalle muestran **Total USD** y **Total Bs** usando `exchange_rate` del documento o tasa BCV de referencia.
- **Finanzas (V4):** documentos en una moneda; equivalencia completa en formularios de caja/CxC/CxP pendiente de homogenizar (V4.1).

### Rutas UI relevantes V5

- `/fiscal` – documentos + crear desde venta  
- `/fiscal/[id]` – emitir, NC, contingencia, PDF  
- `/fiscal/series` – series y proveedores de emisión  
- `/fiscal/taxes` – impuestos, alícuotas, categorías  

### API fiscal (prefijo `/api/v1/`)

- `GET/POST /invoicing/documents/` · `POST .../from_sale/` · `POST .../{id}/issue/`  
- `POST .../{id}/credit_note/` · `POST .../{id}/contingency/` · `GET .../{id}/pdf/`  
- `GET /invoicing/series/` · `GET /invoicing/providers/`  
- `GET /taxes/taxes/` · `GET /taxes/tax-rates/` · `GET /taxes/fiscal-categories/`



## Checklist V10 – estabilización

1. `docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build`
2. Migraciones automáticas en entrypoint; verificar `GET /api/v1/health/`
3. `python manage.py seed_demo` solo en entornos no productivos
4. Configurar empresa: UI `/settings/company` (caja obligatoria, descuento máx., fiscal)
5. Revisar roles: `/settings/roles` — el menú oculta ítems con `permission` si el usuario no los tiene
6. Comisiones: `/commissions` reglas + resumen
7. Backups: volumen `scripts/backups` en compose prod
8. Secretos: `POSTGRES_PASSWORD`, `SECRET_KEY`, JWT, CORS en `.env.prod`

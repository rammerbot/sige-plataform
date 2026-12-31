# Manual de instalación – SIGE

**Producto:** Sistema Integral de Gestión Empresarial (SIGE)  
**Familia:** RammerBot  
**Versión documentada:** 0.10.x

---

## 1. Requisitos previos

| Componente | Mínimo recomendado |
|------------|-------------------|
| SO | Ubuntu 22.04 LTS / Windows 10+ con Docker Desktop |
| Docker | Engine 24+ / Compose v2 |
| CPU | 2 vCPU |
| RAM | 4 GB (8 GB recomendado) |
| Disco | 20 GB libres |
| Puertos libres | 3000 (frontend), 8000 (API), 5432 (Postgres opcional), 80/443 (prod) |

---

## 2. Instalación en desarrollo

### 2.1 Obtener el código

```bash
# Extraer el paquete de entrega o clonar el repositorio
cd sige-platform
cp .env.example .env
```

### 2.2 Variables mínimas (`.env`)

```env
DEBUG=True
SECRET_KEY=dev-change-me
POSTGRES_DB=sige
POSTGRES_USER=sige
POSTGRES_PASSWORD=sige_secure_password
POSTGRES_HOST=db
REDIS_URL=redis://redis:6379/0
CORS_ALLOWED_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1
```

### 2.3 Levantar servicios

```bash
docker compose up -d --build
# Esperar a que db y backend estén healthy
docker compose ps
docker compose exec backend python manage.py seed_demo
curl http://localhost:8000/api/v1/health/
```

### 2.4 Acceso

| Servicio | URL |
|----------|-----|
| Frontend | http://localhost:3000 |
| API | http://localhost:8000/api/v1/ |
| Swagger | http://localhost:8000/api/docs/ |
| Schema OpenAPI | http://localhost:8000/api/schema/ |

**Usuario demo:** `demo@example.local` / ``  
**Admin plataforma:** `admin@example.local` / ``

---

## 3. Instalación en producción

Ver **[DEPLOY.md](./DEPLOY.md)** y usar:

```bash
cp .env.prod.example .env.prod
# completar secretos y dominios
docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build
```

---

## 4. Verificación post-instalación

1. `GET /api/v1/health/` → `status: ok`
2. Login demo en frontend o `POST /api/v1/auth/login/`
3. `docker compose exec backend python -m pytest tests/ -v` (desarrollo)
4. Selector de empresa/sucursal visible tras login

---

## 5. Problemas frecuentes

| Síntoma | Acción |
|---------|--------|
| Backend unhealthy | `docker compose logs backend --tail 100` |
| DB unhealthy | Puerto 5432 ocupado; ver logs `db` |
| Login falla | `python manage.py seed_demo` (resetea passwords) |
| CORS en frontend | Añadir origen en `CORS_ALLOWED_ORIGINS` |


### Verificación post-instalación V5

```bash
curl -s http://localhost:8000/api/v1/health/
# {"version":"0.16.0","phase":"16 - V5 Fiscal / Facturación",...}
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


# Manual de configuración – SIGE

## 1. Variables de entorno

### Desarrollo (`.env`)

| Variable | Descripción | Ejemplo |
|----------|-------------|---------|
| `SECRET_KEY` | Clave Django | cadena aleatoria |
| `DEBUG` | Modo debug | `True` |
| `POSTGRES_*` | Conexión BD | ver `.env.example` |
| `REDIS_URL` | Broker Celery/caché | `redis://redis:6379/0` |
| `CORS_ALLOWED_ORIGINS` | Orígenes front | `http://localhost:3000` |
| `NEXT_PUBLIC_API_URL` | URL API vista por el navegador | `http://localhost:8000/api/v1` |
| `RUN_MIGRATE` | Ejecutar migraciones al arrancar | `1` |

### Producción (`.env.prod`)

Además de lo anterior:

| Variable | Descripción |
|----------|-------------|
| `ALLOWED_HOSTS` | Dominios del servidor |
| `SECURE_SSL_REDIRECT` | Forzar HTTPS |
| `USE_S3` | Almacenamiento de media en S3 |
| `AWS_*` | Credenciales bucket |
| `EMAIL_*` | SMTP saliente |
| `GUNICORN_WORKERS` | Procesos Gunicorn |
| `LOG_LEVEL` | `INFO` / `WARNING` |

Plantilla completa: **`.env.prod.example`**.

---

## 2. Settings Django

| Módulo | Uso |
|--------|-----|
| `config.settings.development` | Local / Docker Compose dev |
| `config.settings.production` | Compose prod / Gunicorn |

Seleccionar con `DJANGO_SETTINGS_MODULE`.

---

## 3. Cabeceras de contexto multiempresa

El API exige contexto de organización en operaciones de negocio:

| Cabecera | Obligatorio | Uso |
|----------|-------------|-----|
| `Authorization: Bearer <token>` | Sí (rutas protegidas) | JWT |
| `X-Company-ID` | Sí en módulos de negocio | Empresa activa |
| `X-Tenant-ID` | Recomendado | Tenant |
| `X-Branch-ID` | Opcional | Sucursal |

El frontend las envía automáticamente tras seleccionar empresa/sucursal.

---

## 4. Planes y suscripciones

Modelos en `apps.subscriptions` / `apps.tenants`.  
Configurar planes comerciales y límites por plan según el contrato SaaS (usuarios, sucursales, módulos).

---

## 5. Fiscalidad y series

1. Crear impuestos y tasas en `/api/v1/taxes/`
2. Configurar series de documentos en `/api/v1/invoicing/series/`
3. Asociar plantillas y, si aplica, proveedor de emisión
4. No modificar documentos ya emitidos (inmutabilidad)

---

## 6. Integraciones

`/api/v1/integrations/connectors/`:

- **webhook:** `config.url` + acción `test` / `send_event`
- **email:** validar host, port, username, from_email

Nunca guardar secretos en el frontend; solo en `config` del conector (servidor).

---

## 7. Celery

Workers y beat se definen en Compose. Tareas periódicas (alertas de stock, recordatorios) se registran con `django-celery-beat` cuando se habiliten schedules.

---

## 8. Branding

Colores corporativos RammerBot:

- Primario: `#EF7522`
- Texto: `#20272B`

Ajustables en frontend (`tailwind.config.ts`) y `BRAND_PRIMARY_COLOR` en settings.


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


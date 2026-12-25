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

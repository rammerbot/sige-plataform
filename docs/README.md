# Documentación SIGE – Índice (Bloque E)

Documentación obligatoria según especificación formal §39.

| # | Entregable | Archivo |
|---|------------|---------|
| 1 | Arquitectura | [ARCHITECTURE.md](./ARCHITECTURE.md) |
| 2 | Base de datos / notas | [DATABASE.md](./DATABASE.md) |
| 3 | Diagrama ER lógico | [ER_DIAGRAM.md](./ER_DIAGRAM.md) |
| 4 | Reglas de negocio | [BUSINESS_RULES.md](./BUSINESS_RULES.md) |
| 5 | Fiscal | [FISCAL.md](./FISCAL.md) |
| 6 | Instalación | [INSTALL.md](./INSTALL.md) |
| 7 | Configuración | [CONFIGURATION.md](./CONFIGURATION.md) |
| 8 | Manual de usuario | [USER_MANUAL.md](./USER_MANUAL.md) |
| 9 | Manual de administración | [ADMIN_MANUAL.md](./ADMIN_MANUAL.md) |
| 10 | API REST | [API.md](./API.md) + Swagger `/api/docs/` |
| 11 | Despliegue | [DEPLOY.md](./DEPLOY.md) |
| 12 | Seguridad | [SECURITY.md](./SECURITY.md) |
| 13 | Capacitación | [TRAINING.md](./TRAINING.md) |

OpenAPI en runtime: `GET /api/schema/` · UI: `GET /api/docs/`.


---


### V6 – Reportes operativos + menú lateral

**Menú lateral** agrupado en categorías:
- Operación (POS, ventas, devoluciones, clientes, catálogo)
- Compras e inventario
- Finanzas
- Fiscal y control
- Análisis (dashboard, reportes)

**Reportes** (`/reports`) pestañas:
- Ventas (resumen dual USD/Bs, serie temporal, margen)
- Inventario (valuación, bajo mínimo)
- Finanzas (CxC/CxP/caja, flujo)
- Clientes / sucursales

**Export:** CSV ventas · XLSX inventario (`/reports/export/...`)



### V7 – Roles y permisos

**UI**
- `/settings/roles` — catálogo de permisos por módulo, crear/editar roles, asignar `permission_codes`
- `/settings/users` — membresías por empresa, asignar rol y activar/desactivar

**API**
- `GET /api/v1/permissions/catalog/`
- `GET/POST/PATCH /api/v1/permissions/roles/`
- `GET/PATCH /api/v1/permissions/memberships/`
- `GET /api/v1/auth/me/` → `permission_codes`, `memberships[].permission_codes`

**Front**
- `useAuth().permissionCodes` y `hasPermission(code)`
- Menú **Administración** en sidebar

**Nota:** con catálogo vacío o usuario sin códigos, `hasPermission` no bloquea (modo no disruptivo). Platform admin siempre autorizado.


### V8 – Producción, notificaciones y auditoría

**UI**
- `/production` — BOM (lista de materiales) + órdenes (crear → liberar → completar / inventario)
- `/notifications` — centro in-app, marcar leída / todas
- `/audit` — log de auditoría filtrable + payload

**API**
- `/api/v1/production/boms/` · `/production/orders/` (+ `release`, `complete`)
- `/api/v1/notifications/` (+ `read`, `read_all`)
- `/api/v1/audit/logs/`

**Menú:** categoría *Especializados*


### V9 – Marketing, importaciones e integraciones

**UI**
- `/marketing` — campañas, cupones, validación de código
- `/imports` — upload CSV/XLSX productos → validar → confirmar
- `/integrations` — conectores (webhook/SMTP/etc.), prueba, entregas

**API**
- `/api/v1/marketing/campaigns|coupons|promotions/`
- `/api/v1/imports/jobs/upload/` · `.../{id}/confirm/`
- `/api/v1/integrations/connectors/` · `test` · `/deliveries/`

**Menú:** Especializados (+ Marketing, Importaciones, Integraciones)


### V10 – Estabilización, comisiones y configuración

**UI**
- `/commissions` — reglas %, movimientos, resumen por vendedor
- `/settings/company` — parámetros operativos (stock, caja, descuentos, fiscal)
- Sidebar: filtro suave por permisos en ítems sensibles

**API**
- `/api/v1/commissions/rules|entries|summary/`
- `GET/PATCH /api/v1/companies/{id}/settings/`

**Ops:** checklist ampliado en `docs/DEPLOY.md`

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


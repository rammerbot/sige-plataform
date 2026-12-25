# Documentación de API – SIGE

## 1. Acceso interactivo

| Recurso | URL (desarrollo) |
|---------|------------------|
| Swagger UI | http://localhost:8000/api/docs/ |
| Schema OpenAPI 3 | http://localhost:8000/api/schema/ |
| Health | http://localhost:8000/api/v1/health/ |

El schema se genera con **drf-spectacular** a partir de las vistas DRF.

---

## 2. Autenticación

```http
POST /api/v1/auth/login/
Content-Type: application/json

{"email": "demo@sige.rammerbot.com", "password": "Demo1234!"}
```

Respuesta: `access`, `refresh`, `user`, `memberships`.

```http
Authorization: Bearer <access>
POST /api/v1/auth/refresh/
{"refresh": "<refresh>"}
GET /api/v1/auth/me/
```

---

## 3. Contexto multiempresa

```http
X-Company-ID: <uuid>
X-Tenant-ID: <uuid>
X-Branch-ID: <uuid>   # opcional
```

Sin `X-Company-ID`, los listados de negocio suelen devolver error de validación o vacío.

---

## 4. Mapa de rutas (prefijo `/api/v1/`)

| Prefijo | Dominio |
|---------|---------|
| `/auth/` | Login, refresh, me |
| `/tenants/`, `/companies/`, `/branches/` | Estructura |
| `/catalog/` | Productos, categorías, precios |
| `/inventory/` | Saldos, documentos, transferencias, conteos, lotes, series, alertas |
| `/purchasing/` | OC, recepciones, facturas proveedor |
| `/customers/`, `/sales/` | CRM y ventas |
| `/pos/` | Terminales, sesiones, tickets |
| `/cash/`, `/treasury/`, `/currencies/` | Caja y tesorería |
| `/receivables/`, `/payables/`, `/expenses/` | CxC, CxP, gastos |
| `/taxes/`, `/invoicing/` | Fiscal |
| `/reports/` | Dashboard, indicadores, exports |
| `/commissions/` | Comisiones |
| `/permissions/` | Roles y membresías |
| `/audit/` | Auditoría |
| `/production/` | BOM, OF, restaurante |
| `/marketing/` | Campañas, cupones |
| `/imports/` | Importaciones CSV/XLSX |
| `/integrations/` | Conectores |
| `/notifications/` | Notificaciones in-app |

---

## 5. Convenciones

- Paginación: `PageNumberPagination` (page size 25).  
- Filtros: `django-filter` en viewsets que declaran `filterset_fields`.  
- Soft-delete: registros con `is_active=false` / `deleted_at`.  
- Decimales: nunca float en montos o cantidades.  
- IDs: UUID.

---

## 6. Ejemplo: confirmar flujo de venta (resumen)

1. `POST /sales/sales/` + líneas  
2. Acción de confirmación (descuenta stock)  
3. `POST` pagos  
4. Opcional: emitir factura `/invoicing/`  

Detalle de serializers y códigos de error: consultar Swagger en tiempo de ejecución.


### Endpoints V5 (resumen)

Ver sección *API fiscal* en el bloque de estado al final de este documento y Swagger `/api/docs/`.

---


### Formato legal para contadores y auditoría (V5.1)

El PDF de cada documento fiscal (`GET /api/v1/invoicing/documents/{id}/pdf/`) incluye:

1. **Emisor**: razón social, RIF, domicilio, sucursal, serie  
2. **Tipo de documento** explícito: Factura / Nota de crédito / Nota de débito / etc.  
3. **Número + número de control** + fecha/hora de emisión  
4. **Receptor**: nombre, RIF/cédula, domicilio  
5. **Moneda, tasa de cambio** y **equivalencia USD + Bs**  
6. **Líneas** con cantidad, precio, descuento %, IVA %, total  
7. **Desglose impositivo** por alícuota (base e impuesto)  
8. **Documento relacionado** en NC/ND (el original no se altera)  
9. **Motivo / observaciones** (obligatorio en correcciones)  
10. **Pie legal + ID de sistema** para trazabilidad de auditoría  

**Reglas de corrección:** tras `issued`, el documento es inmutable. Ajustes solo vía **Nota de crédito** o **Nota de débito** con serie propia (`NC-A`, `ND-A` en seed).

**Devoluciones de venta** siguen el flujo comercial (`/sales/returns`); la contrapartida fiscal se documenta con NC cuando corresponda.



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
| **Versión API** | `0.21.0` |
| **Fase / bloque** | V10 – Estabilización |
| **Fecha doc.** | 2026-12-25 |
| **Stack** | Django 5.1 + DRF · Next.js 14 · PostgreSQL · Redis · Celery · Docker |

### Bloques cerrados (operativos)

| Bloque | Alcance UI |
|--------|------------|
| V1 | POS / ventas (USD+Bs, multipago, caja, devoluciones, ticket) |
| V2 | Proveedores, OC, recepción→stock, factura proveedor, CxP |
| V3 | Existencias, kardex, transferencias, conteo físico, alertas |
| V4 | Caja, CxC, gastos, tesorería, CxP |
| **V5** | Documentos fiscales desde venta, emisión, NC, PDF, series, impuestos |
| **V6** | Reportes operativos (ventas/inventario/finanzas/clientes) + menú lateral por categorías |
| **V7** | Roles, permisos granulares, membresías y permisos en /me |
| **V8** | Producción (BOM/OP), notificaciones in-app, auditoría |
| **V9** | Marketing (campañas/cupones), importaciones CSV, integraciones/webhooks |
| **V10** | Comisiones, config empresa, menú por permisos, checklist deploy |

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

**Demo:** `demo@sige.rammerbot.com` / `Demo1234!`  
**Admin:** `admin@rammerbot.com` / `Admin1234!`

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


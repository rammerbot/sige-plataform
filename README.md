# SIGE – Sistema Integral de Gestión Empresarial

**Producto SaaS multiempresa y multisucursal** · versión `0.23.12`  
**Familia RammerBot** | Mercado inicial: Venezuela

---

## Descripción

SIGE es una plataforma ERP/SaaS diseñada para concentrar, conectar y automatizar las operaciones administrativas, comerciales, financieras y logísticas de empresas. 

Permite a un empresario controlar completamente su negocio (una o varias sucursales) desde una única plataforma, con información confiable y actualizada en tiempo real sobre inventario, ventas, finanzas, clientes, proveedores y rentabilidad.

**Referencia funcional**: Fina Partner (solución independiente, arquitectura y base de datos diseñadas desde cero).

**Stack tecnológico oficial**:
- **Backend**: Python + Django + Django REST Framework
- **Base de datos**: PostgreSQL
- **Frontend**: Next.js + React + TypeScript + Tailwind CSS
- **Procesamiento asíncrono**: Celery + Redis
- **Infraestructura**: Docker + Nginx + Ubuntu Server
- **Monedas**: VES y USD (arquitectura multimoneda extensible)
- **Idioma**: Español

---

## Identidad visual (RammerBot)

- **Color primario**: `#EF7522` (naranja corporativo)
- **Texto**: `#20272B`
- **Estilo**: Minimalista, limpio, profesional
- **Logo**: Variante del logo RammerBot con identificador SIGE

---

## Estructura del repositorio

```
sige-platform/
├── backend/                 # Django + DRF (monolito modular)
├── frontend/                # Next.js + React + TypeScript
├── docker/                  # Dockerfiles y configs
├── docs/                    # Documentación técnica
├── scripts/                 # Scripts de utilidad
├── docker-compose.yml       # Desarrollo
├── docker-compose.prod.yml  # Producción
└── README.md
```

### Backend – Aplicaciones Django (dominios)

```
apps/
├── core/
├── tenants/
├── subscriptions/
├── accounts/
├── permissions/
├── companies/
├── branches/
├── warehouses/
├── customers/
├── suppliers/
├── catalog/
├── inventory/
├── purchasing/
├── sales/
├── pos/
├── invoicing/
├── taxes/
├── cash_registers/
├── treasury/
├── receivables/
├── payables/
├── expenses/
├── commissions/
├── production/
├── currencies/
├── reports/
├── analytics/
├── marketing/
├── integrations/
├── notifications/
├── imports/
├── audit/
└── support/
```

---

## Plan de desarrollo por fases (según especificación)

| Fase | Alcance |
|------|---------|
| 1 | Análisis, arquitectura, ER, prototipo UI, matriz de permisos |
| 2 | Núcleo empresarial (tenants, empresas, sucursales, usuarios, roles, suscripciones) |
| 3 | Catálogo e inventario (productos, variantes, kardex, transferencias, inventarios físicos) |
| 4 | Compras y proveedores |
| 5 | Ventas, clientes, CRM, POS |
| 6 | Finanzas (cajas, tesorería, CxC, CxP, gastos, multimoneda) |
| 7 | Facturación y motor fiscal (preparado para Providencia SNAT/2026/00093) |
| 8 | Reportes y dashboard gerencial |
| 9 | Módulos especializados (recetas, producción, restaurantes, servicios, marketing, IA) |
| 10 | Estabilización, seguridad, despliegue y producción |

---

## Reglas de negocio críticas (RB-001 a RB-018)

El sistema debe cumplir obligatoriamente las 18 reglas de negocio definidas en el documento de especificación (aislamiento multiempresa, transacciones atómicas, inmutabilidad de documentos fiscales, historial de costos y tasas, etc.).

---

## Criterios de aceptación

El proyecto se considerará funcional cuando se cumplan los 20 criterios de aceptación (CA-01 a CA-20) establecidos en la especificación técnica.

---

## Cómo levantar el entorno de desarrollo

```bash
# Clonar / descomprimir
cd sige-platform

# Copiar variables de entorno
cp .env.example .env

# Levantar servicios
docker compose up -d --build

# Backend
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py createsuperuser
```

---

## Documentación adicional

- `docs/ARCHITECTURE.md` – Arquitectura técnica
- `docs/DATABASE.md` – Modelo de datos y tablas principales
- `docs/BUSINESS_RULES.md` – Reglas de negocio críticas
- `docs/FISCAL.md` – Motor fiscal y normativa venezolana
- `docs/API.md` – Documentación de la API (generada con drf-spectacular)

---

**Estado actual**: **V10 – Estabilización (núcleo operativo completo)** (v0.23.12).
**Propietario de producto**: Familia RammerBot  
**Desarrollado por**: NovaCode Solutions (equipo de desarrollo asignado)

---

## Fase 4 – Compras y proveedores (implementado)

Según especificación §§7 y 10:

- Proveedores, contactos, documentos, productos asociados
- Órdenes de compra (estados: borrador→aprobada→enviada→parcial/recibida)
- Recepciones totales/parciales → kardex automático (CA-04)
- Facturas de proveedor (contado/crédito)
- Costos adicionales (flete, seguro, aduanas…)
- API: `/api/v1/suppliers/`, `/api/v1/purchasing/orders|receipts|invoices/`
- Tests: `tests/test_purchasing.py`

## Fase 3 – Catálogo e inventario (implementado)

Según especificación §§8–9 y tablas E/F del diseño de BD:

- Categorías jerárquicas, marcas, unidades y conversiones
- Productos (físico, servicio, combo, receta, fabricado, no inventariable) + variantes
- Listas de precios, canales y precios por canal
- `StockBalance` (físico, reservado, disponible, tránsito, dañado, cuarentena)
- Documentos de inventario + kardex (`StockMovement`) inmutable
- `InventoryService`: entradas/salidas atómicas, promedio ponderado, sin float
- Transferencias (RB-012), alertas de stock mínimo/agotado
- API: `/api/v1/catalog/*`, `/api/v1/inventory/*`
- Tests: `tests/test_inventory.py`

## Fase 2 – Núcleo empresarial (implementado)

- Custom User (`accounts.User`) con email como identificador
- Tenant, Plan, PlanFeature, Subscription
- Company + CompanySettings
- Branch + Warehouse
- Role, Permission, UserMembership, UserBranchAccess
- Middleware `TenantContextMiddleware` (cabeceras X-Tenant-ID / X-Company-ID / X-Branch-ID)
- Auth JWT: `POST /api/v1/auth/login/`, `POST /api/v1/auth/refresh/`, `GET /api/v1/auth/me/`
- Endpoints de lectura: tenants, companies, branches
- Tests de aislamiento multiempresa (`tests/test_isolation.py`)
- Comando `python manage.py seed_demo`

```bash
# Tras levantar Docker y migrar:
docker compose exec backend python manage.py seed_demo
docker compose exec backend pytest tests/ -v
```


© 2026 RammerBot / SIGE. Todos los derechos reservados.


## Documentación

Índice completo en [docs/README.md](docs/README.md).

Inicio rápido: [docs/INSTALL.md](docs/INSTALL.md) · Producción: [docs/DEPLOY.md](docs/DEPLOY.md) · API: [docs/API.md](docs/API.md)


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
| **Versión** | `0.22.69` |
| **Versión API** | `0.23.12` |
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


---

## Actualización Bloque A (v0.22.0) – 2026-12-25

Se integraron las mejoras de producción del **Bloque A**:

1. **Plan enforcement estricto** → `apps/subscriptions/plan_enforcement.py`
2. **POS nativo** → `/pos` (atajos F2/F4/F8 + barcode)
3. **Permisos fail-closed** → `apps/permissions/enforcement.py`
4. **Caja completa** → `apps/cash_registers/services_enhanced.py` (apertura/cierre + aprobación + auditoría)
5. **Motor fiscal** → `apps/invoicing/services.py (InvoicingService)` (NC/ND + control number)
6. **Tests de concurrencia** → `tests/test_concurrency_block_a.py`
7. **Security hardening** → `apps/security/hardening.py` (rate limit + headers + audit)
8. **Ops docs** → `docs/DEPLOY_BLOCK_A.md`

Ver detalle completo en `BLOCK_A_CHANGELOG.md`.

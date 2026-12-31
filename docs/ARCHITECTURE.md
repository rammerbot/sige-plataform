# Arquitectura Técnica – SIGE

## 1. Visión general

SIGE utiliza una **arquitectura de monolito modular**.

- Backend: una aplicación Django dividida en dominios funcionales claramente delimitados.
- Frontend: aplicación Next.js (React + TypeScript) desacoplada que consume la API REST.
- Base de datos: PostgreSQL como fuente de verdad.
- Procesamiento asíncrono: Celery + Redis.
- Infraestructura: Docker + Nginx + Ubuntu Server LTS.

**No se inicia con microservicios** para evitar complejidad innecesaria de desarrollo, despliegue y monitoreo en la primera fase.

## 2. Principios de diseño

1. **Lógica de negocio en el backend**  
   El frontend no calcula ni decide operaciones financieras críticas.

2. **Aislamiento multiempresa estricto**  
   Cada operación valida el contexto de tenant / empresa / sucursal en el servidor.

3. **Transacciones atómicas**  
   Una venta, compra o transferencia actualiza inventario, finanzas y documentos de forma coordinada.

4. **Inmutabilidad de documentos confirmados**  
   Facturas, movimientos de inventario y operaciones financieras confirmadas no se modifican. Se usan documentos correctivos o reversos.

5. **Trazabilidad completa**  
   Todo movimiento deja rastro (kardex, auditoría, historial de tasas y costos).

6. **Multimoneda nativa**  
   Cada importe conserva moneda original + tasa aplicada en el momento de la operación.

## 3. Estructura de aplicaciones Django

Cada módulo debe contener:

- Modelos
- Servicios de negocio (capa de dominio)
- Serializadores
- Vistas / ViewSets
- Permisos
- Validaciones
- Pruebas
- Documentación

### Dominios principales

| Dominio | Responsabilidad |
|---------|-----------------|
| tenants / subscriptions | Cuentas SaaS, planes, límites |
| companies / branches / warehouses | Estructura organizacional |
| accounts / permissions | Usuarios, roles, permisos granulares |
| catalog | Productos, variantes, categorías, precios |
| inventory | Existencias, kardex, transferencias, inventarios físicos |
| purchasing | Órdenes de compra, recepciones, facturas de proveedores |
| sales / pos | Ventas, pedidos, punto de venta |
| invoicing / taxes | Documentos fiscales y motor de reglas |
| cash_registers / treasury | Cajas y cuentas financieras |
| receivables / payables | Cuentas por cobrar y pagar |
| currencies | Monedas y tasas de cambio |
| reports / analytics | Reportes y dashboard |
| audit | Registro de auditoría transversal |

## 4. Multi-tenancy

Estrategia recomendada (fase inicial):

- **Row-level isolation** con `tenant_id` / `company_id` en todas las tablas operativas.
- Validación de contexto en cada ViewSet y servicio.
- Posible uso de PostgreSQL Row Level Security (RLS) como capa adicional de defensa.

Una cuenta SaaS puede administrar una o varias empresas legales según el plan contratado.

## 5. Flujo de una venta (ejemplo de coordinación)

1. Validar caja abierta y permisos del usuario.
2. Validar existencias disponibles en el almacén de la sucursal.
3. Calcular precios, descuentos, impuestos y total (según reglas fiscales vigentes).
4. Registrar la venta y sus líneas (con costo histórico).
5. Descontar inventario (kardex).
6. Registrar pagos / generar cuenta por cobrar.
7. Generar documento comercial o fiscal.
8. Calcular comisiones.
9. Actualizar indicadores y emitir eventos de auditoría.

Todo dentro de una **transacción atómica**.

## 6. Motor fiscal

Las reglas fiscales son **parametrizables y versionadas**.

- No se hardcodean porcentajes ni textos legales en el código fuente.
- Se administran impuestos, alícuotas, exenciones, retenciones, series, numeraciones y reglas de emisión.
- Preparado para la Providencia SNAT/2026/00093 (entrada en vigencia prevista 19 de abril de 2027).
- Documentos emitidos son inmutables.

## 7. Seguridad

- Autenticación JWT + sesiones seguras.
- Autorización siempre en backend.
- Aislamiento multiempresa verificado por pruebas.
- HTTPS obligatorio en producción.
- Auditoría de acciones críticas.
- Soft-delete para datos históricos.

## 8. Despliegue

- Docker Compose (desarrollo y producción).
- Servicios: frontend, backend (Gunicorn), PostgreSQL, Redis, Celery Worker, Celery Beat, Nginx.
- Certificados Let's Encrypt.
- Backups de base de datos y archivos.
- Monitoreo y logs centralizados.

---

Documento vivo. Se actualizará conforme avancen las fases de desarrollo.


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


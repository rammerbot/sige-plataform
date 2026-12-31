# Manual de usuario – SIGE

Guía orientada al usuario de negocio (vendedor, cajero, almacenista, gerente).

---

## 1. Acceso

1. Abrir la URL del sistema (ej. `http://localhost:3000`).
2. Pulsar **Ingresar al sistema**.
3. Introducir correo y contraseña.
4. Tras el login, seleccionar **empresa** y **sucursal** en la barra superior.

Si no ve datos, verifique que la empresa esté seleccionada.

---

## 2. Dashboard

Muestra indicadores del periodo:

- Ventas del día y del mes  
- Ticket promedio y margen  
- Cuentas por cobrar / pagar  
- Caja y bancos  
- Artículos bajo stock mínimo  
- Gráfico de ventas por día  

Los valores se calculan desde operaciones **confirmadas** (no borradores).

---

## 3. Catálogo

**Menú → Catálogo**

- Consulta de productos (SKU, nombre, tipo, costo, precio).  
- Los productos pueden ser físicos, servicios, combos o fabricados.  
- Alta/edición avanzada también vía API o administración Django según permisos.

---

## 4. Inventario

**Menú → Inventario**

- Existencias por almacén (físico, reservado, costo promedio).  
- Las salidas de venta y entradas de compra se registran solas al confirmar documentos.  
- Conteos físicos, lotes, series y alertas están disponibles en API (`/inventory/counts/`, `/lots/`, `/alerts/`).

Buenas prácticas:

- No ajustar stock “a mano” sin documento.  
- Revisar alertas de mínimo y vencimiento.

---

## 5. Ventas

**Menú → Ventas**

- Listado de ventas: número, estado, cobro, totales.  
- Flujo típico: crear venta → líneas → confirmar (descuenta inventario) → registrar pagos.  
- Crédito: genera cuenta por cobrar si queda saldo.  
- Devoluciones reponen stock según reglas del sistema.

POS (mostrador): terminales y tickets vía API `/api/v1/pos/`.

---

## 6. Compras

**Menú → Compras**

- Órdenes de compra y estado.  
- Al recibir mercancía se actualiza inventario y, si aplica, cuentas por pagar.

---

## 7. Caja

**Menú → Caja**

- Apertura y cierre de sesión de caja (API `/api/v1/cash/`).  
- Al cerrar se calcula el teórico vs. contado y la diferencia (CA-09).

---

## 8. Reportes

**Menú → Reportes**

- Resumen de ventas del periodo.  
- Exportaciones CSV/XLSX (requieren sesión y empresa).  
- Dashboard ejecutivo consolidado.

---

## 9. Permisos

Si un botón o listado no carga, su rol puede no tener permiso. Contacte al administrador de la empresa.

---

## 10. Cerrar sesión

En el pie del menú lateral → **Cerrar sesión**.


### 8. Fiscal (V5)

**Menú → Fiscal**

1. Elige una **venta confirmada** y una **serie** → Crear documento fiscal.  
2. En el detalle, revisa totales en **USD y Bs**.  
3. **Emitir** (asigna número/control).  
4. Opcional: nota de crédito, contingencia, descargar PDF.  
5. Consulta series e impuestos en submenús.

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


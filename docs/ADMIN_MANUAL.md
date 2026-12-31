# Manual de administración – SIGE

Para administradores de tenant, empresa y operadores de plataforma RammerBot.

---

## 1. Roles del sistema

| Tipo | Alcance |
|------|---------|
| **Platform admin** | Todos los tenants (`is_platform_admin`) |
| **Owner / Admin empresa** | Configuración y datos de su empresa |
| **Operativo** | Ventas, inventario, caja según permisos del rol |

Gestión de roles y membresías: API `/api/v1/permissions/` y Django Admin.

---

## 2. Alta de empresa y estructura

1. Tenant (cliente SaaS)  
2. Empresa legal (RIF, razón social)  
3. Sucursales  
4. Almacenes por sucursal  
5. Cajas y terminales POS  
6. Usuarios + `UserMembership` (tenant, empresa, rol)

Comando de datos demo:

```bash
docker compose exec backend python manage.py seed_demo
```

---

## 3. Permisos

- Catálogo de permisos por módulo.  
- Roles con M2M a permisos.  
- La UI y la API deben respetar el mismo modelo (CA-14).  
- Nunca confiar solo en ocultar botones en el frontend.

---

## 4. Configuración fiscal

1. Impuestos y alícuotas versionadas  
2. Series de numeración (concurrencia segura)  
3. Plantillas de documento  
4. Emisión / contingencia  
5. PDF: `GET /api/v1/invoicing/documents/{id}/pdf/`

Documentos emitidos son **inmutables**; correcciones vía nota de crédito.

---

## 5. Inventario avanzado

| Función | Endpoint / acción |
|---------|-------------------|
| Conteo físico | `/inventory/counts/` → registrar → submit → approve |
| Lotes / series | `/inventory/lots/`, `/inventory/serials/` |
| Alertas | `POST /inventory/alerts/refresh/` |
| Transferencias | documentos de inventario tipo transfer |

---

## 6. Producción y restaurante

- BOM/recetas: `/api/v1/production/boms/`  
- Órdenes: `release` → `complete` (consume insumos, genera terminado)  
- Mesas y comandas: `/production/tables/`, `/table-orders/`

---

## 7. Marketing e importaciones

- Cupones: validar con `POST /marketing/coupons/validate_code/`  
- Import CSV/XLSX: `POST /imports/jobs/upload/` → revisar válidos/inválidos → `confirm`

---

## 8. Auditoría

`GET /api/v1/audit/logs/` — acciones sensibles con actor, IP y payload (CA-15).

---

## 9. Respaldos

Ver scripts en `scripts/` y **DEPLOY.md** (CA-17).

```bash
./scripts/backup_db.sh
./scripts/backup_media.sh
```

---

## 10. Django Admin

Disponible en `/admin/` (usuario staff). Usar con precaución en producción; preferir API y roles de negocio.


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


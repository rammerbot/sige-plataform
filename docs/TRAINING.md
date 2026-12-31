# Material de capacitación – SIGE

Duración sugerida: **1 jornada (6–8 h)** o dos sesiones de medio día.

---

## Módulo A – Introducción (45 min)

- Qué es SIGE y el modelo SaaS multiempresa  
- Diferencia tenant / empresa / sucursal / almacén  
- Demo de login y selector de contexto  
- **Ejercicio:** iniciar sesión y elegir empresa DEMO  

---

## Módulo B – Maestro de datos (60 min)

- Productos, categorías, precios  
- Clientes y proveedores  
- **Ejercicio:** localizar un producto en catálogo e interpretar stock  

---

## Módulo C – Ciclo de compra (60 min)

- Orden de compra → recepción → inventario → CxP  
- **Ejercicio conceptual:** trazar qué ocurre al recibir mercancía  

---

## Módulo D – Ciclo de venta y caja (90 min)

- Venta de contado y a crédito  
- Pagos parciales / mixtos  
- Devoluciones  
- Apertura/cierre de caja y diferencias  
- **Ejercicio:** interpretar una venta confirmada en listado y dashboard  

---

## Módulo E – Inventario avanzado (45 min)

- Kardex y documentos  
- Conteo físico (aprobar ajustes)  
- Alertas de mínimo  
- **Ejercicio:** refrescar alertas vía API o panel admin  

---

## Módulo F – Reportes y gerencia (45 min)

- KPIs del dashboard (base devengado vs cobrado)  
- Exportaciones  
- **Ejercicio:** explicar margen bruto del mes  

---

## Módulo G – Administración (60 min)

- Usuarios, roles, membresías  
- Series fiscales y buenas prácticas  
- Respaldos y restauración (operaciones)  
- **Ejercicio:** identificar rol de un usuario demo  

---

## Evaluación rápida (15 min)

1. ¿Por qué es obligatoria la cabecera de empresa en API?  
2. ¿Qué pasa con el stock al confirmar una venta?  
3. ¿Se puede editar una factura ya emitida?  
4. ¿Dónde se ve la diferencia de caja al cierre?  

---

## Recursos

- [Manual de usuario](./USER_MANUAL.md)  
- [Manual de administración](./ADMIN_MANUAL.md)  
- [API](./API.md)  
- Swagger: `/api/docs/`  


### Guion demo V5

1. Login demo → POS venta → confirmar/pagar.  
2. Fiscal → desde venta → emitir → PDF.  
3. Mostrar totales USD y Bs.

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


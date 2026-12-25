# Reglas de Negocio Críticas – SIGE

Estas reglas son **obligatorias** y deben cumplirse en todos los módulos.

| Código | Regla |
|--------|-------|
| **RB-001** | Aislamiento empresarial: ningún usuario puede acceder a información de organizaciones a las que no pertenece. |
| **RB-002** | Integridad de operaciones: una venta confirmada actualiza los módulos relacionados dentro de una transacción atómica. |
| **RB-003** | Existencias: no se permiten ventas con existencias insuficientes, salvo autorización y configuración expresa. |
| **RB-004** | Historial: toda operación confirmada conserva su documento de origen y sus movimientos. |
| **RB-005** | Inmutabilidad: los documentos financieros y fiscales confirmados no pueden modificarse directamente. |
| **RB-006** | Correcciones: los errores se resuelven mediante reversos o documentos correctivos. |
| **RB-007** | Multimoneda: cada movimiento conserva la moneda, importe y tasa aplicada. |
| **RB-008** | Costos: cada venta conserva el costo histórico utilizado para calcular su rentabilidad. |
| **RB-009** | Sucursales: cada movimiento identifica su ubicación operativa. |
| **RB-010** | Permisos: cada acción se verifica en el servidor. |
| **RB-011** | Deudas: los pagos se aplican a obligaciones determinadas sin generar duplicidad. |
| **RB-012** | Transferencias: un traslado interno no constituye una compra ni una venta. |
| **RB-013** | Auditoría: las operaciones críticas generan eventos de auditoría. |
| **RB-014** | Aprobaciones: los procesos sensibles permiten separación entre quien ejecuta y quien aprueba. |
| **RB-015** | Duplicidad: las integraciones y solicitudes críticas implementan mecanismos de idempotencia. |
| **RB-016** | Numeración: las numeraciones documentales se generan de forma segura y sin duplicados. |
| **RB-017** | Suscripciones: las restricciones del plan no comprometen la integridad ni la conservación de los datos históricos. |
| **RB-018** | Fechas: se almacenan fechas y horas con política coherente de zona horaria, conservando la zona operativa de cada empresa. |

## Consideraciones de desarrollo (obligatorias)

1. No desarrollar módulos aislados sin integración.
2. No colocar reglas comerciales críticas exclusivamente en JavaScript.
3. No utilizar cálculos monetarios con float.
4. No eliminar operaciones históricas.
5. No permitir cambios silenciosos de documentos confirmados.
6. No confiar en identificadores de empresa enviados desde el frontend.
7. No generar informes financieros con cálculos independientes de las operaciones.
8. No registrar movimientos de inventario sin un documento o motivo identificable.
9. No duplicar ingresos o egresos por la misma operación.
10. No modificar retroactivamente las tasas históricas.
11. No utilizar permisos visuales como único mecanismo de seguridad.
12. No generar operaciones reales mediante inteligencia artificial sin validación humana.
13. No implementar integraciones ficticias o botones sin funcionalidad.
14. No publicar el sistema sin pruebas de aislamiento multiempresa.
15. No considerar terminado un módulo hasta probar su flujo completo.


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


## Estado del proyecto (actualizado)

| Campo | Valor |
|-------|-------|
| **Versión API** | `0.16.2` |
| **Fase / bloque** | V5.1 – Fiscal legal (PDF contable, NC/ND, dual moneda) |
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


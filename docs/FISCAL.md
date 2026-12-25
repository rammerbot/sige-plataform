# Motor Fiscal y Normativa Venezolana – SIGE

## Objetivo

El módulo de facturación debe ser **independiente de la lógica comercial de las ventas**.  
Las normas fiscales se implementan mediante **reglas parametrizables y versionadas**.

## Documentos gestionados

- Facturas
- Notas de crédito
- Notas de débito
- Órdenes de entrega / Guías de despacho
- Comprobantes de retención
- Comprobantes comerciales no fiscales
- Documentos de contingencia

**Importante**: una nota de entrega y una factura fiscal **no son intercambiables**.

## Datos mínimos de cada documento fiscal

- Emisor (RIF, domicilio fiscal)
- Cliente e identificación fiscal
- Fecha y hora
- Número de documento y número de control (cuando aplique)
- Productos/servicios, cantidades, precios, descuentos
- Base imponible, alícuotas, impuestos
- Total, moneda, equivalente en moneda nacional y tasa de cambio
- Referencias a documentos relacionados

## Motor fiscal configurable

Se administran:

- Impuestos y alícuotas
- Exenciones y exoneraciones
- Retenciones
- Categorías fiscales
- Numeraciones y series
- Formatos y reglas de emisión
- Fechas de vigencia
- Documentos de contingencia

Las reglas se pueden actualizar **sin alterar documentos históricos**.

## Normativa venezolana relevante

### Providencia Administrativa SNAT/2026/00093

- Publicada en Gaceta Oficial N.º 43.484 del 21 de octubre de 2026.
- Entrada en vigencia prevista: **19 de abril de 2027** (180 días continuos).
- Establece libre elección entre:
  1. Medios digitales o electrónicos (portal/app SENIAT o imprenta digital / proveedor tecnológico autorizado).
  2. Máquinas fiscales.
- Los talonarios físicos quedan reservados para **contingencias**.
- Deroga, entre otras, la Providencia SNAT/2024/000121 (mediante SNAT/2026/00084).

### Requisitos de arquitectura

La plataforma debe prepararse para:

- Emisión digital / electrónica
- Mecanismos de contingencia
- Numeración segura y sin duplicados
- Conservación de documentos emitidos de forma inmutable
- Tasa de cambio explícita cuando la operación se pacte en moneda extranjera

> **Nota**: La existencia de una aplicación capaz de generar archivos o imprimir facturas **no constituye por sí sola** garantía de cumplimiento legal. Se requiere revisión tributaria con asesoría especializada antes de la emisión fiscal definitiva en producción.

## Documentos inmutables

Una vez emitido un documento fiscal:

- No puede modificarse silenciosamente.
- Las correcciones se realizan mediante documentos o procedimientos autorizados.
- Se conserva: documento emitido, usuario emisor, fecha/hora, numeración, historial de eventos y documento correctivo (si aplica).


### Implementación V5 en plataforma

- Emisión independiente del motor comercial: `InvoicingService.issue` / `from_sale`.
- Documentos inmutables tras emitir; correcciones vía **nota de crédito**.
- PDF autenticado: `GET /api/v1/invoicing/documents/{id}/pdf/`.
- UI dual moneda en listado y detalle.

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


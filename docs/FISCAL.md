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



## Requisitos SENIAT (Providencia SNAT/2024/000102 y SNAT/2026/00093)

Toda factura debe contener como mínimo:

1. Denominación «FACTURA»
2. Numeración consecutiva y única
3. Número de control (formato XX-NNNNNNNN, identificador de 2 dígitos + secuencial de 8)
4. Datos del emisor: razón social, domicilio fiscal, RIF
5. Fecha y hora de emisión
6. Datos del adquirente: nombre/razón social y RIF (o cédula si persona natural)
7. Descripción de bienes/servicios con cantidad y monto (exentos marcados con (E))
8. Base imponible y IVA discriminados por alícuota
9. Total
10. Si es en divisas: equivalente en Bs + tipo de cambio
11. Rango de números de control asignados («desde el N° ... hasta el N° ...»)
12. Datos de la imprenta digital autorizada (razón social, RIF, providencia, fecha)

### Configuración por empresa

En **Configuración de empresa** se registran:

- `imprenta_name`: razón social de la imprenta digital
- `imprenta_tax_id`: RIF de la imprenta
- `imprenta_authorization`: nomenclatura y fecha de la Providencia
- `control_assignment_date`: fecha de asignación del rango

En **Series documentales** se configura:

- `control_identifier`: identificador de 2 dígitos (ej. 00)
- `control_number_from` / `control_number_to`: rango asignado
- `control_number_next`: siguiente número a asignar

El número de control se genera automáticamente al emitir con formato `XX-NNNNNNNN`.

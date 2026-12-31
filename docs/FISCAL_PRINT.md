# Impresión fiscal / comercial y POS

**Versión:** 0.22.66.1 · Actualizado 2026-12-28

## Flujo POS

1. Cobro en POS → `POST /sales/sales/{id}/confirm/` con `issue_document: true`.
2. El backend confirma la venta y **emite** un documento de la serie por defecto
   (comprobante no fiscal por defecto; use `prefer_fiscal: true` o
   `create_fiscal_draft: true` para priorizar serie fiscal).
3. La respuesta incluye `fiscal_documents[]` con `id`, `number`, `control_number`,
   `is_fiscal`, `content_hash` y `pdf_url`.
4. La UI ofrece **Imprimir** y mantiene **Reimprimir / PDF** del último documento.

## Numeración e inmutabilidad

| Elemento | Comportamiento |
|----------|----------------|
| Número de documento | `prefix + next_number` atómico (`select_for_update`) |
| Número de control | Obligatorio en series `is_fiscal`; correlativo interno si no hay rango SENIAT configurado |
| Tras `status=issued` | Campos de montos, identidad fiscal y numeración **bloqueados** en `save()` |
| Correcciones | Solo Nota de Crédito / Nota de Débito referenciadas |
| Integridad | `content_hash` SHA-256 del snapshot `issued_payload` |

## Aspecto legal (Venezuela)

- El PDF incluye RIF/razón social del emisor, receptor, número, control, fecha,
  desglose de IVA, dual moneda (USD/Bs) y pie de inmutabilidad.
- **Facturación electrónica oficial** (proveedor autorizado, firma, QR de
  validación ante el ente fiscal) está modelada vía `EmissionProvider` tipo
  `digital` pero **no está certificada** en esta versión. El comprobante es
  registro interno del ERP y soporte contable.
- Cuando el régimen del contribuyente exija factura digital oficial, debe
  activarse un adaptador de proveedor certificado; hasta entonces use series
  fiscales con rangos de control asignados por su asesor y conserve los PDF.

## Endpoints útiles

- `GET /api/v1/invoicing/documents/{id}/pdf/` — PDF o HTML imprimible
- `POST /api/v1/invoicing/documents/{id}/issue/` — emitir borrador
- `POST /api/v1/invoicing/documents/from_sale/` — crear desde venta



## Modos de facturación en POS

| Modo | Uso | Serie | Receptor en PDF |
|------|-----|-------|-----------------|
| **Consumidor final** (predeterminado) | Venta rápida de mostrador | No fiscal / ticket | CONSUMIDOR FINAL |
| **Factura personalizada** | Cliente con RIF/cédula | Serie fiscal (`invoice`) | Datos del cliente (RIF, nombre, dirección) |

Ambos formatos conservan requisitos documentales VE: RIF emisor, número, control (si fiscal), fecha, desglose IVA, dual moneda e inmutabilidad.

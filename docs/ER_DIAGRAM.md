# Diagrama entidad-relación (lógico) – SIGE

Representación lógica de dominios principales. Las tablas físicas siguen convención Django (`app_model`).  
Todas las entidades de negocio relevantes incluyen `tenant_id` y, salvo excepciones, `company_id` (aislamiento multiempresa).

---

## 1. Núcleo SaaS y acceso

```
Tenant 1──* Company 1──* Branch 1──* Warehouse
Tenant 1──* Plan / Subscription
User 1──* UserMembership *──1 Role *──* Permission
UserMembership → Tenant, Company (opcional)
```

| Entidad | Descripción |
|----------|-------------|
| Tenant | Cliente SaaS |
| Company | Empresa legal |
| Branch | Sucursal |
| Warehouse | Almacén |
| User | Usuario (email = login) |
| Role / Permission | RBAC |
| UserMembership | Alcance del usuario |

---

## 2. Catálogo

```
Category / Brand / UnitOfMeasure
Product → Category, Brand, Unit
Product 1──* ProductVariant
Product 1──* ProductBarcode
SalesChannel / PriceList / ProductPrice
```

Tipos de producto: physical, service, combo, recipe, manufactured, non_inventoriable.

---

## 3. Inventario

```
StockBalance (Product + Warehouse)
StockDocument 1──* StockDocumentLine → Product, Lot?
StockMovement (kardex)
StockTransfer / StockAdjustment
StockCount 1──* StockCountLine
ProductLot / SerialNumber
StockAlert
```

Regla: toda variación de stock pasa por documento/motivo identificable.

---

## 4. Compras y proveedores

```
Supplier
PurchaseOrder 1──* lines
GoodsReceipt → actualiza Stock + opcional AccountPayable
SupplierInvoice
```

---

## 5. Ventas y clientes

```
Customer 1──* CustomerContact / Interaction / Tag
SalesOrder / Sale 1──* SaleLine / SalePayment
SalesReturn
CommissionRule / CommissionEntry
POSTerminal → POSSession → POSTicket → Sale
```

---

## 6. Finanzas

```
Currency / ExchangeRate (histórico)
CashRegister → CashSession → CashMovement
FinancialAccount → FinancialMovement
BankReconciliation
AccountReceivable / AccountPayable
Expense
```

---

## 7. Fiscal

```
Tax / TaxRate
DocumentSeries (numeración atómica)
FiscalDocument 1──* FiscalDocumentLine
FiscalDocumentEvent (auditoría de emisión)
DocumentTemplate / EmissionProvider
```

---

## 8. Fase 9

```
BillOfMaterials 1──* BOMLine → component Product
ProductionOrder → BOM, Warehouse
DiningArea → DiningTable → TableOrder → TableOrderLine
Campaign → Coupon; Promotion
ImportJob
IntegrationConnector → WebhookDelivery
Notification
AuditLog
```

---

## 9. Relaciones de flujo (operación)

```
Venta confirmada → StockDocument(sale) → StockMovement
                → SalePayment → (caja/tesorería)
                → AccountReceivable (si crédito)
                → CommissionEntry
                → opcional FiscalDocument

Recepción compra → StockDocument(purchase_receipt)
                → AccountPayable

Producción complete → consumo componentes + entrada terminado
```

---

## 10. Generar diagrama visual

Con la BD en marcha (opcional):

```bash
# Ejemplo con django-extensions + graph_models (si se instala en el entorno)
# docker compose exec backend python manage.py graph_models -a -o /tmp/er.png
```

O importar este documento en herramientas ER (dbdiagram.io, draw.io) usando las entidades listadas.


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


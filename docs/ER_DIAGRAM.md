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

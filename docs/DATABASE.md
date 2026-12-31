# Diseño de Base de Datos – SIGE

PostgreSQL es la fuente de verdad.

## Principios

- Diseño relacional normalizado.
- Claves foráneas reales.
- Identificador organizacional (tenant / company) en entidades operativas.
- No eliminación física de información histórica vinculada a operaciones financieras o fiscales.
- Uso de `Decimal` / `NUMERIC` para importes (nunca float).
- Saldos actuales reconstruibles a partir de movimientos.

## Grupos de tablas principales

### A. Plataforma y suscripciones
- tenants
- plans
- plan_features
- subscriptions
- subscription_payments
- subscription_events
- platform_users

### B. Organización
- companies
- company_settings
- branches
- warehouses
- warehouse_locations
- cash_registers
- cost_centers

### C. Usuarios y permisos
- users
- user_memberships
- roles
- permissions
- role_permissions
- user_roles
- user_branch_access
- user_sessions

### D. Clientes y proveedores
- customers
- customer_contacts
- customer_addresses
- customer_credit_limits
- customer_tags
- customer_notes
- suppliers
- supplier_contacts
- supplier_documents

### E. Catálogo
- products
- product_variants
- product_barcodes
- categories
- brands
- units_of_measure
- unit_conversions
- product_images
- product_taxes
- price_lists
- sales_channels
- product_prices

### F. Inventario
- stock_balances
- stock_movements (kardex)
- stock_documents
- stock_document_lines
- inventory_reservations
- stock_transfers
- stock_transfer_lines
- stock_adjustments
- stock_counts
- stock_count_lines
- product_lots
- serial_numbers
- stock_alerts

### G. Compras
- purchase_orders
- purchase_order_lines
- goods_receipts
- goods_receipt_lines
- supplier_invoices
- purchase_cost_allocations

### H. Ventas y POS
- sales_orders
- sales_order_lines
- sales_order_payments
- sales_documents
- sales_returns
- sales_return_lines
- sales_discounts
- sales_reservations
- sales_commissions

### I. Finanzas
- financial_accounts
- payment_methods
- financial_transactions
- transaction_allocations
- cash_sessions
- cash_movements
- bank_reconciliations
- bank_statement_lines
- receivables
- receivable_installments
- receivable_payments
- payables
- payable_installments
- payable_payments

### J. Gastos y personal
- expense_categories
- expenses
- recurring_expenses
- expense_attachments
- employees
- commission_rules
- commission_entries

### K. Fiscalidad y monedas
- currencies
- exchange_rates
- tax_types
- tax_rates
- tax_rules
- tax_rule_versions
- fiscal_documents
- fiscal_sequences
- fiscal_events

### L. Seguridad y operaciones
- audit_logs
- notifications
- import_jobs
- import_errors
- export_jobs
- file_assets
- integration_connections
- integration_logs
- system_settings

## Reglas de unicidad (ejemplos)

- SKU único por empresa
- RIF de cliente único por empresa (cuando corresponda)
- Código de sucursal único por empresa
- Código de almacén único por sucursal
- Número de documento único por emisor + serie

## Campos comunes recomendados

Todas las tablas principales deben incluir cuando corresponda:

- id
- tenant / company (identificador organizacional)
- created_at / updated_at
- created_by / updated_by
- is_active / status
- índices adecuados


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


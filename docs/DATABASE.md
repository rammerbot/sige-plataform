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

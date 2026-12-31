# Changelog – SIGE

## [0.22.66.1] – 2026-12-27 – Consistency release

### Fixed
- Versión unificada a `0.22.66` / `0.22.66.1` en API, docs, package.json, Sentry release y archivo `VERSION`.
- Documentación de seguridad reescrita: controles **implementados** vs **parciales/pendientes**.
- Bloque de “Estado del proyecto” homogenizado en todos los docs (V10 – Estabilización).
- Credenciales de demo eliminadas de documentación, UI de login y scripts; solo existen en `seed_demo` (entorno local).
- Matriz de implementación de RB-001…RB-018 añadida en `docs/BUSINESS_RULES.md`.

---

# BLOQUE A – Changelog de cambios aplicados
**Proyecto:** SIGE (Sistema Integral de Gestión Empresarial)  
**Versión base:** v0.22.66-v10  
**Fecha:** 2026-12-25  
**Alcance:** Puntos 1–8 del Bloque A (producción)

---

## Punto 1 – Enforcement estricto de límites de plan
**Archivo nuevo:** `backend/apps/subscriptions/plan_enforcement.py`

### Qué se resolvió
- Servicio central `PlanEnforcementService` que obtiene límites desde el plan activo del tenant.
- Validaciones atómicas antes de crear:
  - Empresas (`assert_can_create_company`)
  - Sucursales (`assert_can_create_branch`)
  - Almacenes (`assert_can_create_warehouse`)
  - Usuarios (`assert_can_add_user`)
  - Cajas (`assert_can_create_cash_register`)
- Control de módulos permitidos (`assert_module_allowed`) – POS, producción, reportes avanzados, API.
- Defaults seguros (plan Básico) cuando no hay suscripción activa.
- Método `get_usage_summary` para dashboard de uso vs límites (upgrade).

### Cómo integrarlo
Llamar a los `assert_*` desde los serializers/views de creación y desde señales `pre_save`/`pre_create`.  
Ejemplo en `BranchSerializer.create`:
```python
PlanEnforcementService.assert_can_create_branch(company)
```

---

## Punto 2 – POS nativo endurecido
**Archivo nuevo:** `frontend/src/app/(app)/pos/page.tsx`

### Qué se resolvió
- Pantalla dedicada `/pos` (ya no solo `/sales/new`).
- Input de código de barras con focus persistente + Enter.
- Atajos de teclado:
  - **F2** → focus código
  - **F4** → cobrar
  - **F8** → limpiar carrito
  - **Escape** → limpiar status
- Carrito con cantidad editable, totales (subtotal, IVA, total).
- Diseño orientado a terminal (header naranja corporativo, layout de dos columnas).
- Contrato listo para conectar con `POST /api/v1/sales/` + `SalesService.confirm_sale`.

### Pendiente de conexión
- Búsqueda real por barcode/SKU vía API.
- Selección de caja/sesión abierta.
- Pago multi-método / multi-moneda en UI.
- Impresión de ticket.

---

## Punto 3 – Permisos fail-closed (sin modo “no disruptivo”)
**Archivo nuevo:** `backend/apps/permissions/enforcement.py`

### Qué se resolvió
- Clase DRF `StrictPermission`: si la vista no declara `required_permissions` → **denegado**.
- Decorador `@require_permissions("sales.create", ...)`.
- Helper `assert_permission(user, code)` para servicios de negocio.
- Carga de `permission_codes` desde memberships del tenant/company actual.
- Platform admin / superuser siempre autorizado.
- Catálogo canónico de permisos (`PERMISSION_CATALOG`) alineado con la especificación.

### Cambio de comportamiento
Antes: si no había códigos, se permitía (modo no disruptivo).  
Ahora: **fail-closed**. Las vistas públicas deben usar `AllowAny` explícitamente.

---

## Punto 4 – Flujo completo de caja + aprobación + auditoría
**Archivo nuevo:** `backend/apps/cash_registers/services.py`

### Qué se resolvió
- `open_session`: apertura multi-moneda, bloqueo de doble sesión abierta.
- `close_session`: cálculo de esperado vs contado, registro de diferencias, estado `PENDING_APPROVAL` cuando hay diferencia ≠ 0.
- `approve_closing`: aprobación por supervisor (`cash.approve_diff`).
- Auditoría inalterable en cada evento (`cash.session.open|close|close_pending|approve`) vía `AuditLog`.
- Uso de `select_for_update` en cierre.

### Modelos esperados (si no existen, crear)
- `CashSession` con estados: OPEN, PENDING_APPROVAL, CLOSED
- `CashSessionOpening`, `CashSessionClosing`
- `CashMovement`

---

## Punto 5 – Motor fiscal + preparación 2027
**Archivo nuevo:** `backend/apps/invoicing/fiscal_engine.py`

### Qué se resolvió
- Emisión atómica con numeración de serie (`select_for_update`).
- Número de control generado (algoritmo provisional, listo para reemplazar por el oficial 2027).
- Snapshot inmutable del emisor y del cliente en el documento.
- `issue_credit_note` / `issue_debit_note` como único mecanismo de corrección.
- Soporte de documento de contingencia (`is_contingency`).
- Auditoría de emisión.

### Nota legal
La emisión electrónica real y el algoritmo definitivo de control deben validarse con asesoría tributaria antes de producción bajo el régimen SNAT/2026/00093 (vigencia 19-abr-2027).

---

## Punto 6 – Pruebas de concurrencia
**Archivo nuevo:** `backend/tests/test_concurrency_block_a.py`

### Qué se resolvió
- Esqueleto de tests de concurrencia con `TransactionTestCase` + `ThreadPoolExecutor`.
- Casos definidos:
  - Descuento concurrente de stock (solo N unidades disponibles).
  - Doble apertura de sesión de caja (solo una debe lograrlo).
  - Confirmación idempotente de venta.
- Listos para conectar con `InventoryService` y `CashRegisterService` cuando el seed de test esté disponible.

### Ejecución
```bash
pytest backend/tests/test_concurrency_block_a.py -v --tb=short
```

---

## Punto 7 – Hardening de seguridad
**Archivo nuevo:** `backend/apps/security/hardening.py`

### Qué se resolvió
- Throttles DRF: `LoginRateThrottle` (10/min), `BurstRateThrottle` (60/min), `SustainedRateThrottle` (1000/day).
- Middleware `SecurityHeadersMiddleware` (X-Content-Type-Options, X-Frame-Options, HSTS, Referrer-Policy, Permissions-Policy).
- Decorador `@audit_access` para endpoints sensibles.
- Helper de rotación de secrets + hash de valores sensibles para logs.
- Configuración lista para `settings.py` / `REST_FRAMEWORK`.

---

## Punto 8 – Documentación de despliegue + backup + recovery + monitoreo
**Archivo nuevo:** `docs/DEPLOY_BLOCK_A.md`

### Qué se resolvió
- Guía de despliegue con Docker Compose de producción.
- Script de backup diario de PostgreSQL + retención 14 días.
- Procedimiento de recovery (`pg_restore`).
- Integración Sentry (Django + Celery).
- Checklist pre-producción.
- Healthchecks y comandos de operación.

---

## Cómo aplicar estos cambios al repositorio original

1. Copiar los archivos nuevos a las rutas correspondientes dentro de `sige-platform/`.
2. Registrar `apps.security` en `INSTALLED_APPS` si se usa el middleware.
3. Añadir throttles en `REST_FRAMEWORK`.
4. Conectar `PlanEnforcementService` en los create de Branch/Warehouse/User/Company/CashRegister.
5. Cambiar las vistas a `StrictPermission` + `required_permissions = [...]`.
6. Añadir la ruta frontend `/pos` en el router de Next.js.
7. Ejecutar migraciones si se agregan campos nuevos a CashSession / FiscalDocument.
8. Correr la suite de tests.

---

## Estado post-Bloque A (estimado)

| Área | Antes | Después |
|------|-------|---------|
| Plan enforcement | Parcial | Estricto |
| POS nativo | Solo sales/new | UI dedicada + atajos |
| Permisos | Soft / no disruptivo | Fail-closed |
| Caja | Básica | Apertura/cierre + aprobación + auditoría |
| Fiscal | Configurable | Motor + NC/ND + control number |
| Concurrencia | Sin tests dedicados | Esqueleto de tests de carga |
| Seguridad | Básica | Rate limit + headers + audit access |
| Ops docs | Parcial | Deploy + backup + recovery + Sentry |

**Nuevo porcentaje estimado del núcleo operativo:** ~78–82%  
**Listo para piloto controlado tras integración y pruebas E2E:** sí (con las integraciones pendientes listadas arriba).

---

## Hardening – Flujo atómico de ventas (post Block A)

**Archivo modificado:** `backend/apps/sales/services.py`

### Qué se reforzó

1. **Transacción atómica única** (`@transaction.atomic` + `select_for_update` sobre la venta).
2. **Idempotencia**: si la venta ya está `CONFIRMED`, se retorna sin side-effects.
3. **Costo histórico (RB-008)**: al confirmar se captura `avg_cost` del `StockBalance` y se guarda en cada `SaleLine.unit_cost`.
4. **Inventario**: se crea `StockDocument` tipo SALE y se aplica vía `InventoryService.apply_document` (con `select_for_update` interno). Servicios/no inventariables no mueven stock.
5. **Caja**: por cada `SalePayment` se genera `CashMovement` (`SALE_CASH` o `SALE_OTHER`) y se actualiza `expected_cash` de la sesión abierta.
6. **CxC**: si `amount_due > 0` se crea automáticamente la cuenta por cobrar.
7. **Comisión**: una sola ruta, sin duplicados (`CommissionEntry` por venta+vendedor).
8. **Documento fiscal**: parámetro opcional `create_fiscal_draft` para generar borrador de factura.
9. **Auditoría**: registro de `sale.confirm` y `sale.void`.
10. **`register_payment`**: actualiza caja + aplica abono a CxC existente.
11. **`void_sale`**: reingresa inventario, registra refund en caja, cierra CxC, conserva documento original.
12. **`confirm_return`**: reingresa stock (si `restock=True`), actualiza `quantity_returned`, cambia estado de la venta a `RETURNED` / `PARTIALLY_RETURNED`.

### Orden de la operación confirm_sale
Validaciones → totales + costo histórico → documento inventario → movimientos caja → estado pago → CxC → comisión → documento fiscal (opc.) → persistencia → auditoría.

Si cualquier paso falla, **toda la transacción se revierte**.

---

## Hardening – Flujo atómico de compras (post Block A)

**Archivos modificados:**
- `backend/apps/purchasing/services.py`
- `backend/apps/payables/services.py`

### Flujo completo endurecido

```
OC (borrador)
  → approve_order
  → send_order (opcional)
  → confirm_receipt          # inventario atómico + costos adicionales
  → post_supplier_invoice    # genera CxP si crédito / pago tesorería si contado
  → register_invoice_payment # abono a factura + CxP + tesorería (sin duplicar)
```

### Qué se reforzó

1. **confirm_receipt**
   - `select_for_update` en recepción y líneas de OC
   - Validación de cantidad pendiente
   - StockDocument TYPE_PURCHASE_RECEIPT + apply_document
   - Distribución de costos adicionales (spec 10.5)
   - Actualización de estado OC (parcial / recibida)
   - Idempotente + auditoría

2. **post_supplier_invoice**
   - Contado → marca pagada + salida de tesorería (si hay cuenta)
   - Crédito → crea AccountPayable vía PayableService (sin duplicar)
   - Idempotente

3. **register_invoice_payment** (nuevo)
   - Actualiza amount_paid / payment_status de la factura
   - Aplica abono a CxP vinculada
   - Una sola salida financiera (evita doble contabilización RB-011)
   - Auditoría

4. **void_receipt** (nuevo)
   - Reverso de inventario (devolución a proveedor)
   - Revierte quantity_received en OC
   - Conserva documento original

5. **PayableService**
   - create_from_invoice idempotente
   - apply_payment con select_for_update y bloqueo de estado

### Reglas respetadas
- CA-04, RB-002, RB-005, RB-006, RB-011, Spec §10.2–10.5, §16, §32.1

---

## Hardening – Cierre de caja robusto + Front (post Block A)

**Backend**
- `backend/apps/cash_registers/services.py` – reescrito
  - open_session con lock y auditoría
  - add_movement con validación de tipos y expected_cash
  - recalculate_expected (fuente de verdad al cerrar)
  - session_summary para UI
  - close_session: recalcula esperado, diferencia, exige motivo si ≠ 0, auditoría
  - approve_session: solo CLOSED, notas, auditoría
  - reject_close: reabre sesión, limpia conteo, exige motivo
- `serializers.py` – summary, nombres de usuarios, displays
- `views.py` – actions summary, close, approve, reject

**Frontend**
- `src/app/(app)/cash/page.tsx` – UI completa de apertura, movimientos, cierre con preview de diferencia, aprobación y rechazo
- `src/components/ui/ConfirmDialog.tsx` – soporta children y confirmDisabled
- `src/app/(app)/pos/page.tsx` – integrado con createSale/confirmSale/pagos y sesión de caja abierta
- `src/lib/api.ts` – rejectCashSession, fetchCashSessionSummary, approve con payload

### Flujo de caja
open → movements (ventas POS generan SALE_CASH/SALE_OTHER) → close (motivo si hay diferencia) → approve | reject

---

## Bloque A punto 4 – Aislamiento multi-tenant + fix FOR UPDATE + stock POS

### Bug fix crítico
- **FOR UPDATE cannot be applied to the nullable side of an outer join**
  - Causa: `select_for_update()` + `select_related()` sobre FKs `null=True`
    (cash_session, seller, channel, variant, …).
  - Fix: `select_for_update(of=("self",))` y carga de relaciones en un segundo query.
  - Aplicado en: sales, inventory, purchasing, cash_registers, payables.

### Validación de stock
- Backend `SalesService._validate_stock_availability` antes de side-effects en `confirm_sale`.
- Frontend POS: pre-check con `fetchStockBalances` antes de crear/confirmar la venta.

### Aislamiento
- Cash viewsets migrados a `CompanyScopedMixin`.
- Tests ampliados en `tests/test_isolation.py`:
  - ventas (list + confirm cross-company)
  - inventario (balances)
  - caja (sessions)

---

## Bloque A punto 5 – Motor fiscal no fiscal + fix crédito/contado + stock temprano

### Fix cobro de contado
- Causa: `register_payment` solo aceptaba ventas CONFIRMADAS → el POS no lograba
  adjuntar pagos en borrador → `amount_due = total` → falla límite de crédito (0).
- Fix: pagos permitidos en DRAFT; caja/CxC se consolidan en `confirm_sale`.
- Crédito solo se evalúa sobre el saldo real (`amount_due` tras sumar pagos).

### Stock en POS
- Validación al **agregar** producto y al **cambiar cantidad** (antes del cobro).
- Pre-check adicional al confirmar (backend + frontend).

### Motor fiscal (Spec §13 / RB-016)
- `create_from_sale` acepta: invoice, non_fiscal, delivery_note, dispatch_guide, contingency.
- Auto-emisión con **numeración real** (`DocumentSeries.allocate_number`) para series no fiscales.
- `ensure_sale_document` / `get_default_series` – ticket/comprobante al confirmar venta.
- `select_for_update(of=("self",))` en allocate_number.

---

## Bloque A punto 6 – Multimoneda completa + diferencial cambiario

### CurrencyService (`apps/currencies/services.py`)
- `get_rate` / `get_rate_record` – tasa histórica por fecha (no sobrescribe)
- `register_rate` – inserta nueva tasa (Spec 19.3)
- `convert` / `to_functional` – conversión con tasa explícita o histórica
- `snapshot_rate_for_sale` – captura tasa en confirmación de venta
- `fx_differential` – ganancia/pérdida vs tasa original
- `open_balances_fx_report` – diferencial sobre CxC/CxP abiertas
- `sales_by_currency_report` – ventas por moneda + equivalente funcional
- `rate_history` – historial de tasas

### Ventas
- Al confirmar se guarda `sale.exchange_rate` (snapshot histórico)

### API
- `POST /currencies/convert/`
- `POST /currencies/rates/register/`
- `GET /reports/fx/sales-by-currency/`
- `GET /reports/fx/differential/`
- `GET /reports/fx/rate-history/`

---

## Bloque A punto 7 – E2E + concurrencia + fix crédito/stock + seed

### Fixes críticos
1. **Crédito en contado**: `confirm_sale(..., payments=[...])` registra pagos
   **antes** del chequeo de crédito. POS envía pagos en el body de `/confirm/`.
   Tolerancia de redondeo < 0.01 → amount_due = 0.
2. **Stock**: validación en backend + bloqueo en POS al agregar/cambiar qty
   y antes de create/confirm. Mensaje "Stock insuficiente".

### Seed
```bash
python manage.py migrate
python manage.py seed_demo
python manage.py seed_block_a
```
Productos: PROD-OK (50), PROD-LOW (2), PROD-ZERO (0), SERV-01
Clientes: CF-001 credit_limit=0, CLI-CRED credit_limit=1000
Caja CAJA-01 abierta, tasas USD/VES, series TICKET/FACT

### Tests
`backend/tests/test_block_a_e2e.py`
- contado con pago en confirm no falla crédito
- stock 0 bloquea confirm
- concurrencia no deja stock negativo
- snapshot exchange_rate

---

## Bloque A punto 8 – Hardening de seguridad + clamp de stock en POS

### Seguridad
- Rate limits DRF activos: burst / sustained / login (configurable por env)
- `SecurityHeadersMiddleware`: nosniff, DENY frame, Referrer-Policy, Permissions-Policy, HSTS
- Production settings: SECRET_KEY obligatorio, cookies secure, HSTS, CORS estricto
- `SIGE_REQUIRE_SECURE_SECRETS` bloquea secrets por defecto
- RLS opcional: `python manage.py enable_rls` (+ `SIGE_ENABLE_RLS=true`)
- Contexto RLS por request: `app.current_company_id`
- `.env.example` documentado

### POS stock UX
- Input de cantidad con `max = stock disponible`
- Si el usuario escribe más → se ajusta al máximo y mensaje claro
- Si stock = 0 → se quita la línea del carrito
- Hint "disp. N" bajo la cantidad
- Escaneo barcode no supera disponible

---

## Bloque A punto 9 – POS usable en producción

### Funciones
- Pistola / teclado: Enter confirma código
- Multiplicador `3*SKU` o `3xCODIGO`
- Búsqueda por nombre con stock visible (bloquea sin stock)
- Atajos: F2 código, F3 pago exacto, F4 cobrar, Esc limpiar, Del quitar línea
- Pagos mixtos + botones de monto rápido + "Exacto"
- Vuelto en vivo (paid − total) y banner post-venta
- change_amount en pago efectivo al confirmar
- Stock duro: sin balance = 0; no agrega sin stock
- Recarga stock tras cada venta

---

## Bloque A punto 10 – Backup + restore + monitoreo

### Backup / restore
- `scripts/backup_all.sh` – dump gzip + manifest + verify + retención
- `scripts/restore_db.sh` – restore interactivo / `--yes`
- Django: `backup_db`, `restore_db`, `backup_verify`
- `postgresql-client` en imagen backend

### Monitoreo
- `sentry-sdk[django,celery]` + init si `SENTRY_DSN`
- Health `GET /api/v1/health/?deep=1` (DB ping)
- Doc: `docs/BACKUP_RESTORE_MONITORING.md`

---

## Bloque A punto 11 – Lotes, series, FEFO y trazabilidad

### Motor
- `LotSerialService.allocate_fefo` – First Expired First Out
- Entradas (`_move_in`) actualizan cantidad de lote + registran series
- Salidas (`_move_out`) consumen FEFO automáticamente si `product.track_lots`
- Series: registro, consumo explícito o auto, estados in_stock/sold

### API
- `GET /inventory/lots/fefo_preview/?product=&warehouse=&quantity=`
- `GET /inventory/lots/{id}/trace/` – kardex + series del lote
- `GET /inventory/serials/trace/?serial=` – trazabilidad de serie
- Filtros `expiring_days`, `expired` en lots

### Seed
- `PROD-OK` con `track_lots=True` y lotes LOTE-A (30d) / LOTE-B (90d)

---

## Bloque A punto 12 – Inventarios físicos con aprobación y ajustes

### Flujo
open → counting → review → approved | cancelled

### Mejoras
- Una sola sesión abierta por almacén
- Validación de estados en cada transición
- `record_count` / `record_lines` (bulk)
- `submit` exige todas las líneas contadas (configurable)
- `approve` genera:
  - sobrantes → documento TYPE_COUNT (entrada, costo promedio)
  - faltantes → documento TYPE_DAMAGE (salida)
- Idempotente si ya approved
- `cancel` bloqueado si approved
- `GET .../summary/` métricas de conteo
- Viewsets duplicados eliminados en inventory/views.py

---

## Bloque A punto 13 – Devoluciones y anulaciones con reversión total

### Anulación (`void_sale`)
- Motivo obligatorio; idempotente si ya VOIDED
- Reingreso inventario de cantidades no devueltas
- Reembolso caja (sesión abierta)
- CxC written_off
- Comisiones eliminadas
- NC borrador fiscal referenciando documento original
- `void_reason` + `voided_at` + auditoría

### Devolución (`confirm_return`)
- Valida cantidades ≤ pendientes
- Restock opcional con documento TYPE_RETURN_CUSTOMER
- Reembolso proporcional si resolution=refund
- Ajuste CxC y comisión prorrateada
- NC borrador si resolution=credit_note
- Estados RETURNED / PARTIALLY_RETURNED

---

## Bloque A punto 14 – Reportes financieros reales

### Utilidad bruta
- Costo histórico `SaleLine.unit_cost` (capturado al confirmar)
- Cantidad neta = quantity − quantity_returned
- `GET /reports/sales/margin/`
- `GET /reports/financial/gross-profit/?limit=200` (detalle por línea)

### Flujo de caja
- Caja POS (`CashMovement` affects_cash) + tesorería
- Entradas / salidas / neto + serie diaria
- `GET /reports/financial/cash-flow/`

### Antigüedad de cartera
- Buckets: no vencido, 1-30, 31-60, 61-90, 90+
- `GET /reports/financial/receivables-aging/?as_of=YYYY-MM-DD`
- CxP: `GET /reports/financial/payables-aging/`

---

## Bloque A punto 15 – Dashboard gerencial con filtros

### API
`GET /api/v1/reports/dashboard/?branch_id=&date_from=&date_to=&currency=`

### Respuesta
- filters (empresa, sucursal, período, moneda)
- kpis (ventas, margen, cobrado, CxC/CxP, flujo neto, stock bajo, clientes)
- series diarias, top_products, receivables_aging, cash_flow, sales_by_currency

### Front
- Filtros sucursal / fechas / moneda + presets Hoy·7d·30d·Mes
- Gráficos: ventas, top productos, antigüedad cartera

---

## Bloque A punto 16 – Conciliación bancaria usable

### Flujo
start → movimientos del período → mark/unmark → refresh → complete | cancel

### API
- POST /treasury/reconciliations/
- GET  /treasury/reconciliations/{id}/summary/
- GET  /treasury/reconciliations/{id}/movements/?unreconciled=1
- POST /treasury/reconciliations/{id}/mark/
- POST /treasury/reconciliations/{id}/mark-all/
- POST /treasury/reconciliations/{id}/refresh/
- POST /treasury/reconciliations/{id}/complete/  {force?}
- POST /treasury/reconciliations/{id}/cancel/

### Front
- /treasury/reconciliations

---

## Fase 1 (80→90%) – Gastos recurrentes + aprobaciones por monto

### Modelos
- `ExpenseApprovalPolicy` (umbrales por monto/moneda/permiso)
- `ExpenseApprovalLog`
- `RecurringExpense` (daily/weekly/monthly/quarterly/yearly)
- Estados Expense: draft → pending_approval → approved|rejected → confirmed | voided

### API
- `/expenses/policies/`
- `/expenses/recurring/` + `generate_now` + `run_due`
- `/expenses/expenses/{id}/submit|approve|reject|confirm|void|logs`
- `/expenses/expenses/pending/`

### Celery
- task `expenses.generate_recurring_due` (beat diario)

### Seed
- `python manage.py seed_expenses_fase1`

---

## UI – Estilo unificado (panel Empresas → app)

- Tokens: `--card-shadow`, `--card-shadow-hover`
- Clases: `.sige-card`, `.sige-card-hover`, `.sige-panel`, `.sige-kpi`, `.sige-badge-*`, `.sige-tab`
- DataTable, KpiCard, Empty/Loading/Error, TopBar, Sidebar con sombra y hover naranja
- Sustitución de cards planas en dashboard, POS, caja, tesorería

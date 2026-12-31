# Consolidación fiscal

## Fuente única
`apps.invoicing.services.InvoicingService` + `DocumentSeries`.

## Retirado
`apps.invoicing.fiscal_engine.FiscalEngine` — cualquier import debe migrarse.
El módulo solo lanza RuntimeError/AttributeError a propósito.

## Plan SaaS
`PlanEnforcementService.assert_can_issue_fiscal` / `assert_can_use_digital_emission`
se invocan desde el flujo de emisión.

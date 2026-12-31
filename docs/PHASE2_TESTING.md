# Fase 2 — Cintillo / sesión (TopBar)

## Qué cambió
- `GET /api/v1/auth/me/` incluye `company_display`, `branch_display` y `plan` (flags + límites).
- TopBar muestra: nombre comercial · RIF · sucursal, badge de plan, selectores solo si el plan/permite varias.

## Testeo manual

1. Login demo (plan Profesional por seed).
2. Mira el cintillo bajo el título de página:
   - Nombre comercial (o razón social)
   - RIF si existe
   - Sucursal
   - Badge del plan (ej. Profesional)
3. Hover en el badge: tooltip fiscal/digital.
4. Con una sola empresa y `max_companies=1`: no debe molestar un selector vacío; se muestra texto fijo.
5. Cambia a plan Básico (Admin suscripción): recarga; badge "Básico"; selectores ocultos si solo hay 1 sucursal.

## API

```bash
# Con token + X-Company-ID
curl -s -H "Authorization: Bearer $TOKEN" -H "X-Company-ID: $CID" \
  http://localhost:8200/api/v1/auth/me/ | jq '.company_display, .plan'
```

Esperado:
- `company_display.display_name` = trade_name o legal_name
- `plan.flags.fiscal_invoicing` / `digital_emission` según plan
- `plan.limits.max_branches` etc.

## Checklist
| # | Prueba | ☐ |
|---|--------|---|
| 1 | me devuelve plan + company_display | |
| 2 | Cintillo muestra nombre comercial | |
| 3 | RIF visible si está cargado | |
| 4 | Badge de plan | |
| 5 | Selector empresa oculto en 1 empresa | |
| 6 | Selector sucursal oculto en 1 sucursal | |

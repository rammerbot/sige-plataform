# Política de identidad de empresa

## Fuente de verdad
Modelo `Company` (+ `CompanySettings` para operación e imprenta).

| Campo | Tenant (settings/company) | Platform admin |
|-------|---------------------------|----------------|
| trade_name, legal_name, tax_id, dirección | Sí (`/profile/`) | Sí |
| Operación (stock, IVA, fiscal_enabled) | Sí (`/settings/`) | Sí (vía empresa) |
| Imprenta digital + rangos de control | No | Sí (`/digital-imprint/`) |
| Plan / suscripción | Solo lectura | Sí (Suscripciones) |

No mantener formularios duplicados con lógica distinta.

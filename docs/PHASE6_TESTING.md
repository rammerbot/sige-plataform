# Fase 6 — Frontend permisos de plan

## Qué hace
- `PlanGuard`: bloquea rutas según `routePlanFlags.ts`
- Sidebar: oculta ítems sin flag (Series fiscales, Producción, Integraciones, Reportes avanzados)
- `PlanBanner` en documentos fiscales si el plan no es fiscal
- `/auth/me` flags: production, advanced_reports

## Rutas protegidas por plan
| Ruta | Flag |
|------|------|
| /fiscal/series | fiscal_invoicing |
| /pos | pos |
| /production | production |
| /integrations | api |
| /reports | advanced_reports |

## Pruebas
1. Tenant Básico: menú sin Series; al ir a /fiscal/series → pantalla upgrade
2. Tenant Pro: Series visible
3. Platform admin: sin bloqueo de plan
4. Dashboard ?plan=1 tras redirección

## Checklist
| # | Prueba | ☐ |
|---|--------|---|
| 1 | Sidebar oculta series en Básico | |
| 2 | PlanGuard bloquea URL directa | |
| 3 | Pro ve series | |
| 4 | Platform admin no bloqueado | |

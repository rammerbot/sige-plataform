# Fase 7 — Pruebas de punta a punta (planes + fiscal + UX)

## Preparación
```bash
docker compose up -d --build
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py seed_demo
docker compose exec backend pytest tests/test_phase1_plan_fiscal.py -q
```

## Matriz de aceptación

### A. Planes y features
| # | Caso | Esperado |
|---|------|----------|
| A1 | Seed: basic sin fiscal/digital | features false |
| A2 | Seed: professional fiscal+digital | features true |
| A3 | Platform → Planes → editar features | Persiste y /auth/me refleja |
| A4 | Assign plan Básico al tenant demo | POS solo ticket |

### B. Cintillo y empresa usuario
| # | Caso | Esperado |
|---|------|----------|
| B1 | Guardar trade_name en /settings/company | Cintillo actualiza |
| B2 | RIF en empresa | Visible en cintillo |
| B3 | Badge de plan | Coincide con suscripción |

### C. POS / punto de venta
| # | Caso | Esperado |
|---|------|----------|
| C1 | Básico: UI documento | Solo ticket |
| C2 | Pro: factura personalizada + cliente | FACT emitida |
| C3 | Prefer_fiscal en Básico (API) | Ticket forzado |

### D. PlanGuard / menú
| # | Caso | Esperado |
|---|------|----------|
| D1 | Básico /fiscal/series | Bloqueo plan |
| D2 | Pro /fiscal/series | Acceso |
| D3 | Platform admin | Sin bloqueo plan |

### E. Platform empresas (UX Fase 7)
| # | Caso | Esperado |
|---|------|----------|
| E1 | Tab Empresas al abrir | **Sin** formulario de alta visible |
| E2 | Botón "+ Nueva empresa" | Abre formulario |
| E3 | Editar empresa Pro | Bloque fiscal + imprenta cargados/guardables |
| E4 | 2ª empresa en Básico | Error de límite |

### F. Fiscal empresa
| # | Caso | Esperado |
|---|------|----------|
| F1 | fiscal_enabled + imprenta vía platform PATCH | Guardado en CompanySettings |
| F2 | PDF / documento usa legal_name + tax_id | Correcto |

## Automatizado
```bash
docker compose exec backend pytest tests/test_phase1_plan_fiscal.py tests/test_isolation.py -q
```

## Criterio de cierre Fase 7
- [ ] A1–A4
- [ ] B1–B3
- [ ] C1–C3
- [ ] D1–D3
- [ ] E1–E4
- [ ] F1–F2

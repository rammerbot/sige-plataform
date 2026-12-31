# Fase 5 — Superusuario / platform

## Endpoints nuevos
- `GET/PUT /api/v1/platform/plans/{id}/features/`
- `GET/POST /api/v1/platform/subscriptions/`
- `POST /api/v1/platform/subscriptions/assign/` `{tenant, plan}`
- `POST /api/v1/platform/companies/` con validación de plan + sucursal/almacén MAIN

## UI Panel plataforma
Pestañas: Empresas | Planes | Suscripciones | Usuarios | Crear cuenta

## Pruebas
1. Login platform admin → /platform
2. Planes → Editar features de Básico/Pro
3. Suscripciones → asignar basic a un tenant → en POS solo ticket
4. Empresas → crear 2ª empresa en tenant Básico → error de límite
5. Editar empresa: trade_name / legal_name / RIF
6. Crear cuenta con plan_id Profesional

## Checklist
| # | Prueba | ☐ |
|---|--------|---|
| 1 | Features plan editable | |
| 2 | Assign plan cambia comportamiento POS | |
| 3 | Límite empresas enforced | |
| 4 | Form empresa comercial vs fiscal | |
| 5 | Crear cuenta con plan | |

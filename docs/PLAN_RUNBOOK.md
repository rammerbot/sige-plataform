# Runbook: planes y suscripciones

## Tras deploy / demo
```bash
python manage.py migrate
python manage.py ensure_subscriptions
# o demo:
python manage.py seed_demo   # solo si DEBUG o SIGE_ALLOW_SEED=true
```

## Verificar contrato
```bash
pytest tests/test_plan_contract.py tests/test_e2e_plan_sales_flow.py -q
```

## Assign manual
POST `/api/v1/platform/subscriptions/assign/` `{"tenant":"...","plan":"..."}`
GET `/api/v1/auth/me/` con `X-Company-ID` → `plan.code`

# Fase 1 — Cómo testear cada implementación

## Requisitos
```bash
docker compose up -d --build
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py seed_demo
```

---

## 1. Features de plan en base de datos

**Qué validar:** Básico 1/1/1 sin fiscal/digital; Profesional con fiscal + digital.

```bash
docker compose exec backend python manage.py shell -c "
from apps.subscriptions.models import Plan, PlanFeature
for p in Plan.objects.all().order_by('sort_order'):
    print('==', p.code, p.name)
    for f in p.features.order_by('key'):
        print(f'  {f.key}={f.value}')
"
```

**Esperado**
- `basic`: max_branches=1, max_warehouses=1, feature_fiscal_invoicing=false, feature_digital_emission=false
- `professional`: feature_fiscal_invoicing=true, feature_digital_emission=true
- `enterprise`: digital=true, multiempresa

Si los valores viejos quedaron: vuelve a correr `seed_demo` (usa update_or_create) o edita en Admin → Planes.

---

## 2. Enforcement de límites (pytest)

```bash
docker compose exec backend pytest tests/test_phase1_plan_fiscal.py -q
```

**Esperado:** todos los tests en verde.

Manual en shell:
```bash
docker compose exec backend python manage.py shell -c "
from apps.subscriptions.models import Subscription
from apps.subscriptions.plan_enforcement import PlanEnforcementService
sub = Subscription.objects.select_related('plan','tenant').first()
t = sub.tenant
print(sub.plan.code, PlanEnforcementService.get_limits(t))
"
```

---

## 3. Segunda sucursal en plan Básico (API)

1. En Admin: pon la suscripción del tenant demo en plan **basic** (o crea tenant de prueba).
2. Con token y headers `X-Tenant-ID`, `X-Company-ID`:

```http
POST /api/v1/branches/
{ "code": "S2", "name": "Segunda" }
```

**Esperado:** 400 con mensaje de límite de sucursales.

Con plan **professional** y una sola sucursal: debe permitir crear la segunda.

---

## 4. Facturación fiscal vs ticket

### 4.1 Plan Básico
- Confirmar venta con `prefer_fiscal: true` o factura personalizada.
- **Esperado:** documento TICKET (no FACT) o error claro de plan; la venta no debe quedar sin cobrar por un 500.

### 4.2 Plan Profesional (demo por defecto tras seed)
- Venta consumidor final → TICKET.
- Venta factura personalizada → FACT emitida, con número/control.

```bash
# Health
curl -s http://localhost:8200/api/v1/health/
```

Revisa en Admin o API el `document_type` / `series.is_fiscal` del FiscalDocument.

---

## 5. Emisión digital (solo Profesional+)

1. Plan Básico + documento con `EmissionProvider` tipo `digital` → al emitir, evento de “digital omitida” o no `emission_sent` exitoso por plan.
2. Plan Profesional + provider digital configurado → evento `emission_sent` (stub/HTTP).

Shell de verificación de flags:
```bash
docker compose exec backend python manage.py shell -c "
from apps.tenants.models import Tenant
from apps.subscriptions.plan_enforcement import PlanEnforcementService
for t in Tenant.objects.all()[:5]:
    lim = PlanEnforcementService.get_limits(t)
    print(t.slug, 'fiscal', lim.allow_fiscal_invoicing, 'digital', lim.allow_digital_emission)
"
```

---

## 6. Segunda empresa

Como platform admin:

```http
POST /api/v1/companies/
{ "tenant": "<uuid>", "code": "C2", "name": "Otra", "legal_name": "Otra CA" }
```

Tenant en Básico/Pro con ya 1 empresa → **400 límite**.  
Tenant Empresarial con cupo → 201.

---

## 7. Checklist rápido post-deploy

| # | Prueba | OK |
|---|--------|----|
| 1 | seed features correctas | ☐ |
| 2 | pytest phase1 | ☐ |
| 3 | Básico no crea 2ª sucursal | ☐ |
| 4 | Básico no emite FACT | ☐ |
| 5 | Pro emite FACT | ☐ |
| 6 | Pro flag digital true | ☐ |
| 7 | Admin Planes muestra features | ☐ |

---

## Orden recomendado al desarrollar

1. Correr migrate + seed  
2. pytest plan fiscal  
3. Probar límites branch/company en API  
4. Probar una venta ticket y una factura en Pro  
5. Cambiar suscripción a basic y repetir venta “factura” → debe degradar a ticket  

No pases a Fase 2 (cintillo) hasta tener ✅ en filas 1–5 del checklist.

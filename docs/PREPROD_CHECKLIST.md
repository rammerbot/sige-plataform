# Checklist pre-producción SIGE

## Configuración
- [ ] `DJANGO_SETTINGS_MODULE=config.settings.production`
- [ ] `DEBUG=False` (forzado en production.py)
- [ ] `SECRET_KEY` fuerte desde entorno
- [ ] `ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS`
- [ ] HTTPS / `SECURE_SSL_REDIRECT=true`
- [ ] `SIGE_ALLOW_SEED=false` (default); no ejecutar `seed_demo` en prod
- [ ] Credenciales demo no publicadas; usuarios demo eliminados o desactivados

## Datos y migraciones
- [ ] `python manage.py migrate`
- [ ] `python manage.py ensure_subscriptions` (tenants con plan)
- [ ] Backup verificado (`docs/BACKUP_RESTORE_MONITORING.md`)

## Salud
- [ ] `GET /api/v1/health/` → 200
- [ ] Frontend build (`npm run build`) sin errores
- [ ] Login admin platform + tenant demo/prod

## Plan / fiscal
- [ ] `pytest tests/test_plan_contract.py tests/test_phase1_plan_fiscal.py -q`
- [ ] Assign plan → `/auth/me` refleja `plan.code`
- [ ] POS Básico = ticket; Pro = FACT con control

## Operación
- [ ] Logs centralizados; no `except: pass` sin log en rutas críticas
- [ ] Rate limit login activo
- [ ] Celery worker/beat healthy si se usan tareas

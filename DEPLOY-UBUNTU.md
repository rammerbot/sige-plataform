# SIGE – despliegue Ubuntu 24.04 + nginx + Docker

## Dominio
- Frontend/API: https://sige.rammerbot.com
- Backend host: 127.0.0.1:8200 → contenedor :8000
- Frontend host: 127.0.0.1:3200 → contenedor :3000

## .env (resumen)
```
DEBUG=False
DJANGO_SETTINGS_MODULE=config.settings.production
ALLOWED_HOSTS=sige.rammerbot.com,127.0.0.1,localhost
CORS_ALLOWED_ORIGINS=https://sige.rammerbot.com
CSRF_TRUSTED_ORIGINS=https://sige.rammerbot.com
NEXT_PUBLIC_API_URL=https://sige.rammerbot.com/api/v1
SECURE_SSL_REDIRECT=1
```

## Build frontend
El contexto `frontend/` debe incluir `src/` completo (no ~7 KB).
Si el VPS tiene poca RAM, crea swap 2–4G o ejecuta `npm run build` en el host
y usa imagen runner solo con `.next/standalone`.

```bash
docker compose -f docker-compose.prod.yml --env-file .env build --no-cache
docker compose -f docker-compose.prod.yml --env-file .env up -d
```

## Nginx
- `/` → 127.0.0.1:3200
- `/api/` → 127.0.0.1:8200

# Backend unhealthy – diagnóstico rápido

```powershell
docker compose logs backend --tail 200
docker compose ps
```

## Causas frecuentes

1. **Migraciones fallidas** – ver el traceback en logs.
2. **`.env` con `SIGE_REQUIRE_SECURE_SECRETS=true` en desarrollo** – quitar o poner `false`.
3. **Volumen montado desactualizado** – asegúrate de descomprimir el ZIP completo sobre `sige-platform`.
4. **Healthcheck timeout** – el backend tarda en migrar; `start_period` es 120s.

## Reinicio limpio (conserva datos)

```powershell
docker compose down
docker compose up -d --build
docker compose logs -f backend
```

## Seed tras levantar

```powershell
docker compose exec backend python manage.py seed_demo
docker compose exec backend python manage.py seed_block_a
```

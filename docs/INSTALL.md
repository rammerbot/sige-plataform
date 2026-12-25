# Manual de instalación – SIGE

**Producto:** Sistema Integral de Gestión Empresarial (SIGE)  
**Familia:** RammerBot  
**Versión documentada:** 0.10.x

---

## 1. Requisitos previos

| Componente | Mínimo recomendado |
|------------|-------------------|
| SO | Ubuntu 22.04 LTS / Windows 10+ con Docker Desktop |
| Docker | Engine 24+ / Compose v2 |
| CPU | 2 vCPU |
| RAM | 4 GB (8 GB recomendado) |
| Disco | 20 GB libres |
| Puertos libres | 3000 (frontend), 8000 (API), 5432 (Postgres opcional), 80/443 (prod) |

---

## 2. Instalación en desarrollo

### 2.1 Obtener el código

```bash
# Extraer el paquete de entrega o clonar el repositorio
cd sige-platform
cp .env.example .env
```

### 2.2 Variables mínimas (`.env`)

```env
DEBUG=True
SECRET_KEY=dev-change-me
POSTGRES_DB=sige
POSTGRES_USER=sige
POSTGRES_PASSWORD=sige_secure_password
POSTGRES_HOST=db
REDIS_URL=redis://redis:6379/0
CORS_ALLOWED_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1
```

### 2.3 Levantar servicios

```bash
docker compose up -d --build
# Esperar a que db y backend estén healthy
docker compose ps
docker compose exec backend python manage.py seed_demo
curl http://localhost:8000/api/v1/health/
```

### 2.4 Acceso

| Servicio | URL |
|----------|-----|
| Frontend | http://localhost:3000 |
| API | http://localhost:8000/api/v1/ |
| Swagger | http://localhost:8000/api/docs/ |
| Schema OpenAPI | http://localhost:8000/api/schema/ |

**Usuario demo:** `demo@sige.rammerbot.com` / `Demo1234!`  
**Admin plataforma:** `admin@rammerbot.com` / `Admin1234!`

---

## 3. Instalación en producción

Ver **[DEPLOY.md](./DEPLOY.md)** y usar:

```bash
cp .env.prod.example .env.prod
# completar secretos y dominios
docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build
```

---

## 4. Verificación post-instalación

1. `GET /api/v1/health/` → `status: ok`
2. Login demo en frontend o `POST /api/v1/auth/login/`
3. `docker compose exec backend python -m pytest tests/ -v` (desarrollo)
4. Selector de empresa/sucursal visible tras login

---

## 5. Problemas frecuentes

| Síntoma | Acción |
|---------|--------|
| Backend unhealthy | `docker compose logs backend --tail 100` |
| DB unhealthy | Puerto 5432 ocupado; ver logs `db` |
| Login falla | `python manage.py seed_demo` (resetea passwords) |
| CORS en frontend | Añadir origen en `CORS_ALLOWED_ORIGINS` |

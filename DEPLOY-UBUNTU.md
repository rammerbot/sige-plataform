# SIGE v0.23.12 – despliegue Ubuntu 24.04 + nginx (host) + Docker

Nginx ya está instalado en el servidor. Docker Compose solo levanta app, DB y Redis.

## Dominio de referencia
- Público: https://sige.rammerbot.com
- Backend contenedor: 127.0.0.1:8200 → :8000
- Frontend contenedor: 127.0.0.1:3200 → :3000

## 1. Variables de entorno
```bash
cd /ruta/sige-platform
cp .env.prod.example .env
# Editar SECRET_KEY (>=50 chars), POSTGRES_PASSWORD, ALLOWED_HOSTS,
# CORS_*, CSRF_*, NEXT_PUBLIC_API_URL
```

## 2. Build y arranque
```bash
docker compose -f docker-compose.prod.yml --env-file .env build --no-cache
docker compose -f docker-compose.prod.yml --env-file .env up -d
docker compose -f docker-compose.prod.yml logs -f backend
```

Si el VPS tiene poca RAM al construir el frontend, crea swap (2–4G) o construye en otra máquina y carga la imagen.

## 3. Nginx del host
Usar o adaptar `docker/nginx/conf.d/sige.conf`. Ejemplo mínimo (proxy a contenedores):

```nginx
upstream sige_backend { server 127.0.0.1:8200; keepalive 32; }
upstream sige_frontend { server 127.0.0.1:3200; keepalive 16; }

server {
    listen 80;
    server_name sige.rammerbot.com;
    # Redirigir a HTTPS si corresponde...

    location = /api/v1/health/ {
        proxy_pass http://sige_backend;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
    location /api/ {
        proxy_pass http://sige_backend;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 120s;
    }
    location /admin/ {
        proxy_pass http://sige_backend;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
    location /static/ {
        proxy_pass http://sige_backend;
        expires 7d;
    }
    location /media/ {
        proxy_pass http://sige_backend;
        expires 1d;
    }
    location / {
        proxy_pass http://sige_frontend;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
```

Importante: enviar `X-Forwarded-Proto` para que `SECURE_SSL_REDIRECT` y cookies secure funcionen detrás del proxy.

## 4. Verificación
```bash
curl -s http://127.0.0.1:8200/api/v1/health/
curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:3200/
```

## Cambios de producción incluidos en este paquete
- Entrypoint embebido en la imagen (build context = raíz del repo)
- Dockerfile.backend.prod con libs de WeasyPrint
- NEXT_PUBLIC_API_URL como build-arg del frontend
- Volúmenes persistentes media_data y static_data
- requirements de prod sin pytest
- Versión unificada 0.23.12

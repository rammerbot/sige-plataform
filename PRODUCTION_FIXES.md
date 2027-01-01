# Correcciones de producción – SIGE 0.23.12

## Crítico
1. **Entrypoint en la imagen**: build context = raíz del repo; `Dockerfile.backend.prod` copia `docker/entrypoint.backend.py` dentro de `/app/docker/`.
2. **Dockerfile de producción**: compose usa `docker/Dockerfile.backend.prod` (no el de desarrollo).
3. **WeasyPrint**: instaladas libs de sistema (pango, cairo/gdk-pixbuf, fonts).
4. **NEXT_PUBLIC_API_URL**: pasado como `build.args` al servicio frontend.

## Alto / medio
5. **requirements**: `prod.txt` sin pytest/factory-boy; `base.txt` limpio de deps de test.
6. **Volúmenes**: `media_data` y `static_data` persistentes.
7. **Healthcheck**: `start_period` 120s para migraciones.
8. **Versiones unificadas** a 0.23.12 (VERSION, package.json, SPECTACULAR, health, Sentry release, README).
9. **Nginx del host**: configs actualizadas a `127.0.0.1:8200/3200` (no nombres de servicio Docker).
10. **Secrets**: validación de SECRET_KEY en `production.py`.

## Notas
- No se añade contenedor nginx: el servidor ya tiene instalación global.
- Tras desplegar, enlazar `docker/nginx/conf.d/sige.conf` en el nginx del host y recargar.

## Fix adicional (build frontend en VPS)
- `package-lock.json` apuntaba a registry privado `http://35.245.43.102/npm/` (inaccesible en el servidor).
- Reescrito a `https://registry.npmjs.org/`.
- Dockerfile frontend: verifica que exista `node_modules/.bin/next` y usa `npm run build`.

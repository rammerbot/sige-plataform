# Documentación de seguridad – SIGE

**Versión:** `0.22.66.1` · **Fecha:** 2026-12-27

## Controles implementados (activos)

| Control | Estado | Notas |
|---------|--------|-------|
| Autenticación JWT (access + refresh) | Activo | Access ~60 min, refresh 7 días, rotación de refresh |
| Aislamiento multi-tenant / multi-empresa | Activo | Headers `X-Tenant-ID` / `X-Company-ID` / `X-Branch-ID` + filtrado en queryset + tests de isolation |
| Soft-delete | Activo | Documentos históricos no se borran físicamente |
| Documentos fiscales inmutables tras emisión | Activo | Correcciones solo vía NC/ND |
| Cabeceras de seguridad | Activo | HSTS (prod), secure cookies, XSS, nosniff, X-Frame-Options DENY |
| Rate limiting | Activo | Burst / sustained / login (stricter en production settings) |
| Auditoría de acciones sensibles | Activo | App `audit`, endpoint `/api/v1/audit/logs/` |
| Secretos por variables de entorno | Activo | Nunca embebidos en imagen Docker de producción |
| Permisos granulares en backend | Activo | `StrictPermission` / códigos por rol; platform admin bypass |
| Throttling de login | Activo | Configurable vía env (`THROTTLE_LOGIN`) |

## Controles parciales o en mejora

| Control | Estado | Notas |
|---------|--------|-------|
| Row Level Security (PostgreSQL) | Opcional | Helper `apply_rls_db_context`; desactivado por defecto (`SIGE_ENABLE_RLS`) |
| Content-Security-Policy | Pendiente | Recomendado añadir CSP estricta en Nginx / Next.js |
| Blacklist de refresh tokens | Pendiente | Logout seguro completo |
| Fail-closed de contexto company | Parcial | Algunas vistas aún toleran ausencia de `X-Company-ID` |

## Roles y permisos (implementado)

**UI**
- `/settings/roles` — catálogo de permisos por módulo, crear/editar roles, asignar `permission_codes`
- `/settings/users` — membresías por empresa, asignar rol y activar/desactivar

**API**
- `GET /api/v1/permissions/catalog/`
- `GET/POST/PATCH /api/v1/permissions/roles/`
- `GET/PATCH /api/v1/permissions/memberships/`
- `GET /api/v1/auth/me/` → `permission_codes`, `memberships[].permission_codes`

**Front**
- `useAuth().permissionCodes` y `hasPermission(code)`
- Menú filtrado por permisos en ítems sensibles

**Nota de seguridad:** el backend es la fuente de verdad. Los permisos de UI son solo UX; toda acción se valida en el servidor (RB-010).

## Recomendaciones operativas

1. Rotar `SECRET_KEY` y passwords de BD periódicamente.
2. No exponer el puerto de Postgres ni Redis al host en producción (ya así en `docker-compose.prod.yml`).
3. Usar TLS terminado en Nginx o balanceador.
4. Restringir CORS a dominios reales.
5. Revisar logs de `django.security` y fallos de login.
6. Backups cifrados fuera del servidor de aplicación.
7. No publicar credenciales de `seed_demo` fuera del entorno local.
8. Activar `SIGE_ENABLE_RLS=true` tras validar políticas en staging.

## Credenciales de desarrollo

Las cuentas de demostración **solo** se crean con:

```bash
docker compose exec backend python manage.py seed_demo
```

El comando imprime email y contraseña en consola. **Prohibido** usar esas cuentas o contraseñas en producción o en documentación pública.

## Estado del proyecto (actualizado)

| Campo | Valor |
|-------|-------|
| **Versión** | `0.22.66.1` |
| **Versión API** | `0.22.66` |
| **Fase / bloque** | V10 – Estabilización (núcleo operativo completo) |
| **Fecha** | 2026-12-27 |
| **Stack** | Django 5.1 + DRF · Next.js 14 · PostgreSQL · Redis · Celery · Docker |

### Bloques operativos (cerrados en esta versión)

| Bloque | Alcance |
|--------|---------|
| V1 | POS / ventas (USD+Bs, multipago, caja, devoluciones, ticket) |
| V2 | Proveedores, OC, recepción→stock, factura proveedor, CxP |
| V3 | Existencias, kardex, transferencias, conteo físico, alertas |
| V4 | Caja, CxC, gastos, tesorería, CxP |
| V5 | Documentos fiscales desde venta, emisión, NC, PDF, series, impuestos |
| V6–V9 | Producción (BOM), notificaciones, marketing, imports, integraciones |
| **V10** | Comisiones, config empresa, menú por permisos, estabilización |

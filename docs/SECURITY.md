# Documentación de seguridad – SIGE

## Controles implementados

- Autenticación JWT (access corto + refresh)
- Aislamiento multi-tenant / multi-empresa en backend (no confiar solo en el frontend)
- Soft-delete y documentos fiscales inmutables tras emisión
- Cabeceras de seguridad en producción (HSTS, secure cookies, XSS, nosniff)
- Rate limit básico en Nginx (`/api/`)
- Auditoría de acciones sensibles (`/api/v1/audit/logs/`)
- Secretos solo por variables de entorno (nunca en imagen)

## Recomendaciones operativas

1. Rotar `SECRET_KEY` y passwords de BD periódicamente.
2. No exponer el puerto de Postgres ni Redis al host en producción.
3. Usar TLS terminado en Nginx o balanceador.
4. Restringir CORS a dominios reales.
5. Revisar logs de `django.security` y fallos de login.
6. Backups cifrados fuera del servidor de aplicación.

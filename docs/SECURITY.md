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


---

## Estado del proyecto (actualizado)

| Campo | Valor |
|-------|-------|
| **Versión API** | `0.16.0` |
| **Fase / bloque** | V5 – Fiscal / Facturación (UI + motor backend) |
| **Fecha doc.** | 2026-12-25 |
| **Stack** | Django 5.1 + DRF · Next.js 14 · PostgreSQL · Redis · Celery · Docker |

### Bloques cerrados (operativos)

| Bloque | Alcance UI |
|--------|------------|
| V1 | POS / ventas (USD+Bs, multipago, caja, devoluciones, ticket) |
| V2 | Proveedores, OC, recepción→stock, factura proveedor, CxP |
| V3 | Existencias, kardex, transferencias, conteo físico, alertas |
| V4 | Caja, CxC, gastos, tesorería, CxP |
| **V5** | Documentos fiscales desde venta, emisión, NC, PDF, series, impuestos |

### Ejecución local

```bash
cp .env.example .env
docker compose up -d --build
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py seed_demo
# API  http://localhost:8000/api/v1/health/
# Front http://localhost:3000
# Docs  http://localhost:8000/api/docs/
```

**Demo:** `demo@sige.rammerbot.com` / `Demo1234!`  
**Admin:** `admin@rammerbot.com` / `Admin1234!`

### Dual moneda (USD + Bs)

- **POS / ventas:** tasa BCV o manual; montos en ambas monedas.
- **Fiscal (V5):** listado y detalle muestran **Total USD** y **Total Bs** usando `exchange_rate` del documento o tasa BCV de referencia.
- **Finanzas (V4):** documentos en una moneda; equivalencia completa en formularios de caja/CxC/CxP pendiente de homogenizar (V4.1).

### Rutas UI relevantes V5

- `/fiscal` – documentos + crear desde venta  
- `/fiscal/[id]` – emitir, NC, contingencia, PDF  
- `/fiscal/series` – series y proveedores de emisión  
- `/fiscal/taxes` – impuestos, alícuotas, categorías  

### API fiscal (prefijo `/api/v1/`)

- `GET/POST /invoicing/documents/` · `POST .../from_sale/` · `POST .../{id}/issue/`  
- `POST .../{id}/credit_note/` · `POST .../{id}/contingency/` · `GET .../{id}/pdf/`  
- `GET /invoicing/series/` · `GET /invoicing/providers/`  
- `GET /taxes/taxes/` · `GET /taxes/tax-rates/` · `GET /taxes/fiscal-categories/`


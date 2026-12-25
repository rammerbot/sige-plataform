# Documentación de API – SIGE

## 1. Acceso interactivo

| Recurso | URL (desarrollo) |
|---------|------------------|
| Swagger UI | http://localhost:8000/api/docs/ |
| Schema OpenAPI 3 | http://localhost:8000/api/schema/ |
| Health | http://localhost:8000/api/v1/health/ |

El schema se genera con **drf-spectacular** a partir de las vistas DRF.

---

## 2. Autenticación

```http
POST /api/v1/auth/login/
Content-Type: application/json

{"email": "demo@sige.rammerbot.com", "password": "Demo1234!"}
```

Respuesta: `access`, `refresh`, `user`, `memberships`.

```http
Authorization: Bearer <access>
POST /api/v1/auth/refresh/
{"refresh": "<refresh>"}
GET /api/v1/auth/me/
```

---

## 3. Contexto multiempresa

```http
X-Company-ID: <uuid>
X-Tenant-ID: <uuid>
X-Branch-ID: <uuid>   # opcional
```

Sin `X-Company-ID`, los listados de negocio suelen devolver error de validación o vacío.

---

## 4. Mapa de rutas (prefijo `/api/v1/`)

| Prefijo | Dominio |
|---------|---------|
| `/auth/` | Login, refresh, me |
| `/tenants/`, `/companies/`, `/branches/` | Estructura |
| `/catalog/` | Productos, categorías, precios |
| `/inventory/` | Saldos, documentos, transferencias, conteos, lotes, series, alertas |
| `/purchasing/` | OC, recepciones, facturas proveedor |
| `/customers/`, `/sales/` | CRM y ventas |
| `/pos/` | Terminales, sesiones, tickets |
| `/cash/`, `/treasury/`, `/currencies/` | Caja y tesorería |
| `/receivables/`, `/payables/`, `/expenses/` | CxC, CxP, gastos |
| `/taxes/`, `/invoicing/` | Fiscal |
| `/reports/` | Dashboard, indicadores, exports |
| `/commissions/` | Comisiones |
| `/permissions/` | Roles y membresías |
| `/audit/` | Auditoría |
| `/production/` | BOM, OF, restaurante |
| `/marketing/` | Campañas, cupones |
| `/imports/` | Importaciones CSV/XLSX |
| `/integrations/` | Conectores |
| `/notifications/` | Notificaciones in-app |

---

## 5. Convenciones

- Paginación: `PageNumberPagination` (page size 25).  
- Filtros: `django-filter` en viewsets que declaran `filterset_fields`.  
- Soft-delete: registros con `is_active=false` / `deleted_at`.  
- Decimales: nunca float en montos o cantidades.  
- IDs: UUID.

---

## 6. Ejemplo: confirmar flujo de venta (resumen)

1. `POST /sales/sales/` + líneas  
2. Acción de confirmación (descuenta stock)  
3. `POST` pagos  
4. Opcional: emitir factura `/invoicing/`  

Detalle de serializers y códigos de error: consultar Swagger en tiempo de ejecución.

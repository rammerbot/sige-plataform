# Manual de administración – SIGE

Para administradores de tenant, empresa y operadores de plataforma RammerBot.

---

## 1. Roles del sistema

| Tipo | Alcance |
|------|---------|
| **Platform admin** | Todos los tenants (`is_platform_admin`) |
| **Owner / Admin empresa** | Configuración y datos de su empresa |
| **Operativo** | Ventas, inventario, caja según permisos del rol |

Gestión de roles y membresías: API `/api/v1/permissions/` y Django Admin.

---

## 2. Alta de empresa y estructura

1. Tenant (cliente SaaS)  
2. Empresa legal (RIF, razón social)  
3. Sucursales  
4. Almacenes por sucursal  
5. Cajas y terminales POS  
6. Usuarios + `UserMembership` (tenant, empresa, rol)

Comando de datos demo:

```bash
docker compose exec backend python manage.py seed_demo
```

---

## 3. Permisos

- Catálogo de permisos por módulo.  
- Roles con M2M a permisos.  
- La UI y la API deben respetar el mismo modelo (CA-14).  
- Nunca confiar solo en ocultar botones en el frontend.

---

## 4. Configuración fiscal

1. Impuestos y alícuotas versionadas  
2. Series de numeración (concurrencia segura)  
3. Plantillas de documento  
4. Emisión / contingencia  
5. PDF: `GET /api/v1/invoicing/documents/{id}/pdf/`

Documentos emitidos son **inmutables**; correcciones vía nota de crédito.

---

## 5. Inventario avanzado

| Función | Endpoint / acción |
|---------|-------------------|
| Conteo físico | `/inventory/counts/` → registrar → submit → approve |
| Lotes / series | `/inventory/lots/`, `/inventory/serials/` |
| Alertas | `POST /inventory/alerts/refresh/` |
| Transferencias | documentos de inventario tipo transfer |

---

## 6. Producción y restaurante

- BOM/recetas: `/api/v1/production/boms/`  
- Órdenes: `release` → `complete` (consume insumos, genera terminado)  
- Mesas y comandas: `/production/tables/`, `/table-orders/`

---

## 7. Marketing e importaciones

- Cupones: validar con `POST /marketing/coupons/validate_code/`  
- Import CSV/XLSX: `POST /imports/jobs/upload/` → revisar válidos/inválidos → `confirm`

---

## 8. Auditoría

`GET /api/v1/audit/logs/` — acciones sensibles con actor, IP y payload (CA-15).

---

## 9. Respaldos

Ver scripts en `scripts/` y **DEPLOY.md** (CA-17).

```bash
./scripts/backup_db.sh
./scripts/backup_media.sh
```

---

## 10. Django Admin

Disponible en `/admin/` (usuario staff). Usar con precaución en producción; preferir API y roles de negocio.

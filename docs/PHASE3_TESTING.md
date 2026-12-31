# Fase 3 — Información de empresa al usuario

## Cambios
- `GET/PATCH /api/v1/companies/{id}/profile/` — identidad (trade_name, legal_name, RIF, dirección…) para miembros del tenant.
- Settings: no se puede activar `fiscal_enabled` si el plan no tiene fiscal.
- UI `/settings/company`: bloque plan, identidad comercial/fiscal, operación.

## Pruebas

1. Login → menú **Empresa**.
2. Ver banner de plan (Básico vs Profesional).
3. Editar nombre comercial + razón social + RIF → Guardar.
4. Recargar: cintillo debe mostrar el nombre comercial y RIF.
5. Plan Básico: checkbox “Preferir facturación fiscal” deshabilitado.
6. API:
```bash
curl -X PATCH -H "Authorization: Bearer $T" -H "Content-Type: application/json" \
  -d '{"trade_name":"Mi Tienda","legal_name":"Mi Tienda CA","tax_id":"J-123"}' \
  http://localhost:8200/api/v1/companies/$CID/profile/
```

## Checklist
| # | Prueba | ☐ |
|---|--------|---|
| 1 | Profile GET/PATCH funciona sin ser platform admin | |
| 2 | Cintillo actualiza tras guardar trade_name | |
| 3 | Banner plan correcto | |
| 4 | Básico no activa fiscal_enabled | |
| 5 | Razón social obligatoria en UI | |

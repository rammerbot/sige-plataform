# Imprenta digital (panel superusuario)

## API
- `GET  /api/v1/platform/companies/{id}/digital-imprint/`
- `PATCH /api/v1/platform/companies/{id}/digital-imprint/`

Body PATCH: datos de imprenta + `series[]` con rangos de control.

## UI
Pestaña **Imprenta digital** en `/platform`:
1. Elegir empresa
2. Completar imprenta / autorización / fecha
3. Ajustar por serie: prefijo, sig. documento, ID control, desde/hasta, sig. control
4. Guardar

## Validaciones
- `from <= to`
- `next` dentro del rango si from/to están definidos

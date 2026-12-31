# Flujo de cambios (front ↔ backend ↔ BD)

Toda modificación debe respetar este orden lógico:

1. **Regla de negocio / modelo de datos**  
   Si cambia un estado, campo o validación → actualizar `models.py` + migración.

2. **Servicio de dominio**  
   Encapsular la lógica en `services.py` (transacciones, permisos, side-effects).

3. **API (serializers + views)**  
   Exponer acciones claras, errores en español legible (`ValidationError` con mensaje de usuario).

4. **Cliente API (`frontend/src/lib/api.ts`)**  
   Métodos alineados a las rutas nuevas/cambiadas.

5. **UI**  
   Formularios, botones y estados visibles coherentes con el backend.  
   Mensajes de error vía `getErrorMessage` + `swal` (nunca stack traces).

6. **Seed / docs / pruebas**  
   Datos de prueba y nota breve de cómo validar el flujo.

## Errores orientados al usuario

- Backend: mensajes de negocio explícitos (“requiere aprobación”, “sin stock”, …).
- Frontend: `getErrorMessage` traduce DRF/Axios; `swal.error` + banner en página.
- No mostrar HTML de error 500 ni traces de PostgreSQL en crudo.

## Checklist antes de entregar un ZIP

- [ ] ¿Hace falta migración?
- [ ] ¿El servicio cubre el caso de error?
- [ ] ¿La API devuelve mensaje claro?
- [ ] ¿La UI muestra el siguiente paso del flujo?
- [ ] ¿Se puede probar de punta a punta con seed?

# Reglas de Negocio Críticas – SIGE

Estas reglas son **obligatorias** y deben cumplirse en todos los módulos.

| Código | Regla |
|--------|-------|
| **RB-001** | Aislamiento empresarial: ningún usuario puede acceder a información de organizaciones a las que no pertenece. |
| **RB-002** | Integridad de operaciones: una venta confirmada actualiza los módulos relacionados dentro de una transacción atómica. |
| **RB-003** | Existencias: no se permiten ventas con existencias insuficientes, salvo autorización y configuración expresa. |
| **RB-004** | Historial: toda operación confirmada conserva su documento de origen y sus movimientos. |
| **RB-005** | Inmutabilidad: los documentos financieros y fiscales confirmados no pueden modificarse directamente. |
| **RB-006** | Correcciones: los errores se resuelven mediante reversos o documentos correctivos. |
| **RB-007** | Multimoneda: cada movimiento conserva la moneda, importe y tasa aplicada. |
| **RB-008** | Costos: cada venta conserva el costo histórico utilizado para calcular su rentabilidad. |
| **RB-009** | Sucursales: cada movimiento identifica su ubicación operativa. |
| **RB-010** | Permisos: cada acción se verifica en el servidor. |
| **RB-011** | Deudas: los pagos se aplican a obligaciones determinadas sin generar duplicidad. |
| **RB-012** | Transferencias: un traslado interno no constituye una compra ni una venta. |
| **RB-013** | Auditoría: las operaciones críticas generan eventos de auditoría. |
| **RB-014** | Aprobaciones: los procesos sensibles permiten separación entre quien ejecuta y quien aprueba. |
| **RB-015** | Duplicidad: las integraciones y solicitudes críticas implementan mecanismos de idempotencia. |
| **RB-016** | Numeración: las numeraciones documentales se generan de forma segura y sin duplicados. |
| **RB-017** | Suscripciones: las restricciones del plan no comprometen la integridad ni la conservación de los datos históricos. |
| **RB-018** | Fechas: se almacenan fechas y horas con política coherente de zona horaria, conservando la zona operativa de cada empresa. |

## Consideraciones de desarrollo (obligatorias)

1. No desarrollar módulos aislados sin integración.
2. No colocar reglas comerciales críticas exclusivamente en JavaScript.
3. No utilizar cálculos monetarios con float.
4. No eliminar operaciones históricas.
5. No permitir cambios silenciosos de documentos confirmados.
6. No confiar en identificadores de empresa enviados desde el frontend.
7. No generar informes financieros con cálculos independientes de las operaciones.
8. No registrar movimientos de inventario sin un documento o motivo identificable.
9. No duplicar ingresos o egresos por la misma operación.
10. No modificar retroactivamente las tasas históricas.
11. No utilizar permisos visuales como único mecanismo de seguridad.
12. No generar operaciones reales mediante inteligencia artificial sin validación humana.
13. No implementar integraciones ficticias o botones sin funcionalidad.
14. No publicar el sistema sin pruebas de aislamiento multiempresa.
15. No considerar terminado un módulo hasta probar su flujo completo.

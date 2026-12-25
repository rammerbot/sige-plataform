# Manual de usuario – SIGE

Guía orientada al usuario de negocio (vendedor, cajero, almacenista, gerente).

---

## 1. Acceso

1. Abrir la URL del sistema (ej. `http://localhost:3000`).
2. Pulsar **Ingresar al sistema**.
3. Introducir correo y contraseña.
4. Tras el login, seleccionar **empresa** y **sucursal** en la barra superior.

Si no ve datos, verifique que la empresa esté seleccionada.

---

## 2. Dashboard

Muestra indicadores del periodo:

- Ventas del día y del mes  
- Ticket promedio y margen  
- Cuentas por cobrar / pagar  
- Caja y bancos  
- Artículos bajo stock mínimo  
- Gráfico de ventas por día  

Los valores se calculan desde operaciones **confirmadas** (no borradores).

---

## 3. Catálogo

**Menú → Catálogo**

- Consulta de productos (SKU, nombre, tipo, costo, precio).  
- Los productos pueden ser físicos, servicios, combos o fabricados.  
- Alta/edición avanzada también vía API o administración Django según permisos.

---

## 4. Inventario

**Menú → Inventario**

- Existencias por almacén (físico, reservado, costo promedio).  
- Las salidas de venta y entradas de compra se registran solas al confirmar documentos.  
- Conteos físicos, lotes, series y alertas están disponibles en API (`/inventory/counts/`, `/lots/`, `/alerts/`).

Buenas prácticas:

- No ajustar stock “a mano” sin documento.  
- Revisar alertas de mínimo y vencimiento.

---

## 5. Ventas

**Menú → Ventas**

- Listado de ventas: número, estado, cobro, totales.  
- Flujo típico: crear venta → líneas → confirmar (descuenta inventario) → registrar pagos.  
- Crédito: genera cuenta por cobrar si queda saldo.  
- Devoluciones reponen stock según reglas del sistema.

POS (mostrador): terminales y tickets vía API `/api/v1/pos/`.

---

## 6. Compras

**Menú → Compras**

- Órdenes de compra y estado.  
- Al recibir mercancía se actualiza inventario y, si aplica, cuentas por pagar.

---

## 7. Caja

**Menú → Caja**

- Apertura y cierre de sesión de caja (API `/api/v1/cash/`).  
- Al cerrar se calcula el teórico vs. contado y la diferencia (CA-09).

---

## 8. Reportes

**Menú → Reportes**

- Resumen de ventas del periodo.  
- Exportaciones CSV/XLSX (requieren sesión y empresa).  
- Dashboard ejecutivo consolidado.

---

## 9. Permisos

Si un botón o listado no carga, su rol puede no tener permiso. Contacte al administrador de la empresa.

---

## 10. Cerrar sesión

En el pie del menú lateral → **Cerrar sesión**.

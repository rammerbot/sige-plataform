# Fase 4 — POS y punto de venta según plan

## Comportamiento
| Plan | UI documento |
|------|----------------|
| Básico | Solo comprobante (ticket); sin botón factura personalizada |
| Profesional | Consumidor final + Factura personalizada; nota digital si aplica |
| Empresarial | Igual + digital |

`prefer_fiscal` solo se envía si el plan tiene `fiscal_invoicing`.

## Pruebas
1. Demo (Pro): en POS y /sales/new ver ambos tipos de documento.
2. Admin: suscripción → basic. Recargar POS: solo ticket.
3. Intentar API confirm con prefer_fiscal en Básico → backend fuerza ticket.
4. Factura personalizada sin cliente → error claro.
5. Tras venta, imprimir sigue funcionando.

## Checklist
| # | Prueba | ☐ |
|---|--------|---|
| 1 | Pro muestra FACT | |
| 2 | Básico oculta FACT | |
| 3 | prefer_fiscal respetado por plan | |
| 4 | POS y sales/new alineados | |
| 5 | Mensajes de error legibles | |

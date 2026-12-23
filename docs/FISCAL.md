# Motor Fiscal y Normativa Venezolana – SIGE

## Objetivo

El módulo de facturación debe ser **independiente de la lógica comercial de las ventas**.  
Las normas fiscales se implementan mediante **reglas parametrizables y versionadas**.

## Documentos gestionados

- Facturas
- Notas de crédito
- Notas de débito
- Órdenes de entrega / Guías de despacho
- Comprobantes de retención
- Comprobantes comerciales no fiscales
- Documentos de contingencia

**Importante**: una nota de entrega y una factura fiscal **no son intercambiables**.

## Datos mínimos de cada documento fiscal

- Emisor (RIF, domicilio fiscal)
- Cliente e identificación fiscal
- Fecha y hora
- Número de documento y número de control (cuando aplique)
- Productos/servicios, cantidades, precios, descuentos
- Base imponible, alícuotas, impuestos
- Total, moneda, equivalente en moneda nacional y tasa de cambio
- Referencias a documentos relacionados

## Motor fiscal configurable

Se administran:

- Impuestos y alícuotas
- Exenciones y exoneraciones
- Retenciones
- Categorías fiscales
- Numeraciones y series
- Formatos y reglas de emisión
- Fechas de vigencia
- Documentos de contingencia

Las reglas se pueden actualizar **sin alterar documentos históricos**.

## Normativa venezolana relevante

### Providencia Administrativa SNAT/2026/00093

- Publicada en Gaceta Oficial N.º 43.484 del 21 de octubre de 2026.
- Entrada en vigencia prevista: **19 de abril de 2027** (180 días continuos).
- Establece libre elección entre:
  1. Medios digitales o electrónicos (portal/app SENIAT o imprenta digital / proveedor tecnológico autorizado).
  2. Máquinas fiscales.
- Los talonarios físicos quedan reservados para **contingencias**.
- Deroga, entre otras, la Providencia SNAT/2024/000121 (mediante SNAT/2026/00084).

### Requisitos de arquitectura

La plataforma debe prepararse para:

- Emisión digital / electrónica
- Mecanismos de contingencia
- Numeración segura y sin duplicados
- Conservación de documentos emitidos de forma inmutable
- Tasa de cambio explícita cuando la operación se pacte en moneda extranjera

> **Nota**: La existencia de una aplicación capaz de generar archivos o imprimir facturas **no constituye por sí sola** garantía de cumplimiento legal. Se requiere revisión tributaria con asesoría especializada antes de la emisión fiscal definitiva en producción.

## Documentos inmutables

Una vez emitido un documento fiscal:

- No puede modificarse silenciosamente.
- Las correcciones se realizan mediante documentos o procedimientos autorizados.
- Se conserva: documento emitido, usuario emisor, fecha/hora, numeración, historial de eventos y documento correctivo (si aplica).

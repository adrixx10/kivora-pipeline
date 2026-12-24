# Contrato de datos: `daily_customer_metrics`

- **Consumidor:** Control de Gestión (Finanzas).
- **Responsable:** equipo de datos.
- **Fichero:** `output/daily_customer_metrics.csv`.
- **Origen:** [KIV-101](../tickets/KIV-101.md). Las reglas completas están en su
  [especificación](../specs/KIV-101/spec.md).

## Grano

Una fila por cliente y día con alguna compra o alguna devolución aceptada. Las
devoluciones van en el día en que se hicieron, no en el de la compra.

## Columnas

| Columna | Tipo | Descripción |
| --- | --- | --- |
| `metric_date` | fecha `AAAA-MM-DD` | Día natural en hora peninsular española (`Europe/Madrid`) |
| `customer_id` | texto | Cliente. `UNKNOWN` reúne los pedidos que no traen cliente |
| `country` | texto | Último país informado del cliente. Si no hay ninguno, `UNKNOWN` |
| `orders_count` | entero | Ventas del día |
| `gross_amount` | decimal | Importe de esas ventas |
| `refunded_amount` | decimal | Importe devuelto ese día, en positivo |
| `net_amount` | decimal | `gross_amount - refunded_amount`. Puede ser negativo |
| `refunds_count` | entero | Devoluciones aceptadas ese día |
| `last_purchase_date` | fecha `AAAA-MM-DD` | Última venta del cliente hasta `metric_date`, incluido |

Los importes van en EUR, con punto y siempre dos decimales. El fichero se ordena
por `metric_date` y `customer_id`.

## Qué cuenta

- **Ventas:** las mismas que en [`daily_sales`](daily_sales.md).
- **Devoluciones:** cada `refund_id` cuenta una vez, con su última copia recibida. Se
  acepta si su pedido es una venta, está en la misma moneda, no es anterior a él y cabe en
  lo que queda de su importe. Las demás van a [`rejected`](rejected.md).
- **Conversión:** cada venta y cada devolución se convierte y se redondea a dos decimales
  antes de sumar.

## Garantías

- La suma de `gross_amount` coincide con la de `daily_sales`.
- Lo devuelto de un pedido nunca supera su importe, en la moneda del pedido.
- Dos ejecuciones sobre los mismos datos dan el mismo fichero.

`output/quality_report.json` comprueba en cada ejecución las dos primeras, y además que el
neto cuadra, que no hay filas repetidas, que ninguna devolución se pierde, que se han leído
todos los ficheros y que a ninguna devolución le falta un campo obligatorio. Un control
fallido no detiene el pipeline: hay que mirar el informe.

## Qué no garantiza

- **Los días pasados pueden cambiar** si la tienda corrige un pedido, un cliente o una
  devolución, o si un pago llega más tarde.
- **El neto puede no coincidir con caja:** una devolución rechazada no se resta, aunque el
  dinero haya salido.
- **Puede haber diferencias de un céntimo** cuando un pedido en otra moneda se devuelve en
  varias partes, porque cada una se redondea por separado.

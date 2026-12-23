# Contrato de datos: `rejected`

- **Consumidor:** Control de Gestión (Finanzas).
- **Responsable:** equipo de datos.
- **Fichero:** `output/rejected.csv`.
- **Origen:** [KIV-101](../tickets/KIV-101.md). Las reglas completas están en su
  [especificación](../specs/KIV-101/spec.md).

## Grano

Una fila por cada pedido o devolución que no se puede usar por un problema de datos.

No incluye lo que es negocio normal: duplicados, versiones antiguas, y pedidos cancelados o
no cobrados. Tampoco las filas de un fichero que no se ha podido leer: de eso informan un
aviso al ejecutar y `quality_report.json`.

## Columnas

| Columna | Tipo | Descripción |
| --- | --- | --- |
| `source` | texto | `orders` o `refunds` |
| `record_id` | texto | `order_id` o `refund_id`. Vacío si el registro no lo trae |
| `reason` | texto | Motivo, de la tabla siguiente |
| `day` | fecha `AAAA-MM-DD` | Carpeta de `data/inbox/` en la que llegó el registro |
| `amount` | texto | Importe original, sin convertir. Con dos decimales si es válido; si no, como llegó |
| `currency` | texto | Moneda original |

El fichero se ordena por sus columnas, de izquierda a derecha.

## Motivos

Cada registro tiene un solo motivo: el primero que se cumpla.

| Orden | `reason` | Se aplica a | Significado |
| ---: | --- | --- | --- |
| 1 | `missing_id` | ambos | No trae identificador |
| 2 | `invalid_date` | ambos | Falta una fecha necesaria o no se puede leer |
| 3 | `invalid_amount` | ambos | Importe vacío, ilegible, negativo o desmesurado. En `refunds`, también cero |
| 4 | `unknown_currency` | ambos | Moneda sin tipo de cambio |
| 5 | `order_not_found` | `refunds` | El pedido no existe |
| 6 | `order_rejected` | `refunds` | El pedido fue rechazado |
| 7 | `order_cancelled` | `refunds` | El pedido está cancelado |
| 8 | `order_not_paid` | `refunds` | El pedido no está cobrado |
| 9 | `currency_mismatch` | `refunds` | Moneda distinta a la del pedido |
| 10 | `refund_before_order` | `refunds` | Devolución anterior al pedido |
| 11 | `exceeds_order_amount` | `refunds` | Supera lo que queda del pedido |

## Garantías

- Toda devolución recibida y leída está en `daily_customer_metrics` o aquí, y solo en uno de
  los dos.
- Si no hay rechazos, el fichero existe y tiene solo la cabecera.
- Dos ejecuciones sobre los mismos datos dan el mismo fichero.

# Fuentes de datos

La tienda online de Kivora deja cada día una carpeta en `data/inbox/` con el
nombre del día (`data/inbox/2026-09-01/`). Cada carpeta trae los registros
nuevos o modificados de ese día, no una foto completa. El pipeline trata como un día
cualquier subcarpeta. Si su nombre no es una fecha `AAAA-MM-DD`, la usa y muestra un aviso: el
orden de los días sale del nombre, y con `2026-9-08` un dato antiguo puede quedar como el último.

Todas las marcas de tiempo vienen en **UTC**, en formato ISO 8601 con `Z`
(`2026-09-01T22:10:00Z`). Una fecha sin zona horaria no se puede situar y el registro se
rechaza con `invalid_date`. Los importes usan punto decimal.

`data/inbox/` es lo que envía la tienda y **no se modifica nunca**: los
problemas del origen se resuelven en el pipeline.

## `orders.csv`

| Campo | Descripción |
| --- | --- |
| `order_id` | Identificador del pedido |
| `customer_id` | Cliente |
| `created_at` | Momento en que se hizo el pedido (UTC) |
| `updated_at` | Momento de la última modificación del pedido (UTC) |
| `status` | `confirmed` o `cancelled` |
| `currency` | Moneda del pedido (ISO 4217) |
| `total_amount` | Importe total, en la moneda del pedido |

Cuando un pedido cambia, la tienda lo vuelve a enviar el día del cambio, con
el mismo `order_id` y un `updated_at` posterior.

## `customers.csv`

| Campo | Descripción |
| --- | --- |
| `customer_id` | Identificador del cliente |
| `name` | Nombre |
| `country` | País (ISO 3166-1 alfa-2). Puede venir vacío |
| `signup_date` | Fecha de alta |

Trae las altas y las modificaciones del día.

## `payments.csv`

| Campo | Descripción |
| --- | --- |
| `payment_id` | Identificador del pago |
| `order_id` | Pedido al que corresponde |
| `paid_at` | Momento del intento de pago (UTC) |
| `method` | `card`, `paypal` o `bizum` |
| `status` | `captured` (cobrado) o `failed` |
| `amount` | Importe del pago, en la moneda del pedido |

Un pedido puede tener más de un pago.

## `refunds.json`

Devoluciones a clientes, desde el 4 de septiembre de 2026. Es una lista JSON con un objeto
por devolución. Hay **dos formatos**, y los dos son válidos:

| Campo | Tipo | Hasta el 7 de septiembre | Desde el 8 de septiembre | Descripción |
| --- | --- | --- | --- | --- |
| `refund_id` | texto | Sí | Sí | Identificador de la devolución |
| `order_id` | texto | Sí | Sí | Pedido al que corresponde |
| `refunded_at` | texto | Sí | Sí | Momento de la devolución (UTC) |
| `amount` | número | Sí | No | Importe devuelto, en la moneda del pedido |
| `refund_amount` | número | No | Sí | El mismo importe, con su nombre nuevo |
| `currency` | texto | Sí | Sí | Moneda (ISO 4217) |
| `reason` | texto o `null` | No | Sí | Motivo del cliente. El pipeline no lo usa |

Un pedido puede tener varias devoluciones, y una devolución puede llegar repetida: cuenta la
última copia recibida, sea cual sea su formato. **Los días sin devoluciones no traen el
fichero**; también es normal una lista vacía.

Las reglas están en la [especificación de KIV-102](specs/KIV-102/spec.md):

- **El formato se decide en cada devolución**, por los campos que trae y no por la fecha. Un
  fichero puede mezclar los dos.
- **Un importe a `null` o vacío cuenta como ausente**: se usa el otro campo.
- **Si trae dos importes distintos**, se rechaza con `amount_conflict`.
- **Si falta un campo**, falla el control `all_refunds_have_required_fields` de
  `output/quality_report.json`. Son obligatorios todos menos `reason`; del importe basta uno
  de los dos campos. Un campo a `null` o vacío no cuenta como ausente para este control.

El control avisa de un nuevo cambio de nombre, pero no lo corrige: esas devoluciones se
rechazan hasta que se adapte el pipeline.

## Ficheros que faltan o no se pueden leer

`refunds.json` es el único que puede faltar. Si falta otro, o si alguno está cortado, no es
UTF-8, no tiene las columnas esperadas, trae una fila con más o menos campos que la cabecera
(por ejemplo, `10,50` sin comillas) o no es una lista de objetos:

- no se usa **ninguna** de sus filas, aunque el problema esté solo en una, y el resto de ficheros se procesa igual;
- el programa muestra un aviso con su nombre y termina con código 0;
- falla el control `all_input_files_readable` de `output/quality_report.json`.

Las cifras de esa ejecución están incompletas.

**Un CSV cortado no siempre se detecta.** Si el corte cae dentro del último valor de la última
fila (`125.50` queda en `12`), la fila parece completa y se usa. Como la tienda termina cada
CSV con un salto de línea, su falta se avisa al ejecutar (`no acaba en salto de línea`), pero el
fichero no se descarta y ningún control falla. Un corte justo después de un salto de línea no
se puede distinguir de un fichero completo.

## `data/reference/fx_rates.csv`

Tabla fija de tipos de cambio a euros.

| Campo | Descripción |
| --- | --- |
| `currency` | Moneda (ISO 4217) |
| `rate_to_eur` | Euros por unidad de la moneda: `importe_eur = importe × rate_to_eur` |

Cada moneda debería aparecer una vez. Si se repite, se usa la última fila, y si los tipos son
distintos el programa muestra un aviso.

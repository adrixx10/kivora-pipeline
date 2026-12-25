# KIV-101 · Especificación: devoluciones y métricas diarias por cliente

Petición: [`docs/tickets/KIV-101.md`](../../tickets/KIV-101.md). Define **qué**
debe hacer el pipeline. El cómo irá en `plan.md`.

Todas las cifras salen de un cálculo independiente del pipeline:

```bash
uv run python docs/specs/KIV-101/explore.py
```

## Objetivo

- Dar a Finanzas una tabla con lo comprado y lo devuelto por cada cliente y día,
  en euros y sin contar dos veces ningún pedido.
- Explicar qué pedidos y devoluciones no se han podido usar, y por qué.
- Que `daily_sales` cumpla
  [su contrato](../../data-contracts/daily_sales.md) y cuadre con la tabla nueva.
- Que `top_customers` use las mismas ventas e importes.

`daily_sales` y `top_customers` cambian sus cifras, también las ya publicadas.
Hay que avisar a Dirección Comercial antes de ponerlo en marcha.

## Fuera de alcance

- Cambiar la interfaz de ejecución o los datos de entrada.
- Restar devoluciones en `daily_sales` o `top_customers`: siguen siendo brutos.
- Tipos de cambio por fecha: se usa la tabla fija.
- Conciliar el importe cobrado con el importe del pedido.
- Conservar versiones anteriores de los informes.
- Avisar automáticamente si falla un control.
- Otros formatos de `refunds.json` distintos del descrito en el ticket. El que llega desde el
  8 de septiembre lo cubre [KIV-102](../KIV-102/spec.md).
- Una tabla de tipos de cambio (`fx_rates.csv`) ausente o ilegible: es un fichero
  de `--reference` y sin él no se puede convertir ningún importe. R24 solo cubre
  `--inbox`.

## Requisitos

### Ventas

- **R1. Última versión.** De cada `order_id` solo se usa la versión con el
  `updated_at` más reciente. Si empatan, la última recibida: la de la carpeta más
  reciente y, dentro de ella, la última fila. Las repeticiones no suman. Si esa
  versión tiene un valor imposible, o alguna tiene un `updated_at` ilegible, se
  rechaza el pedido: no se usa una versión anterior. Un pedido cancelado o no cobrado no
  se rechaza por un valor imposible (P13), salvo que sea un `updated_at` ilegible: entonces
  se rechaza y se informa de la última versión recibida (P14).
- **R2. Venta.** Un pedido cuenta si su última versión no está cancelada y tiene
  al menos un pago `captured`. Cuenta una vez y entero, tenga los pagos que tenga.
  Un importe cero es válido (puede ser un cupón del 100 %) y cuenta como pedido.
  Un `status` desconocido no impide que cuente: solo excluye `cancelled`. Un pago
  solo está cobrado si su estado es exactamente `captured`.
- **R3. Importe en euros.** Se usa el importe de la última versión. Cada pedido
  y cada devolución se convierte con la tabla de tipos de cambio y se redondea a
  dos decimales (la mitad, hacia arriba) antes de sumar.
- **R4. Día.** El día de una compra o de una devolución es el de la hora de
  `Europe/Madrid`, en verano y en invierno.
- **R5. País.** Es el último país informado del cliente. Un valor vacío no borra
  el anterior. Si nunca se informó, o el cliente no existe, es `UNKNOWN` y la
  venta cuenta. Un pedido sin `customer_id` cuenta en el cliente `UNKNOWN`.

### Devoluciones

- **R6. Duplicados.** Cada `refund_id` cuenta una vez. Si se repite con otro
  contenido, gana el de la carpeta de día más reciente y, dentro de ella, el
  último.
- **R7. Pedido válido.** Solo se usa la devolución de un pedido que es una venta.
  Si el pedido no existe, está cancelado, no está cobrado o fue rechazado, la
  devolución se rechaza.
- **R8. Moneda y fecha coherentes.** Se rechaza la devolución en una moneda
  distinta a la del pedido o anterior a él.
- **R9. Límite del pedido.** Las devoluciones de un pedido se aceptan por
  `refunded_at` y, si empatan, por `refund_id`, mientras quepan en su importe.
  La que lo superaría se rechaza entera; una posterior que quepa se acepta. Se
  compara en la moneda del pedido.
- **R10. Días sin devoluciones.** Que falte `refunds.json` o traiga una lista
  vacía es normal: el resto se procesa igual.

### `daily_customer_metrics.csv`

- **R11. Grano.** Una fila por cliente y día con alguna compra o alguna
  devolución aceptada. Las devoluciones van en el día en que se hicieron.
- **R12. Columnas,** en este orden:

  | Columna | Contenido |
  | --- | --- |
  | `metric_date` | Día (`AAAA-MM-DD`) |
  | `customer_id` | Cliente |
  | `country` | País según R5 |
  | `orders_count` | Ventas del día |
  | `gross_amount` | Importe de esas ventas |
  | `refunded_amount` | Importe devuelto ese día, en positivo |
  | `net_amount` | `gross_amount - refunded_amount`; puede ser negativo |
  | `refunds_count` | Devoluciones aceptadas ese día |
  | `last_purchase_date` | Última venta del cliente hasta `metric_date`, incluido |

  Los importes van en EUR, con punto y siempre dos decimales.

### `rejected.csv`

- **R13. Contenido.** Una fila por cada pedido o devolución que no se puede usar
  por un problema de datos. No incluye duplicados, versiones antiguas ni pedidos
  cancelados o no cobrados.
- **R14. Columnas,** en este orden: `source` (`orders` o `refunds`), `record_id`,
  `reason`, `day` (carpeta de día del registro), `amount` y `currency` (los
  originales, sin convertir). Un importe válido lleva dos decimales; uno
  imposible, o con más decimales (P23), se muestra como llegó.
- **R15. Motivos.** Un registro tiene un solo motivo: el primero que se cumpla.
  `amount_conflict` lo añade [KIV-102](../KIV-102/spec.md).

  | Orden | `reason` | Se aplica a | Significado |
  | ---: | --- | --- | --- |
  | 1 | `missing_id` | ambos | No trae identificador |
  | 2 | `invalid_date` | ambos | Falta una fecha necesaria o no se puede leer |
  | 3 | `amount_conflict` | `refunds` | Trae `amount` y `refund_amount` con valores distintos |
  | 4 | `invalid_amount` | ambos | Importe vacío, ilegible, negativo o de 1.000.000.000.000 o más en su moneda (P12). En `refunds`, también cero |
  | 5 | `unknown_currency` | ambos | Moneda sin tipo de cambio |
  | 6 | `order_not_found` | `refunds` | El pedido no existe |
  | 7 | `order_rejected` | `refunds` | El pedido fue rechazado |
  | 8 | `order_cancelled` | `refunds` | El pedido está cancelado |
  | 9 | `order_not_paid` | `refunds` | El pedido no está cobrado |
  | 10 | `currency_mismatch` | `refunds` | Moneda distinta a la del pedido |
  | 11 | `refund_before_order` | `refunds` | Devolución anterior al pedido |
  | 12 | `exceeds_order_amount` | `refunds` | Supera lo que queda del pedido |

### `quality_report.json`

- **R16. Controles.** Con el formato del ticket y en este orden. Los cinco
  primeros se miden sobre el resultado final; los dos últimos, sobre la entrada. El
  séptimo lo añade [KIV-102](../KIV-102/spec.md):

  | `name` | Comprueba | `failed_records` cuenta |
  | --- | --- | --- |
  | `net_equals_gross_minus_refunded` | Neto = bruto − devuelto | Filas |
  | `refunds_within_order_amount` | Lo devuelto no supera el pedido, en su moneda | Pedidos |
  | `one_row_per_customer_and_day` | No hay filas repetidas | Filas sobrantes |
  | `gross_matches_daily_sales` | El bruto total coincide con `daily_sales` | 1 si no coincide |
  | `all_refunds_used_or_rejected` | Toda devolución única está usada o rechazada | Devoluciones de diferencia |
  | `all_input_files_readable` | Se han podido leer todos los ficheros (R24) | Ficheros |
  | `all_refunds_have_required_fields` | Toda devolución trae sus campos obligatorios (R28, en KIV-102) | Devoluciones recibidas |

- **R17. Un control fallido no detiene el pipeline.** Se informa y el código de
  salida es 0.

### Otras salidas y ejecución

- **R18. `daily_sales`** cumple su contrato: una fila por día y país con las
  ventas de R1 a R5.
- **R19. `top_customers`** contiene los 10 clientes con mayor bruto en EUR, según
  R1 a R3. Los empates se ordenan por `customer_id`.
- **R20. Registros imposibles.** Un registro con valores imposibles se rechaza
  (R13) y el resto se procesa. El código de salida es 0.
- **R21. Mismo resultado.** Dos ejecuciones sobre los mismos datos dan ficheros
  idénticos. `daily_customer_metrics.csv` se ordena por `metric_date` y
  `customer_id`; `rejected.csv`, por sus columnas de izquierda a derecha.
- **R22. Entrada intacta.** El pipeline nunca escribe en `--inbox`.
- **R23. Datos generales.** Ninguna regla depende de fechas, identificadores ni
  importes concretos.
- **R24. Ficheros ilegibles.** Si un fichero de `--inbox` no se puede leer entero,
  no se usa ninguna de sus filas y el resto se procesa. El control
  `all_input_files_readable` falla, la salida del programa muestra un aviso con
  el nombre de cada fichero y el código de salida es 0. Es ilegible si no es
  UTF-8, si le faltan columnas o alguna fila tiene más o menos campos que la cabecera
  (CSV, P18), si no es una lista JSON válida
  (`refunds.json`) o si falta, salvo `refunds.json` (R10). Una lista JSON con algún
  elemento que no es un objeto tampoco es válida: el fichero entero es ilegible (P11).

## Escenarios de aceptación

- **E1 a E21:** datos reales de las carpetas `2026-09-01` a `2026-09-07`.
- **E22 y E23:** los mismos datos, con un fichero dañado o ausente.
- **E24 a E38:** datos sintéticos, para las reglas que los reales no activan.
- **E39 a E42:** comportamiento al ejecutar el pipeline.

Las filas de métricas siguen este orden:

```text
metric_date,customer_id,country,orders_count,gross_amount,refunded_amount,net_amount,refunds_count,last_purchase_date
```

Y las de rechazos, este:

```text
source,record_id,reason,day,amount,currency
```

### Datos reales

**E1. Varias devoluciones de un pedido** (R9, R11, R12). C011 compró K-10068 el
día 3 y devolvió 20.00 (R-1001) y 15.50 (R-1007). Cada una va en su día.

```text
2026-09-03,C011,ES,2,256.61,0.00,256.61,0,2026-09-03
2026-09-04,C011,ES,1,49.04,20.00,29.04,1,2026-09-04
2026-09-06,C011,ES,2,164.64,15.50,149.14,1,2026-09-06
```

**E2. Devoluciones que superan el pedido** (R3, R9, R13). K-10148 (C022) es de
100.00 USD. R-1004 (60.00 USD) se acepta; R-1009 (50.00 USD) ya no cabe.

```text
2026-09-04,C022,US,3,325.17,0.00,325.17,0,2026-09-04
2026-09-05,C022,US,2,85.59,55.20,30.39,1,2026-09-05
2026-09-07,C022,US,1,56.19,0.00,56.19,0,2026-09-07
```

```text
refunds,R-1009,exceeds_order_amount,2026-09-07,50.00,USD
```

**E3. Pedido modificado** (R1, R3). K-10151 (C010) pasa de 64.00 a 58.50. Cuenta
una vez, con 58.50, junto a K-10076.

```text
2026-09-04,C010,ES,2,258.32,0.00,258.32,0,2026-09-04
```

**E4. Pedido con dos pagos cobrados** (R2, R3). K-10145 (C018, 210.00 GBP) y
K-10146 (C006, 134.50 EUR) cuentan una vez cada uno.

```text
2026-09-04,C018,GB,1,245.70,0.00,245.70,0,2026-09-04
2026-09-06,C006,ES,1,134.50,0.00,134.50,0,2026-09-06
```

**E5. Devolución sin pedido** (R7, R13, R14). K-19999 no existe.

```text
refunds,R-1003,order_not_found,2026-09-05,25.00,EUR
```

**E6. Pedido cancelado con devolución** (R1, R2, R7, R13). K-10149 (C014) se
cancela el día 5. No cuenta el día 4, no aparece en `rejected.csv` y C014 no
tiene fila el día 5. Su devolución se rechaza.

```text
2026-09-04,C014,ES,2,244.19,0.00,244.19,0,2026-09-04
```

```text
refunds,R-1005,order_cancelled,2026-09-05,75.00,EUR
```

**E7. Devolución repetida** (R6, R13). R-1006 (C028) llega los días 5 y 6. Cuenta
una vez, C028 no tiene fila el día 6 y R-1006 no aparece en `rejected.csv`.

```text
2026-09-05,C028,ES,1,39.21,12.00,27.21,1,2026-09-05
```

**E8. Devolución de madrugada** (R4, R11, R12). R-1008 (C020) es de las 22:40 UTC
del día 6: en Madrid ya es día 7. Ese día no hay compras, así que el neto es
negativo y la última compra es la del día 6.

```text
2026-09-05,C020,ES,1,80.00,0.00,80.00,0,2026-09-05
2026-09-06,C020,ES,1,64.02,0.00,64.02,0,2026-09-06
2026-09-07,C020,ES,0,0.00,20.00,-20.00,1,2026-09-06
```

**E9. Cliente modificado** (R5, R11). C005 cambia de nombre el día 5. Sus dos
pedidos de ese día no se duplican.

```text
2026-09-05,C005,ES,2,211.93,0.00,211.93,0,2026-09-05
```

**E10. Cliente sin país** (R5). C032:

```text
2026-09-04,C032,UNKNOWN,1,139.44,0.00,139.44,0,2026-09-04
2026-09-05,C032,UNKNOWN,1,42.00,0.00,42.00,0,2026-09-05
2026-09-07,C032,UNKNOWN,1,188.72,0.00,188.72,0,2026-09-07
```

**E11. Devolución total en otra moneda** (R3, R9). R-1011 devuelve los 36.40 GBP
de K-10153 (C025) y se acepta: iguala el pedido, no lo supera. La devolución del
día 6 es R-1028, de otro pedido.

```text
2026-09-06,C025,GB,2,158.08,43.56,114.52,1,2026-09-06
2026-09-07,C025,GB,0,0.00,42.59,-42.59,1,2026-09-06
```

**E12. Pedido sin cobrar** (R2, R13). K-10062 (C024) solo tiene pagos fallidos.
No cuenta ni aparece en `rejected.csv`.

```text
2026-09-02,C024,ES,1,197.51,0.00,197.51,0,2026-09-02
```

**E13. Pedido repetido idéntico** (R1, R13). K-10156 (C017) llega dos veces.
Cuenta una y no aparece en `rejected.csv`.

```text
2026-09-06,C017,ES,1,23.10,0.00,23.10,0,2026-09-06
```

**E14. Compras de madrugada** (R4). K-10143 (C002, día 4 en UTC) cuenta el día 5 y
K-10144 (C027, día 6 en UTC), el día 7. C027 no tiene fila el día 6.

```text
2026-09-04,C002,ES,2,405.40,0.00,405.40,0,2026-09-04
2026-09-05,C002,ES,2,263.75,0.00,263.75,0,2026-09-05
2026-09-07,C027,ES,3,409.09,0.00,409.09,0,2026-09-07
```

**E15. `rejected.csv` completo** (R13, R14, R15, R21). Solo estas filas:

```text
refunds,R-1003,order_not_found,2026-09-05,25.00,EUR
refunds,R-1005,order_cancelled,2026-09-05,75.00,EUR
refunds,R-1009,exceeds_order_amount,2026-09-07,50.00,USD
```

**E16. Totales de `daily_sales`** (R18). 35 filas, que por día suman:

| Día | Ventas | Bruto (EUR) |
| --- | ---: | ---: |
| 2026-09-01 | 22 | 2481.55 |
| 2026-09-02 | 22 | 2760.80 |
| 2026-09-03 | 22 | 2555.93 |
| 2026-09-04 | 27 | 3354.34 |
| 2026-09-05 | 20 | 2444.62 |
| 2026-09-06 | 24 | 2642.32 |
| 2026-09-07 | 19 | 2251.18 |
| **Total** | **156** | **18490.74** |

**E17. Filas concretas de `daily_sales`** (R3, R4, R5, R18).
`sales_date,country,orders_count,gross_amount`:

```text
2026-09-01,ES,14,1567.14
2026-09-01,UNKNOWN,3,314.95
2026-09-02,ES,11,1378.83
2026-09-03,GB,1,67.08
```

- **Sin país:** las tres ventas de `UNKNOWN` son de C007 y C019.
- **De madrugada:** K-10053 (107.92, C003) es de las 22:10 UTC del día 1. Cuenta en
  la fila `ES` del día 2, no en la del día 1.
- **Convertida:** la venta de `GB` del día 3 es K-10037, de 57.33 GBP.

**E18. Totales de `daily_customer_metrics`** (R6, R10, R11). Los días 1 a 3 no
traen `refunds.json` y se procesan igual, con 0 devoluciones.

| Medida | Valor |
| --- | ---: |
| Filas | 126 |
| Filas sin compras | 11 |
| Filas con neto negativo | 12 |
| Suma de `orders_count` | 156 |
| Suma de `gross_amount` | 18490.74 |
| Suma de `refunded_amount` | 1264.19 |
| Suma de `net_amount` | 17226.55 |
| Suma de `refunds_count` | 28 |

De 31 devoluciones únicas, 28 se usan y 3 se rechazan (E15).

**E19. Controles de calidad** (R16). El contenido de `checks` es:

```text
{"name": "net_equals_gross_minus_refunded", "passed": true, "failed_records": 0}
{"name": "refunds_within_order_amount", "passed": true, "failed_records": 0}
{"name": "one_row_per_customer_and_day", "passed": true, "failed_records": 0}
{"name": "gross_matches_daily_sales", "passed": true, "failed_records": 0}
{"name": "all_refunds_used_or_rejected", "passed": true, "failed_records": 0}
{"name": "all_input_files_readable", "passed": true, "failed_records": 0}
{"name": "all_refunds_have_required_fields", "passed": true, "failed_records": 0}
```

**E20. `top_customers`** (R19). `customer_id,orders_count,gross_amount`:

```text
C005,11,1540.18
C027,7,1109.17
C003,9,1082.40
C025,7,978.80
C014,8,905.12
C004,7,871.88
C021,5,818.00
C006,6,817.67
C002,5,743.10
C011,7,673.83
```

**E21. Cambios en días anteriores** (R1, R2, R11). Al recibir los días 5 a 7,
solo cambian dos filas de los días 1 a 4: las de K-10151 (modificado) y K-10149
(cancelado).

```text
antes:   2026-09-04,C010,ES,2,263.82,0.00,263.82,0,2026-09-04
después: 2026-09-04,C010,ES,2,258.32,0.00,258.32,0,2026-09-04
antes:   2026-09-04,C014,ES,3,319.19,0.00,319.19,0,2026-09-04
después: 2026-09-04,C014,ES,2,244.19,0.00,244.19,0,2026-09-04
```

### Fichero ilegible o ausente

**E22. `refunds.json` cortado a la mitad** (R16, R17, R24). Son los datos reales,
con `2026-09-05/refunds.json` dañado en una copia. Las ventas no cambian; faltan
las devoluciones de ese día. El código de salida es 0 y el aviso nombra el fichero.

| Medida | Sin daño (E18) | Con el fichero dañado |
| --- | ---: | ---: |
| Suma de `orders_count` | 156 | 156 |
| Suma de `gross_amount` | 18490.74 | 18490.74 |
| Suma de `refunded_amount` | 1264.19 | 905.91 |
| Suma de `net_amount` | 17226.55 | 17584.83 |
| Suma de `refunds_count` | 28 | 22 |

R-1006 (C028) sigue contando, porque también llega el día 6. Al faltar R-1004,
R-1009 (C022) sí cabe en su pedido y se acepta. `rejected.csv` queda sin filas.

```text
2026-09-05,C028,ES,1,39.21,12.00,27.21,1,2026-09-05
2026-09-05,C022,US,2,85.59,0.00,85.59,0,2026-09-05
2026-09-07,C022,US,1,56.19,46.00,10.19,1,2026-09-07
```

Los otros seis controles pasan, y este falla:

```text
{"name": "all_input_files_readable", "passed": false, "failed_records": 1}
```

**E23. Falta un `payments.csv`** (R2, R7, R24). Son los datos reales, sin
`2026-09-05/payments.csv`. Los pedidos cobrados en él dejan de contar y sus
devoluciones (R-1008 y R-1028) se rechazan. El control falla igual que en E22, el
código de salida es 0 y el aviso nombra el fichero.

| Medida | Completo (E18) | Sin el fichero |
| --- | ---: | ---: |
| Suma de `orders_count` | 156 | 137 |
| Suma de `gross_amount` | 18490.74 | 16234.38 |
| Suma de `refunded_amount` | 1264.19 | 1200.63 |
| Suma de `net_amount` | 17226.55 | 15033.75 |
| Suma de `refunds_count` | 28 | 26 |

```text
refunds,R-1003,order_not_found,2026-09-05,25.00,EUR
refunds,R-1005,order_cancelled,2026-09-05,75.00,EUR
refunds,R-1008,order_not_paid,2026-09-06,20.00,EUR
refunds,R-1009,exceeds_order_amount,2026-09-07,50.00,USD
refunds,R-1028,order_not_paid,2026-09-06,37.23,GBP
```

### Datos sintéticos

Salvo que se indique otra cosa, el cliente es C1 (`ES`) y el pedido, K1: 10.00 EUR,
cobrado, a las 12:00 UTC del 2026-12-15.

**E24. Horario de invierno** (R4, R23). Madrid es UTC+1: lo ocurrido a las 22:30
UTC se queda en su día y lo de las 23:30 pasa al siguiente. Hay un pedido de
10.00 a cada hora el día 15, y devoluciones de 4.00 (22:30) y 3.00 (23:30) el 16.

```text
2026-12-15,C1,ES,1,10.00,0.00,10.00,0,2026-12-15
2026-12-16,C1,ES,1,10.00,4.00,6.00,1,2026-12-16
2026-12-17,C1,ES,0,0.00,3.00,-3.00,1,2026-12-16
```

**E25. Devolución que cabe después de un exceso** (R9). El día 16 llegan, por
orden, 6.00 (R1), 5.00 (R2) y 4.00 (R3). R2 se rechaza; R3 cabe.

```text
2026-12-15,C1,ES,1,10.00,0.00,10.00,0,2026-12-15
2026-12-16,C1,ES,0,0.00,10.00,-10.00,2,2026-12-15
```

```text
refunds,R2,exceeds_order_amount,2026-12-16,5.00,EUR
```

**E26. Pedido en moneda desconocida, con devolución** (R7, R13). K1 es de 1000
JPY. No hay filas de métricas.

```text
orders,K1,unknown_currency,2026-12-15,1000.00,JPY
refunds,R1,order_rejected,2026-12-16,5.00,EUR
```

**E27. Devolución en otra moneda (R1) o anterior al pedido (R2)** (R8).

```text
2026-12-15,C1,ES,1,10.00,0.00,10.00,0,2026-12-15
```

```text
refunds,R1,currency_mismatch,2026-12-16,5.00,USD
refunds,R2,refund_before_order,2026-12-14,5.00,EUR
```

**E28. Valores imposibles** (R7, R13, R14, R20). K2 no trae importe. Las
devoluciones traen importe nulo (R1), importe negativo (R2), una fecha ilegible
(R3) y una referencia a K2 (R4). K1 cuenta con normalidad.

```text
2026-12-15,C1,ES,1,10.00,0.00,10.00,0,2026-12-15
```

```text
orders,K2,invalid_amount,2026-12-15,,EUR
refunds,R1,invalid_amount,2026-12-16,,EUR
refunds,R2,invalid_amount,2026-12-16,-5,EUR
refunds,R3,invalid_date,2026-12-16,5.00,EUR
refunds,R4,order_rejected,2026-12-16,5.00,EUR
```

**E29. Cliente inexistente** (R5). K1 es de C9, que no está en los clientes. No
hay rechazos.

```text
2026-12-15,C9,UNKNOWN,1,10.00,0.00,10.00,0,2026-12-15
```

**E30. Cambio de país** (R5). C1 pasa de `ES` a `FR` y después llega vacío.

```text
2026-12-15,C1,FR,1,10.00,0.00,10.00,0,2026-12-15
```

**E31. Mismo `refund_id` con otro importe** (R6). R1 llega con 5.00 y, en la
carpeta siguiente, con 7.00.

```text
2026-12-15,C1,ES,1,10.00,0.00,10.00,0,2026-12-15
2026-12-16,C1,ES,0,0.00,7.00,-7.00,1,2026-12-15
```

**E32. Importes cero y negativos** (R2, R13, R15). K1 es de 0.00, K2 de 10.00 y K3
de -10.00. La devolución R1, de K2, es de 0. K1 y K2 cuentan; K3 y R1 se rechazan.

```text
2026-12-15,C1,ES,2,10.00,0.00,10.00,0,2026-12-15
```

```text
orders,K3,invalid_amount,2026-12-15,-10.00,EUR
refunds,R1,invalid_amount,2026-12-16,0,EUR
```

**E33. Identificadores ausentes** (R5, R15). K1 no trae cliente y cuenta en
`UNKNOWN`. Un pedido de 20.00 sin `order_id` y una devolución de 5.00 sin
`refund_id` se rechazan.

```text
2026-12-15,UNKNOWN,UNKNOWN,1,10.00,0.00,10.00,0,2026-12-15
```

```text
orders,,missing_id,2026-12-15,20.00,EUR
refunds,,missing_id,2026-12-16,5.00,EUR
```

**E34. Devolución de un pedido no cobrado** (R2, R7, R13). K1 solo tiene un pago
fallido. No hay filas de métricas y K1 no aparece en `rejected.csv`.

```text
refunds,R1,order_not_paid,2026-12-16,5.00,EUR
```

**E35. Empate entre versiones** (R1). K1 llega dos veces en la misma carpeta con el
mismo `updated_at`: primero 10.00 y después 8.00. Gana la última.

```text
2026-12-15,C1,ES,1,8.00,0.00,8.00,0,2026-12-15
```

**E36. Una versión válida seguida de otra imposible** (R1, R7, R13). K1 y K2 llegan
bien el día 15, con 10.00, y se reenvían el 16: K1, con importe -8.00; K2, con 9.00
y un `updated_at` ilegible. Se rechazan los dos, sin recuperar la versión del día
15, y también la devolución R1, de K1. K3 (10.00) cuenta con normalidad.

```text
2026-12-15,C1,ES,1,10.00,0.00,10.00,0,2026-12-15
```

```text
orders,K1,invalid_amount,2026-12-16,-8.00,EUR
orders,K2,invalid_date,2026-12-16,9.00,EUR
refunds,R1,order_rejected,2026-12-16,5.00,EUR
```

**E37. Pedido cobrado en parte** (R2, R3). K1 es de 10.00 y solo tiene un pago
cobrado, de 4.00. Cuenta entero.

```text
2026-12-15,C1,ES,1,10.00,0.00,10.00,0,2026-12-15
```

**E38. Estados desconocidos** (R2). K1 (10.00) está cobrado y su `status` es
`on_hold`: no está cancelado, así que cuenta, y su devolución R1 se acepta. K2
(20.00) está confirmado y su único pago está `pending`: no cuenta ni aparece en
`rejected.csv`. K3 (30.00) cuenta con normalidad. No hay rechazos.

```text
2026-12-15,C1,ES,2,40.00,0.00,40.00,0,2026-12-15
2026-12-16,C1,ES,0,0.00,5.00,-5.00,1,2026-12-15
```

### Ejecución

Se comprueban ejecutando el pipeline, no con `explore.py`.

**E39. Repetición** (R21). Dos ejecuciones sobre los mismos datos, en carpetas de
salida distintas, dan `daily_customer_metrics.csv`, `rejected.csv` y
`quality_report.json` idénticos byte a byte. También `daily_sales.csv` y
`top_customers.csv`.

**E40. Entrada intacta** (R22). Tras ejecutar, `--inbox` tiene los mismos
ficheros con el mismo contenido.

**E41. Lista vacía** (R10). Un día con `refunds.json` igual a `[]` da el mismo
resultado que sin el fichero, con código de salida 0.

**E42. Control fallido** (R17). Si se fuerza el fallo de un control, este aparece
con `"passed": false` y su número de registros, y el código de salida es 0.

## Aclaraciones

Todas están decididas. P1 a P10 surgieron al escribir los requisitos; P11 a
P14, al escribir los tests de T2 a T4; P15 a P17, al escribir
los de T6, T7 y T9; las demás, en la revisión de la fase 6
([`docs/review.md`](../../review.md)).

| Código | Pregunta | Opciones | Decisión | Motivo | Escenarios |
| --- | --- | --- | --- | --- | --- |
| A1 | ¿A qué día va una devolución? | Día de la devolución / día de la compra | Día de la devolución | Contabilidad registra el dinero cuando sale y así una devolución normalmente no cambia un día ya cerrado; los días pasados cambian cuando la tienda corrige un pedido (versión nueva o cancelación) | E1, E8 |
| A2 | ¿Qué filas existen? | Con compra / con compra o devolución / todos los clientes y días | Con compra o devolución | Queda registro de todo | E8, E18 |
| A3 | ¿Qué zona horaria? | Madrid / UTC | Madrid | Es la del contrato de `daily_sales` | E8, E14, E17, E24 |
| A4 | ¿Última compra respecto a qué? | Hasta `metric_date` / todo el histórico / vacía si no compró | Hasta `metric_date`, incluido | Recibir más días no cambia la fila por compras posteriores | E8 |
| B1 | ¿Devolución de un pedido cancelado? | Aceptar / rechazar / contar también el pedido | Rechazar con motivo | El pedido no es una venta: restarla daría un neto negativo sin compra | E6 |
| B2 | ¿Y si se devuelve más que el pedido? | Aceptar todo / limitar el importe / rechazar la que excede / rechazar todas | Rechazar la que excede, por orden | Tabla coherente, resultado determinista y exceso explicado | E2, E25 |
| B3 | ¿Qué cuenta como pedido? | Definición de `daily_sales` / todo pedido no cancelado | Definición de `daily_sales` | Las dos tablas cuadran | E12, E18 |
| B4 | ¿Qué importe? | Última versión / cobrado | Última versión | Es el del contrato de `daily_sales` | E3 |
| B5 | ¿Y un pedido cobrado en parte? | Entero / lo cobrado / entero con control | Entero | Se aplica la misma definición de venta que en el contrato | E37 |
| B6 | ¿Qué es una devolución duplicada? | Mismo `refund_id` / fila idéntica | Mismo `refund_id`; gana la carpeta más reciente | Un reenvío modificado no se cuenta dos veces | E7, E31 |
| B7 | ¿Moneda distinta a la del pedido? | Convertir / rechazar | Rechazar | El ticket dice que viene en la moneda del pedido | E27 |
| B8 | ¿Fechas o importes imposibles? | Rechazar / aceptar e informar / detener | Rechazar el registro | Un dato malo no impide entregar los demás | E28 |
| C1 | ¿País vacío? | `UNKNOWN` / vacío | `UNKNOWN` | Es la regla del contrato | E10, E17 |
| C2 | ¿Qué país si cambia? | El último / el vigente cada día | El último conocido | Las fuentes no dicen desde cuándo se aplica el cambio | E30 |
| C3 | ¿Pedido de un cliente inexistente? | `UNKNOWN` / rechazar | Cuenta en `UNKNOWN` | No se pierde la venta y el total cuadra | E29 |
| C4 | ¿Cuándo se redondea? | Por registro / al sumar | Por registro | Es la regla del contrato | E2 |
| D1 | ¿Qué va a `rejected.csv`? | Solo problemas de datos / todo lo no contado | Solo problemas de datos | Lo demás es negocio normal | E6, E7, E12, E13 |
| D2 | ¿Con qué formato? | Mínimo / con día, importe y moneda | Ampliado, con códigos fijos | Finanzas lo entiende sin buscar en el origen | E15 |
| D3 | ¿A qué nivel se mide el exceso? | Pedido / cliente y día | Pedido | Por cliente y día, otras compras pueden ocultarlo | E2 |
| D4 | ¿Sobre qué datos se mide? | Antes / después de rechazar | Tabla final, salvo el control de ficheros (P8) | Los incumplimientos evitados ya se ven en `rejected.csv` | E15, E19 |
| D5 | ¿Y si falla un control? | Informar / detener | Informar, con salida 0 | Plataforma necesita los ficheros cada noche | E42 |
| D6 | ¿Qué controles? | Los dos del ejemplo / añadir más | Los cinco primeros de R16; P8 añade el sexto | Cubren importes, duplicados, cuadre y registros perdidos | E19 |
| D7 | ¿Se corrigen las tablas actuales? | Solo la nueva / también `daily_sales` / las tres | Las tres, con la misma base | No puede haber dos brutos distintos | E16, E17, E20 |
| D8 | ¿Qué hacer con `test_gross_matches_source_total`? | Mantenerlo / adaptarlo / sustituirlo | Sustituirlo, con justificación | Suma importes sin convertir y contradice el contrato | E16 |
| P1 | Tras rechazar un exceso, ¿se acepta una devolución posterior que cabe? | Sí / rechazar todas las siguientes | Sí | Es la lectura literal de "mientras quepan" | E25 |
| P2 | ¿Devolución de un pedido no cobrado? | Rechazar / aceptar | Rechazar con `order_not_paid` | No es una venta: restarla daría un neto negativo sin compra, como en B1 | E34 |
| P3 | ¿Y si la última versión de un pedido tiene un valor imposible? | Rechazar el pedido / usar la versión anterior | Rechazar el pedido. También si alguna versión tiene un `updated_at` ilegible | La versión anterior está desfasada; sin `updated_at` no se sabe cuál es la última | E36 |
| P4 | ¿Cómo se desempata entre versiones? | Última recibida / rechazar | Última recibida | Es determinista y lo último enviado suele ser lo vigente | E35 |
| P5 | ¿Y si faltan identificadores? | Rechazar / asignar `UNKNOWN` | Sin `order_id` o `refund_id`, rechazar con `missing_id`; un pedido sin `customer_id` cuenta en el cliente `UNKNOWN` | Sin su identificador no se puede deduplicar; sin cliente la venta es real, como en C3 | E33 |
| P6 | ¿Un importe cero es imposible? | Rechazar / aceptar / distinguir pedido y devolución | Pedido: válido y cuenta. Devolución: se rechaza. Los negativos se rechazan siempre | Un pedido puede llevar un cupón del 100 %; una devolución de cero no devuelve nada | E32 |
| P7 | ¿Qué es `day` en `rejected.csv`? | Carpeta de origen / fecha del registro | Carpeta de origen | Existe aunque la fecha sea ilegible y permite localizar el registro | E23, E28 |
| P8 | ¿Y si un fichero entero no se puede leer? | Detener / informar y seguir | Seguir, con salida 0, un control propio y un aviso | Plataforma recibe siempre los ficheros, y queda dicho que las cifras están incompletas | E22 |
| P9 | ¿Y si falta un `orders.csv`, `customers.csv` o `payments.csv`? | Tratarlo como ilegible / ignorarlo | Como ilegible | La documentación solo permite que falte `refunds.json`; ignorarlo ocultaría ventas perdidas | E23 |
| P10 | ¿Y si un pedido o un pago trae un estado desconocido? | Pedido: contarlo por no estar cancelado / rechazarlo. Pago: no cobrado / cobrado | Seguir el contrato: el pedido cuenta si no está cancelado y tiene algún pago `captured`; un pago solo está cobrado si su estado es exactamente `captured` | Es el contrato que consume Dirección Comercial y no cambia con este ticket | E38 |
| P11 | ¿Y si `refunds.json` es una lista válida con un elemento que no es un objeto (`[{…}, 7]`)? | Fichero ilegible / rechazar solo ese elemento / ignorarlo | Fichero ilegible (R24) | Ese elemento no tiene ningún campo que mostrar en `rejected.csv`, e ignorarlo ocultaría una posible devolución perdida. Así queda avisado | Ninguno: `tests/test_ingest.py` |
| P12 | ¿Y un importe legible pero desmesurado (`1e20`)? | Rechazar desde un límite / aceptarlo | Rechazar con `invalid_amount` desde 1.000.000.000.000 en la moneda original | En céntimos puede no caber en un entero de SQLite, y el pipeline se detendría (R20). El límite es arbitrario: muy por encima de un pedido real y con margen para sumar | Ninguno: `tests/test_values.py` |
| P13 | ¿Y si un pedido cancelado o no cobrado tiene además un valor imposible? | No informar (R13) / rechazarlo (R1) | No informar, salvo un `updated_at` ilegible | No es una venta perdida, y a Finanzas no le aporta nada. Sin `updated_at` no se sabe si la última versión está cancelada (P3) | Ninguno: `tests/test_sales.py` |
| P14 | Si un `updated_at` es ilegible, ¿qué versión se muestra en `rejected.csv`? | La última recibida / la ilegible | La última recibida | Es lo último que envió la tienda, y es determinista como en P4 | Ninguno: `tests/test_sales.py` |
| P15 | ¿Puede aparecer `UNKNOWN` en `top_customers`? | Sí, como un cliente más / excluirlo | Sí, y puede ocupar una de las 10 plazas | R19 no lo excluye y sus ventas son reales (P5). Agrupa todas las ventas sin `customer_id`: no es un cliente concreto | Ninguno: `tests/test_top_customers.py` |
| P16 | ¿Y si la última copia de una devolución tiene un valor imposible? | Rechazar la devolución / usar la copia anterior | Rechazarla; no se usa la anterior | Es la lectura literal de R6 y el mismo criterio que en los pedidos (P3): la copia anterior está desfasada | Ninguno: `tests/test_refunds.py` |
| P17 | ¿Cómo cuenta diferencias `all_refunds_used_or_rejected`? | Restar los totales / comparar cada `refund_id` | Comparar cada `refund_id` | Con los totales, una devolución perdida y otra contada dos veces se compensarían y el control pasaría. `explore.py` resta totales; con los datos reales el resultado es el mismo | Ninguno: `tests/test_quality.py` |
| P18 | ¿Y si una fila de un CSV trae más campos que la cabecera (`10,50` sin comillas)? | Fichero ilegible / rechazar solo la fila / aceptarla | Fichero ilegible, como con las filas cortas | Los valores quedan desplazados: `10,50` contaría como 10.00 sin que nadie lo supiera | Ninguno: `tests/test_ingest.py` |
| P19 | ¿Y si un CSV no acaba en salto de línea? | Ilegible / usarlo con un aviso / no decir nada | Usarlo, con un aviso al ejecutar. Ningún control falla | Puede estar cortado dentro del último importe (`125.50` queda en `12`), pero también puede estar completo: descartarlo perdería un día entero | Ninguno: `tests/test_ingest.py` |
| P20 | ¿Y si un texto de `refunds.json` trae un carácter Unicode inválido (`"\ud83d"`)? | Fichero ilegible / sustituirlo / escaparlo | Se guarda escapado, tal como está escrito, y la devolución sigue las reglas normales | Detenía el pipeline (R20). Sustituirlo por `?` podría igualar dos identificadores distintos | Ninguno: `tests/test_ingest.py` |
| P21 | ¿Y si un fichero UTF-8, también `fx_rates.csv`, empieza por BOM? | Leerlo sin él / ilegible | Leerlo sin él | Es UTF-8 y tiene sus columnas, así que R24 no lo hace ilegible. Es lo que guarda Excel como «CSV UTF-8» | Ninguno: `tests/test_ingest.py` |
| P22 | ¿Y si `fx_rates.csv` repite una moneda? | La última fila / tratarla como desconocida / detener | Pedidos y devoluciones usan la última fila. Si los tipos son distintos, un aviso al ejecutar; ningún control falla | Es el criterio de R1, R5 y R6, y con tipos distintos el neto no cuadraría. Rechazar la moneda perdería todas sus ventas | Ninguno: `tests/test_ingest.py` |
| P23 | ¿Cómo se muestra en `rejected.csv` un importe con más de dos decimales? | Redondeado / como llegó | Como llegó | El contrato pide el importe original. Redondeado, una devolución de 10.004 sobre un pedido de 10.00 salía como 10.00 con `exceeds_order_amount`: no se entendía | Ninguno: `tests/test_values.py` |
| P24 | ¿Y si solo una fila de un CSV trae menos campos, en mitad del fichero? | Rechazar la fila (R20) / fichero ilegible (R24) | Fichero ilegible: manda R24. R20 es para filas completas con valores imposibles | No se sabe qué campo falta, así que ningún valor de la fila es fiable. El aviso y el control lo señalan | Ninguno: `tests/test_ingest.py` |
| P25 | ¿Y si el nombre de una subcarpeta de `--inbox` no es una fecha `AAAA-MM-DD` (`2026-9-08`, `tmp/`)? | Usarla con un aviso / descartarla con un aviso / solo documentarlo | Usarla como un día más, con un aviso al ejecutar. Ningún control falla por el nombre; los ficheros que le falten salen como ausentes | Descartarla perdería las ventas de ese día. Pero el orden de llegada sale del nombre, como texto: `2026-9-08` va después de `2026-09-10`, y en R1, R5 y R6 puede ganar un dato antiguo | Ninguno: `tests/test_ingest.py` |
| P26 | ¿Y una fecha legible sin zona horaria (`2026-09-01T10:00:00`)? | Suponer UTC / rechazar | Rechazar con `invalid_date` | Las fuentes prometen `Z`. Sin zona no se sabe qué momento es, y suponerla podría cambiar el día de la venta | Ninguno: `tests/test_values.py` |

### Consecuencias

- **Los días pasados cambian si la tienda corrige un pedido** (R1, R2; ejemplo en
  E21). Hay otros tres casos, sin ejemplos en los datos actuales: un cambio de
  país (R5), un pago que llega más tarde (R2) y una devolución que llega o se
  corrige en una carpeta posterior a su fecha (R6, R11).
- **Una devolución aceptada puede pasar a rechazada.** Ocurre si su pedido se
  cancela después: desaparece del día en que se publicó.
- **El neto puede no coincidir con caja.** R-1003 (25.00 EUR) y R-1009 (50.00 USD,
  46.00 EUR) se rechazan enteras, aunque el dinero haya salido: hasta 71.00 EUR de
  diferencia. R-1005 no altera el total, porque su pedido cancelado tampoco cuenta;
  solo difieren los días, con el cobro el día 4 y la devolución el 5. Finanzas las
  encontrará en `rejected.csv`.
- **Los cinco primeros controles deberían pasar siempre.** Miden la tabla ya
  filtrada: un fallo indica un error del pipeline, no un problema en los datos.
- **Un pedido de importe cero también necesita un pago `captured`.** Es la
  definición de venta del contrato de `daily_sales` (R2) y se mantiene: ese
  contrato no es de Finanzas ni cambia con este ticket. Si la tienda no
  registra ningún pago en los cupones del 100 %, esos pedidos no contarán ni
  saldrán en `rejected.csv`.
- **Un estado de pago desconocido no deja rastro.** Si es el único pago de un
  pedido, este no cuenta ni sale en `rejected.csv`, porque ahí no van los no
  cobrados (D1). Si la tienda estrenara un estado de pago, faltarían ventas sin
  aviso.
- **Un fichero ilegible altera más que sus filas.** Sin un `orders.csv`, las
  devoluciones de sus pedidos salen como `order_not_found`; sin un `payments.csv`,
  sus pedidos dejan de contar sin aparecer en `rejected.csv`. Si
  `all_input_files_readable` falla, las cifras no son definitivas.

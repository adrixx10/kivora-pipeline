# KIV-102 · Especificación: dos formatos de `refunds.json`

Petición: [`docs/tickets/KIV-102.md`](../../tickets/KIV-102.md). Parte del
[análisis de impacto](impact.md).

Contiene **solo lo que cambia** respecto a la
[especificación de KIV-101](../KIV-101/spec.md). Lo que no se menciona aquí sigue igual. La
numeración de requisitos (R) y escenarios (E) continúa la suya.

## Objetivo

- Usar las devoluciones de los dos formatos, que conviven en `data/inbox/`, con las mismas
  reglas.
- Que un futuro cambio en los campos no vuelva a perder devoluciones sin aviso.

## Fuera de alcance

- Publicar o analizar `reason`, el motivo del cliente (D3).
- Adivinar el nombre nuevo de un campo: se detecta que falta, no se corrige.
- Vigilar los campos de los CSV: ya son ilegibles si les falta una columna (R24).
- Cambiar la interfaz de ejecución o las columnas de las salidas.

## Requisitos nuevos

- **R25. Dos formatos.** El importe de una devolución viene en `amount` o en
  `refund_amount`. Se decide en cada devolución por sus campos, nunca por la fecha ni por el
  fichero, que puede mezclar los dos. Después se aplican las mismas reglas (R3, R4 y R6 a
  R9).
- **R26. Los dos campos a la vez.** Un campo a `null` o vacío (`""`) no trae valor: cuenta
  como ausente. Si los dos traen valor:
  - si representan el mismo número (`4` y `4.00`) o son el mismo texto, se usa
    `refund_amount`;
  - si no, la devolución se rechaza con `amount_conflict`.
- **R27. Motivo del cliente.** `reason` se ignora, traiga lo que traiga o aunque falte. No
  aparece en ninguna salida ni tiene relación con la columna `reason` de `rejected.csv`.
- **R28. Campos obligatorios.** Toda devolución debe traer `refund_id`, `order_id`,
  `refunded_at`, `currency` y al menos uno de `amount` y `refund_amount`. Lo comprueba un
  control nuevo. Cuenta el campo ausente, no el que viene a `null` o vacío. Que falte un
  campo no cambia cómo se trata la devolución: se rechaza con el motivo de R15 que
  corresponda.

## Requisitos de KIV-101 que cambian

- **R6. Duplicados.** No cambia, y se aplica también entre formatos: gana la última copia
  recibida, sea cual sea el suyo. `amount_conflict` solo se mira en esa copia.
- **R14. Columnas de `rejected.csv`.** En una devolución, `amount` muestra el importe
  recibido, venga en el campo que venga. Con `amount_conflict`, muestra `refund_amount`.
- **R15. Motivos.** Se añade uno, entre `invalid_date` e `invalid_amount`. Los siguientes
  bajan un puesto:

  | Orden | `reason` | Se aplica a | Significado |
  | ---: | --- | --- | --- |
  | 3 | `amount_conflict` | `refunds` | Trae `amount` y `refund_amount` con valores distintos |

- **R16. Controles.** Pasan de seis a siete. El nuevo va el último y se mide sobre la entrada:

  | `name` | Comprueba | `failed_records` cuenta |
  | --- | --- | --- |
  | `all_refunds_have_required_fields` | Toda devolución trae sus campos obligatorios (R28) | Devoluciones recibidas a las que les falta alguno |

  Cuenta cada devolución de los ficheros leídos, también las copias repetidas. Las de un
  fichero ilegible no se pueden contar: de ellas avisa `all_input_files_readable`. Si falla,
  el código de salida sigue siendo 0 (R17).

## Escenarios de aceptación

Los formatos de las filas son los de KIV-101:

```text
metric_date,customer_id,country,orders_count,gross_amount,refunded_amount,net_amount,refunds_count,last_purchase_date
source,record_id,reason,day,amount,currency
```

### Datos reales

Carpetas `2026-09-01` a `2026-09-10`. E47 usa una copia modificada.

**E43. Totales con los dos formatos** (R25). De 46 devoluciones únicas, 41 se usan y 5 se
rechazan.

| Medida | Valor |
| --- | ---: |
| Filas | 186 |
| Filas sin compras | 22 |
| Filas con neto negativo | 24 |
| Suma de `orders_count` | 213 |
| Suma de `gross_amount` | 25072.41 |
| Suma de `refunded_amount` | 1576.04 |
| Suma de `net_amount` | 23496.37 |
| Suma de `refunds_count` | 41 |

Los siete controles pasan, con 0 registros.

**E44. `rejected.csv` completo** (R14, R25). R-1034 y R-1035 llegan en el formato nuevo.
K-19998 no existe. K-10155 es de 80.00 y ya se habían devuelto 70.00 el día 7, en el formato
antiguo.

```text
refunds,R-1003,order_not_found,2026-09-05,25.00,EUR
refunds,R-1005,order_cancelled,2026-09-05,75.00,EUR
refunds,R-1009,exceeds_order_amount,2026-09-07,50.00,USD
refunds,R-1034,order_not_found,2026-09-09,18.00,EUR
refunds,R-1035,exceeds_order_amount,2026-09-09,20.00,EUR
```

**E45. Devoluciones del formato nuevo** (R3, R4, R25, R27).

```text
2026-09-08,C018,GB,0,0.00,36.86,-36.86,1,2026-09-05
2026-09-08,C029,DE,0,0.00,10.00,-10.00,1,2026-09-07
2026-09-09,C015,ES,0,0.00,35.00,-35.00,1,2026-09-08
2026-09-09,C023,ES,1,118.01,3.58,114.43,1,2026-09-09
2026-09-11,C031,ES,0,0.00,9.95,-9.95,1,2026-09-09
```

- **Convertida:** R-1039 (C018) es de 31.50 GBP.
- **Sin motivo:** R-1033 (C029) trae `reason` a `null`.
- **Un pedido con los dos formatos:** K-10154 (C015, 150.00) tiene 40.00 devueltos el día 7
  en el antiguo y 35.00 el día 9 en el nuevo (R-1032).
- **Con compra el mismo día:** R-1042 (C023).
- **De madrugada:** R-1036 (C031) es de las 23:10 UTC del día 10: en Madrid, día 11.

**E46. Los días 1 a 7 no cambian** (R25). Las 126 filas de `daily_customer_metrics` hasta el
`2026-09-07` son idénticas con las carpetas 1 a 7 y con las carpetas 1 a 10.

**E47. Otro cambio de nombre** (R17, R28). En una copia, `2026-09-09/refunds.json` trae
`importe` en lugar de `refund_amount`. El código de salida es 0. Sus 6 devoluciones se
rechazan y el control lo señala; los otros seis pasan.

| Medida | E43 | Con el campo renombrado |
| --- | ---: | ---: |
| Suma de `gross_amount` | 25072.41 | 25072.41 |
| Suma de `refunded_amount` | 1576.04 | 1473.17 |
| Suma de `net_amount` | 23496.37 | 23599.24 |
| Suma de `refunds_count` | 41 | 37 |

```text
refunds,R-1032,invalid_amount,2026-09-09,,EUR
refunds,R-1034,invalid_amount,2026-09-09,,EUR
refunds,R-1035,invalid_amount,2026-09-09,,EUR
refunds,R-1041,invalid_amount,2026-09-09,,EUR
refunds,R-1042,invalid_amount,2026-09-09,,EUR
refunds,R-1043,invalid_amount,2026-09-09,,EUR
```

```text
{"name": "all_refunds_have_required_fields", "passed": false, "failed_records": 6}
```

### Datos sintéticos

Como en KIV-101, el cliente es C1 (`ES`) y el pedido, K1: 10.00 EUR, cobrado, a las 12:00
UTC del 2026-12-15. Las devoluciones son de K1, en EUR y del día 16. En todos, la fila de la
compra es esta:

```text
2026-12-15,C1,ES,1,10.00,0.00,10.00,0,2026-12-15
```

Salvo en E52, los siete controles pasan. Si no se muestran rechazos, no hay ninguno.

**E48. Un fichero con los dos formatos** (R25, R27). R1 trae `amount` 2.00. R2 trae
`refund_amount` 3.00 y un `reason` que no es texto (7).

```text
2026-12-16,C1,ES,0,0.00,5.00,-5.00,2,2026-12-15
```

**E49. Los dos campos con el mismo valor** (R26). R1 trae `amount` 4 y `refund_amount` 4.00.
Cuenta una vez.

```text
2026-12-16,C1,ES,0,0.00,4.00,-4.00,1,2026-12-15
```

**E50. Los dos campos con valores distintos** (R14, R15, R26). R1 trae `amount` 4.00 y
`refund_amount` 5.00. R2, `amount` 3.00 y `refund_amount` `"abc"`. No hay fila el día 16.

```text
refunds,R1,amount_conflict,2026-12-16,5.00,EUR
refunds,R2,amount_conflict,2026-12-16,abc,EUR
```

**E51. Un campo a `null`** (R26, R28). R1 trae `amount` a `null` y `refund_amount` 4.00; R2,
al revés, `amount` 3.00 y `refund_amount` a `null`. Las dos se aceptan. R3 trae los dos a
`null`: se rechaza, pero no le falta ningún campo.

```text
2026-12-16,C1,ES,0,0.00,7.00,-7.00,2,2026-12-15
```

```text
refunds,R3,invalid_amount,2026-12-16,,EUR
```

**E52. Campo ausente frente a campo a `null`** (R16, R28). A R1 le falta el importe; a R2
(5.00), `currency`. R3 trae `refund_amount` a `null` y R4 está completa (4.00). El control
cuenta 2: R1 y R2.

```text
2026-12-16,C1,ES,0,0.00,4.00,-4.00,1,2026-12-15
```

```text
refunds,R1,invalid_amount,2026-12-16,,EUR
refunds,R2,unknown_currency,2026-12-16,5.00,
refunds,R3,invalid_amount,2026-12-16,,EUR
```

```text
{"name": "all_refunds_have_required_fields", "passed": false, "failed_records": 2}
```

**E53. El mismo `refund_id` en los dos formatos** (R6). R1 llega con `amount` 5.00 y, en la
carpeta siguiente, con `refund_amount` 7.00. R2, al revés: primero `refund_amount` 2.00 y
después `amount` 1.00. Ganan las últimas: 7.00 y 1.00.

```text
2026-12-16,C1,ES,0,0.00,8.00,-8.00,2,2026-12-15
```

**E54. Un importe vacío** (R26, R28). Igual que E51, con `""` en lugar de `null`. R1 trae
`amount` vacío y `refund_amount` 4.00; R2, `amount` 3.00 y `refund_amount` vacío. Las dos se
aceptan. R3 trae los dos vacíos: se rechaza, pero no le falta ningún campo.

```text
2026-12-16,C1,ES,0,0.00,7.00,-7.00,2,2026-12-15
```

```text
refunds,R3,invalid_amount,2026-12-16,,EUR
```

### Sin regresiones

Los 42 escenarios de KIV-101 siguen en verde con las mismas cifras. Solo cambia la lista de
controles: E19 pasa a tener siete, y en E22 y E23 pasan los otros seis.

## Aclaraciones

Los códigos D1 a D5 son los del [análisis de impacto](impact.md), no los de KIV-101.

### Decisiones del responsable

| Código | Pregunta | Opciones | Decisión | Motivo | Escenarios |
| --- | --- | --- | --- | --- | --- |
| D1 | ¿Cómo se distingue el formato? | Por los campos / por fichero / por fecha | Por los campos de cada devolución | No depende de fechas y admite ficheros mezclados | E43, E48 |
| D2 | ¿Y si trae `amount` y `refund_amount`? | Usarla si coinciden y si no rechazarla / gana uno / rechazarla siempre | Usarla si coinciden; si no, rechazarla con `amount_conflict` y mostrar `refund_amount`. Un campo a `null` cuenta como ausente | Si se contradicen, no se sabe cuál es el correcto | E49, E50, E51 |
| D3 | ¿Qué se hace con `reason`? | Ignorarlo / cargarlo / publicarlo | Ignorarlo | Nadie lo ha pedido y puede traer datos personales | E45, E48 |
| D4 | ¿Cómo se detecta el próximo cambio? | Nada / control nuevo / fichero ilegible / motivo nuevo / aviso | Control nuevo sobre todos los campos obligatorios. Cuenta el ausente, no el `null` | Este cambio pasó con todos los controles en verde | E47, E52 |
| D5 | ¿Y si un `refund_id` llega en los dos formatos? | Última copia / formato nuevo / rechazar si difieren | Última copia recibida | Es la regla de R6 | E53 |

### Detalles concretados al escribirla

Q1 a Q4, propuestos por el agente y aprobados por el responsable. Q5, decidido por el
responsable al revisar el plan.

| Código | Pregunta | Decisión | Motivo |
| --- | --- | --- | --- |
| Q1 | ¿Qué es «coincidir»? | Mismo número, aunque se escriba distinto; si alguno no es un número, mismo texto | `4` y `4.00` son el mismo importe. Dos importes iguales pero imposibles son `invalid_amount` |
| Q2 | ¿En qué orden va `amount_conflict`? | Antes de `invalid_amount` | Si se contradicen, no se sabe qué importe habría que validar |
| Q3 | ¿El control cuenta copias o devoluciones únicas? | Cada devolución recibida | Vigila el formato de lo que llega: una copia antigua mal formada también es un aviso |
| Q4 | ¿Es obligatorio `reason`? | No | El formato antiguo no lo trae y no se usa |
| Q5 | ¿Un importe vacío (`""`) cuenta como valor? | No: cuenta como ausente al elegir el importe, igual que `null` (E54). Para el control de R28, el campo sí ha llegado | Un campo vacío no trae valor |

### Consecuencias

- **Una devolución con `amount_conflict` no se resta,** aunque el dinero haya salido. Como en
  KIV-101, el neto puede no coincidir con caja y se ve en `rejected.csv`.
- **Un conflicto de importes se muestra aunque el pedido no exista** (Q2). Cada devolución
  tiene un solo motivo, y `amount_conflict` va antes que los del pedido: sale ese y no
  `order_not_found`, `order_cancelled` ni los demás. Al corregir el importe puede aparecer el
  otro.
- **Una copia antigua reenviada más tarde sustituye a la nueva** (D5).
- **El control avisa, pero no corrige ni detiene.** `tasks.py check` lo muestra como aviso;
  en la ejecución de Plataforma hay que mirar `quality_report.json`.
- **Un campo que llegue siempre a `null` no hace fallar el control.** Se vería en los
  rechazos.
- **Quien lea `quality_report.json` esperando seis controles encontrará siete.** El formato
  del ticket no fija cuántos hay.

## Qué hay que actualizar por el séptimo control

Se hará en la implementación, no en este commit:

| Dónde | Qué exige hoy seis |
| --- | --- |
| `kivora/quality.py` | La lista `CHECKS` |
| `acceptance/harness.py` | La lista `CHECKS`, que valida nombres y orden |
| `acceptance/kiv_101.py` | El bloque de E19 y el título de `inbox-quality` |
| `docs/specs/KIV-101/explore.py` | `quality_checks`, que hace de referencia en `tests/test_acceptance.py` |
| `tests/test_quality.py` | El desempaquetado de `CHECKS` y los casos de cada control |
| `docs/specs/KIV-101/spec.md` | R15, R16, E19, E22 y «Fuera de alcance», con referencia a KIV-102 |
| `README.md`, `docs/sources.md`, `docs/data-contracts/rejected.md` | Número de controles, formato nuevo y motivo nuevo |

Los documentos que cuentan lo que se hizo o se respondió en KIV-101 (`plan.md`, `report.md`
y su ticket) no se reescriben.

## Origen de las cifras

`uv run python docs/specs/KIV-102/explore.py` reproduce E43 a E54 sin usar el pipeline. Los
resultados de E48 a E54 se dedujeron primero a mano a partir de las reglas; el script, escrito
después, da los mismos.

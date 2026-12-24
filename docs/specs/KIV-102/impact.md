# KIV-102 · Análisis de impacto: nuevo formato de `refunds.json`

Petición: [`docs/tickets/KIV-102.md`](../../tickets/KIV-102.md). Describe qué pasa **hoy**,
con el código del tag `phase-4` y los datos de la entrega 2 (commit `afe6e96`), y qué habrá
que cambiar. Se ha escrito antes de tocar el código.

## Resumen

- **El pipeline no se rompe, pero pierde todas las devoluciones nuevas.** Las 15 de los días
  8 a 10 se rechazan con `invalid_amount`. Con el formato bien leído se aceptarían 13.
- **Faltan 311.85 € de devoluciones,** y el neto sale inflado en la misma cantidad.
- **Nada avisa.** El código de salida es 0, los seis controles pasan, y `test` (589) y
  `acceptance` (46 de 46) siguen en verde.
- **Las cifras del 1 al 7 de septiembre que ya tiene Finanzas no cambian.** Tampoco afecta a
  `daily_sales` ni a `top_customers`, que no usan devoluciones.
- **El cambio de código es pequeño y está en la carga** (`kivora/ingest.py`). Lo delicado son
  las decisiones que el ticket no resuelve y que un cambio así no vuelva a pasar inadvertido.

## Qué ha cambiado en los datos

| | Días 4 a 7 | Días 8 a 10 |
| --- | --- | --- |
| Importe | `amount` | `refund_amount` |
| Motivo | No viene | `reason`, texto o `null` |
| Devoluciones | 32 filas, 31 únicas | 15 filas, 15 únicas |

- Ningún fichero mezcla los dos formatos y ninguna devolución trae los dos campos.
- Ningún `refund_id` aparece en los dos formatos. El único repetido, R-1006, es del formato
  antiguo.
- `reason` solo es `null` en R-1033.

## Qué pasa hoy

1. `SOURCES["refunds"]` espera `amount` (`kivora/ingest.py:13`).
2. `_parse_json` lee cada campo con `item.get(c)` (`kivora/ingest.py:45`). Un campo ausente
   se carga como nulo, a propósito: falla el registro, no el fichero (R15).
   `refund_amount` y `reason` se ignoran.
3. `_problem` ve un importe nulo y devuelve `invalid_amount` (`kivora/refunds.py:33`).
4. En `rejected.csv` quedan 15 filas con el importe vacío, por ejemplo
   `refunds,R-1032,invalid_amount,2026-09-09,,EUR`. El motivo engaña: el importe sí viene.

### Por qué no avisa nada

| Comprobación | Por qué pasa |
| --- | --- |
| `all_input_files_readable` | El fichero es una lista JSON válida. A los CSV se les exigen las columnas; a `refunds.json`, no |
| `all_refunds_used_or_rejected` | Una devolución rechazada está justificada, sea cual sea el motivo |
| Los otros cuatro controles | Miden la tabla final, que es coherente aunque falten devoluciones |
| `tasks.py test` | Los tests usan datos sintéticos o de los días 1 a 7, siempre con `amount` |
| `tasks.py acceptance` | La parte 1 usa los días 1 a 7. La parte 2 lee los diez, pero no comprueba cifras ni rechazos |

## Impacto en las cifras

Días 1 a 10. La columna «Leyendo `refund_amount`» aplica las reglas de KIV-101 sin cambios.

| Medida | Hoy | Leyendo `refund_amount` | Diferencia |
| --- | ---: | ---: | ---: |
| Filas | 175 | 186 | +11 |
| Filas sin compras | 11 | 22 | +11 |
| Filas con neto negativo | 12 | 24 | +12 |
| Ventas | 213 | 213 | 0 |
| Bruto (EUR) | 25072.41 | 25072.41 | 0.00 |
| Devuelto (EUR) | 1264.19 | 1576.04 | +311.85 |
| Neto (EUR) | 23808.22 | 23496.37 | -311.85 |
| Devoluciones aceptadas | 28 | 41 | +13 |
| Devoluciones rechazadas | 18 | 5 | -13 |

Por día de Madrid:

| Día | Bruto | Devuelto hoy | Devuelto correcto | Neto hoy | Neto correcto |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2026-09-08 | 2261.14 | 0.00 | 112.06 | 2261.14 | 2149.08 |
| 2026-09-09 | 1933.46 | 0.00 | 102.87 | 1933.46 | 1830.59 |
| 2026-09-10 | 2228.61 | 0.00 | 86.97 | 2228.61 | 2141.64 |
| 2026-09-11 | 158.46 | 0.00 | 9.95 | 158.46 | 148.51 |

El día 11 aparece por registros de la carpeta del 10 que en Madrid ya son del día siguiente;
entre ellos, R-1036, de las 23:10 UTC.

De las 15 devoluciones, 2 se seguirán rechazando, pero con su motivo real:

| Devolución | Hoy | Correcto | Por qué |
| --- | --- | --- | --- |
| R-1034 (18.00 EUR) | `invalid_amount` | `order_not_found` | K-19998 no está en ningún `orders.csv` |
| R-1035 (20.00 EUR) | `invalid_amount` | `exceeds_order_amount` | K-10155 es de 80.00 y ya se habían devuelto 70.00 el día 7 |

### ¿Afecta a lo que ya tiene Finanzas?

- **Del 1 al 7, no.** Ninguna fila de `daily_customer_metrics` de esos días cambia al recibir
  los días 8 a 10, ni con el código de hoy ni con el formato bien leído.
- **Desde el 8, sí.** Lo generado con el código actual para esos días no se debe usar.
- `daily_sales` y `top_customers` son idénticos en los dos casos.

## Qué partes se ven afectadas

### Código

| Fichero | Impacto |
| --- | --- |
| `kivora/ingest.py` | **Cambia.** Tiene que reconocer los dos formatos y dejar un solo importe en `raw_refunds` |
| `kivora/quality.py` | **Depende de D4**: el control que falta |
| `kivora/refunds.py` | No cambia si la carga unifica el campo: lee `amount` de `raw_refunds` |
| `kivora/values.py`, `kivora/pipeline.py`, `kivora/check.py`, `sql/` | No cambian: nunca ven el nombre original del campo |

La interfaz de Plataforma no cambia.

### Tests y oráculo

| Fichero | Impacto |
| --- | --- |
| `tests/test_ingest.py` | Tests nuevos: formato nuevo, convivencia, `reason` a `null` e importe con su texto original |
| `tests/test_refunds.py` | Tests nuevos: las reglas R6 a R9 cuando un pedido o un `refund_id` tiene devoluciones en los dos formatos |
| `acceptance/` | Escenarios nuevos con cifras de los días 8 a 10. Los 42 de KIV-101 no se tocan: usan los días 1 a 7 |
| `tasks.py` | `acceptance` solo ejecuta `acceptance.kiv_101`: tendrá que ejecutar también los de KIV-102 |
| `docs/specs/KIV-101/explore.py` | Solo conoce `amount` y termina en el día 7. Sus cifras siguen siendo válidas; las de KIV-102 necesitan un cálculo que lea los dos formatos |
| Tests existentes | Ninguno contradice el cambio: el formato antiguo sigue siendo válido |

### Documentación

| Fichero | Impacto |
| --- | --- |
| `docs/sources.md` | Describe solo el formato antiguo |
| `docs/specs/KIV-101/spec.md` | «Fuera de alcance» excluye otros formatos de `refunds.json`: debe remitir a KIV-102 |
| `docs/data-contracts/` | Las columnas no cambian. `rejected.md` solo si D3 o D4 lo exigen |
| `README.md`, `CLAUDE.md` | Enlaces a la especificación nueva y alcance de `acceptance` |
| `docs/report.md`, `docs/STATUS.md` | Sección 5 (cambio de esquema), trazabilidad y estado |

## Riesgos

- **Decidir el formato por la fecha.** Un reenvío o los datos de otro entorno lo romperían, y
  R23 prohíbe depender de fechas concretas.
- **Confundir los dos `reason`.** En `refunds.json` es el motivo del cliente; en
  `rejected.csv`, el del rechazo. No se pueden mezclar.
- **Perder el importe original.** `rejected.csv` debe mostrar el que llegó, venga en el campo
  que venga.
- **Que se repita.** Si la tienda vuelve a renombrar un campo, hoy volvería a pasar sin aviso.

## Decisiones que habrá que tomar

El ticket no las resuelve. Irán en las aclaraciones de la especificación.

| Código | Pregunta | Propuesta |
| --- | --- | --- |
| D1 | ¿Cómo se distingue el formato? | Por los campos de cada devolución, no por la fecha ni por el fichero |
| D2 | ¿Y si una devolución trae los dos campos? | Si valen lo mismo, se usa. Si no, se rechaza con `invalid_amount`: no se sabe cuál es el bueno |
| D3 | ¿Qué se hace con `reason`? | No se publica: el ticket no lo pide y es texto libre, que podría traer datos personales. Se acepta con cualquier valor, también `null` o ausente |
| D4 | ¿Cómo se detecta el próximo cambio de formato? | Un control de calidad nuevo que cuente las devoluciones sin ningún campo de importe conocido. Amplía R16, que hoy fija seis controles |
| D5 | ¿Y si un `refund_id` llega en los dos formatos? | Es la misma devolución: gana la última copia (R6) |

## Cómo se ha comprobado

| Dato | Comprobación |
| --- | --- |
| Cifras de hoy | `uv run python -m kivora --inbox data/inbox --reference data/reference --out <carpeta temporal>` |
| Tests y escenarios | `uv run python tasks.py test`: `589 passed`. `uv run python tasks.py acceptance`: `46 de 46 en verde` |
| Cifras correctas | Funciones de `docs/specs/KIV-101/explore.py`, que no usan el pipeline, hasta el día 10 y copiando en memoria `refund_amount` en `amount`. Con `amount` a secas dan las mismas cifras que el pipeline de hoy |
| Campos y repetidos | Recuento de claves y de `refund_id` en `data/inbox/*/refunds.json` |

El cálculo de las cifras correctas no está guardado en el repositorio: la especificación
incluirá un script que las reproduzca.

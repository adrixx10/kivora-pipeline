# KIV-101 · Plan de implementación

**Estado: revisado.** Desarrolla [`spec.md`](spec.md). Los cambios sobre el borrador
están en [Revisión del plan](#revisión-del-plan). Los códigos R (requisitos), E (escenarios) y A–P (decisiones) son los de la
especificación.

## Enfoque

```text
CSV y JSON ─> raw_* ─> versión vigente y validación ─> sales ─┬─> daily_sales
             (texto)                    │                     ├─> top_customers
                                        │                     └─> daily_customer_metrics
                                        ├─> accepted_refunds ────────^
                                        └─> rejected ─> rejected.csv
             tablas finales y ficheros ilegibles ─> quality_report.json
```

- **Una sola base.** `sales` tiene una fila por venta, con día de Madrid, país e
  importe en EUR. Las tres tablas salen de ella, así que cuentan lo mismo (D7).
- **Python para lo que SQLite no resuelve bien:** leer ficheros, `Europe/Madrid`,
  aritmética decimal y aceptar devoluciones por orden (R9). El resto, en SQL.
- **Dinero sin `REAL`.** Los importes originales se guardan como texto y se operan
  con `Decimal`. En EUR se guardan céntimos enteros; los dos decimales se ponen al
  exportar.
- **Sin dependencias nuevas:** biblioteca estándar y `tzdata`.

### Ficheros

| Fichero | Cambio |
| --- | --- |
| `kivora/ingest.py` | Carga `refunds.json`, posición de cada fila y ficheros ilegibles |
| `kivora/values.py` | Nuevo: fechas, importes y conversión; funciones para SQLite |
| `kivora/refunds.py` | Nuevo: clasifica las devoluciones y aplica el límite del pedido |
| `kivora/quality.py` | Nuevo: controles y `quality_report.json` |
| `kivora/pipeline.py` | Orquesta los pasos, exporta y muestra avisos |
| `kivora/check.py` | Comprueba también las tres salidas nuevas |
| `sql/staging.sql` | Versión vigente, clientes, `sales` y rechazos de pedidos |
| `sql/daily_sales.sql`, `sql/top_customers.sql` | Se calculan desde `sales` |
| `sql/daily_customer_metrics.sql` | Nuevo |
| `acceptance/harness.py`, `acceptance/kiv_101.py`, `tasks.py` | Nuevo oráculo (mecánica y escenarios) y su tarea `acceptance` |
| `tests/` | Tests nuevos, por tema |
| `docs/specs/KIV-101/mutants.py` | Nuevo: comprueba que los tests detectan roturas |
| `docs/report.md` | Registro de cada tarea (regla 6) |

## Reglas para todas las tareas

1. Se empieza por el test. Se ejecuta y **se comprueba que falla** por el motivo
   esperado antes de escribir el código.
2. Una tarea, un commit, con el código de la tarea en el mensaje. Los tests quedan
   en verde en cada commit.
3. `acceptance` empieza en rojo. Cada tarea indica qué escenarios pasan a verde, y
   ninguno que ya pasara puede volver a fallar.
4. No se copian cifras de la salida del pipeline: las esperadas salen de `spec.md`.
5. Si un resultado no coincide con la especificación, se para y se decide. No se
   ajusta el valor esperado.
6. Al cerrar cada tarea se apunta en `docs/report.md`, en el mismo commit: qué
   feedback hubo (tests, `acceptance` o revisión), qué cambió y por qué se da por
   terminada.

## Tareas

### T1. Oráculo de aceptación

**Es el primer commit de la fase 4.** El mecanismo de la fase 3 que lo usa como señal
de parada ya existirá, y tiene que funcionar también antes de T1.

`uv run python tasks.py acceptance` ejecuta siempre el pipeline con la interfaz de
Plataforma (`python -m kivora --inbox … --reference … --out …`), con la salida en una
carpeta temporal. Tiene dos partes.

**Parte 1: escenarios de la especificación, con cifras exactas.** Incluye los 42.

| Escenarios | Entrada |
| --- | --- |
| E1 a E21 | Copia temporal de las carpetas `2026-09-01` a `2026-09-07` de `data/inbox/` |
| E22 y E23 | La misma copia, con un fichero dañado o ausente |
| E24 a E38 | Inboxes sintéticos temporales |
| E39 a E41 | Repetición, entrada intacta y lista vacía |
| E42 | La copia con un fichero dañado: `all_input_files_readable` falla y la salida es 0 |

**Parte 2: `data/inbox/` completo,** con los días que haya. Solo comprueba lo que no
depende de ellos:

- El código de salida es 0.
- Existen `daily_customer_metrics.csv`, `rejected.csv` y `quality_report.json`, con las
  columnas o el formato de R12, R14 y R16.
- Los seis controles pasan.
- La suma de `gross_amount` de `daily_customer_metrics.csv` es igual a la de
  `daily_sales.csv`, calculada desde los ficheros y no desde el control.

Imprime una línea por escenario y por comprobación. **Sale con 0 si todo pasa y con 1
si algo falla.** Una excepción o un fichero que falta cuenta como fallo.

**Verificación**
- `uv run python tasks.py acceptance` termina con código 1 y lista lo que falla en las
  dos partes, sin romperse porque falten las salidas nuevas.
- Imprime una línea `PASS <id>` o `FAIL <id>` por comprobación: 42 escenarios (`E1` a
  `E42`) y 4 de la parte 2 (`inbox-exit-code`, `inbox-files`, `inbox-quality` e
  `inbox-gross`). Es el formato que lee `gate.py`, y nunca sale con 2.
- Ya pasan E40 e `inbox-exit-code`, que el pipeline actual cumple. Nada más.
- `uv run pytest tests/test_acceptance.py -q`: con `explore.py` en lugar del pipeline,
  leyendo los mismos ficheros, pasan las 46.
- Las líneas esperadas coinciden con las de `spec.md` y las de `explore.py`.
- Al alterar a mano una cifra esperada, ese escenario falla.
- `git status` no muestra cambios en `data/inbox/` después de ejecutarlo.
- El mecanismo de la fase 3 se prueba en los tres casos: `acceptance` no existe (hoy
  `tasks.py` responde con código 2), falla (1) y pasa (0).

### T2. Carga de devoluciones y ficheros ilegibles (R6, R10, R22, R24)

- Cargar `refunds.json` en `raw_refunds`, con importes como texto para conservar el
  valor original.
- Guardar en todas las tablas `raw_*` la carpeta y la posición de la fila, para
  desempatar (P4).
- Leer cada fichero entero antes de insertar. Si no es válido, no se inserta
  ninguna fila y se anota en `unreadable_files`.
- Mostrar un aviso con el nombre de cada fichero ilegible.

**Verificación**: `uv run pytest tests/test_ingest.py -q`
- `refunds.json` ausente y con `[]` dan 0 devoluciones y ningún aviso.
- JSON cortado, JSON que no es una lista, CSV sin una columna, fichero que no es
  UTF-8 y `payments.csv` ausente: 0 filas de ese fichero, un aviso y el resto
  cargado.
- `amount: null` llega como nulo y `amount: 20.0`, como `20.0`.

### T3. Fechas e importes (R3, R4, R20, R23)

Funciones puras en `kivora/values.py`: instante, día de Madrid, importe válido y
conversión a céntimos. Devuelven nulo ante un valor imposible, sin excepciones, y se
registran en SQLite.

**Verificación**: `uv run pytest tests/test_values.py -q`
- Día: `2026-09-01T22:10:00Z` es el 2; `2026-12-15T22:30:00Z`, el 15;
  `2026-12-15T23:30:00Z`, el 16. También los dos cambios de hora de 2026.
- Importe: vacío, texto, `NaN` y negativo son nulos; cero vale para pedidos y no
  para devoluciones.
- Conversión: 57.33 GBP son 67.08 €; un caso que cae justo en medio céntimo sube.

### T4. Base común de ventas (R1, R2, R3, R5, R13, R15)

En `sql/staging.sql`, sin cambiar todavía las tablas que ya existen:

- Versión vigente de cada pedido: `updated_at`, carpeta y posición.
- `sales`: no cancelado, con algún pago `captured` (con `EXISTS`, no con un `JOIN`)
  y con valores válidos.
- País: último no vacío de cada cliente; si no hay, `UNKNOWN`.
- `order_status`: por qué cada otro pedido no es una venta. Lo usa T7.
- `rejected`: pedidos con problemas de datos, con el primer motivo de R15.

**Verificación**: `uv run pytest tests/test_sales.py -q`
- Pedido repetido, modificado, cancelado después, empatado en `updated_at` y con la
  última versión imposible (E3, E6, E13, E35, E36).
- Dos pagos cobrados, cobro parcial, pagos solo fallidos, estados desconocidos e
  importe cero (E4, E12, E32, E37, E38).
- Cliente repetido, inexistente, sin identificador y con cambio de país (E9, E29,
  E30, E33).
- `COUNT(*) = COUNT(DISTINCT order_id)` en `sales`, con los datos reales.
- Con los días 1 a 7, `sales` tiene 156 filas y suma 18490.74.

### T5. `daily_sales` según su contrato (R18)

- Calcularla desde `sales` y exportar siempre dos decimales.
- Sustituir `test_gross_matches_source_total`. Suma importes sin convertir, en
  contra del contrato, y exige 7840.72 donde el contrato da 7905.15 (días 1 a 3). El
  test nuevo comprueba filas y total convertidos. El mensaje del commit lo explica.

**Verificación**
- `uv run pytest tests/test_daily_sales.py tests/test_pipeline.py -q`
- `acceptance`: E16 y E17 pasan.
- El test sustituto falla con el código del commit anterior.
- `uv run python docs/analysis/contract_reference.py` da las 16 filas de los días 1 a
  3 como coincidentes.

### T6. `top_customers` y limpieza (R19)

- Calcularla desde `sales`: 10 clientes, por bruto y `customer_id`.
- Eliminar `stg_orders`, `stg_customers` y `stg_payments` si ya nadie las usa, y
  adaptar el resumen que imprime el programa.

**Verificación**: `uv run pytest tests/test_top_customers.py -q`
- Un empate se resuelve por `customer_id` y hay como mucho 10 filas.
- `acceptance`: E20 pasa.
- `grep -rn "stg_" kivora sql` no devuelve nada.

### T7. Clasificación de devoluciones (R6, R7, R8, R9, R13, R15)

En `kivora/refunds.py`:

1. Quedarse con la última aparición de cada `refund_id`.
2. Asignar el primer motivo de R15 que se cumpla.
3. Recorrer el resto por instante y `refund_id`, y aceptar cada una si cabe en lo que
   queda del pedido, en su moneda.
4. Guardar `accepted_refunds` y añadir las demás a `rejected`.

**Verificación**: `uv run pytest tests/test_refunds.py -q`
- Un test por cada motivo de R15 y uno con dos problemas a la vez, para comprobar el
  orden.
- Devolución total, varias que caben, exceso, una posterior que cabe y empate en
  `refunded_at` (E1, E2, E11, E25).
- Varias devoluciones en GBP cuyo redondeo a EUR suma más que el pedido se aceptan si
  caben en GBP.
- Repetida igual y con otro importe (E7, E31).
- Con los días 1 a 7: 31 únicas, 28 aceptadas y 3 rechazadas.

### T8. `daily_customer_metrics.csv` y `rejected.csv` (R11 a R14, R21)

- Agregar ventas y devoluciones **por separado** por cliente y día, y unirlas después.
  Un `JOIN` directo entre pedidos y devoluciones multiplicaría importes.
- `last_purchase_date`: máxima venta del cliente hasta `metric_date`.
- Exportar los dos ficheros con el orden de R21, también cuando no tengan filas:
  siempre llevan cabecera.

**Verificación**: `uv run pytest tests/test_metrics.py tests/test_rejected.py -q`
- Los tests de devolución parcial, importe neto y duplicidades de
  [Tests que pide el enunciado](#tests-que-pide-el-enunciado).
- Día solo con devolución: neto negativo y última compra anterior (E8).
- `acceptance`: pasan E1 a E15, E18, E21, E24 a E38 e `inbox-gross`.

### T9. Controles de calidad (R16, R17, R24)

Los seis controles de R16, calculados sobre las tablas finales y no sobre los pasos
intermedios.

**Verificación**: `uv run pytest tests/test_quality.py -q`
- **Cada control sabe fallar.** Un test por control altera la tabla final (por
  ejemplo, un neto incorrecto o una fila repetida) y espera `passed: false` con el
  número de registros.
- `acceptance`: pasan E19, E22, E23, E39, E41, E42, `inbox-files` e `inbox-quality`.

### T10. Ejecución de extremo a extremo (R17, R20 a R23)

**Verificación**
- `uv run python tasks.py acceptance`: pasan los 42 escenarios y la parte 2
  (`data/inbox/` completo), con código 0. No hay ninguno nuevo: el último pasa en T9.
- Dos ejecuciones con distinto `PYTHONHASHSEED` dan ficheros idénticos.
- Un inbox sin carpetas termina con 0 y ficheros solo con cabecera.
- Los mismos datos reales, desplazados a diciembre, conservan las reglas de R4.
- `grep -rnE "2026-|K-1|R-1|C0" kivora sql` no encuentra ningún valor de los datos.

### T11. Comprobar que los tests detectan roturas

`docs/specs/KIV-101/mutants.py` copia el proyecto a una carpeta temporal, aplica una
rotura cada vez y ejecuta allí los tests. Sustituye a `docs/analysis/mutants.py`, que
dejará de funcionar al cambiar el SQL.

- Aplica las roturas de [Tests que pide el enunciado](#tests-que-pide-el-enunciado) y
  exige que falle **el test indicado en la tabla**, no cualquiera.
- Aplica otras cuatro y exige que falle algún test: fecha en UTC, sin conversión de
  moneda, exceso comparado en EUR y sin filtro de cancelados.
- Aplica las siete roturas con las que se probó T10 y exige que falle el test indicado, de
  `tests/test_end_to_end.py`. Esos tests pasaron desde el principio: sin estas roturas no
  consta que sepan fallar.

  | Rotura | Cambio | Test que debe fallar |
  | --- | --- | --- |
  | Filas en el orden de un conjunto | `kivora/pipeline.py`: `writer.writerows(set(cursor.fetchall()))` | `test_the_result_does_not_depend_on_the_hash_seed` |
  | Un inbox sin días da error | `kivora/pipeline.py`: quitar `if days else "Sin días."` | `test_inbox_without_days_gives_only_headers` |
  | Hora fija UTC+2 | `kivora/values.py`: `MADRID = timezone(timedelta(hours=2))` | `test_the_same_data_in_december_follow_winter_time` |
  | Solo pedidos que empiezan por `K-` | `sql/staging.sql`, en `sales`: añadir `AND o.order_id LIKE 'K-%'` | `test_figures_do_not_depend_on_the_identifiers` |
  | Clientes cortados a cuatro letras | `sql/top_customers.sql`: `substr(customer_id, 1, 4) AS customer_id` | `test_figures_do_not_depend_on_the_identifiers` |
  | Pedidos tratados como números | `sql/staging.sql`, en los pagos: `CAST(p.order_id AS INTEGER) = o.order_id` | `test_figures_do_not_depend_on_the_identifiers` |
  | Una fecha escrita en el SQL | `sql/top_customers.sql`: `FROM sales WHERE sale_day >= '2026-09-01'` | `test_code_has_no_values_from_the_data` |
- Incluye las cinco roturas que pasaban los tests de la fase 1 (sin filtro de cancelados,
  fecha fija, país fijo, `orders_count` siempre 1 y `top_customers` vacía), marcadas para
  comparar antes y después.
- Incluye unos controles de calidad que siempre dan `passed: true`: tiene que fallar
  `test_a_failed_check_does_not_stop_the_pipeline`.
- Si no encuentra el texto que debe cambiar, da error: una rotura que no se aplica no
  cuenta como detectada.
- Sale con 0 solo si los tests pasan sin roturas y se detectan todas.

**Verificación**: `uv run python docs/specs/KIV-101/mutants.py` termina con 0. Si una
rotura sobrevive, se añade el test que falta.

### T12. Documentación

- `docs/data-contracts/`: contratos de `daily_customer_metrics` y `rejected`.
- `docs/sources.md`: `refunds.json` y qué se hace con un fichero ilegible.
- `README.md` y `CLAUDE.md`: salidas nuevas, tarea `acceptance` y el nuevo `mutants.py`
  en lugar del de la fase 1.
- `kivora/check.py`: ficheros y columnas nuevas. El neto sí puede ser negativo.
- `docs/analysis.md` y `docs/analysis/`: indicar que describen el código del tag
  `phase-1`, y que `docs/analysis/mutants.py` solo funciona en ese tag.

**Verificación**: `run`, `test`, `check` y `acceptance` terminan con 0, y todos los
comandos documentados se han ejecutado.

### T13. Respuestas y cierre

- `docs/tickets/KIV-101.md`: respuesta a Finanzas en lenguaje de negocio. Incluye las
  tres devoluciones rechazadas, por qué el neto puede no coincidir con caja y por qué
  pueden cambiar días pasados. También, por qué puede quedar un neto de -0.01: si un pedido
  en otra moneda se devuelve entero en varias partes, cada una se redondea a euros por
  separado (R3 y R9). Ejemplo: 1.00 GBP son 1.17 €, y dos devoluciones de 0.50 GBP, 1.18 €.
- Aviso a Dirección Comercial, con las cifras de `daily_sales` y `top_customers` antes
  y después. Lo envía el responsable del repositorio.
- `docs/report.md`: revisar el registro de las tareas y añadir la trazabilidad.
- `docs/STATUS.md`.

**Verificación**: cada cifra de la respuesta aparece en la salida del pipeline, y
`git status` no muestra cambios inesperados.

## Tests que pide el enunciado

Los siete casos de la fase 4 de `assignment.md`. Cada test tiene que fallar con su
rotura (T11).

| Caso | Test | Fichero | Escenarios | Tarea | Rotura que debe detectar |
| --- | --- | --- | --- | --- | --- |
| 1. Duplicados | `test_repeated_order_counts_once` | `tests/test_sales.py` | E13 | T4 | No elegir la última versión del pedido |
| 1. Duplicados | `test_repeated_refund_counts_once` | `tests/test_refunds.py` | E7, E31 | T7 | No deduplicar por `refund_id` |
| 2. Nulos | `test_missing_country_is_unknown` | `tests/test_sales.py` | E10, E30 | T4 | Dejar el país vacío |
| 2. Nulos | `test_null_refund_amount_is_rejected` | `tests/test_refunds.py` | E28 | T7 | Tratar un importe nulo como cero válido |
| 3. Devolución parcial | `test_partial_refund_subtracts_only_its_amount` | `tests/test_metrics.py` | E7, E8 | T8 | Restar el importe del pedido entero |
| 4. Varias devoluciones | `test_several_refunds_of_one_order_all_count` | `tests/test_refunds.py` | E1, E25 | T7 | Usar solo la primera de cada pedido |
| 5. Devolución sin pedido | `test_refund_without_order_is_rejected` | `tests/test_refunds.py` | E5 | T7 | Descartarla sin informar |
| 6. Importe neto | `test_net_amount_is_gross_minus_refunded` | `tests/test_metrics.py` | E2, E8 | T8 | Sumar lo devuelto en vez de restarlo |
| 7. Duplicidades tras los `JOIN` | `test_split_payments_do_not_duplicate_order` | `tests/test_sales.py` | E4 | T4 | Unir con pagos sin `EXISTS` |
| 7. Duplicidades tras los `JOIN` | `test_orders_and_refunds_same_day_do_not_multiply` | `tests/test_metrics.py` | E9, E11 | T8 | Unir pedidos y devoluciones antes de agregar |

- **Devolución parcial:** un pedido de 100.00 con una devolución de 30.00 otro día.
  Se espera devuelto 30.00, bruto intacto y pedido contado.
- **Importe neto:** un día con compra y devolución (neto positivo) y otro solo con
  devolución (neto negativo). Los netos esperados se escriben como cifras, sin
  calcularlos en el test.
- **`JOIN`:** un cliente con dos pedidos y dos devoluciones el mismo día. Se espera una
  fila, con 2 pedidos, 2 devoluciones y sus importes sin multiplicar.

## Trazabilidad

| Requisitos | Tareas |
| --- | --- |
| R1, R2, R5 | T4 |
| R3, R4 | T3, T4 |
| R6 a R9 | T7 |
| R10 | T2 |
| R11, R12, R14 | T8 |
| R13, R15 | T4, T7, T8 |
| R16, R17 | T9 |
| R18 | T5 |
| R19 | T6 |
| R20 | T3, T4, T7, T10 |
| R21 | T8, T10 |
| R22, R23 | T10 |
| R24 | T2, T9 |

## Riesgos

| Riesgo | Cómo se controla |
| --- | --- |
| `explore.py` y el pipeline comparten un mismo error de interpretación | El oráculo usa las líneas de la especificación, ya contrastadas aparte por el responsable |
| Ajustarse a los datos de ejemplo | Casos sintéticos en invierno, y búsqueda de valores fijos en T10 |
| La entrega 2 cambia los totales | Las cifras exactas usan solo los días 1 a 7; sobre el inbox completo se comprueba lo que no depende de los días |
| `acceptance` está en rojo de T1 a T9, y el mecanismo de la fase 3 podría impedir cerrar tareas intermedias | Decidir en la fase 3 cómo distingue el cierre de una tarea del final de la fase |
| Un CSV cortado a mitad de fila conserva la cabecera y parece legible | Se detecta solo la última fila, si queda incompleta. Las que faltan no se pueden detectar |
| Un cambio en la base altera las tres tablas a la vez | Una tarea por tabla, y `acceptance` en cada commit |

## Revisión del plan

Cambios sobre el borrador (commit `919c03d`).

| Qué se cambió | Por qué | Quién lo propuso |
| --- | --- | --- |
| `acceptance` se ejecuta también sobre `data/inbox/` completo (T1, T10) | `assignment.md` lo pide en la fase 4. El borrador solo usaba una copia de los días 1 a 7 | Responsable |
| Tabla con los siete casos de test del enunciado, enlazada con T11 | Estaban repartidos, y la devolución parcial y el neto no tenían un test claro | Responsable |
| Nombres de los tests y rotura asociada a cada uno | T11 puede exigir que falle el test previsto, y no otro por casualidad | Agente |
| Regla 6: registro en `docs/report.md` al cerrar cada tarea | Evita reconstruir el ciclo de trabajo al final | Responsable |
| T1 es el primer commit de la fase 4, y el mecanismo de la fase 3 funciona sin `acceptance` | Ese mecanismo existirá antes que `acceptance` | Responsable |
| Códigos de salida 0 y 1 fijados, y prueba del mecanismo en los tres casos | Permite distinguir "no existe" (2) de "falla" (1) | Agente |
| `acceptance` incluye los 42 escenarios, también los sintéticos | Resuelve una duda del borrador: es el oráculo de toda la especificación | Responsable |
| E42 pasa a `acceptance`, con un fichero dañado | El borrador lo dejaba en pytest. Así se fuerza un control fallido sin alterar el programa | Agente |
| Las devoluciones se clasifican en Python | Resuelve una duda del borrador: se lee y se prueba mejor que en SQL | Propuesto por el agente, confirmado por el responsable |
| T11 queda como script en `docs/specs/KIV-101/mutants.py` | Resuelve una duda del borrador: sustituye al de la fase 1, que dejará de funcionar | Responsable |
| Riesgo nuevo: `acceptance` en rojo de T1 a T9 | Una señal de parada estricta podría bloquear el cierre de las tareas intermedias | Agente |

Ajustes al empezar la fase 4, en el commit de T1.

| Qué se cambió | Por qué | Quién lo propuso |
| --- | --- | --- |
| Formato `PASS <id>` / `FAIL <id>` en la verificación de T1 | `gate.py` lo lee para saber qué escenarios pasan | Decidido en la fase 3 |
| E39, E41 y la parte 2 se anuncian en T8 y T9, y E40 e `inbox-exit-code` en T1, no en T10 | Pasan en cuanto existen las salidas que comparan. `cerrar-tarea` se detiene si pasa a verde algo no anunciado | Agente, aprobado por el responsable |
| `acceptance/` tiene dos ficheros | Los escenarios se revisan junto a `spec.md`, sin mecánica en medio | Agente, aprobado por el responsable |
| `explore.py` hace de pipeline en los tests del oráculo | `acceptance` nace en rojo: un inbox sintético mal escrito no se vería hasta T8 | Agente, aprobado por el responsable |

# KIV-101 · Plan de implementación

**Estado: borrador del agente, sin revisar.** Desarrolla [`spec.md`](spec.md). Los
códigos R (requisitos), E (escenarios) y A–P (decisiones) son los de la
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
| `acceptance/kiv_101.py`, `tasks.py` | Nuevo oráculo y su tarea `acceptance` |
| `tests/` | Tests nuevos, por tema |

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

## Tareas

### T1. Oráculo de aceptación

`uv run python tasks.py acceptance` ejecuta el pipeline con la interfaz de
Plataforma y compara su salida con las líneas de la especificación.

- E1 a E23 usan una copia temporal de las carpetas `2026-09-01` a `2026-09-07` de
  `data/inbox/`. Así no cambian al recibir más días.
- E24 a E38 usan inboxes sintéticos temporales.
- E39 a E41 comprueban repetición, entrada intacta y lista vacía. E42 se comprueba
  en T9, porque hay que forzar un fallo dentro del programa.
- Imprime una línea por escenario. Sale con 0 solo si todos pasan. Una excepción o
  un fichero que falta cuenta como escenario fallido.

**Verificación**
- `uv run python tasks.py acceptance` termina con código 1 y lista los escenarios
  que fallan, sin romperse porque falten las salidas nuevas.
- Las líneas esperadas coinciden con las de `explore.py`.
- Al alterar a mano una cifra esperada, ese escenario falla.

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
- Un cliente con dos pedidos y dos devoluciones el mismo día tiene una fila y no
  duplica importes.
- Día solo con devolución: neto negativo y última compra anterior (E8).
- `acceptance`: pasan E1 a E15, E18, E21 y E24 a E38.

### T9. Controles de calidad (R16, R17, R24)

Los seis controles de R16, calculados sobre las tablas finales y no sobre los pasos
intermedios.

**Verificación**: `uv run pytest tests/test_quality.py -q`
- **Cada control sabe fallar.** Un test por control altera la tabla final (por
  ejemplo, un neto incorrecto o una fila repetida) y espera `passed: false` con el
  número de registros.
- E42: con un control fallido, `python -m kivora` termina con 0.
- `acceptance`: pasan E19, E22 y E23.

### T10. Ejecución de extremo a extremo (R17, R20 a R23)

**Verificación**
- `uv run python tasks.py acceptance`: pasan E39, E40, E41 y todos los demás, con
  código 0.
- Dos ejecuciones con distinto `PYTHONHASHSEED` dan ficheros idénticos.
- Un inbox sin carpetas termina con 0 y ficheros solo con cabecera.
- Los mismos datos reales, desplazados a diciembre, conservan las reglas de R4.
- `grep -rnE "2026-|K-1|R-1|C0" kivora sql` no encuentra ningún valor de los datos.

### T11. Comprobar que los tests detectan roturas

Aplicar cada rotura en una copia temporal, ejecutar los tests y exigir que alguno
falle. Cubre los siete casos del enunciado:

| Caso del enunciado | Rotura |
| --- | --- |
| Duplicados | No elegir la última versión; no deduplicar `refund_id` |
| Nulos | Quitar `UNKNOWN`; aceptar un importe nulo como cero |
| Devolución parcial | Restar el pedido entero |
| Varias devoluciones | Usar solo la primera |
| Devolución sin pedido | Descartarla sin informar |
| Importe neto | Sumar lo devuelto |
| Duplicidades en los `JOIN` | Unir con pagos sin `EXISTS`; unir pedidos y devoluciones antes de agregar |

También: fecha en UTC, sin conversión de moneda, comparar el exceso en EUR y quitar el
filtro de cancelados.

**Verificación**: todas las roturas se detectan. Si una sobrevive, se añade el test que
falta.

### T12. Documentación

- `docs/data-contracts/`: contratos de `daily_customer_metrics` y `rejected`.
- `docs/sources.md`: `refunds.json` y qué se hace con un fichero ilegible.
- `README.md` y `CLAUDE.md`: salidas nuevas y tarea `acceptance`.
- `kivora/check.py`: ficheros y columnas nuevas. El neto sí puede ser negativo.
- `docs/analysis.md` y `docs/analysis/`: indicar que describen el código del tag
  `phase-1`. `mutants.py` modifica el SQL antiguo y dejará de funcionar.

**Verificación**: `run`, `test`, `check` y `acceptance` terminan con 0, y todos los
comandos documentados se han ejecutado.

### T13. Respuestas y cierre

- `docs/tickets/KIV-101.md`: respuesta a Finanzas en lenguaje de negocio. Incluye las
  tres devoluciones rechazadas, por qué el neto puede no coincidir con caja y por qué
  pueden cambiar días pasados.
- Aviso a Dirección Comercial, con las cifras de `daily_sales` y `top_customers` antes
  y después. Lo envía el responsable del repositorio.
- `docs/report.md` (vueltas del ciclo y trazabilidad) y `docs/STATUS.md`.

**Verificación**: cada cifra de la respuesta aparece en la salida del pipeline, y
`git status` no muestra cambios inesperados.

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
| La entrega 2 cambia los totales | `acceptance` usa solo los días 1 a 7 |
| Un CSV cortado a mitad de fila conserva la cabecera y parece legible | Se detecta solo la última fila, si queda incompleta. Las que faltan no se pueden detectar |
| Un cambio en la base altera las tres tablas a la vez | Una tarea por tabla, y `acceptance` en cada commit |

## Dudas para la revisión

1. ¿`acceptance` debe incluir los casos sintéticos, o basta con cubrirlos con pytest?
2. ¿Las devoluciones se clasifican en Python, como se propone, o en SQL con una
   consulta recursiva? Python es más legible; SQL mantendría toda la lógica junta.
3. ¿T11 se queda como script del repositorio o es una comprobación puntual?

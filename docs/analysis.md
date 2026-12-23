# Análisis del pipeline (KIV-100)

> **Describe el código del tag `phase-1`, no el actual.** KIV-101 corrigió después estos
> defectos: lo que hace ahora el pipeline está en su
> [especificación](specs/KIV-101/spec.md). Los números de línea, las salidas y el comando
> del apartado A son de ese tag. Con el código actual, `latent_cases.py` y
> `contract_reference.py` siguen funcionando y ya no encuentran diferencias;
> `docs/analysis/mutants.py` solo funciona en `phase-1`, y lo sustituye
> [`docs/specs/KIV-101/mutants.py`](specs/KIV-101/mutants.py).

Describe el pipeline **tal como estaba en la fase 1**, defectos incluidos. No se ha
cambiado código, SQL ni tests. Los datos son los de `data/inbox/` del 1 al 3
de septiembre de 2026.

**Conclusión: `daily_sales` no cumple su contrato.** Cuenta bien el total de
ventas (67), pero suma 7840.72 € en vez de 7905.15 €, y solo 4 de sus 16 filas
tienen los valores correctos. Además, tiene cinco fallos latentes que los datos
actuales no activan. Los 4 tests pasan a pesar de todo.

## 1. Ejecución real

```text
$ uv run python tasks.py run
Días procesados: 3 (2026-09-01 .. 2026-09-03)
Pedidos en staging: 68
Salida en output/: daily_sales.csv, top_customers.csv

$ uv run python tasks.py test
....                                                                     [100%]
4 passed in 0.43s

$ uv run python tasks.py check
OK: output/ tiene los ficheros y columnas esperados
```

Las tres terminan con código 0.

Los scripts de `docs/analysis/` reproducen el resto de las evidencias. Trabajan
en carpetas temporales y no modifican el repositorio ni `output/`:

| Script | Qué demuestra |
| --- | --- |
| [`latent_cases.py`](analysis/latent_cases.py) | Fallos que los datos actuales no activan (B) |
| [`contract_reference.py`](analysis/contract_reference.py) | Cifras correctas con los datos actuales (C) |
| [`mutants.py`](analysis/mutants.py) | Qué roturas detectan los tests (sección 4) |

Son demostraciones, no tests: terminan con código 0 aunque encuentren
diferencias.

## 2. Qué hace, paso a paso

1. `python -m kivora` lee `--inbox`, `--reference` y `--out`
   (`kivora/__main__.py:19-27`).
2. Borra y vuelve a crear `output/warehouse.db` (`kivora/pipeline.py:29-32`).
3. Carga cada carpeta de día, en orden, en `raw_orders`, `raw_customers` y
   `raw_payments`, todo como texto (`kivora/ingest.py:19-34`), y los tipos de
   cambio en `ref_fx_rates` (`kivora/ingest.py:37-42`).
4. Ejecuta `staging.sql`, `daily_sales.sql` y `top_customers.sql`, en ese orden
   (`kivora/pipeline.py:13,36-37`). Staging convierte los importes a número,
   obtiene la fecha y quita solo las filas idénticas de pedidos y clientes
   (`sql/staging.sql:6,13-14,19`).
5. Exporta `daily_sales.csv` y `top_customers.csv`
   (`kivora/pipeline.py:14,38-39`) e imprime el resumen
   (`kivora/pipeline.py:43-45`).

## 3. `daily_sales` frente a su contrato

"Contrato" es `docs/data-contracts/daily_sales.md`. **Ya** significa que afecta
a la salida actual; **latente**, que se demuestra con datos sintéticos (B).

| Punto | Contrato | ¿Cumple? | Causa | Evidencia |
| --- | --- | --- | --- | --- |
| Día en `Europe/Madrid` | `:15` | **No, ya** | `sql/staging.sql:14` corta la fecha UTC | A: 4 pedidos caen un día antes. B: en invierno también falla |
| Conversión a EUR | `:31-33` | **No, ya** | `sql/daily_sales.sql:10` suma `total_amount`; ningún SQL usa `ref_fx_rates` | A: 825.09 GBP y 947.72 USD sumados como euros |
| País `UNKNOWN` | `:16` | **No, ya** | `sql/daily_sales.sql:8` copia el país vacío | A: 5 ventas y 569.78 sin país |
| Dos decimales | `:18` | **No, ya** | `ROUND` devuelve un número y `kivora/pipeline.py:23` lo escribe tal cual | `output/daily_sales.csv:6` → `201.0` |
| Última versión del pedido | `:22` | **No, latente** | `sql/staging.sql:6` conserva las versiones distintas; ningún SQL elige por `updated_at` | B: 2 ventas y 122.5 en vez de 1 y 58.5; un pedido cancelado después sigue contando |
| Una venta con varios pagos | `:27` | **No, latente** | El `JOIN` con pagos multiplica filas (`sql/daily_sales.sql:12-14`) | B: 2 ventas y 20.0 en vez de 1 y 10.0 |
| Clientes modificados | `:27`, `docs/sources.md:37` | **No, latente** | `sql/staging.sql:19` conserva ambas versiones y el `JOIN` duplica la venta | B: 2 ventas en vez de 1 |
| Pedidos sin cliente | `:39-40` | **No, latente** | El `JOIN` interno los descarta sin aviso (`sql/daily_sales.sql:15-16`) | B: la venta desaparece |
| Moneda desconocida | `:34-35` | **No, latente** | No se valida ni se informa | B: 1000 JPY cuentan como 1000 €. Ningún SQL ni Python del pipeline informa de ello |
| Excluir cancelados y no cobrados | `:24-25` | Sí, fila a fila | `sql/daily_sales.sql:14,17` | Falla solo si hay varias versiones |
| Mismo fichero al repetir | `:41` | Sí | Días y filas ordenados (`kivora/ingest.py:23`, `sql/daily_sales.sql:19`) | Dos `run` seguidos y `cmp`: ficheros idénticos |

`top_customers` comparte tres causas: no convierte la moneda, no elige la última
versión y multiplica por pago (`sql/top_customers.sql:7-12`).

**Sin definir en el contrato:**

- Si un pedido cuyo cliente no existe va a `UNKNOWN`. Es la propuesta usada
  aquí, porque la garantía de suma impide perder la venta.
- Qué país corresponde a una venta si el cliente cambia de país después.

### A. Fallos visibles en la salida actual

Lee `output/warehouse.db`: necesita un `run` previo.

```bash
uv run python -c "import sqlite3; c=sqlite3.connect('file:output/warehouse.db?mode=ro',uri=True); print(c.execute('select currency,count(*),round(sum(total_amount),2) from stg_orders group by 1').fetchall()); print(c.execute('select order_id,created_at,order_date from stg_orders where substr(created_at,12,2)>=?',('22',)).fetchall()); print(c.execute('select country,sum(orders_count),round(sum(gross_amount),2) from daily_sales where country=? group by 1',('',)).fetchall())"
```

```text
[('EUR', 53, 6166.91), ('GBP', 8, 825.09), ('USD', 7, 947.72)]
[('K-10053', '2026-09-01T22:10:55Z', '2026-09-01'), ('K-10054', '2026-09-01T23:35:33Z', '2026-09-01'), ('K-10055', '2026-09-02T22:47:11Z', '2026-09-02'), ('K-10056', '2026-09-03T23:05:49Z', '2026-09-03')]
[('', 5, 569.78)]
```

En septiembre Madrid es UTC+2: los cuatro pedidos de la segunda línea son del
día siguiente.

### B. Casos sintéticos

[`docs/analysis/latent_cases.py`](analysis/latent_cases.py) ejecuta el pipeline
real sobre inboxes mínimos. Incluye los fallos latentes, un caso de control y
dos casos de zona horaria en invierno, cuando Madrid es UTC+1. El caso de JPY
solo comprueba que el registro no se use: el contrato también exige informar de
él (`docs/data-contracts/daily_sales.md:34-35`) y el script no lo mira.

```bash
uv run python docs/analysis/latent_cases.py
```

```text
[OK] Control: un pedido normal (debe coincidir)
    pipeline: [('2026-09-01', 'ES', 1, 10.0)]
    contrato: [('2026-09-01', 'ES', 1, 10.0)]
[DIFIERE] Última versión: el pedido baja de 64.00 a 58.50 al día siguiente
    pipeline: [('2026-09-01', 'ES', 2, 122.5)]
    contrato: [('2026-09-01', 'ES', 1, 58.5)]
[DIFIERE] Última versión: el pedido se cancela al día siguiente
    pipeline: [('2026-09-01', 'ES', 1, 10.0)]
    contrato: sin filas
[DIFIERE] Varios pagos: 4.00 + 6.00 cobrados para un pedido de 10.00
    pipeline: [('2026-09-01', 'ES', 2, 20.0)]
    contrato: [('2026-09-01', 'ES', 1, 10.0)]
[DIFIERE] Cliente modificado: cambia el nombre
    pipeline: [('2026-09-01', 'ES', 2, 20.0)]
    contrato: [('2026-09-01', 'ES', 1, 10.0)]
[DIFIERE] Cliente modificado: cambia el país de ES a FR
    pipeline: [('2026-09-01', 'ES', 1, 10.0), ('2026-09-01', 'FR', 1, 10.0)]
    contrato: [('2026-09-01', 'FR', 1, 10.0)]
[DIFIERE] Pedido sin cliente: C9 no existe en customers
    pipeline: sin filas
    contrato: [('2026-09-01', 'UNKNOWN', 1, 10.0)]
[DIFIERE] Moneda desconocida: 1000 JPY, que no está en fx_rates.csv
    pipeline: [('2026-09-01', 'ES', 1, 1000.0)]
    contrato: sin filas
[OK] Zona horaria en invierno: 2026-12-15T22:30:00Z se queda en el día 15
    pipeline: [('2026-12-15', 'ES', 1, 10.0)]
    contrato: [('2026-12-15', 'ES', 1, 10.0)]
[DIFIERE] Zona horaria en invierno: 2026-12-15T23:30:00Z pasa al día 16
    pipeline: [('2026-12-15', 'ES', 1, 10.0)]
    contrato: [('2026-12-16', 'ES', 1, 10.0)]

8 de 10 casos difieren del contrato.
```

### C. Qué debería salir con los datos actuales

[`docs/analysis/contract_reference.py`](analysis/contract_reference.py) calcula
las ventas desde los CSV, sin usar el SQL del proyecto, y las compara con las
del pipeline. Usa siempre los días 1 a 3 de septiembre.

```bash
uv run python docs/analysis/contract_reference.py
```

| Día | País | Pipeline: ventas | Pipeline: importe | Contrato: ventas | Contrato: importe | ¿Coincide? |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| 2026-09-01 | (vacío) | 3 | 314.95 | – | – | No |
| 2026-09-01 | ES | 15 | 1675.06 | 14 | 1567.14 | No |
| 2026-09-01 | FR | 1 | 17.92 | 1 | 17.92 | Sí |
| 2026-09-01 | GB | 3 | 325.25 | 3 | 380.54 | No |
| 2026-09-01 | PT | 1 | 201.0 | 1 | 201.00 | Sí |
| 2026-09-01 | UNKNOWN | – | – | 3 | 314.95 | No |
| 2026-09-01 | US | 1 | 136.57 | – | – | No |
| 2026-09-02 | (vacío) | 1 | 173.58 | – | – | No |
| 2026-09-02 | DE | 1 | 106.02 | 1 | 106.02 | Sí |
| 2026-09-02 | ES | 11 | 1375.74 | 11 | 1378.83 | No |
| 2026-09-02 | GB | 3 | 351.17 | 3 | 410.87 | No |
| 2026-09-02 | UNKNOWN | – | – | 1 | 173.58 | No |
| 2026-09-02 | US | 5 | 615.08 | 6 | 691.50 | No |
| 2026-09-03 | (vacío) | 1 | 81.25 | – | – | No |
| 2026-09-03 | ES | 17 | 2105.55 | 18 | 2210.38 | No |
| 2026-09-03 | FR | 1 | 16.84 | 1 | 16.84 | Sí |
| 2026-09-03 | GB | 2 | 148.67 | 1 | 67.08 | No |
| 2026-09-03 | UNKNOWN | – | – | 1 | 81.25 | No |
| 2026-09-03 | US | 1 | 196.07 | 1 | 180.38 | No |
| 2026-09-04 | GB | – | – | 1 | 106.87 | No |
| **Total** | | **67** | **7840.72** | **67** | **7905.15** | |

```text
Filas del pipeline con valores correctos: 4 de 16.
Pedidos sin tipo de cambio: ninguno.
```

Los 64.43 € de diferencia en el total vienen de la moneda. La zona horaria y el
país solo reparten mal las ventas.

## 4. Qué comprueban los tests

| Test en `tests/test_pipeline.py` | Comprueba de verdad | No detecta |
| --- | --- | --- |
| `test_pipeline_generates_daily_sales` (`:44`) | Hay al menos una fila | Ningún valor incorrecto |
| `test_sales_dates_are_iso` (`:50`) | La fecha tiene la forma `NNNN-NN-NN` | Días equivocados. Con la tabla vacía también pasa: el bucle no se ejecuta |
| `test_exact_duplicate_orders_counted_once` (`:63`) | Dos filas idénticas de un pedido cuentan como 1 | Un `orders_count` fijo a 1, el importe o las versiones distintas |
| `test_gross_matches_source_total` (`:75`) | El total coincide con la suma **sin convertir** (`:73`) | Día, país u `orders_count` erróneos |

**`test_gross_matches_source_total` contradice el contrato.** Con la moneda
corregida falla: `assert 7905.15 == 7840.72`.

### ¿Pasan con el código roto?

[`docs/analysis/mutants.py`](analysis/mutants.py) copia el proyecto a una carpeta
temporal, aplica una rotura del SQL cada vez y ejecuta allí los tests con pytest.

```bash
uv run python docs/analysis/mutants.py
```

```text
Código sin cambios: 4 passed

[NO DETECTADA] Sin filtro de cancelados: 4 passed
[NO DETECTADA] Fecha fija 1999-01-01: 4 passed
[NO DETECTADA] País fijo XX: 4 passed
[NO DETECTADA] orders_count siempre 1: 4 passed
[NO DETECTADA] top_customers vacía: 4 passed
[DETECTADA] Sin DISTINCT de pedidos: 2 failed, 2 passed
    falla test_exact_duplicate_orders_counted_once
    falla test_gross_matches_source_total
[DETECTADA] Sin DISTINCT de clientes: 1 failed, 3 passed
    falla test_gross_matches_source_total
[DETECTADA] Sin filtro de pagos cobrados: 1 failed, 3 passed
    falla test_gross_matches_source_total
[DETECTADA] Importe multiplicado por 2: 1 failed, 3 passed
    falla test_gross_matches_source_total
[DETECTADA] daily_sales vacía: 3 failed, 1 passed
    falla test_pipeline_generates_daily_sales
    falla test_exact_duplicate_orders_counted_once
    falla test_gross_matches_source_total

5 de 10 roturas pasan todos los tests.

Moneda corregida según el contrato: 1 failed, 3 passed
    falla test_gross_matches_source_total: assert 7905.15 == 7840.72
```

Quitar el filtro de cancelados no se nota porque no hay ningún pedido cancelado
en los datos actuales.

**Deberían comprobar y no comprueban:** zona horaria (verano e invierno),
moneda, `UNKNOWN`, última versión, cancelación posterior, varios pagos, cliente
modificado, cliente inexistente, moneda desconocida, dos decimales y
`top_customers`.

`tasks.py check` tampoco valida las cifras: solo mira que existan los ficheros
y columnas y que no haya importes negativos (`kivora/check.py:17-30`).

## 5. ¿Es fiable la documentación?

### `CLAUDE.md` heredado

Los números de línea son los de la versión del commit `b2f64e2`
(`git show b2f64e2:CLAUDE.md`).

| Línea | Veredicto | Prueba |
| --- | --- | --- |
| `:3` "Pipeline diario de ventas" | Correcta, incompleta | También genera `top_customers` (`kivora/pipeline.py:14`) |
| `:7` `python run.py` | **Falsa** | `can't open file '…run.py'`, código 2 |
| `:8` `python -m unittest discover tests` | **Falsa** | `Ran 0 tests` y `NO TESTS RAN`, código 5: son tests de pytest |
| `:12` "Los importes ya vienen en euros" | **Falsa** | 9 filas en GBP y 7 en USD en los `orders.csv`; `docs/sources.md:23` |
| `:13` "SQL en `queries/`" | **Falsa** | La carpeta no existe; está en `sql/` (`kivora/pipeline.py:10`) |
| `:14` "Salida en `output/`" | Correcta | Es el valor por defecto de `--out` (`kivora/__main__.py:23`) |

### Resto

- **`README.md`:** `run`, `test`, `check`, la interfaz y la estructura coinciden
  con el código. "El pipeline funciona" (`README.md:26`) solo es cierto en que
  termina y genera ficheros.
- **`docs/sources.md:25-26`:** dice que un pedido reenviado trae un `updated_at`
  posterior. K-10060 llega dos veces idéntico
  (`data/inbox/2026-09-02/orders.csv:21` y
  `data/inbox/2026-09-03/orders.csv:21`).
- **`sql/staging.sql:1`:** anuncia que trata duplicados, pero conserva las
  versiones de un mismo pedido o cliente y no toca los pagos.

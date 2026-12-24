# KIV-102 · Plan de implementación

**Estado: revisado.** Desarrolla [`spec.md`](spec.md). Los cambios sobre el borrador están en
[Revisión del plan](#revisión-del-plan). Los códigos R, E, D y Q son los de esa
especificación.

## Enfoque

```text
refunds.json ─> raw_refunds (amount y refund_amount, como llegan) ─> importe único ─> reglas R6 a R9
            └─> incomplete_refunds (devoluciones a las que les falta un campo) ─> séptimo control
```

- **La carga sigue sin interpretar nada.** `kivora/ingest.py` guarda los dos campos tal como
  llegan. Elegir el importe y detectar el conflicto se hace en `kivora/refunds.py`, después
  de quedarse con la última copia (R6).
- **Diferencia con [`impact.md`](impact.md).** Allí se suponía que la carga unificaría el campo
  y `refunds.py` no cambiaría. Con `amount_conflict` no sirve: es un motivo de rechazo, y los
  motivos se deciden en `refunds.py`.
- **El campo ausente se anota al cargar.** Después ya no se distingue de un `null`. Va en una
  tabla propia, como `unreadable_files`, para no cambiar las `raw_*` de las otras fuentes.
- **Sin dependencias nuevas** y sin cambios en `sql/`, `kivora/pipeline.py` ni
  `kivora/check.py`. Comprobado: `check.py` valida el formato de cada control
  (`read_controls`), no sus nombres ni cuántos hay, y `tests/test_check.py` usa controles
  inventados.

## Reglas para todas las tareas

Las seis del [plan de KIV-101](../KIV-101/plan.md#reglas-para-todas-las-tareas): test primero
y verlo fallar, un commit por tarea, ningún escenario retrocede, las cifras salen de la
especificación, parar si algo no coincide y registrar cada tarea en `docs/report.md`.
Además:

7. No se empieza una tarea hasta que el responsable lo pida.
8. Los tests existentes no se renombran ni se retiran. Si alguno tiene que cambiar, la tarea
   dice cuál y por qué.

## Tareas

| Tarea | Qué hace | Escenarios que pasan a verde |
| --- | --- | --- |
| T1 | Skill y permisos para KIV-102 | — |
| T2 | Script que reproduce E43 a E54 | — |
| T3 | Séptimo control | — (E19 cambia y sigue en verde) |
| T4 | Oráculo de KIV-102 | E46 y E49 |
| T5 | Leer los dos formatos | E43, E44, E45, E47, E48, E51, E52, E53, E54 |
| T6 | `amount_conflict` | E50 |
| T7 | Comprobar que los tests detectan roturas | — |
| T8 | Documentación | — |
| T9 | Respuesta al ticket y cierre | — |

### T1. Skill y permisos para KIV-102

`cerrar-tarea` solo conoce el plan de KIV-101 y sus commits `KIV-101 Tn`. Además,
`.claude/settings.json` solo permite sin preguntar los scripts de `docs/specs/KIV-101/`.

- `.claude/skills/cerrar-tarea/SKILL.md`: recibe el ticket y la tarea, y busca el plan en
  `docs/specs/<ticket>/plan.md`.
- `.claude/settings.json`: el mismo permiso para `docs/specs/KIV-102/`.

**Verificación**
- `uv run pytest tests/test_agent_hooks.py -q` en verde.
- T1 se cierra con el skill ya cambiado, y encuentra esta sección.

### T2. Script que reproduce E43 a E54

`docs/specs/KIV-102/explore.py`, independiente del pipeline: no usa `kivora/` ni `sql/`.
**Los resultados de E48 a E54 se dedujeron a mano y aún no los ha comprobado ningún
script:** esta tarea los comprueba antes de escribir código.

- Carga su propia copia de `docs/specs/KIV-101/explore.py` para las reglas que no cambian.
- Añade lo nuevo: los dos campos (R25, R26), `amount_conflict` (R15), los campos ausentes
  (R28) y los siete controles (R16).
- Imprime cada escenario con las mismas líneas que `spec.md`. E47 cambia el campo en
  memoria. No escribe nada.
- Las entradas sintéticas distinguen un campo ausente, uno a `null` y uno vacío.

**Verificación**
- `uv run python docs/specs/KIV-102/explore.py` muestra E43 a E54, y cada bloque y tabla
  coincide con `spec.md`. **Si alguno no coincide, se para y decide el responsable.**
- `uv run python docs/specs/KIV-101/explore.py` da lo mismo que antes.
- `git status` no muestra más cambios que los de la tarea.

### T3. Séptimo control (R16, R28)

Va antes que el oráculo porque `acceptance/harness.py` exige la lista exacta de controles. Si
los escenarios nuevos esperasen siete y el pipeline diera seis, E19, E22, E23 y E42
retrocederían.

- `kivora/ingest.py`: tabla `incomplete_refunds`, con la carpeta y la posición de cada
  devolución a la que le falta un campo obligatorio.
- `kivora/quality.py`: `all_refunds_have_required_fields`, el último de `CHECKS`.
- Lo que hoy exige seis: `CHECKS` de `acceptance/harness.py`; E19 y el título de
  `inbox-quality` en `acceptance/kiv_101.py`; `quality_checks` de
  `docs/specs/KIV-101/explore.py`; R16, E19 y E22 de `docs/specs/KIV-101/spec.md`.

**Tests.** En `tests/test_quality.py`, que hoy desempaqueta seis controles:
- Falla con el número exacto si falta cada uno de los campos: `refund_id`, `order_id`,
  `refunded_at`, `currency` o el importe.
- No falla con un campo a `null` o vacío, sin `reason`, ni con cualquiera de los dos
  formatos.
- Cuenta cada copia recibida (Q3), y no cuenta un fichero ilegible.

**Verificación**
- Los tests nuevos fallan antes del código y pasan después.
- `acceptance`: 46 de 46, con siete controles en E19.
- `test_a_failed_check_does_not_stop_the_pipeline` sigue en verde (R17).
- `tasks.py run` y `tasks.py check` terminan con 0 y sin avisos con los siete controles, sin
  tocar `check.py`.

### T4. Oráculo de KIV-102

- `acceptance/kiv_102.py`: E43 a E54, con las cifras transcritas de `spec.md`. Usa copias de
  los días 1 a 10, no `data/inbox/` completo, para no depender de entregas futuras.
- `acceptance/__main__.py`: ejecuta KIV-101 y KIV-102, y sale con 0 solo si pasan los dos.
  `tasks.py acceptance` lo usa. `kiv_101.py` conserva su `main` y sus 46 resultados.
- `tests/test_acceptance_kiv_102.py`: con `explore.py` de KIV-102 en lugar del pipeline,
  pasan los 12; las cifras son las de `spec.md`; y una cifra alterada hace fallar su
  escenario.

**Verificación**
- `uv run python tasks.py acceptance` sale con 1: los 46 de KIV-101 en verde y, de los
  nuevos, solo **E46** y **E49**. E46 pasa porque los días 1 a 7 no cambian; E49, porque el
  código actual ya lee `amount`.
- `gate.py` lee los 58 resultados y admite el commit.

### T5. Leer los dos formatos (R6, R14, R25, R26, R27)

- `kivora/ingest.py`: carga también `refund_amount`.
- `kivora/refunds.py`: tras elegir la última copia, usa `refund_amount` si trae valor y, si
  no, `amount`. Ni `null` ni `""` son un valor (Q5). El resto de reglas no cambia.

Hasta T6, si los dos campos se contradicen gana `refund_amount` sin avisar. Por eso no se
pone nada en marcha entre T5 y T6.

**Tests**
- `tests/test_ingest.py`: los dos campos conservan su texto original (`36.40`), y un
  `reason` a `null`, ausente, numérico u objeto no afecta a la carga.
- `tests/test_refunds.py`: fichero mezclado; campo a `null` o vacío junto al otro con valor; límite
  del pedido (R9) sumando devoluciones de los dos formatos; el mismo `refund_id` en los dos,
  en ambos órdenes; importe imposible en `refund_amount`, mostrado como llegó.
- `tests/test_end_to_end.py`: **los días 1 a 7 reescritos al formato nuevo dan los cinco
  ficheros idénticos** a los del formato antiguo.

**Verificación**
- Los tests del formato nuevo fallan antes del código, con `invalid_amount`.
- `acceptance`: pasan a verde E43, E44, E45, E47, E48, E51, E52, E53 y E54. Solo queda E50.

### T6. `amount_conflict` (R14, R15, R26)

- `kivora/values.py`: comparación de dos importes originales (Q1).
- `kivora/refunds.py`: motivo nuevo, entre `invalid_date` e `invalid_amount` (Q2), y
  `refund_amount` como importe mostrado.
- `docs/specs/KIV-101/spec.md` (R15) y `docs/data-contracts/rejected.md`: el motivo nuevo.

**Tests**
- Coinciden: `4` y `4.00`, `"4"` y `4`. No coinciden: `4` y `5`, `4` y `"abc"`.
- Iguales pero imposibles (`-5` y `-5.0`, `"abc"` y `"abc"`): `invalid_amount`.
- Un número desmesurado (`1e999999`) no detiene el pipeline (R20).
- Con fecha ilegible y conflicto, el motivo es `invalid_date`. Con conflicto y moneda
  desconocida, `amount_conflict`.
- Un conflicto en una copia antigua no importa si la última está bien (R6).

**Verificación**
- Los tests fallan antes del código. `acceptance`: E50 pasa a verde, 58 de 58.

### T7. Comprobar que los tests detectan roturas

`docs/specs/KIV-102/mutants.py`, con la mecánica del de KIV-101. Roturas:

| Rotura | Test que debe fallar |
| --- | --- |
| Leer solo `amount` (el código anterior) | Formato nuevo aceptado |
| Leer solo `refund_amount` | Formato antiguo aceptado |
| Decidir por el primer registro del fichero | Fichero mezclado |
| Un `null` cuenta como valor | Campo a `null` junto al otro con valor |
| Un importe vacío cuenta como valor | Campo vacío junto al otro con valor |
| Sin `amount_conflict` | Valores distintos |
| Comparar los importes como texto | `4` y `4.00` coinciden |
| Mostrar `amount` en el conflicto | Importe mostrado |
| El formato nuevo gana siempre entre copias | Mismo `refund_id`, la antigua la última |
| El control cuenta también los `null` | Campo a `null` |
| El control nunca falla | Campo ausente |

**Verificación**
- `uv run python docs/specs/KIV-102/mutants.py`: 11 de 11 detectadas.
- `uv run python docs/specs/KIV-101/mutants.py`: siguen siendo 26 de 26. Si T5 o T6 cambian
  un texto que busca, se ajusta la búsqueda, no la rotura.

### T8. Documentación

- `docs/sources.md`: los dos formatos y el control nuevo.
- `docs/specs/KIV-101/spec.md`: «Fuera de alcance» remite a KIV-102.
- `README.md` y `CLAUDE.md`: siete controles, especificación y comandos de KIV-102.
- `docs/report.md`: trazabilidad de R25 a R28 y sección 5, «Cambio de esquema».

**Verificación**
- Cada comando citado se ejecuta y hace lo que dice el texto.
- Ningún documento vigente habla de seis controles. Los que cuentan la fase 4 no se tocan.

### T9. Respuesta al ticket y cierre

- `docs/tickets/KIV-102.md`: notas con hechos comprobados y respuesta en lenguaje de negocio.
  Debe contestar a Finanzas: las cifras del 1 al 7 no cambian, y las generadas desde el 8 con
  el código anterior no se deben usar. Se enseña el borrador antes del commit.
- `docs/STATUS.md` al día. El responsable exporta la sesión a `docs/sessions/`.
- Tag `phase-5` en el último commit, cuando lo pida el responsable.

**Verificación**
- `run`, `test`, `check` y `acceptance` terminan con 0, y `check` no muestra avisos.
- Las cifras de la respuesta coinciden con `explore.py` de KIV-102.
- `git diff phase-4 -- data/reference` y los días 1 a 7 de `data/inbox/` no muestran cambios.

## Riesgos

| Riesgo | Cómo se controla |
| --- | --- |
| Un escenario sintético mal deducido | T2 lo comprueba antes del código |
| El script y el pipeline comparten el mismo error | El script no usa código del proyecto, y los datos reales de E43 a E45 se pueden seguir a mano |
| Cambiar E19 oculta un retroceso | En T3 solo se añade una línea; los otros seis controles y todas las cifras quedan igual |
| `acceptance` tarda más y agota el tiempo del hook | Se mide en T4. KIV-102 ejecuta el pipeline sobre 10 entradas más, aproximadamente |

## Revisión del plan

Cambios sobre el borrador (commit `204a694`).

| Qué se cambió | Por qué | Quién lo propuso |
| --- | --- | --- |
| Un importe vacío cuenta como ausente: Q5 y E54 en la especificación (commit `a103e40`), y T2, T4, T5 y T7 ajustadas. Pasan a ser 12 escenarios, 58 resultados de `acceptance` y 11 roturas | Un campo vacío no trae valor. En el borrador, `""` junto a `4.00` era `amount_conflict` | Duda del agente, decidida por el responsable |
| El enfoque explica por qué `check.py` no cambia, y T3 lo verifica ejecutando `check` con siete controles | El responsable pidió comprobar si `check.py` esperaba seis controles, para llevarlo a T3 con `test_check.py`. No los espera: valida el formato, no los nombres. Los nombres los exige `acceptance/harness.py`, que ya estaba en T3 | Comprobación pedida por el responsable; resultado y verificación, del agente |

Dudas del borrador que se confirman sin cambiar las tareas:

| Duda | Decisión | Motivo | Quién |
| --- | --- | --- | --- |
| ¿T1 va dentro del plan? | Sí | Sin ella, el skill obligatorio no sirve para estas tareas | Propuesto por el agente, confirmado por el responsable |
| ¿`mutants.py` propio o ampliar el de KIV-101? | Propio | Cada ticket conserva sus evidencias | Propuesto por el agente, confirmado por el responsable |

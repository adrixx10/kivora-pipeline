# Estado del proyecto

_Actualizado: 2026-12-25._

## Fase actual

Fase 6 (revisar y cerrar), en curso. Hecha la [revisión](review.md), en dos rondas del
subagente `revisor`: 19 hallazgos del proyecto y 12 de los cambios de la primera. También están la
memoria completa, el `README.md`, la ampliación [`AGENTS.md`](../AGENTS.md) y el aviso a Plataforma
en su [ticket](tickets/KIV-102.md#actualización-tras-la-revisión-final). Solo falta exportar la
última sesión y crear el tag.

Comprobación final, con el commit `9b2078f`:

- `uv run python tasks.py run`: 10 días, 213 ventas y ningún aviso.
- `uv run python tasks.py acceptance`: 46 de 46 (KIV-101) y 12 de 12 (KIV-102) en verde.
- `uv run python tasks.py test`: 866 tests en verde.
- `uv run python tasks.py check`: sin avisos; pasan los siete controles.
- `uv run python docs/specs/KIV-101/mutants.py`: 26 de 26 roturas detectadas.
- `uv run python docs/specs/KIV-102/mutants.py`: 11 de 11.
- Clon limpio de `cf3a754`: `run`, `test`, `check` y `acceptance` terminan con 0. Desde entonces solo
  ha cambiado documentación.
- Documentos: 112 enlaces internos, ninguno roto. Los entregables están en su ruta.
- Tags `phase-1` a `phase-5`: en orden, en `master` y subidos.
- `data/inbox/` y `data/reference/`: ningún fichero modificado desde que se recibió.
- Secretos: ninguno en los ficheros ni en su historia, buscando por patrones y sin mirar
  `deliveries/`, que el agente no lee.

En cada tarea, el agente enseña los tests (o los borradores, si son textos) y espera la
aprobación antes de seguir.

## Cerrado

- **Fase 1 (KIV-100):** [`analysis.md`](analysis.md), respuesta al
  [ticket](tickets/KIV-100.md) y `CLAUDE.md`. Tag `phase-1`.
- **Fase 2 (KIV-101):**
  - Entrega 1 recibida: días 4 a 7 y [ticket](tickets/KIV-101.md).
  - [Especificación](specs/KIV-101/spec.md): 24 requisitos y 42 escenarios. Sus cifras
    se comprueban con `uv run python docs/specs/KIV-101/explore.py`.
  - [Plan](specs/KIV-101/plan.md) revisado: 13 tareas. Tag `phase-2`.
- **Fase 3:** tag `phase-3`.
  - Permisos en `.claude/settings.json`.
  - Hooks `guard.py` (protecciones) y `gate.py` (señal de parada).
  - Skill `cerrar-tarea`.
  - Pruebas en `tests/test_agent_hooks.py`.
  - Justificación, tabla de protecciones y pruebas en vivo en
    [`report.md`](report.md#2-configuración-del-agente).
- **Fase 4 (KIV-101):** tag `phase-4`. Sesiones en `docs/sessions/`, de `phase-4a.md` a
  `phase-4c.md`.
  - T1: oráculo `acceptance` (`acceptance/`) y sus pruebas (`tests/test_acceptance.py`).
  - T2: carga de `refunds.json`, posición de cada fila y ficheros ilegibles con aviso
    (`kivora/ingest.py`). Decisión nueva: P11.
  - T3: fechas, importes y conversión (`kivora/values.py`), también para SQL. Decisión
    nueva: P12.
  - T4: `sales`, `order_status` y `rejected` en `sql/staging.sql`. Decisiones nuevas: P13 y
    P14.
  - Ajustes de `gate.py`: un test que deja de ejecutarse cuenta como retroceso, salvo que el
    commit lo declare con `Test-retirado: <nombre>`.
  - T5: `daily_sales` cumple su contrato. Sus cifras cambian. Se sustituyó
    `test_gross_matches_source_total` (D8).
  - T6: `top_customers` se calcula desde `sales`. Sus cifras cambian. Eliminadas las tablas
    `stg_*`; el resumen del programa dice "Ventas: N". Decisión nueva: P15.
  - T7: clasificación de devoluciones (`kivora/refunds.py`). Decisión nueva: P16.
  - T8: `daily_customer_metrics.csv` y `rejected.csv`.
  - T9: seis controles de calidad (`kivora/quality.py`) en `quality_report.json`. Decisión
    nueva: P17.
  - T10: pruebas de extremo a extremo (`tests/test_end_to_end.py`), también con los datos
    reales en invierno y con otros identificadores.
  - T11: `docs/specs/KIV-101/mutants.py` comprueba que los tests detectan código roto.
  - T12: contratos de las salidas nuevas, documentación al día y `check` para las cinco
    salidas. Un control de calidad fallido es un aviso de `check`, no un error.
  - T13: respuesta a Finanzas ([`tickets/KIV-101.md`](tickets/KIV-101.md)),
    [aviso a Dirección Comercial](tickets/KIV-101-aviso-comercial.md) y trazabilidad en
    [`report.md`](report.md#4-trazabilidad).
- **Fase 5 (KIV-102):** tag `phase-5`, en el commit de la sesión (`docs/sessions/`).
  - Entrega 2 recibida: días 8 a 10 y [ticket](tickets/KIV-102.md).
  - [Análisis de impacto](specs/KIV-102/impact.md),
    [especificación](specs/KIV-102/spec.md) (R25 a R28, E43 a E54) y
    [plan](specs/KIV-102/plan.md) revisado: 9 tareas.
  - T1: `cerrar-tarea` recibe el ticket y la tarea.
  - T2: `docs/specs/KIV-102/explore.py` reproduce los escenarios sin el pipeline.
  - T3: séptimo control, `all_refunds_have_required_fields`.
  - T4: oráculo de KIV-102 (`acceptance/kiv_102.py`). `acceptance` ejecuta los dos tickets.
  - T5: lectura de los dos formatos de `refunds.json`.
  - T6: motivo `amount_conflict`.
  - T7: `docs/specs/KIV-102/mutants.py`.
  - T8: documentación, trazabilidad y sección 5 de [`report.md`](report.md#5-cambio-de-esquema).
  - T9: respuesta a Plataforma y Finanzas en el ticket.

El pipeline ya genera todo lo que piden KIV-101 y KIV-102. No debe ponerse en marcha hasta
que el responsable envíe el [aviso](tickets/KIV-101-aviso-comercial.md) a Dirección Comercial,
que está **preparado y pendiente de enviar**.

## Decisiones tomadas

- **KIV-101:** están en la sección
  [Aclaraciones](specs/KIV-101/spec.md#aclaraciones) de la especificación, con su
  motivo y sus consecuencias. Incluyen las dos que quedaban pendientes de la fase 1:
  cliente inexistente (C3) y cambio de país (C2). P18 a P26 son de la revisión de la fase 6.
- **KIV-102:** D1 a D5 y Q1 a Q5, en las
  [Aclaraciones](specs/KIV-102/spec.md#aclaraciones) de su especificación.
- **Markdown y no OpenSpec:** la fase 1 ya está en Markdown, y no se añade una
  herramienta nueva para las fases siguientes.
- **La rama es `master`,** la de la plantilla, aunque el enunciado hable de `main`.
- **Señal de parada:** cada commit aceptado guarda una foto de qué tests y escenarios
  pasaban, y el commit y el Stop solo bloquean si algo que estaba en verde falla. Desde
  `phase-4`, el tag exige `acceptance` en verde.
- **Los hooks no se endurecen más.** Son una barrera contra errores, no seguridad completa, y cada
  parche abría otro hueco. Lo que no cubren está en [`report.md`](report.md#qué-no-cubren).
- **Commit, tag y push preguntan siempre.** Los `!` del responsable no pasan por los
  hooks (comprobado).

## Decisiones pendientes

Ninguna.

## Próximos pasos

Para cerrar `phase-6`, en este orden:

1. **Exportar la última sesión** con `/export` (responsable), sin editarla; comprobar que no tiene
   secretos ni datos personales, y hacer su commit.
2. **Tag `phase-6`** en ese commit, y subir `master` y los tags.

Aparte, antes de poner en marcha el pipeline:

- **Enviar el [aviso](tickets/KIV-101-aviso-comercial.md) a Dirección Comercial** (responsable).
  Está preparado. No hay un cuadro de mando real con el que contrastar sus cifras de "antes": salen
  de ejecutar el código del tag `phase-3` con los mismos siete días.

# Estado del proyecto

_Actualizado: 2026-12-23._

## Fase actual

Fase 4 (implementar KIV-101), siguiendo el [plan](specs/KIV-101/plan.md). Hechas T1 a
T5, de 13. La siguiente es **T6**: `top_customers` y limpieza.

`uv run python tasks.py acceptance`: 4 de 46 en verde (E16, E17, E40 e
`inbox-exit-code`). Seguirá en rojo hasta T9; el plan dice qué pasa a verde en cada tarea.
En cada tarea, el agente enseña los tests y espera la aprobación antes de escribir código.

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
- **Fase 4, en curso:**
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

`top_customers` todavía no usa `sales`: ahí siguen los defectos de `analysis.md`, y sus
cifras no cuadran con `daily_sales` hasta T6. Esta versión intermedia no debe ponerse en
marcha.

## Decisiones tomadas

- **KIV-101:** están en la sección
  [Aclaraciones](specs/KIV-101/spec.md#aclaraciones) de la especificación, con su
  motivo y sus consecuencias. Incluyen las dos que quedaban pendientes de la fase 1:
  cliente inexistente (C3) y cambio de país (C2).
- **Markdown y no OpenSpec:** la fase 1 ya está en Markdown, y no se añade una
  herramienta nueva en las fases que más puntúan.
- **La rama es `master`,** la de la plantilla, aunque el enunciado hable de `main`.
- **Señal de parada:** cada commit aceptado guarda una foto de qué tests y escenarios
  pasaban, y el commit y el Stop solo bloquean si algo que estaba en verde falla. El tag
  `phase-4` exige `acceptance` en verde.
- **Commit, tag y push preguntan siempre.** Los `!` del responsable no pasan por los
  hooks (comprobado).

## Decisiones pendientes

- **T6, resumen del programa:** al eliminar las tablas `stg_*`, la línea "Pedidos en
  staging: N" deja de tener sentido. El agente propone "Ventas: 156" (el número de filas de
  `sales`). Falta que el responsable lo confirme.

## Próximos pasos

1. **Fase 4:** seguir el plan, desde T6.
   - Cada tarea se cierra con `/cerrar-tarea Tn`.
2. **Antes de poner KIV-101 en marcha:** avisar a Dirección Comercial de que cambian las
   cifras de `daily_sales` y `top_customers`.

La entrega 2 no se recibe hasta la fase 5.

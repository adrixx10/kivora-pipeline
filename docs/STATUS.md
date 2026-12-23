# Estado del proyecto

_Actualizado: 2026-12-23._

## Fase actual

Fase 4 (implementar KIV-101), siguiendo el [plan](specs/KIV-101/plan.md). Hechas T1 a
T12, de 13. La siguiente es **T13**, la última: respuesta a Finanzas y aviso a Dirección
Comercial.

- `uv run python tasks.py acceptance`: 46 de 46 en verde.
- `uv run python tasks.py test`: 589 tests en verde.
- `uv run python docs/specs/KIV-101/mutants.py`: 26 de 26 roturas detectadas.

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

El pipeline ya genera todo lo que pide KIV-101. No debe ponerse en marcha hasta avisar a
Dirección Comercial (T13).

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

Ninguna.

## Próximos pasos

1. **T13,** según el [plan](specs/KIV-101/plan.md#t13-respuestas-y-cierre). El responsable
   revisa los borradores antes del commit.
   - Respuesta a Finanzas en [`tickets/KIV-101.md`](tickets/KIV-101.md): las tres devoluciones
     rechazadas, por qué el neto puede no coincidir con caja, por qué pueden cambiar días
     pasados y por qué puede quedar un neto de -0.01.
   - Aviso a Dirección Comercial, con las cifras de `daily_sales` y `top_customers` antes y
     después. Lo envía el responsable, antes de poner KIV-101 en marcha.
   - Revisar el registro de tareas de [`report.md`](report.md) y añadir la trazabilidad.
2. **Cerrar la fase 4:** tag `phase-4` en su último commit, con `acceptance` en verde.
3. **Sesión exportada:** `docs/sessions/phase-4b.md` está sin commit y no recoge desde T11.
   Hay que volver a exportarla antes de subirla.

La entrega 2 no se recibe hasta la fase 5.

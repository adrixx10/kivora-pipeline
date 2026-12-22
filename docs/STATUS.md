# Estado del proyecto

_Actualizado: 2026-12-22._

## Fase actual

Fase 3 (preparar al agente) terminada: falta exportar la sesión a
`docs/sessions/phase-3.md` (opcional) y crear el tag `phase-3`, que lo pone el
responsable. Si `git tag` ya lo muestra, la siguiente es la fase 4: implementar KIV-101.

## Cerrado

- **Fase 1 (KIV-100):** [`analysis.md`](analysis.md), respuesta al
  [ticket](tickets/KIV-100.md) y `CLAUDE.md`. Tag `phase-1`.
- **Fase 2 (KIV-101):**
  - Entrega 1 recibida: días 4 a 7 y [ticket](tickets/KIV-101.md).
  - [Especificación](specs/KIV-101/spec.md): 24 requisitos y 42 escenarios. Sus cifras
    se comprueban con `uv run python docs/specs/KIV-101/explore.py`.
  - [Plan](specs/KIV-101/plan.md) revisado: 13 tareas. Tag `phase-2`.
- **Fase 3:**
  - Permisos en `.claude/settings.json`.
  - Hooks `guard.py` (protecciones) y `gate.py` (señal de parada).
  - Skill `cerrar-tarea`.
  - Pruebas en `tests/test_agent_hooks.py`.
  - Justificación, tabla de protecciones y pruebas en vivo en
    [`report.md`](report.md#2-configuración-del-agente).

El código del pipeline sigue como al principio: los defectos de `analysis.md` no están
corregidos. Con los días 1 a 7, varios que eran latentes ya afectan a las cifras. Se
corrigen en la fase 4.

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

1. **Fase 4:** seguir el plan.
   - T1 (`acceptance`) es el primer commit, y tiene que imprimir `PASS <id>` o
     `FAIL <id>` por comprobación: `gate.py` lee ese formato. Hay que añadirlo a la
     verificación de T1 en `plan.md`.
   - Cada tarea se cierra con `/cerrar-tarea Tn`.
2. **Antes de poner KIV-101 en marcha:** avisar a Dirección Comercial de que cambian las
   cifras de `daily_sales` y `top_customers`.

La entrega 2 no se recibe hasta la fase 5.

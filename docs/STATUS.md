# Estado del proyecto

_Actualizado: 2026-12-21._

## Fase actual

Fase 2 (KIV-101, especificación y plan) cerrada: su último commit lleva el tag
`phase-2`. Si `git tag` no lo muestra, falta exportar la sesión a
`docs/sessions/phase-2.md` y crearlo. La siguiente es la fase 3, preparar al agente.

## Cerrado

- **Fase 1 (KIV-100):** [`analysis.md`](analysis.md), respuesta al
  [ticket](tickets/KIV-100.md) y `CLAUDE.md`. Tag `phase-1`.
- **Fase 2 (KIV-101):**
  - Entrega 1 recibida: días 4 a 7 y [ticket](tickets/KIV-101.md).
  - [Especificación](specs/KIV-101/spec.md): 24 requisitos y 42 escenarios. Sus cifras
    se comprueban con `uv run python docs/specs/KIV-101/explore.py`.
  - [Plan](specs/KIV-101/plan.md) revisado: 13 tareas.

El código sigue como al principio: los defectos de `analysis.md` no están corregidos.
Con los días 1 a 7, varios que eran latentes ya afectan a las cifras. Se corrigen en
la fase 4.

## Decisiones tomadas

- **KIV-101:** están en la sección
  [Aclaraciones](specs/KIV-101/spec.md#aclaraciones) de la especificación, con su
  motivo y sus consecuencias. Incluyen las dos que quedaban pendientes de la fase 1:
  cliente inexistente (C3) y cambio de país (C2).
- **Markdown y no OpenSpec:** la fase 1 ya está en Markdown, y no se añade una
  herramienta nueva en las fases que más puntúan.
- **La rama es `master`,** la de la plantilla, aunque el enunciado hable de `main`.

## Decisiones pendientes

- **Señal de parada (fase 3).** `acceptance` estará en rojo de T1 a T9. Hay que decidir
  cómo se cierra una tarea intermedia sin que el mecanismo lo impida.

## Próximos pasos

1. **Fase 3,** sin implementar todavía KIV-101:
   - Permisos en `.claude/settings.json`.
   - Al menos un mecanismo de extensión, probado. Si usa `acceptance`, tiene que
     funcionar cuando no existe (código 2), falla (1) y pasa (0).
   - Sección "Configuración del agente" en `docs/report.md`, con la tabla de
     protecciones.
   - Tag `phase-3`.
2. **Fase 4:** seguir el plan. T1 (`acceptance`) es el primer commit, y cada tarea se
   apunta en `docs/report.md`.
3. **Antes de poner KIV-101 en marcha:** avisar a Dirección Comercial de que cambian las
   cifras de `daily_sales` y `top_customers`.

La entrega 2 no se recibe hasta la fase 5.

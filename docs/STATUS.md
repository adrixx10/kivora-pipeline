# Estado del proyecto

_Actualizado: 2026-12-20._

## Fase actual

Fase 1 (KIV-100), terminada a falta del tag `phase-1`, que crea el responsable
del repositorio después de exportar la sesión.

## Cerrado

- Análisis del pipeline: [`analysis.md`](analysis.md) y scripts de `analysis/`.
- Respuesta a [KIV-100](tickets/KIV-100.md).
- `CLAUDE.md` nuevo, con comandos comprobados y reglas de trabajo.

## Decisiones tomadas

- Los defectos están documentados, no corregidos: la fase 1 no cambia código.
- El análisis usa solo los días 1 a 3. Lo que esos datos no activan se
  demuestra con casos sintéticos.

## Decisiones pendientes (equipo de datos)

- ¿Un pedido cuyo cliente no existe cuenta en `UNKNOWN`? Propuesta: sí, para
  que el total cuadre.
- Si un cliente cambia de país, ¿sus ventas anteriores van al antiguo o al nuevo?

## Próximos pasos (fase 2, sin tocar `kivora/`, `sql/` ni `tests/`)

1. `uv run python tasks.py deliver 1` y un commit solo con lo recibido.
2. Especificación de KIV-101: `docs/specs/KIV-101/spec.md`.
3. Plan: `docs/specs/KIV-101/plan.md`, con un commit del borrador y otro de la
   versión revisada.

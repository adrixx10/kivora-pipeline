# Instrucciones para otros agentes

Para herramientas distintas de Claude Code. Las instrucciones del proyecto están en
[`CLAUDE.md`](CLAUDE.md): **léelo entero antes de ejecutar o cambiar nada.** Aquí solo está lo que
cambia si no usas Claude Code. Si algo no coincide, manda `CLAUDE.md`.

## Qué no te protege

Los permisos, los hooks, el skill y el subagente de `.claude/` están hechos para Claude Code. No
cuentes con que tu herramienta los aplique:

- **Nada te va a bloquear.** Cumple por tu cuenta «No se toca» y «Reglas de trabajo».
- **Pide permiso** al responsable antes de cada commit, tag, push o cambio de dependencias.
- **Antes de cada commit,** ejecuta las dos órdenes siguientes. Si falla algo que antes pasaba, no
  hagas el commit.

  ```bash
  uv run python tasks.py test
  uv run python tasks.py acceptance
  ```

## Qué hacer en su lugar

- **Cerrar una tarea del plan:** sigue a mano los pasos de
  [`cerrar-tarea`](.claude/skills/cerrar-tarea/SKILL.md).
- **Revisar el proyecto:** usa las instrucciones de [`revisor`](.claude/agents/revisor.md) en una
  sesión nueva y sin permiso de escritura.
- **Firmar los commits:** pon la línea `Co-Authored-By` de tu herramienta, no la de Claude.

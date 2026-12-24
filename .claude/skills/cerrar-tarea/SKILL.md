---
name: cerrar-tarea
description: Cierra una tarea del plan de implementación de un ticket (docs/specs/<ticket>/plan.md) con sus comprobaciones, su entrada en docs/report.md y su commit. Úsalo cuando una tarea del plan parezca terminada y antes de hacer su commit, o cuando el responsable escriba /cerrar-tarea KIV-NNN Tn.
argument-hint: "KIV-NNN Tn (por ejemplo, KIV-102 T5)"
---

# Cerrar la tarea $ARGUMENTS

En lo que sigue, `<ticket>` es el ticket indicado (`KIV-102`) y `Tn`, la tarea. Si falta el
ticket, es el de la fase actual según `docs/STATUS.md`; si no queda claro, pregunta. Los
números de tarea se repiten entre tickets: di siempre los dos.

Una tarea del plan se cierra con un commit propio (regla 2 del plan). Este
procedimiento reúne lo que hay que comprobar antes. Los hooks vuelven a comprobar
tests y `acceptance` en el commit, pero no saben qué prometía la tarea: eso lo
comprueba este skill.

Si no se ha indicado tarea, pregunta cuál es. No cierres dos tareas a la vez.

## 1. Qué prometía la tarea

Lee en `docs/specs/<ticket>/plan.md` las reglas para todas las tareas y la sección de la
tarea: su **Verificación** y qué escenarios de `acceptance` deben pasar a verde. Anótalos:
son el criterio de terminado, no la salida del pipeline.

## 2. Qué ha cambiado

```bash
git status --short
git diff --stat
```

- Solo hay cambios de esta tarea. Si hay otros, para y pregunta.
- Nada en `data/inbox/`, `data/reference/` ni `deliveries/`.
- Cada cambio de comportamiento tiene un test nuevo o cambiado. El test se vio fallar
  antes del código (regla 1 del plan): si no consta, dilo.

## 3. Tests y acceptance

```bash
uv run python tasks.py test
uv run python tasks.py acceptance
```

- `test` tiene que terminar con 0.
- `acceptance`:
  - Código 2 (`tasks.py` no la conoce): es un error. Existe desde KIV-101 T1.
  - Código 0 o 1: compara las líneas `PASS`/`FAIL` con la foto del último commit
    (`.claude/state/snapshot.json`, campo `scenarios_passed`; si no existe, no hay foto).
    Los escenarios **nuevos** en verde tienen que ser los que anuncia la tarea. Si sobra
    o falta alguno, para y explica por qué. Ninguno de la foto puede estar en rojo.
- Si alguna cifra no coincide con `docs/specs/<ticket>/spec.md`, para y pregunta (regla 5):
  no se cambia el valor esperado.

Ejecuta también los comandos concretos de la **Verificación** de la tarea.

## 4. Registro en docs/report.md

Añade con Edit (nunca desde el shell) una entrada en la sección "Ciclo de iteración" de
`docs/report.md`, después de la última y con esta forma. Las entradas sin ticket son de
KIV-101:

```markdown
### <ticket> Tn. <título de la tarea>

- **Feedback:** qué dijeron los tests, `acceptance` o la revisión en cada vuelta.
- **Cambios:** qué se cambió en respuesta.
- **Escenarios:** de X a Y en verde (nuevos: …).
- **Terminada porque:** el criterio de la Verificación que se cumplió.
```

## 5. Commit

Propón el commit, que el responsable confirma:

```bash
git add <ficheros de la tarea> docs/report.md
git commit -m "<ticket> Tn: <qué hace la tarea>" -m "<por qué y qué escenarios pasan>" -m "Co-Authored-By: ..."
```

Si la tarea retira o renombra un test, el mensaje explica por qué y lleva una línea
`Test-retirado: <nombre>` por cada uno, con el nombre que muestra la puerta.

Usa la línea `Co-Authored-By` de las instrucciones de la sesión. No uses `--amend`
ni `--no-verify`. Si la puerta de commit lo bloquea, lee el motivo, arréglalo y vuelve
al paso 3. No intentes rodearla.

Al terminar, resume en dos líneas qué tarea se cerró, cuántos escenarios pasan y cuál
es la siguiente tarea del plan.

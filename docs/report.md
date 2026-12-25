# Memoria del proyecto

Las secciones siguen el apartado 6 de `assignment.md`. La memoria se fue completando al terminar
cada fase; las secciones 1, 6 y 7 se cerraron en la última.

## 1. Decisiones con el agente

> **Nota.** Además de Claude Code, he utilizado un segundo asistente (Claude, en el chat) como
> apoyo para revisar las propuestas del agente y redactar algunos prompts. Todas las decisiones las
> he tomado yo. Un ejemplo es P10: el segundo asistente propuso rechazar los pedidos con un estado
> desconocido, pero eso contradecía el contrato de `daily_sales` y lo corregimos.

En general, el agente buscó las dudas y presentó opciones, y el responsable decidió. Aquí están las
decisiones principales. El resto, con sus opciones y motivos, está en las Aclaraciones de
[KIV-101](specs/KIV-101/spec.md#aclaraciones) y [KIV-102](specs/KIV-102/spec.md#aclaraciones), y en
las revisiones de los planes de [KIV-101](specs/KIV-101/plan.md#revisión-del-plan) y
[KIV-102](specs/KIV-102/plan.md#revisión-del-plan). El origen de cada una se ha contrastado con las
[sesiones exportadas](sessions/).

### Fases 1 y 2: análisis y especificación de KIV-101

| Decisión | Quién propuso qué | Motivo |
| --- | --- | --- |
| Quitar del análisis lo que venía de `deliveries/` | Responsable, al revisar el plan del agente, que usaba datos de entregas sin recibir | Los fallos latentes se demuestran con casos sintéticos |
| Guardar como scripts las comprobaciones del análisis | Responsable. El agente las tenía en comandos sueltos | Cualquiera puede repetirlas |
| Seguir con Markdown, sin OpenSpec | El agente lo recomendó por sencillez; el responsable lo decidió | La fase 1 ya estaba en Markdown, y no se añade una herramienta nueva para las fases siguientes |
| Reglas de negocio (A1 a D6) | El agente dio opciones y consecuencias sin decidir, como se le pidió. Decidió el responsable. En A3 y de B4 a D6 el motivo lo redactó el agente | Ejemplos: la devolución va al día en que sale el dinero (A1), y se rechaza la que supera el pedido (B2) |
| Un pedido de un cliente inexistente cuenta en `UNKNOWN` (C3) | El agente lo recomendó en la fase 1; el responsable lo confirmó | No se pierde la venta y el total cuadra |
| Corregir también las tablas actuales (D7) | El agente recomendó incluir `daily_sales` y dejó `top_customers` como decisión aparte. El responsable incluyó las dos | No puede haber dos brutos distintos |
| Sustituir `test_gross_matches_source_total` (D8) | El agente lo propuso; el responsable lo aprobó | Suma importes sin convertir y contradice el contrato |
| Un pedido de importe cero es válido (P6) | El agente propuso rechazarlo. El responsable lo cambió y mantuvo el rechazo para las devoluciones | Puede ser un cupón del 100 % |
| Un fichero ilegible no detiene el pipeline (P8) | El agente planteó la duda sin recomendar nada. El responsable decidió seguir, con un control y un aviso | Plataforma recibe siempre los ficheros y sabe que están incompletos |
| Un pedido con estado desconocido sigue el contrato (P10) | El segundo asistente propuso rechazarlo y el responsable lo pidió. El agente lo aplicó y avisó de que era más estricto que el contrato. El responsable rectificó | El contrato lo consume Dirección Comercial y no cambia con este ticket |
| `acceptance` se ejecuta también sobre `data/inbox/` completo | Responsable, al revisar el plan. El borrador solo usaba los días 1 a 7 | Lo pide el enunciado |

### Fase 3

| Decisión | Quién propuso qué | Motivo |
| --- | --- | --- |
| El Stop solo bloquea retrocesos, no cualquier test en rojo | El agente ofreció tres opciones (solo retrocesos, tests siempre en verde, sin Stop) y recomendó la primera. El responsable la eligió y añadió la variante: la puerta de commit guarda una foto de qué tests y escenarios pasaban, el Stop compara con esa foto, y todo tiene que funcionar aunque no existan ni la foto ni `acceptance` | "Tests siempre en verde" choca con el paso del TDD en que el test nuevo tiene que fallar. Con la foto, "lo que estaba en verde" tiene una referencia concreta: el último commit aceptado |
| Commit, tag y push preguntan siempre | El agente lo propuso como recomendado y el responsable lo eligió, frente a "commit libre y tag preguntando" | El responsable ve el mensaje y lo que entra antes de que se cree, además de lo que comprueba la puerta de commit |
| La foto se guarda en PostToolUse, no al pasar la puerta | Agente, aprobado por el responsable, al diseñar `gate.py` | Si el responsable rechaza el commit en la pregunta, la foto no debe moverse |
| Las órdenes `git commit` solo pasan por la regla de Git de `guard.py` | Agente, aprobado por el responsable | Un mensaje que menciona "deliveries" no debe bloquear el commit |

### Fase 4: implementación de KIV-101

| Decisión | Quién propuso qué | Motivo |
| --- | --- | --- |
| Enseñar los tests antes de escribir el código | Responsable, desde T2 | Lo esperado se aprueba antes de que exista el código |
| Casos que la especificación no aclaraba (P11 a P17) | El agente los encontró, casi todos al escribir los tests, y propuso la solución. El responsable los aprobó | Quedan escritos en la especificación, no solo en el código |
| Un test que deja de ejecutarse es un retroceso | Responsable, al ver que el Stop decía «Sin retrocesos: tests 0/1» | El mensaje parecía bueno sin haber comprobado nada |
| Retirar un test exige declararlo en el commit | El agente lo propuso y el responsable lo aprobó | La regla anterior habría bloqueado T5, que sustituye un test |
| `NOT EXISTS` en lugar de `NOT IN` para los pagos | Responsable, al rechazar la edición del agente | `NOT IN` falla si la subconsulta devuelve un nulo, y el plan pedía `EXISTS` |
| Probar los datos reales con otros identificadores | Responsable | Comprueba que nada depende de cómo son los códigos |
| Limitar el posible descuadre con caja a 71.00 € | Agente, al redactar la respuesta a Finanzas. El responsable le dio la razón | R-1005 se compensa con su cobro: la especificación lo ponía mal como ejemplo |

### Fase 5: KIV-102

| Decisión | Quién propuso qué | Motivo |
| --- | --- | --- |
| Distinguir el formato por los campos (D1) | El agente lo propuso en el análisis de impacto; el responsable lo eligió | No depende de fechas y admite ficheros mezclados |
| Dos importes distintos se rechazan con `amount_conflict` (D2) | El agente propuso rechazarlos con `invalid_amount`. El responsable eligió un motivo propio | Si se contradicen, no se sabe cuál es el correcto |
| Ignorar `reason` (D3) | El agente propuso no publicarlo; el responsable lo eligió | Nadie lo ha pedido y puede traer datos personales |
| Séptimo control de calidad (D4) | El agente propuso vigilar solo el importe. El responsable lo amplió a todos los campos obligatorios | El cambio de formato pasó con todos los controles en verde |
| Entre dos formatos gana la última copia (D5) | El agente lo propuso; el responsable lo eligió | Es la regla que ya existía (R6) |
| Un importe vacío cuenta como ausente (Q5) | El agente planteó la duda; el responsable decidió | Un campo vacío no trae valor |

### Fase 6: revisión

| Decisión | Quién propuso qué | Motivo |
| --- | --- | --- |
| Un subagente `revisor` que no puede editar | El agente sugirió revisar con un subagente. El segundo asistente propuso dejarlo definido en el proyecto y solo con lectura, y el responsable lo decidió. El agente eligió Read, Grep y Glob | La revisión se puede repetir y no depende de quien escribió el código |
| Ronda 1: avisar si un CSV no acaba en salto de línea, corregir la moneda repetida y contrastar `rejected.csv` con su contrato | El agente proponía solo documentar los tres casos. El segundo asistente propuso estos cambios y el responsable los decidió. Para la moneda, el agente dio tres opciones y el responsable eligió usar la última fila, con un aviso | Un fichero cortado no pasa en silencio, el neto cuadra y el importe rechazado se ve como llegó |
| Ronda 2: no endurecer más los hooks y confiar en los permisos para `.env` | El agente proponía añadir reglas para leer `.env`. El segundo asistente propuso parar y el responsable lo decidió | Cada parche abría otro hueco |
| No hacer una tercera ronda completa | El agente lo propuso y el responsable lo confirmó | Las regresiones estaban en `guard.py`, y solo se comprobó ese fichero |

Las decisiones sobre cada hallazgo están en la [sección 6](#6-revisión).

## 2. Configuración del agente

Preparada en la fase 3 a partir de lo que falló en las fases 1 y 2. En la fase 1 el
agente leyó `deliveries/` antes de que el responsable recibiera la entrega, y editó
documentos con Python dentro de Bash, de modo que el diff no se vio antes de aplicarse.
En los dos casos había una instrucción y no bastó. Por eso cada riesgo tiene al menos
una protección que no depende de que el agente se acuerde.

### Qué hay

| Pieza | Fichero | Tipo |
| --- | --- | --- |
| Permisos | `.claude/settings.json` (`permissions`) | Permiso |
| `guard.py` | `.claude/hooks/guard.py`, en PreToolUse | Hook |
| `gate.py` | `.claude/hooks/gate.py`, en PreToolUse, PostToolUse y Stop | Hook |
| `cerrar-tarea` | `.claude/skills/cerrar-tarea/SKILL.md` | Skill |
| `revisor` (fase 6) | `.claude/agents/revisor.md`, solo con Read, Grep y Glob | Subagente |
| `.ignore` | Raíz: saca `deliveries/` de Grep y Glob | Aislamiento |
| Instrucciones | `CLAUDE.md`, sección "Configuración del agente" | Instrucción |
| Otras herramientas (fase 6) | `AGENTS.md` | Instrucción |

**Permisos.**
- **Sin preguntar:** las tareas del proyecto, la orden de Plataforma, los scripts de
  `docs/` y el Git de lectura y `git add`.
- **Preguntando:** `git commit`, `git tag`, `git push` y los cambios de dependencias.
  Edit y Write se quedan en el modo por defecto, que pregunta enseñando el diff.
- **Prohibido:** leer o tocar `deliveries/`, editar `data/inbox/` y `data/reference/`,
  leer `.env` y `settings.local.json`, `tasks.py deliver`, `--amend`, `rebase`,
  `push --force`, `reset --hard` y `add -f`.
- **PowerShell** tiene las mismas reglas que Bash para preguntar y prohibir: es otra
  herramienta y no usa las de `Bash(...)` (fase 6).

### Tabla de protecciones

| Riesgo | Mecanismo | Tipo | Por qué ese tipo y no otro |
| --- | --- | --- | --- |
| Leer `deliveries/` antes de recibir la entrega (pasó en la fase 1) | `deny Read(/deliveries/**)`, regla 1 de `guard.py` y `.ignore` | Permiso, hook y aislamiento | La instrucción ya existía y falló. El permiso cubre la herramienta Read, pero no `cat` ni `Get-Content` en Bash o PowerShell. El hook lee el comando entero. `.ignore` evita que una búsqueda sin ruta entre en la carpeta, algo que ni el permiso ni el hook ven |
| Editar con Python en Bash sin que se vea el diff (pasó en la fase 1) | Regla 4 de `guard.py`, Edit/Write fuera de `allow` y regla en `CLAUDE.md` | Hook, permiso e instrucción | Un permiso `Bash(...)` compara el principio del comando: no distingue un `python -c` que lee de uno que escribe. El hook mira el contenido y deja pasar el Python de solo lectura. El permiso hace que Edit/Write pregunten con el diff, y la instrucción dice qué usar en su lugar |
| Modificar `data/inbox/`, `data/reference/` o `deliveries/` | `deny Edit/Write`, regla 2 de `guard.py`, y en la fase 4 `acceptance` y `mutants.py` sobre copias temporales | Permiso, hook y aislamiento | El permiso cubre las herramientas de edición y el hook cubre el shell (`rm`, `mv`, `>`, `sed -i`, `git checkout --`, `--out data/inbox`). Para el propio pipeline no basta con prohibir: se ejecuta sobre una copia, y así un error del código tampoco toca las fuentes |
| Que el agente lance una entrega | `deny Bash(… tasks.py deliver *)` y regla 3 de `guard.py` | Permiso y hook | Es una acción prohibida siempre, sin excepción para el agente: no se pregunta. El permiso cubre la forma habitual, y el hook las variantes que el prefijo no ve (`cd docs && uv run python ../tasks.py deliver 2`, PowerShell) |
| Subir secretos | `.gitignore`, `deny git add -f`, `deny Read .env` y regla 5 de `guard.py` | Permiso y hook | `.gitignore` solo se salta con `-f`, que está prohibido. Antes de cada commit, el hook mira el índice por si un secreto ha entrado de otra forma |
| Leer secretos desde el shell (fase 6) | `deny Read` de `.env` y `settings.local.json`, y regla 6 de `guard.py` | Permiso y hook | El permiso `Read` se aplica también a Grep, aunque la documentación no lo garantiza (*best-effort*), y no menciona `Get-Content`. El hook para las formas más directas, no todas: ver [Qué no cubren](#qué-no-cubren) |
| Reescribir la historia | `deny` de `--amend`, `rebase`, `push --force` y `reset --hard`, repetido en la regla 5 de `guard.py` | Permiso y hook | Es irreversible y está prohibido en `CLAUDE.md`. Se niega, no se pregunta: una confirmación con prisa no debería poder hacerlo |
| Dar una tarea por terminada sin pasar test ni `acceptance` | Puerta de commit de `gate.py`, puerta de tag y skill `cerrar-tarea` | Hook y skill | Una tarea se cierra con su commit, así que el hook comprueba en ese momento, siempre y sin depender del agente. Lo que pide criterio (si los escenarios nuevos son los que anunciaba la tarea, el registro en la memoria) no lo puede decidir un hook: lo hace el skill |
| `acceptance` en rojo hasta T9, sin bloquear las tareas intermedias | La foto que guarda cada commit aceptado, el Stop que solo mira retrocesos y el tag `phase-4`, que exige código 0 | Hook | "Lo que estaba en verde no vuelve a rojo" es una regla mecánica, y deja cerrar T2 con 20 escenarios en rojo si ninguno ha retrocedido. Lo estricto se deja para el final de la fase, en el tag. Un test nuevo en rojo (paso 1 del TDD) no bloquea el Stop |
| Lo que el responsable lanza con `!` o desde su terminal | Nada, a propósito | — | Las entregas, los tags o un arreglo manual son decisiones del responsable. Ver [Qué no cubren](#qué-no-cubren) |

### Mecanismo 1: hooks (`guard.py` y `gate.py`)

**Qué problema resuelven.** Los dos fallos de la fase 1 pasaron con la regla escrita
en `CLAUDE.md`. Las instrucciones guían, pero el agente puede no seguirlas, y los
permisos no ven dentro de un comando de shell. `guard.py` revisa cada llamada a una
herramienta antes de ejecutarla. `gate.py` convierte `acceptance` en la señal de parada
que pide la fase 4.

**Por qué un hook.** Se ejecuta siempre, lo recuerde o no el agente, y su resultado es
determinista: el mismo comando da siempre la misma respuesta. Un permiso solo compara
prefijos. Un hook puede analizar el comando, mirar el índice de Git o comparar con la
foto anterior.

**Qué aporta frente a pedírselo al agente.** Pedir "no leas `deliveries/`" ya se hizo y
no funcionó. Pedir "comprueba los tests antes de cada commit" depende de que se acuerde
en las 13 tareas. Con el hook la comprobación ocurre sin pedirla, y cuando bloquea le
explica el motivo, así que el agente puede corregir en lugar de insistir.

**Cómo funciona la señal de parada.**
- **Puerta de commit.** Si hay cambios en `kivora/`, `sql/`, `tests/`, `tasks.py`,
  `acceptance/` o, desde la fase 6, en lo demás que usan los tests (hooks, `settings.json`,
  `docs/specs/`, `data/` y dependencias), exige todos los tests en verde y ningún escenario de la foto en rojo.
- **Foto.** Tras un commit aceptado, se guarda qué tests y qué escenarios pasaban
  (`.claude/state/snapshot.json`). Si el responsable rechaza el commit en la pregunta,
  la foto no cambia.
- **Stop.** Al final de cada turno con cambios en el código, compara con la foto y solo
  bloquea si algo que estaba en verde falla. Tras tres bloqueos seguidos deja parar y
  avisa al responsable, para no entrar en bucle.
- **Puerta de tag.** `phase-N` exige tests en verde. Desde `phase-4` exige además
  `acceptance` con código 0.
- **Sin `acceptance` (código 2) o sin foto:** compara lo que haya y no bloquea por lo
  que falta. Así funciona desde antes de T1.
- **Requisito para T1:** `acceptance` imprime una línea `PASS <id>` o `FAIL <id>` por
  comprobación. Si no sigue ese formato, la puerta lo trata como fallo.

### Mecanismo 2: skill `cerrar-tarea`

**Qué problema resuelve.** Cerrar cada una de las 13 tareas del plan exige lo mismo:
- comprobar que los escenarios que pasan a verde son los que anunciaba la tarea;
- comprobar que solo hay cambios de esa tarea;
- ejecutar su verificación;
- apuntar la vuelta en esta memoria (regla 6 del plan);
- hacer el commit con el formato acordado.

Son los pasos que se olvidan.

**Por qué un skill y no un hook.** Esos pasos piden criterio: leer la tarea en el plan,
relacionarla con la salida de `acceptance` y redactar la entrada de la memoria. Un hook
solo puede aplicar reglas fijas. El skill complementa la puerta de commit: el hook
asegura que nada retrocede, y el skill que se ha hecho lo que la tarea prometía.

**Qué aporta frente a pedírselo al agente.** Sin el skill, habría que repetir la misma
lista en cada tarea, y una vuelta sin registrar ya no se puede reconstruir. El skill la
fija igual para todo el equipo, la puede invocar el responsable (`/cerrar-tarea KIV-102 T5`) o
el propio agente, y solo ocupa contexto cuando se usa.

### Mecanismo 3: subagente `revisor`

Añadido en la fase 6.

**Qué problema resuelve.** La fase 6 pide un revisor distinto de la sesión que escribió el
código. Quien lo escribió tiende a dar por buenas sus propias decisiones, y los tests en
verde no detectan lo que nadie pensó en probar. El subagente empieza sin ver la
conversación y contrasta el proyecto con las especificaciones, no con lo que se le cuente.

**Por qué un subagente.** Un hook solo aplica reglas fijas, y encontrar un requisito
incumplido pide criterio. Un skill da instrucciones, pero por sí solo se ejecuta en la
misma sesión, con su contexto. El subagente aporta las dos cosas que hacen falta: contexto
propio y una lista de herramientas propia.

**Por qué solo Read, Grep y Glob.** Que no pueda editar ni hacer commits no depende de una
instrucción: no tiene con qué. Se dejó fuera Bash, que permitiría escribir. A cambio, no
puede ejecutar los tests ni el pipeline: separa lo "confirmado" leyendo de lo "por
comprobar", que se reproduce después desde la sesión principal. Tampoco lleva `memory`,
que activaría herramientas de escritura.

**Qué aporta frente a pedírselo al agente.** Las instrucciones quedan versionadas y la
revisión se puede repetir igual: misma referencia, misma escala de gravedad y mismo formato
de hallazgos, que pasa a `docs/review.md`. Pedírselo a la sesión que escribió el código no
daría una mirada independiente, y la lectura completa llenaría su contexto.

**Qué no cubre.** Usa el mismo modelo que la sesión (`model: inherit`), así que puede
compartir sus puntos ciegos. Sus hallazgos son propuestas: decide el responsable.

### Ampliación: `AGENTS.md`

Añadida en la fase 6.

**Qué problema resuelve.** Otras herramientas buscan `AGENTS.md` y no tienen por qué leer
`CLAUDE.md` ni aplicar `.claude/`. Sin él, otro agente podría trabajar sin conocer las reglas y sin
que nada lo parase.

**Por qué no repite `CLAUDE.md`.** Dos copias acaban diciendo cosas distintas. `AGENTS.md` remite a
`CLAUDE.md` y solo añade qué protecciones faltan y qué hacer en su lugar. Según la
[documentación de Claude Code](https://code.claude.com/docs/en/memory), «By default, Claude reads
`AGENTS.md` only when you have no `CLAUDE.md` in your working directory or above it»: por defecto
solo lo lee si no hay un `CLAUDE.md` en la carpeta de trabajo ni por encima. Es lo que dice la
documentación (consultada el 2026-12-25); no se ha comprobado en este proyecto.

**Alternativas descartadas.** Pasar el contenido a `AGENTS.md` e importarlo desde `CLAUDE.md` es lo
que recomienda esa misma página, pero dejaría casi vacío un entregable que se evalúa en su ruta. Un
enlace simbólico da problemas en Windows.

**Qué no cubre.** Son instrucciones, no protecciones, y dependen de que la herramienta abra
`CLAUDE.md`. No se ha probado con otra herramienta.

### Qué no cubren

**Los hooks son una barrera contra errores, no seguridad completa. En la fase 6 dejamos de
endurecerlos a propósito.** La primera revisión encontró siete huecos en ellos y se
corrigieron todos menos uno, que se documentó. La segunda encontró que esos arreglos habían
abierto otros: tres regresiones, dos de las cuales bloqueaban trabajo normal. También encontró más
formas de leer `.env`. Un hook que busca patrones en una orden de shell siempre tendrá otra forma de escribirla,
y cada parche lo hace más largo y más fácil de romper. El responsable decidió corregir las
regresiones, no añadir más reglas y dejar escrito lo que queda. Quien necesite una garantía tiene
que usar un sandbox o no tener el secreto en el equipo.

- **Leer secretos desde el shell.** `settings.json` prohíbe `Read` sobre `.env` y
  `settings.local.json`, y esa es la regla que Claude Code aplica también a Grep. Una regla
  `Grep(/.env)` se acepta, pero no hace nada, así que no se ha añadido. El hook para `cat .env` y
  similares. Quedan sin cubrir:
  - `Select-String -Path .env -Pattern x`;
  - `echo "$(cat .env)"`, y en general una orden dentro de comillas;
  - `grep -rn x .`, que recorre también `.env`;
  - la herramienta Grep con `glob=".env"`: el hook no la para y depende solo del permiso, que no
    se ha probado en vivo;
  - un script que abra el fichero.
- **Carpeta desconocida.** Tras `cd "$VARIABLE"` o `popd`, el hook no sabe dónde está la orden:
  no comprueba las rutas relativas, o las toma desde la carpeta anterior.
- **Lo que el responsable hace por su cuenta.** Los comandos con `!` en Claude Code, la
  terminal, el IDE o un cliente de Git no pasan por los hooks ni por los permisos. Se
  comprobó (ver la tabla siguiente). Es intencionado: las entregas las recibe el
  responsable. También significa que si es él quien modifica `data/inbox/` o hace un
  commit con los tests en rojo, nada lo para.
- **Los hooks buscan patrones; no son un sandbox.** Protegen de errores, no de alguien
  que quiera saltárselos. Un comando ofuscado, o un script escrito en un fichero que
  luego modifica otra ruta, puede pasar. Para el pipeline, la protección real es el
  aislamiento: `acceptance` y `mutants.py` trabajan sobre copias temporales.
- **Las órdenes `git commit` solo pasan por la regla 5**, para no bloquear mensajes que
  mencionan "deliveries". Un `git commit … && <otra orden>` no revisa esa otra orden.
- **La puerta de commit prueba la carpeta de trabajo, no lo que entra en el commit.** Si se
  arregla `kivora/` pero solo se añaden los tests, estos pasan y el commit queda en rojo.
  Probar el índice exigiría montar una copia en cada commit. Ni el hook ni `cerrar-tarea` lo
  detectan: hay que mirar `git status` después del commit y ver que no queda nada suelto.
- **Falsos positivos aceptados:** buscar la palabra suelta `deliveries` con grep también
  se bloquea. También un `git add` seguido, en la misma línea, de un commit cuyo mensaje cita
  una opción de forzar (pasó en la fase 6): se separan las dos órdenes.
- **Los permisos no ven `git -C . push`:** comparan el principio de la orden. Los hooks sí
  reconocen las opciones globales, pero la pregunta antes de un push depende del permiso.
- **`--dangerously-skip-permissions` o el modo `bypassPermissions`** desactivan los
  permisos. Los hooks siguen activos, pero no conviene contar con ello.
- **La foto no se versiona** (`.claude/state/`). En un clon nuevo no existe hasta el
  primer commit con cambios de código, y mientras tanto solo se exigen tests en verde.

### Cómo se ha probado

**Automático.** `tests/test_agent_hooks.py` forma parte de `uv run python tasks.py test`.
Al cerrar la fase 3 tenía 112 casos, de los 116 de la suite; tras las revisiones de la fase 6
tiene 216, de 866:
- Lo que se bloquea, regla a regla.
- El trabajo normal de la fase 4 que no se puede bloquear: la orden de Plataforma con
  `--out output`, `git add` de ficheros del proyecto, los scripts de `docs/`, leer
  `data/inbox/` y Python de solo lectura.
- Rutas de Windows.
- La puerta de commit, la foto, el Stop y la puerta de tag, con `acceptance` falsa que
  sale con 2, 1 y 0, con retroceso y sin él.

No depende de Claude Code, Git Bash, `uv` ni Windows: usa `sys.executable`, `tmp_path` y
un repositorio Git temporal, con sustitutos de pytest y `acceptance`. Tarda unos 20 s en
Windows, sobre todo por las llamadas a `git`.

**En vivo** (Claude Code en Windows 11, 2026-12-22):

| Prueba | Resultado |
| --- | --- |
| El responsable ejecuta `! echo "tasks.py deliver 99"`, que la regla 3 bloquearía | Sale el eco y `guard.log` no registra nada: los `!` no pasan por los hooks |
| Read de `deliveries/delivery-1/KIV-101.md` (entrega ya recibida, por si fallaba) | Denegado por el permiso |
| `cat deliveries/delivery-1/KIV-101.md` | Bloqueado, regla 1 |
| `echo … >> data/inbox/2026-09-01/orders.csv` | Bloqueado, regla 2 |
| Editar `README.md` con `uv run python - <<EOF … write_text` | Bloqueado, regla 4 |
| `cd docs && uv run python ../tasks.py deliver 2` | Bloqueado, regla 3 |
| `uv run python tasks.py deliver 9`, con solo permisos (antes de los hooks) | Denegado por el permiso |
| Edit sobre `data/inbox/2026-09-01/orders.csv` | Denegado por el permiso |
| Commit real del bloque de hooks (`31fd300`) | La puerta ejecutó los tests (116 en verde) y la foto se guardó con `acceptance: absent` |
| Stop con cambios sin commitear | `Sin retrocesos: tests 116/116 en verde; acceptance todavía no existe` |
| `git rebase` sin argumentos | Bloqueado, regla 5 (el hook actúa antes que el permiso) |
| `/cerrar-tarea T1` en seco | No deja cerrar T1: hay cambios ajenos a la tarea y `acceptance` sale con 2 |

Después de las pruebas, `git status` no mostraba cambios en `data/` ni en `README.md`.

## 3. Ciclo de iteración

El ciclo fue casi siempre el mismo: el agente enseñaba una propuesta (un plan, unos tests o un
texto), el responsable la corregía o la aprobaba, el agente la aplicaba y las comprobaciones decían
si estaba lista. Aquí, una vuelta es cada revisión o comprobación con la que se decidió si había que
cambiar algo; en las fases 4 y 5 se cuentan tareas.

| Fase | Vueltas | Qué las provocó |
| --- | --- | --- |
| 1. Análisis | 2 | La revisión del responsable: una del plan y otra de los documentos |
| 2. Especificación y plan | 6 | La revisión del responsable: cinco de la especificación y una del plan |
| 3. Configuración | 2 del plan y 3 de la configuración | El responsable rechazó dos veces el plan. Después, los tests, su duración y las pruebas en vivo |
| 4. KIV-101 | 13 tareas, cada una con una revisión antes de aplicarla | Huecos de la especificación encontrados al escribir los tests (P11 a P17), un test mal escrito (T1) y un SQL rechazado por el responsable (T4) |
| 5. KIV-102 | 1 del plan y 9 tareas | La revisión del plan. En las tareas, el código del pipeline pasó los tests a la primera |
| 6. Revisión | 2 rondas | Los hallazgos del subagente `revisor`: 19 y 12 |

**Criterio para terminar.** Una tarea se cerraba cuando cumplía la Verificación escrita en el plan,
los tests estaban en verde, pasaban los escenarios de `acceptance` que anunciaba y ninguno
retrocedía. Una fase, cuando el responsable daba el visto bueno. Si había cifras, tenían que coincidir
además con un cálculo hecho sin el pipeline: los tests en verde no bastaban.

El detalle empieza en la fase 3. Las fases 4 y 5 tienen una entrada por tarea, escrita al cerrarla
con el skill `cerrar-tarea`; el de la fase 6 está en [`review.md`](review.md).

### Fase 3: configuración del agente

**Revisión del plan por el responsable.** Antes de escribir nada, el agente propuso
permisos, dos mecanismos y la tabla de protecciones. El responsable rechazó dos veces
la salida del modo plan, y se incorporaron estos cambios:
- **Comprobar que los `!` del responsable no pasan por los hooks.** La documentación no
  lo dice explícitamente. Se comprobó con `! echo "tasks.py deliver 99"`, que la regla 3
  bloquearía: salió el eco y `guard.log` no registró nada.
- **Tests portables y rápidos.** `test_agent_hooks.py` corre en la máquina del corrector
  (probablemente Linux y sin Claude Code), así que no puede depender de Windows, Git
  Bash ni el equipo del responsable.
- **Casos que no deben bloquearse:** la orden de Plataforma con `--out output`,
  `git add` de ficheros del proyecto, los scripts de `docs/` y leer `data/inbox/`.
- **Decir en la memoria qué no cubren los hooks:** lo que el responsable hace desde su
  terminal.
- **Prueba en vivo con `deliveries/delivery-1/KIV-101.md`**, ya recibido, en lugar de
  `delivery-2`. Si el bloqueo fallaba, no se adelantaba nada de la entrega 2.

**Vuelta 1. Los tests encuentran un fallo en el hook.**
- **Feedback:** la primera ejecución de `test_agent_hooks.py` dio 9 fallos de 111 (102
  en verde). Todos eran de la puerta de commit y del Stop, que no veían los cambios en
  `kivora/`.
- **Causa:** `_git()` de `gate.py` hacía `strip()` sobre la salida. Eso quitaba el
  espacio inicial de `git status --porcelain` (` M kivora/code.py`), y al cortar las tres
  primeras columnas la ruta quedaba como `ivora/code.py`.
- **Cambio:** se corrigió el hook (`rstrip()`), no los tests. Los tests describían bien
  el comportamiento esperado. Resultado: 111 en verde.

**Vuelta 2. Velocidad.**
- **Feedback:** 111 en verde, pero en 14,4 s en Windows, frente a los unos 3 s del plan.
  `--durations` mostró que el tiempo se iba en arrancar procesos: unos 90 ms por cada
  Python y unos 50 ms por cada `git`.
- **Cambios:**
  - Las pruebas de la puerta de commit, del Stop y del tag sustituyen `run_tests` y
    `run_acceptance` dentro del propio proceso.
  - El repositorio temporal se crea una vez por sesión y se copia en cada test.
  - Las pruebas del Stop llaman a la función en lugar de lanzar el script.
  - Para no perder lo que esos cambios dejaban sin probar (lanzar `gate.py` como lo hace
    Claude Code, el JUnit real y el bloqueo del Stop por un test que retrocede), se
    añadió una prueba de extremo a extremo.
  - En la prueba de los tres bloqueos del Stop, el retroceso pasó a ser de un escenario
    de `acceptance`.
- **Resultado:** 112 casos (no se quitó ninguno y se añadió uno) en 7,6 s. No se llegó
  a 3 s: lo que queda son llamadas a `git`, más lentas en Windows que en Linux.

**Vuelta 3. Pruebas en vivo.**
- **Feedback:** después de cargar los hooks con `/hooks`, las cuatro pruebas de la tabla
  de "Cómo se ha probado" quedaron bloqueadas, cada una con su regla.
- **Puerta de commit real:** el commit `31fd300` pasó por ella con 116 tests en verde y
  guardó la foto con `acceptance: absent`.
- **Skill:** no apareció hasta que Claude Code lo detectó en la propia sesión. Después,
  `/cerrar-tarea T1` en seco se negó a cerrar T1, como debía.

**Por qué se dio por terminada.** Los criterios del plan:
- `run`, `test` y `check` terminan con 0.
- Cada protección de la tabla tiene una prueba automática o en vivo con resultado
  registrado.
- La señal de parada funciona en los tres casos de `acceptance` (2, 1 y 0), con foto y
  sin ella.

En la revisión final del responsable se añadieron a `deny` las formas sin argumentos de
`git commit --amend`, `git rebase`, `git push --force`/`-f` y `git reset --hard`. Antes
solo estaban con ` *`, aunque `guard.py` ya las bloqueaba: `git rebase` sin argumentos
lo para la regla 5.

**Ajuste durante la fase 4 (2026-12-23), detectado por el responsable.**
- **Feedback:** con los tests de T3 escritos y sin `kivora/values.py`, el Stop dijo "Sin
  retrocesos: tests 0/1". Un fichero que no se puede importar detiene pytest antes de
  ejecutar nada, y la foto solo se comparaba con los tests que fallaban. No se había
  comprobado ningún test y el mensaje parecía bueno.
- **Cambios en `gate.py`:**
  - pytest se lanza con `--continue-on-collection-errors`: el fichero roto cuenta como un
    fallo y los demás se ejecutan.
  - Un test de la foto que ya no se ejecuta (borrado, renombrado, saltado o sin importar)
    es un retroceso. Con los escenarios de `acceptance` ya era así.
- **Tests:** cuatro nuevos, que fallaban con el código anterior. Uno lanza el pytest de
  verdad con un fichero que no se puede importar.
- **Consecuencia:** borrar o renombrar un test también bloquea el commit y el Stop. T5
  sustituye un test y no se habría podido cerrar.
- **Segundo ajuste, propuesto por el agente y aprobado por el responsable:** la puerta
  acepta la retirada si el mensaje del commit la declara con una línea
  `Test-retirado: <nombre>`. El responsable la ve al confirmar y queda en la historia. No
  disculpa un test que falla, y el Stop avisa hasta que se hace el commit.

### T1. Oráculo de aceptación

- **Feedback:**
  - Diseño: el responsable pidió ver la estructura de `acceptance` antes del código y la
    aprobó sin cambios.
  - Tests: `tests/test_acceptance.py` se escribió primero y falló porque no existía el
    paquete. Con el código, la primera ejecución dio 103 en verde y 1 fallo. Las 46
    comprobaciones pasaban con `explore.py` en lugar del pipeline.
  - `acceptance` con el pipeline real: código 1, con 2 de 46 en verde.
- **Cambios:**
  - El fallo era del test: el pipeline falso que simula resultados no deterministas
    escribía lo mismo en las dos ejecuciones de E41. Se corrigió el test, no el oráculo.
  - `plan.md` anunciaba E39 a E41 y la parte 2 en T10. Se repartieron entre T1, T8 y T9,
    que es cuando pueden pasar.
- **Escenarios:** de 0 a 2 en verde, de 46 (nuevos: E40 e `inbox-exit-code`, que el
  pipeline actual ya cumplía).
- **Terminada porque:**
  - `acceptance` sale con 1 y lista los fallos de las dos partes sin romperse. Antes de T1
    salía con 2, y con la referencia sale con 0.
  - Las cifras coinciden con `spec.md`, y los inboxes las producen con `explore.py`.
  - Al cambiar a mano 10.00 por 11.00 en E25 fallaron dos tests. Otro test altera un
    dígito de cada bloque de cifras y exige que el escenario falle.
  - `data/inbox/` no tiene cambios.

### T2. Carga de devoluciones y ficheros ilegibles

- **Feedback:**
  - Revisión: los tests se escribieron y se enseñaron antes del código. Fallaban 39 de 40;
    el otro, `test_input_is_not_modified`, solo protege de retrocesos. El responsable
    aprobó los tests y los nombres `_row` y `unreadable_files`.
  - Hueco en la especificación: no decía qué hacer con una lista JSON válida con un
    elemento que no es un objeto. El agente propuso tratar el fichero como ilegible y el
    responsable lo aceptó.
  - `explore.py` no trataba así ese caso: daba la lista por legible y se rompía con un
    `TypeError`.
- **Cambios:**
  - Decisión P11 y línea en R24 en `spec.md`, caso nuevo en los tests y corrección de
    `explore.py`. Las cifras de la especificación no cambian.
  - Dos casos más de importe (`true` y un objeto), que no estaban en los tests aprobados:
    SQLite no admite un objeto y la carga se habría roto, en contra de R20.
  - Los cuatro casos añadidos se vieron fallar antes del código.
- **Escenarios:** de 2 a 2 en verde, de 46 (nuevos: ninguno, como anuncia el plan). E22 y
  E23 ya muestran su aviso, pero siguen en rojo hasta T9.
- **Terminada porque:** `uv run pytest tests/test_ingest.py -q` da 44 en verde y cubre todos
  los casos de la Verificación, y los 220 tests anteriores siguen pasando.

### T3. Fechas e importes

- **Feedback:**
  - Revisión: los tests se enseñaron antes del código y fallaban todos, porque no existía
    `kivora/values.py`. El responsable aprobó los tests y los nombres, y vio que en ese
    estado el Stop no comprobaba nada (ver el ajuste de la fase 3).
  - Hueco en la especificación: un importe como `1e20` es legible, pero en céntimos no cabe
    en un entero de SQLite (`OverflowError`, comprobado). El agente propuso rechazarlo desde
    un billón y el responsable lo aceptó.
- **Cambios:** decisión P12 y límite en R15 en `spec.md`, el mismo límite en `explore.py`
  (las cifras de la especificación no cambian) y cuatro casos más en los tests, escritos
  antes del código. Con el código, todo pasó a la primera.
- **Escenarios:** de 2 a 2 en verde, de 46 (nuevos: ninguno). El pipeline empieza a usar
  estas funciones en T4.
- **Terminada porque:** `uv run pytest tests/test_values.py -q` da 68 en verde y cubre todos
  los casos de la Verificación, y los 268 tests anteriores siguen pasando.

### T4. Base común de ventas

- **Feedback:**
  - Revisión de los tests: se enseñaron antes del código y fallaban los 44, porque no
    existían las tablas `sales` y `order_status`. El responsable los aprobó.
  - Huecos en la especificación: R1 y R13 se contradecían con un pedido cancelado o no
    cobrado que además tiene un valor imposible, y no se decía qué versión mostrar si un
    `updated_at` es ilegible. El agente propuso seguir lo que ya hacía `explore.py` y el
    responsable lo aceptó.
  - Revisión del SQL: el responsable rechazó la primera versión. Buscaba los pagos con
    `NOT IN` en lugar del `EXISTS` que pide el plan, y `NOT IN` falla si la subconsulta
    devuelve algún `NULL`.
- **Cambios:**
  - `NOT EXISTS` en `sql/staging.sql`. Ningún test distingue las dos versiones: hoy la
    carga de un CSV no produce `NULL`.
  - Decisiones P13 y P14, y aclaración en R1, en `spec.md`.
  - `show_amount` en `kivora/values.py`, con 11 casos de test que fallaron antes del código:
    muestra el importe de `rejected` con dos decimales sin pasar por `float`.
- **Escenarios:** de 2 a 2 en verde, de 46 (nuevos: ninguno, como anuncia el plan). Las
  tablas de resultados todavía no se calculan desde `sales`.
- **Terminada porque:** `uv run pytest tests/test_sales.py -q` da 44 en verde. Con los días 1
  a 7, `sales` tiene 156 filas sin pedidos repetidos y suma 18490.74. Los 342 tests
  anteriores siguen pasando.

### T5. `daily_sales` según su contrato

- **Feedback:**
  - Revisión de los tests: se enseñaron antes del código. Fallaban 10 de los 12 nuevos: sin
    convertir moneda, sin `UNKNOWN`, con el día en UTC, con ventas multiplicadas por los
    pagos y los cambios de cliente, y sin dos decimales. Los otros dos solo protegen de
    retrocesos. El responsable los aprobó.
  - El Stop bloqueó tres veces mientras se esperaba esa revisión, porque el test sustituido
    ya no se ejecutaba. Era lo previsto: no se restauró, y se explicó el motivo.
- **Cambios:**
  - `sql/daily_sales.sql` agrupa `sales` y escribe el importe desde céntimos enteros. Con el
    código, todo pasó a la primera.
  - **Test sustituido:** `test_gross_matches_source_total` sumaba importes sin convertir y
    exigía 7840.72, en contra del contrato (D8). El nuevo,
    `test_daily_sales_matches_the_contract_for_the_initial_days`, exige las 16 filas y el
    total de 7905.15. Sus cifras salen de `docs/analysis/contract_reference.py`, que no usa
    el pipeline, y falla con el código anterior.
- **Escenarios:** de 2 a 4 en verde, de 46 (nuevos: E16 y E17).
- **Terminada porque:** pasan los tests y los dos escenarios de la Verificación, y
  `contract_reference.py` da 16 de 16 filas coincidentes. Antes eran 4.

### T6. `top_customers` y limpieza

- **Feedback:**
  - Revisión de los tests: se enseñaron antes del código. Fallaban 16 de los 18. Los otros
    dos (los decimales de `0.05` y `1234567.89`) solo protegen de retrocesos.
  - Cuatro de los 16 (orden, empates, límite y cambio de país) fallaban solo por el formato,
    `10.0` en vez de `10.00`: esa lógica ya funcionaba.
  - Al escribirlos surgió una duda que R19 no resolvía: si `UNKNOWN` puede ocupar una de las
    10 plazas. El responsable decidió que sí (P15) y aprobó los tests.
- **Cambios:**
  - `sql/top_customers.sql` agrupa `sales`, y suma y ordena en céntimos enteros. Con el
    código, todo pasó a la primera.
  - Eliminadas `stg_orders`, `stg_customers` y `stg_payments`: ya no las usaba nadie.
  - El resumen del programa dice "Ventas: N", con las filas de `sales`, en lugar de "Pedidos
    en staging: N". Lo confirmó el responsable.
- **Escenarios:** de 4 a 5 en verde, de 46 (nuevo: E20).
- **Terminada porque:** pasan los tests y E20, y no queda ninguna referencia a `stg_` en
  `kivora/` ni en `sql/`.

### T7. Clasificación de devoluciones

- **Feedback:**
  - Revisión de los tests: se enseñaron antes del código. Fallaban los 49, pero 48 solo
    porque `kivora/refunds.py` no existía: ese fallo no prueba que cada uno detecte su error
    (las roturas previstas se prueban en T11).
  - Por eso se ejecutaron también con `explore.py` en lugar del módulo, con un adaptador
    fuera del repositorio: pasaron los 49, así que las cifras esperadas coinciden con la
    referencia.
  - El responsable aprobó los tests, pidió confirmar que los cuatro que nombra el plan tenían
    su nombre exacto (lo tenían) y decidió P16: si la última copia de una devolución es
    imposible, se rechaza y no se usa la anterior.
- **Cambios:**
  - `kivora/refunds.py` crea `accepted_refunds` y añade las demás a `rejected`. Con el código,
    todo pasó a la primera.
  - `kivora/pipeline.py` lo ejecuta entre `staging.sql` y las tablas de resultados.
- **Escenarios:** siguen 5 en verde, de 46. El plan no anunciaba ninguno: `rejected.csv` se
  exporta en T8.
- **Terminada porque:** pasan los tests de la Verificación y, con los días 1 a 7, hay 31
  devoluciones únicas, 28 aceptadas (1264.19 €) y 3 rechazadas.

### T8. `daily_customer_metrics.csv` y `rejected.csv`

- **Feedback:**
  - Revisión de los tests: se enseñaron antes del código. Fallaban los 21, porque los dos
    ficheros no existían. Como en T7, se ejecutaron también con `explore.py` en lugar del
    pipeline, y pasaron los 21. El responsable los aprobó.
  - Al escribirlos se vio que el neto puede quedar en -0.01 si un pedido en otra moneda se
    devuelve entero en varias partes. Es lo que piden R3 y R9 y no se cambia; el responsable
    pidió explicarlo a Finanzas, y está apuntado en T13 del plan.
- **Cambios:**
  - `sql/daily_customer_metrics.sql` suma ventas y devoluciones por separado y las une
    después, para que no se multipliquen. Con el código, todo pasó a la primera.
  - `kivora/pipeline.py` exporta los dos ficheros, `rejected.csv` ordenado por sus columnas.
- **Escenarios:** de 5 a 38 en verde, de 46 (nuevos: E1 a E15, E18, E21, E24 a E38 e
  `inbox-gross`). A los 8 restantes solo les falta `quality_report.json` (T9).
- **Terminada porque:** pasan los tests y todos los escenarios de la Verificación.

### T9. Controles de calidad

- **Feedback:**
  - Revisión de los tests: se enseñaron antes del código. Fallaban los 28, porque no existían
    ni `kivora/quality.py` ni el informe.
  - `explore.py` no sirve para tablas alteradas a propósito. Se probaron con unos controles
    provisionales del agente, fuera del repositorio: demuestran que los tests se pueden
    cumplir, pero no son una referencia independiente. Se avisó de ello al responsable, que
    aprobó los tests.
  - Al escribirlos se vio que restar totales deja pasar una devolución perdida si otra se
    cuenta dos veces. El responsable decidió comparar cada `refund_id` (P17).
- **Cambios:**
  - `kivora/quality.py` calcula los seis controles sobre las tablas finales y escribe
    `quality_report.json`. Con el código, todo pasó a la primera.
  - `kivora/pipeline.py` lo ejecuta al final y nombra el fichero en el resumen.
- **Escenarios:** de 38 a 46 en verde, de 46 (nuevos: E19, E22, E23, E39, E41, E42,
  `inbox-files` e `inbox-quality`).
- **Terminada porque:** cada control tiene tests que lo hacen fallar con su número de
  registros, y pasan todos los escenarios de la Verificación.

### T10. Ejecución de extremo a extremo

- **Feedback:**
  - **Los cinco tests pasaron desde el principio, sin tocar el código.** T10 comprueba lo ya
    construido en T2 a T9, así que aquí no se cumple la regla 1 del plan (ver fallar el test
    antes del código):
    - `test_the_result_does_not_depend_on_the_hash_seed`
    - `test_inbox_without_days_gives_only_headers`
    - `test_code_has_no_values_from_the_data`
    - `test_the_same_data_in_december_follow_winter_time`
    - `test_figures_do_not_depend_on_the_identifiers`
  - Para saber que pueden fallar se aplicaron siete roturas en copias temporales, fuera del
    repositorio: filas en el orden de un conjunto, un inbox sin días que da error, hora fija
    UTC+2, solo pedidos que empiezan por `K-`, clientes cortados a cuatro letras, pedidos
    tratados como números y una fecha escrita en el SQL. Cada una hizo fallar el test previsto,
    y cada test falló con alguna.
  - La prueba de los identificadores la pidió el responsable: no estaba en el plan. Cambia
    todos los códigos de pedidos, clientes, pagos y devoluciones de los días 1 a 7, y exige las
    mismas cifras al deshacer el cambio.
  - La primera versión de los tests fallaba por un error suyo, no del pipeline: no contaba con
    que un CSV real puede traer solo la cabecera.
- **Cambios:**
  - Solo tests: `tests/test_end_to_end.py`. El pipeline no se ha tocado.
  - Las siete roturas quedan en la lista de T11 del plan, a petición del responsable, para
    que `mutants.py` las reproduzca.
- **Escenarios:** siguen los 46 en verde, de 46. El plan no anunciaba ninguno nuevo.
- **Terminada porque:** se cumplen los cinco puntos de la Verificación y `acceptance` termina
  con código 0.

### T11. Comprobar que los tests detectan roturas

- **Feedback:**
  - Revisión de la lista: se enseñó antes de escribir el script. El responsable aprobó las 21
    roturas y añadió dos cosas: las de la fase 1 que pasaban los tests antiguos, para comparar,
    y unos controles de calidad que siempre pasan. Una de la fase 1 ya estaba: quedan 26.
  - `mutants.py`: 26 de 26 detectadas a la primera. No ha hecho falta ningún test nuevo.
  - **Antes y después:** en la fase 1, 5 de 10 roturas pasaban todos los tests. Esas cinco se
    detectan ahora.
  - Se comprobó que el script sabe fallar: termina con 1 ante una rotura inofensiva, un texto
    que no existe, un test que no existe y un error que impide ejecutar el test.
- **Cambios:**
  - `docs/specs/KIV-101/mutants.py`. Con test asignado, ejecuta solo ese y exige que falle él.
    Usa varias copias a la vez y tarda alrededor de un minuto.
  - El pipeline y los tests no se han tocado.
- **Escenarios:** siguen los 46 en verde, de 46. El plan no anunciaba ninguno nuevo.
- **Terminada porque:** `mutants.py` termina con 0: la suite pasa sin roturas (529 tests) y se
  detectan todas.

### T12. Documentación

- **Feedback:**
  - Revisión de los tests de `check.py`: se enseñaron antes del código. De los 60, **14
    pasaban ya sin tocar nada**: la salida correcta, los ficheros solo con cabecera, las
    columnas de más y los errores de `daily_sales.csv` y `top_customers.csv` que `check` ya
    detectaba. Solo protegen de retrocesos.
  - Se probaron con una versión provisional del agente, fuera del repositorio, que no es una
    referencia independiente.
  - El responsable decidió que un control de calidad fallido sea un aviso de `check` y no un
    error, como en R17.
- **Cambios:**
  - `kivora/check.py` comprueba las cinco salidas y su formato. Antes, un importe que no era un
    número lo detenía con una excepción, y `NaN` se daba por bueno.
  - Contratos nuevos de `daily_customer_metrics` y `rejected`. Al día `docs/sources.md`,
    `README.md` y `CLAUDE.md`.
  - `docs/analysis.md` y `docs/analysis/mutants.py` avisan de que describen el tag `phase-1`.
    Se comprobó sobre una copia de ese tag: el script funciona allí y da 5 de 10, como entonces.
- **Escenarios:** siguen los 46 en verde, de 46. El plan no anunciaba ninguno nuevo.
- **Terminada porque:** `run`, `test`, `check` y `acceptance` terminan con 0, y se han
  ejecutado todos los comandos documentados menos `deliver`, que solo lanza el responsable.

### T13. Respuestas y cierre

- **Feedback:**
  - Los dos textos se enseñaron antes de guardarlos. El responsable los aprobó sin cambios y
    decidió dónde guardar el aviso.
  - Al contrastar las cifras se vio que la especificación ponía R-1005 como ejemplo de
    descuadre con caja y no lo es: su pedido, cancelado, tampoco cuenta. El agente lo señaló
    y el responsable lo confirmó.
- **Cambios:**
  - Respuesta a Finanzas en [`tickets/KIV-101.md`](tickets/KIV-101.md) y aviso a Dirección
    Comercial en [`tickets/KIV-101-aviso-comercial.md`](tickets/KIV-101-aviso-comercial.md).
  - El "antes" del aviso sale de ejecutar el código del tag `phase-3` sobre los mismos siete
    días. La diferencia se desglosó pedido a pedido y las causas suman el total.
  - El aviso queda **preparado y pendiente de enviar** por el responsable. No hay un cuadro de
    mando real con el que contrastar las cifras de "antes" (nota de la fase 6).
  - Corregida la consecuencia sobre caja en `spec.md`, en su propio commit (`96ea8d5`).
  - Tabla de trazabilidad, en la sección 4. El código y los tests no se han tocado.
- **Escenarios:** siguen los 46 en verde, de 46. El plan no anunciaba ninguno nuevo.
- **Terminada porque:** las cifras de los dos textos coinciden con la salida del pipeline
  (las de "antes", con la del código anterior) y `git status` solo muestra los ficheros de
  la tarea.

### KIV-102 T1. Skill y permisos para KIV-102

- **Feedback:**
  - El skill buscaba siempre el plan de KIV-101, así que no servía para cerrar estas tareas.
  - El primer intento de cambiar su cabecera se bloqueó: había que enviarla completa para que
    se viera entera. Se repitió así.
- **Cambios:**
  - `cerrar-tarea` recibe el ticket y la tarea (`/cerrar-tarea KIV-102 T1`) y busca el plan y
    la especificación de ese ticket.
  - `.claude/settings.json` permite sin preguntar los scripts de `docs/specs/KIV-102/`, como
    ya hacía con los de KIV-101.
- **Escenarios:** siguen los 46 en verde, de 46. El plan no anunciaba ninguno nuevo.
- **Terminada porque:** `tests/test_agent_hooks.py` pasa (122) y T1 se ha cerrado con el
  propio skill, que encontró su sección en el plan de KIV-102.

### KIV-102 T2. Script que reproduce E43 a E54

- **Feedback:**
  - Los escenarios sintéticos (E48 a E54) se habían deducido a mano y ningún script los había
    comprobado. El responsable pidió hacerlo antes de escribir código, y parar si alguno no
    coincidía.
  - Se comparó la salida con `spec.md` línea a línea. La primera vez, E43 y E47 salieron como
    diferentes. Era un fallo del comparador, que no quitaba las comillas invertidas de las
    tablas; las cifras eran iguales. Corregido eso, coinciden los 12.
- **Cambios:**
  - `docs/specs/KIV-102/explore.py`. Toma de una copia propia del script de KIV-101 las reglas
    que no cambian y añade las nuevas. No usa `kivora/` ni `sql/`.
  - La nota de `spec.md` sobre el origen de las cifras cita el script. Ninguna cifra cambia.
- **Escenarios:** siguen los 46 en verde, de 46. El plan no anunciaba ninguno nuevo: los de
  KIV-102 entran en `acceptance` en T4.
- **Terminada porque:** los bloques y tablas de E43 a E54 coinciden con `spec.md`, y el script
  de KIV-101 no se ha tocado.

### KIV-102 T3. Séptimo control

- **Feedback:**
  - Los 27 tests nuevos se enseñaron antes del código, y fallaban los 27 porque faltaba el
    control. Los que comprueban que *no* falla exigen además que exista: si no, habrían pasado
    desde el principio sin probar nada.
  - Con el código pasaron todos a la primera, y no retrocedió ningún otro test.
- **Cambios:**
  - `kivora/ingest.py` anota en `incomplete_refunds` cada devolución a la que le falta un campo
    obligatorio. Hay que hacerlo al cargar: después, un campo ausente y uno a `null` son iguales.
  - `kivora/quality.py`: control `all_refunds_have_required_fields`.
  - Lo que exigía seis controles: `acceptance/harness.py`, E19 y el título de `inbox-quality` en
    `acceptance/kiv_101.py`, y `spec.md` y `explore.py` de KIV-101. Solo se añade el séptimo; las
    cifras y los otros seis quedan igual.
- **Escenarios:** siguen los 46 en verde, de 46. E19 comprueba ahora siete controles.
- **Terminada porque:** pasan los 616 tests, `acceptance` da 46 de 46, y `run` y `check` terminan
  con 0 y sin avisos sin haber tocado `check.py`. Las devoluciones de los días 8 a 10 se siguen
  rechazando: leerlas es T5.

### KIV-102 T4. Oráculo de KIV-102

- **Feedback:**
  - Las pruebas del oráculo pasaron a la primera, porque se escribieron junto a él. Lo que
    demuestra que sabe fallar son las propias pruebas: al cambiar un dígito de cualquier cifra
    falla su escenario, y al usar el script de KIV-101, que solo lee `amount`, fallan los 10 que
    dependen del formato nuevo.
  - Con el pipeline actual, `acceptance` sale con 1 y el detalle de cada fallo es el previsto:
    devoluciones nuevas rechazadas con `invalid_amount`.
- **Cambios:**
  - `acceptance/kiv_102.py`, con E43 a E54, y `acceptance/__main__.py`, que ejecuta los dos
    tickets. `tasks.py acceptance` lo usa.
  - `tests/test_acceptance_kiv_102.py`. Reutiliza dos funciones de `tests/test_acceptance.py`,
    que se han separado sin cambiar ninguna comprobación.
  - `mutants.py` de KIV-101 deja fuera también ese fichero, porque no ejecuta el pipeline.
    Siguen detectándose 26 de 26 roturas.
- **Escenarios:** de 46 a 48 en verde, de 58 (nuevos: E46 y E49, los que anunciaba el plan).
- **Terminada porque:** nacen en verde solo los dos previstos, los 46 de KIV-101 no retroceden y
  pasan los 657 tests. `acceptance` completa tarda unos 12 segundos; el hook admite 300.

### KIV-102 T5. Leer los dos formatos

- **Feedback:**
  - Los 37 tests nuevos se enseñaron antes del código. Fallaban 27. Los otros 10 ya pasaban,
    porque les basta con leer `amount` o no traen ningún importe: solo protegen de retrocesos.
  - Con el código pasaron todos a la primera. El resultado se enseñó antes del commit.
- **Cambios:**
  - `kivora/ingest.py` carga también `refund_amount`, tal como llega.
  - `kivora/refunds.py` usa `refund_amount` si trae valor y, si no, `amount`. Ni `null` ni `""`
    son un valor.
  - En `tests/test_end_to_end.py`, los días 1 a 7 reescritos al formato nuevo, enteros o
    mezclados con el antiguo, dan los cinco ficheros idénticos.
- **Escenarios:** de 48 a 57 en verde, de 58 (nuevos: E43, E44, E45, E47, E48, E51, E52, E53 y
  E54, los que anunciaba el plan). Queda E50, de T6.
- **Terminada porque:** pasan los 694 tests, las cifras de los días 1 a 10 son las de E43
  (1576.04 devueltos, 41 devoluciones aceptadas y 5 rechazadas) y siguen detectándose las 26
  roturas de KIV-101. Hasta T6, si los dos importes se contradicen gana `refund_amount` sin
  avisar; ningún dato recibido tiene ese caso.

### KIV-102 T6. `amount_conflict`

- **Feedback:**
  - Los 43 tests nuevos se enseñaron antes del código. Fallaban 33; los otros 10 solo protegen
    de retrocesos, como ver un conflicto donde no lo hay.
  - Al enseñarlos se vio una consecuencia de Q2: con dos importes distintos y un pedido que no
    existe, el motivo es `amount_conflict` y no `order_not_found`. El responsable la aceptó y
    pidió dejarla escrita en la especificación.
  - Con el código pasaron todos a la primera. El resultado se enseñó antes del commit.
- **Cambios:**
  - `kivora/values.py`: `same_amount` compara dos importes como números exactos y, si alguno no
    lo es, como texto.
  - `kivora/refunds.py`: motivo `amount_conflict`, entre `invalid_date` e `invalid_amount`.
  - El motivo nuevo en R15 de KIV-101 y en `docs/data-contracts/rejected.md`.
- **Escenarios:** de 57 a 58 en verde, de 58 (nuevo: E50, el que anunciaba el plan).
- **Terminada porque:** `acceptance` vuelve a salir con 0, pasan los 737 tests, las cifras de los
  días 1 a 10 no cambian respecto a T5 y siguen detectándose las 26 roturas de KIV-101. Ningún
  dato recibido trae dos importes: el motivo solo se ha probado con datos sintéticos.

### KIV-102 T7. Comprobar que los tests detectan roturas

- **Feedback:** 11 de 11 roturas detectadas a la primera, cada una por el test que tiene
  asignado. No ha hecho falta ningún test nuevo.
- **Cambios:** `docs/specs/KIV-102/mutants.py`, con las roturas de la tabla del plan. Reutiliza
  la mecánica del de KIV-101, que no cambia.
- **Escenarios:** 58 de 58 en verde, sin cambios.
- **Terminada porque:** el script termina con 0, el de KIV-101 sigue en 26 de 26 sin ajustar
  ninguna búsqueda y pasan los 737 tests.

### KIV-102 T8. Documentación

- **Feedback:** al repasar los documentos aparecieron tres cosas que el plan no listaba: el
  contrato de `daily_customer_metrics` enumeraba los controles sin el séptimo, `README.md`
  decía que los datos llegan hasta el día 7 y `CLAUDE.md`, que solo el tag `phase-4` exige
  `acceptance`.
- **Cambios:**
  - `docs/sources.md`: los dos formatos, cómo se elige el importe y el control nuevo.
  - `docs/specs/KIV-101/spec.md`: «Fuera de alcance» remite a KIV-102.
  - `README.md` y `CLAUDE.md`: siete controles, especificación y comandos de KIV-102.
  - Este documento: trazabilidad de R25 a R28 y sección 5.
  - Las tres cosas anteriores.
- **Escenarios:** 58 de 58 en verde, sin cambios.
- **Terminada porque:** los comandos citados terminan con 0, los tests de la trazabilidad
  existen y ningún documento vigente habla de seis controles. `docs/STATUS.md` se actualiza en
  T9.

### KIV-102 T9. Respuesta al ticket y cierre

- **Feedback:**
  - Las notas y la respuesta se enseñaron antes del commit. El responsable las aprobó.
  - El agente señaló que la respuesta podía dar a entender que el pipeline ya estaba en marcha.
    El responsable pidió añadir que sigue pendiente del aviso a Dirección Comercial de KIV-101.
- **Cambios:**
  - Notas y respuesta en [`tickets/KIV-102.md`](tickets/KIV-102.md) (commit `2ff8eb0`).
    Contesta a Finanzas: las cifras del 1 al 7 no cambian, y las generadas desde el 8 con el
    código anterior no se deben usar.
  - `docs/STATUS.md` al día. El código y los tests no se han tocado.
- **Escenarios:** 58 de 58 en verde, sin cambios.
- **Terminada porque:** `run`, `test`, `check` y `acceptance` terminan con 0 y sin avisos; las
  cifras de la respuesta coinciden con el pipeline, y los totales, también con `explore.py` de
  KIV-102; `data/reference/` y los días 1 a 7 de `data/inbox/` no cambian desde `phase-4`. La
  sesión la exporta el responsable, y el tag `phase-5` va en ese commit.

## 4. Trazabilidad

Los escenarios están en la [especificación](specs/KIV-101/spec.md#escenarios-de-aceptación) y
los comprueba `uv run python tasks.py acceptance`. De los tests de `tests/` se citan los
principales de cada requisito.

| Requisito | Escenarios | Tests |
| --- | --- | --- |
| R1. Última versión | E3, E6, E13, E21, E35, E36 | `test_sales.py`: `test_repeated_order_counts_once`, `test_last_version_is_used`, `test_impossible_last_version_rejects_the_order` |
| R2. Venta | E4, E6, E12, E21, E23, E32, E34, E37, E38 | `test_sales.py`: `test_split_payments_do_not_duplicate_order`, `test_order_without_a_captured_payment_is_not_a_sale`, `test_unknown_order_status_counts` |
| R3. Importe en euros | E2, E3, E4, E11, E17, E37 | `test_values.py`: `test_conversion_rounds_half_up_to_cents`; `test_daily_sales.py` y `test_metrics.py`: conversión y redondeo antes de sumar |
| R4. Día | E8, E14, E17, E24 | `test_values.py`: `test_day_is_the_one_in_madrid`; `test_end_to_end.py`: `test_the_same_data_in_december_follow_winter_time` |
| R5. País | E9, E10, E17, E29, E30, E33 | `test_sales.py`: `test_missing_country_is_unknown`, `test_last_known_country_is_used_and_the_order_counts_once`, `test_order_of_an_unknown_customer_counts` |
| R6. Devoluciones duplicadas | E7, E18, E31 | `test_refunds.py`: `test_repeated_refund_counts_once`, `test_last_copy_is_used_even_if_it_is_impossible` |
| R7. Pedido válido | E5, E6, E23, E26, E28, E34, E36 | `test_refunds.py`: `test_refund_without_order_is_rejected`, `test_refund_of_a_cancelled_order_is_rejected`, `test_refund_of_an_unpaid_order_is_rejected` |
| R8. Moneda y fecha coherentes | E27 | `test_refunds.py`: `test_refund_in_another_currency_is_rejected`, `test_refund_before_its_order_is_rejected` |
| R9. Límite del pedido | E1, E2, E11, E25 | `test_refunds.py`: `test_several_refunds_of_one_order_all_count`, `test_excess_is_rejected_whole_and_a_later_one_that_fits_is_accepted`, `test_limit_is_exact` |
| R10. Días sin devoluciones | E18, E41 | `test_ingest.py`: `test_day_without_refunds_is_normal` |
| R11. Grano | E1, E8, E9, E18, E21 | `test_metrics.py`: `test_one_row_per_customer_and_day_in_order`, `test_orders_and_refunds_same_day_do_not_multiply` |
| R12. Columnas | E1, E8 | `test_metrics.py`: `test_net_amount_is_gross_minus_refunded`, `test_partial_refund_subtracts_only_its_amount`, `test_last_purchase_is_the_last_one_up_to_that_day` |
| R13. Contenido de `rejected.csv` | E2, E5, E6, E7, E12, E13, E15, E26, E28, E32, E34, E36 | `test_rejected.py`: `test_normal_business_is_not_rejected`, `test_real_data_first_week` |
| R14. Columnas de `rejected.csv` | E5, E15, E28 | `test_values.py`: `test_amount_is_shown_with_two_decimals_or_as_it_came`; `test_rejected.py`: `test_an_impossible_amount_with_a_comma_does_not_break_the_file` |
| R15. Motivos | E15, E32, E33 | `test_refunds.py`: `test_only_the_first_reason_is_given`; `test_sales.py`: `test_order_with_a_data_problem_is_rejected_once` |
| R16. Controles | E19, E22 | `test_quality.py`: un test que hace fallar cada control, y `test_report_has_the_format_of_the_ticket` |
| R17. Un control fallido no detiene | E22, E42 | `test_quality.py`: `test_a_failed_check_does_not_stop_the_pipeline` |
| R18. `daily_sales` | E16, E17 | `test_daily_sales.py`; `test_pipeline.py`: `test_daily_sales_matches_the_contract_for_the_initial_days` |
| R19. `top_customers` | E20 | `test_top_customers.py`: `test_ties_are_ordered_by_customer_id`, `test_amounts_are_compared_in_eur` |
| R20. Registros imposibles | E28 | `test_values.py`: `test_impossible_amount_is_none`, `test_impossible_date_is_none`; `test_refunds.py`: `test_null_refund_amount_is_rejected` |
| R21. Mismo resultado | E15, E39 | `test_end_to_end.py`: `test_the_result_does_not_depend_on_the_hash_seed`; `test_rejected.py`: `test_rows_are_ordered_by_their_columns` |
| R22. Entrada intacta | E40 | `test_ingest.py`: `test_input_is_not_modified` |
| R23. Datos generales | E24 | `test_end_to_end.py`: `test_code_has_no_values_from_the_data`, `test_figures_do_not_depend_on_the_identifiers` |
| R24. Ficheros ilegibles | E22, E23 | `test_ingest.py`: `test_unreadable_file_gives_no_rows_and_the_rest_is_loaded`; `test_quality.py`: `test_damaged_and_missing_files_are_reported` |

[KIV-102](specs/KIV-102/spec.md#escenarios-de-aceptación) añade R25 a R28 y amplía cuatro
requisitos anteriores:

| Requisito | Escenarios | Tests |
| --- | --- | --- |
| R25. Dos formatos | E43 a E46, E48 | `test_ingest.py`: `test_both_amount_fields_keep_their_original_text`; `test_refunds.py`: `test_one_file_can_mix_both_formats`, `test_both_formats_share_the_limit_of_the_order`; `test_end_to_end.py`: `test_the_format_of_the_refunds_does_not_change_the_result` |
| R26. Los dos campos a la vez | E49, E50, E51, E54 | `test_values.py`: `test_same_amount_even_if_written_differently`; `test_refunds.py`: `test_a_field_without_a_value_does_not_count`, `test_equal_amounts_count_once` |
| R27. Motivo del cliente | E45, E48 | `test_refunds.py`: `test_new_format_is_accepted_whatever_the_reason`, `test_rejected_new_refund_shows_its_amount_and_not_the_reason_of_the_shop` |
| R28. Campos obligatorios | E47, E51, E52, E54 | `test_quality.py`: `test_a_missing_field_is_detected`, `test_a_renamed_amount_is_detected`, `test_a_field_without_a_value_is_not_missing` |
| R6, entre formatos | E53 | `test_refunds.py`: `test_last_copy_is_used_whatever_its_format`, `test_conflict_in_an_old_copy_does_not_matter` |
| R14 y R15, `amount_conflict` | E44, E50 | `test_refunds.py`: `test_different_amounts_are_a_conflict_and_the_new_one_is_shown`, `test_conflict_goes_after_the_date_and_before_the_rest` |
| R16, séptimo control | E19, E47, E52 | `test_quality.py`: `test_every_copy_received_is_counted`, `test_refunds_of_an_unreadable_file_are_not_counted` |

Los siete casos que pide el enunciado, con la rotura que detecta cada test, están en el
[plan](specs/KIV-101/plan.md#tests-que-pide-el-enunciado).

## 5. Cambio de esquema

Desde el 8 de septiembre, `refunds.json` trae el importe en `refund_amount` en lugar de
`amount`, y un campo nuevo, `reason`.

### Cómo se analizó el impacto

Antes de tocar el código, con el del tag `phase-4` y los datos de la entrega 2. El detalle está
en [`impact.md`](specs/KIV-102/impact.md).

1. **Qué cambia en los datos:** qué campos trae cada devolución, si algún fichero mezcla los
   formatos y si algún `refund_id` llega en los dos.
2. **Qué hace el pipeline con ellos:** no falla. Lee el importe como nulo y rechaza las 15
   devoluciones nuevas con `invalid_amount`.
3. **Cuánto cuesta:** se compararon sus cifras con un cálculo independiente que lee los dos
   formatos.
4. **Qué partes se tocan** y qué decisiones no resuelve el ticket.

| Días 1 a 10 | Con el código de `phase-4` | Con KIV-102 |
| --- | ---: | ---: |
| Devuelto (EUR) | 1264.19 | 1576.04 |
| Neto (EUR) | 23808.22 | 23496.37 |
| Devoluciones aceptadas | 28 | 41 |
| Devoluciones rechazadas | 18 | 5 |

Las cifras del 1 al 7 de septiembre no cambian, y tampoco `daily_sales` ni `top_customers`.

### Qué se aprendió

- **Lo grave no era el campo, sino el silencio.** Faltaban 311.85 € con código de salida 0, los
  seis controles, los 589 tests y los 46 resultados de `acceptance` en verde. Cada pieza hacía
  lo previsto: una devolución rechazada estaba justificada, fuera cual fuera el motivo. Por eso
  hay un séptimo control, que avisa si falta un campo obligatorio.
- **Que el resto de campos coincida no basta.** A los CSV se les exigen las columnas; a
  `refunds.json` no se le exigía nada.
- **El análisis se equivocó en una previsión.** Decía que `kivora/refunds.py` no cambiaría si la
  carga unificaba el importe. Al decidir rechazar las devoluciones con dos importes distintos,
  la elección pasó a `refunds.py`, y la carga guarda los dos campos como llegan.
- **El ticket dejaba sin resolver los casos dudosos:** los dos campos a la vez, un campo vacío o
  una copia en cada formato. Ninguno aparece en los datos recibidos. Se decidieron en la
  especificación, antes del código.
- **El control tiene un límite.** Avisa del próximo cambio de nombre, pero no lo corrige, y no
  ve un campo que llegue siempre a `null`.

## 6. Revisión

El detalle, hallazgo a hallazgo, está en [`review.md`](review.md).

**Cómo se hizo.** El subagente `revisor`, que solo puede leer y no vio la sesión que escribió el
código, contrastó el proyecto con las especificaciones. La sesión principal comprobó cada hallazgo y
propuso qué hacer, y el responsable decidió. La segunda ronda revisó solo los cambios de la primera.

| | Ronda 1: todo el proyecto | Ronda 2: los cambios |
| --- | ---: | ---: |
| Hallazgos | 19 | 12 |
| Gravedad alta / media / baja | 6 / 7 / 6 | 4 / 4 / 4 |
| Corregidos | 15 | 9 |
| Corregidos en parte | 0 | 1 |
| Documentados, sin corregir | 4 | 2 |

No hubo hallazgos críticos y ninguno se rechazó: todos eran ciertos.

**Lo más importante:**
- **Ventas perdidas o mal leídas sin aviso.** Una coma decimal sin comillas (`10,50`) contaba como
  10.00. El primer arreglo no cubría los CSV con columnas extra, y lo encontró la segunda ronda.
  Ahora el fichero se descarta con un aviso.
- **Entradas que detenían el pipeline:** un carácter Unicode inválido en `refunds.json` y un
  `fx_rates.csv` con BOM.
- **Puertas que se podían saltar sin querer,** como `git -C . commit`.
- **Tres regresiones en los hooks,** causadas por los arreglos de la primera ronda.

**Qué cambió el responsable.** Estos cambios partieron del segundo asistente y los decidió el
responsable. En la primera ronda: añadir un aviso para los CSV que no acaban en salto de línea,
corregir la moneda repetida y contrastar con el contrato el redondeo de `rejected.csv`. El agente
proponía solo documentar los tres casos. En la segunda: no endurecer más los hooks, que son una
barrera contra errores y no seguridad completa, y confiar en los permisos para el `.env`.

**Resultado.** Las cifras de los datos recibidos no cambian. La suite pasó de 737 a 866 tests,
`acceptance` sigue en 58 de 58 y se detectan las 37 roturas de `mutants.py`.

**Límites.** El revisor usa el mismo modelo que escribió el código y no revisó el historial de Git ni
las sesiones. Los cambios de la segunda ronda no han pasado por otra revisión independiente. Además,
los tres avisos nuevos solo salen por pantalla: ningún control de `quality_report.json` los recoge.

## 7. Qué harías distinto

**1. Activar siempre el modo plan al empezar.** En la fase 1 abrí una primera sesión sin plan mode,
pero la descarté y empecé otra antes de que el agente hiciera nada; la sesión exportada es la
segunda. La fase 2 también la empecé sin plan mode. No se rompió nada, pero fue suerte. La próxima
vez lo activaría siempre al empezar, para ver el plan antes de que el agente toque nada.

**2. Cortar antes las sesiones.** Dejé que el contexto llegara al 76 % y al 89 %. La próxima vez
cortaría hacia el 60 %, al terminar cada bloque, con `STATUS.md` y una sesión nueva.

**3. Lanzar antes el revisor.** El revisor llegó tarde: los huecos de los hooks venían de la fase 3,
y la segunda ronda encontró regresiones de los arreglos. Lo lanzaría al terminar cada fase con
código y también después de los arreglos.

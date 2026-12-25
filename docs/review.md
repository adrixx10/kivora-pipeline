# Revisión del trabajo (fase 6)

_2026-12-25. Dos rondas: el proyecto completo (commit `624d282`) y, después, solo los cambios que
salieron de la primera (de `27d0717` a `a02ed07`)._

## Cómo se hizo

1. **Revisión.** El subagente [`revisor`](../.claude/agents/revisor.md), que solo puede leer y no
   vio la sesión que escribió el código, contrastó el código, el SQL, los tests, `acceptance`, los
   hooks y la documentación con las especificaciones de KIV-101 y KIV-102. Dio 19 hallazgos,
   ninguno crítico.
2. **Comprobación.** La sesión principal reprodujo en carpetas temporales los que se podían
   ejecutar. El 8, el 9 y el 19 se comprobaron leyendo; el 10 y el 18, con la
   [documentación de permisos](https://code.claude.com/docs/en/permissions) de Claude Code.
3. **Decisión.** El agente propuso qué hacer con cada uno y decidió el responsable, que cambió
   cuatro propuestas (1, 16, 17 y la comprobación previa del 10 y el 18). Los cambios del 1, el 16 y
   el 17, y no endurecer más los hooks en la segunda ronda, partieron de un segundo asistente
   (Claude, en el chat) y los decidió el responsable.
4. **Aplicación.** Un commit por hallazgo. Cada cambio de comportamiento tiene un test que falló
   antes de cambiar el código.
5. **Segunda ronda.** El mismo subagente, otra vez sin contexto, revisó esos cambios con el diff y
   la indicación de no dar por bueno este documento. Dio 12 hallazgos, ninguno crítico, que se
   comprobaron, decidieron y aplicaron igual.
6. **Cierre.** No hay tercera ronda completa, por decisión del responsable. Solo se comprobó
   `guard.py`, donde aparecieron las regresiones.

## Ronda 1: el proyecto completo

Los 19 los encontró el subagente `revisor`; la gravedad es la suya. «Documentar» significa que el
hallazgo es cierto, pero el comportamiento se mantiene y queda escrito. La segunda ronda encontró
problemas en cómo se aplicaron el 2, el 5, el 7, el 8, el 11, el 12, el 13 y el 14.

### Pipeline

| # | Encontrado por | Gravedad | Hallazgo | Decisión | Motivo | Commit |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | `revisor` | Alta | Un CSV cortado dentro del último importe (`125.50` queda en `12`) se usa sin aviso | Aceptado: aviso, sin descartar el fichero | Los 30 CSV recibidos acaban en salto de línea, así que su falta es una señal. Descartarlo perdería un día entero si estuviera completo. El responsable añadió el aviso a la propuesta, que era solo documentarlo | `3cfe8cc` |
| 2 | `revisor` | Alta | Una fila con campos de más se acepta: `10,50` cuenta como 10.00 | Aceptado: fichero ilegible, con aviso | Los valores quedan desplazados. Es lo que ya se hacía con las filas cortas (R24) | `6881a56` |
| 3 | `revisor` | Alta, muy improbable | Un carácter Unicode inválido en `refunds.json` detiene el pipeline | Aceptado: se guarda escapado | R20: un registro malo no impide entregar los demás | `7af1ac6` |
| 12 | `revisor` | Media | Un CSV UTF-8 con BOM se da por ilegible | Aceptado: se lee sin el BOM | Es UTF-8 y tiene sus columnas: R24 no lo hace ilegible | `3cc035d` |
| 13 | `revisor` | Media | Una sola fila corta descarta el CSV entero, y la spec no dice si manda R20 o R24 | Documentar (P24) | No se sabe qué campo falta, así que ningún valor de la fila es fiable. El aviso y el control lo señalan | `64d7dba` |
| 14 | `revisor` | Baja | Cualquier subcarpeta de `--inbox` cuenta como un día | Documentar (P25) | Ignorar una carpeta mal nombrada ocultaría sus ventas | `5021e52` |
| 15 | `revisor` | Baja | Una fecha sin zona horaria se rechaza, y la spec no lo decía | Documentar (P26) | Suponer una zona podría cambiar el día de la venta | `86dfde3` |
| 16 | `revisor` | Baja | Con una moneda repetida en `fx_rates.csv`, pedidos y devoluciones usan tipos distintos | Aceptado: las dos usan la última fila, y hay un aviso si los tipos difieren | Con tipos distintos el neto no cuadra. El agente propuso documentarlo; el responsable pidió arreglarlo y eligió entre tres opciones | `167b0be` |
| 17 | `revisor` | Baja | `rejected.csv` redondea los importes con más de dos decimales | Aceptado: se muestran como llegaron | El contrato pide el «importe original». El agente propuso documentarlo; el responsable pidió contrastarlo con el contrato | `d91c473` |

### Hooks y permisos

| # | Encontrado por | Gravedad | Hallazgo | Decisión | Motivo | Commit |
| --- | --- | --- | --- | --- | --- | --- |
| 4 | `revisor` | Alta | `git tag phase-6 && git tag -l` evita la puerta de tag | Aceptado | La puerta es lo que garantiza que una fase se cierra en verde | `c2bf522` |
| 5 | `revisor` | Alta | `git -C . commit` y similares evitan las protecciones de Git | Aceptado | Es una forma normal de escribir la orden, no un intento de saltársela | `49810d6` |
| 6 | `revisor` | Alta | `--out=data/inbox` no se bloquea | Aceptado, también con las abreviaturas que admite `argparse` | Escribiría en la carpeta de entrada sin preguntar | `8796ec9` |
| 7 | `revisor` | Media | No se detectan `&>`, `1>`, `cd data/inbox && rm` ni `cp` sobre el código | Aceptado, también si el `cd` es de una orden anterior | Son órdenes habituales, no ofuscadas | `5a88b1a` |
| 8 | `revisor` | Media | La puerta de commit prueba la carpeta de trabajo, no lo que entra en el commit | Documentar | Probar el índice exigiría montar una copia en cada commit | `fcd26c3` |
| 9 | `revisor` | Media | Un cambio solo en los hooks o en `explore.py` no ejecuta los tests | Aceptado: vigila todo lo que usan los tests | Un commit podía dejar la suite en rojo sin que nada avisara | `f7510d3` |
| 10 | `revisor` | Media | No hay reglas `ask` para PowerShell | Aceptado, tras comprobarlo | PowerShell tiene su propia sintaxis de reglas. La documentación no dice que use las de `Bash(...)`, así que no se da por hecho | `648e2b2`, `ebbf921` |
| 11 | `revisor` | Media | El hook no bloquea `cat .env` | Aceptado: regla 6 nueva | La documentación dice que el permiso `Read` puede cubrir `cat`, pero no menciona `Get-Content` | `f13ce9a` |
| 18 | `revisor` | Baja | El permiso de `git tag -l` puede no tener efecto | Aceptado, tras comprobarlo: se quita | `ask` se evalúa antes que `allow`, aunque la regla sea menos específica. Listar tags sigue preguntando | `863bb47`, `ebbf921` |

### Documentación

| # | Encontrado por | Gravedad | Hallazgo | Decisión | Motivo | Commit |
| --- | --- | --- | --- | --- | --- | --- |
| 19 | `revisor` | Baja | `docs/report.md` da como actuales las cifras de tests de la fase 3 | Aceptado | Contradecía otras partes del mismo documento | `89862e7` |

Ningún hallazgo se rechazó: todos eran ciertos. En cuatro (8, 13, 14 y 15) se mantuvo el
comportamiento; el 14 cambió en la segunda ronda.

## Ronda 2: los cambios de la primera

| # | Encontrado por | Gravedad | Hallazgo | Decisión | Motivo | Commit |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | `revisor` | Alta | Si un CSV trae una columna extra, una fila corta se acepta desplazada: la venta desaparece sin aviso | Aceptado: fichero ilegible | Es la regla de P18 y P24, que solo se aplicaba a las columnas que se usan | `fa18c4a` |
| 2 | `revisor` | Alta | Aún se puede leer `.env` con `Select-String -Path`, `echo "$(cat .env)"` o `grep -rn x .` | Documentar | El responsable decidió no añadir más reglas al hook (ver abajo). `settings.json` ya prohíbe `Read` sobre `.env` | `d784a90` |
| 3 | `revisor` | Alta | **Regresión:** `X=1 git checkout -- data/inbox` dejó de bloquearse | Aceptado | La introdujo el arreglo 5 de la primera ronda | `52043d0` |
| 4 | `revisor` | Alta | **Regresión:** `cp a /tmp/b 2>/dev/null` se bloquea sin motivo. Y con esa redirección, una copia hacia el código pasa | Aceptado | La introdujo el arreglo 7 | `49ff74a` |
| 5 | `revisor` | Media | **Regresión:** el `cd` de un paréntesis sigue contando fuera de él. Con `cd "$VARIABLE"` se dejan de vigilar las rutas relativas | Aceptado el paréntesis; documentar la variable | La introdujo el arreglo 7. El valor de una variable no se puede saber leyendo la orden | `1b726cd`, `d784a90` |
| 6 | `revisor` | Media | El hook no bloquea Grep con `glob=".env"` | Documentar | `Read(/.env)` es la regla que Claude Code aplica también a Grep, sin garantizarlo. Una regla `Grep(/.env)` se acepta, pero no hace nada: no se añade | `d784a90` |
| 7 | `revisor` | Media | P25 decía que una carpeta mal nombrada no cambia las cifras, y sí las cambia: `2026-9-08` va después de `2026-09-10` | Aceptado: se usa, con un aviso | Descartarla perdería sus ventas. Lo eligió el responsable entre tres opciones | `5da1928` |
| 8 | `revisor` | Media | P24 cita un test de una fila corta en mitad del fichero que no existía | Aceptado: se añade | El código ya era correcto. Se comprobó que el test falla con un lector que solo mira la última fila | `4bebf07` |
| 9 | `revisor` | Baja | `fx_rates.csv` con BOM detiene el pipeline | Aceptado: se lee sin él | Ya pasaba antes, pero es la misma regla (P21) | `9e63828` |
| 10 | `revisor` | Baja | `explore.py` no aplica las reglas nuevas de lectura | Aceptado | Es la referencia independiente: tiene que seguir la especificación | `33219b0` |
| 11 | `revisor` | Baja | La memoria dice que `cerrar-tarea` detecta un commit parcial, y no es así | Aceptado: se corrige el texto | El skill no lo comprueba | `7e7b710` |
| 12 | `revisor` | Baja | «Qué cambia en los resultados» estaba incompleto | Aceptado: se completa | Faltaban la moneda repetida, el redondeo y el Unicode inválido | El de esta tabla |

## Por qué paramos de endurecer los hooks

Es una decisión del responsable, no una tarea pendiente. La primera ronda cerró seis huecos de los
hooks; esos arreglos abrieron tres regresiones, y el revisor siguió encontrando formas de leer
`.env`. **Cada parche abría otro hueco.** Un hook que busca patrones en una orden de shell siempre
tendrá otra forma de escribirla, y cuanto más largo es, más fácil es romper el trabajo normal.

Los hooks son **una barrera contra errores, no seguridad completa**. En esta ronda solo se
corrigieron las regresiones. Lo que queda sin cubrir está en
[`report.md`](report.md#qué-no-cubren).

**Comprobación de `guard.py`.** Se comparó con el de la fase 5 en 15.120 órdenes generadas
(prefijos, órdenes, rutas y redirecciones):
- No se ha perdido ninguna protección. Dejan de bloquearse 80 órdenes, todas `tee` hacia `output/` o
  temporales con una redirección: antes se bloqueaban por error.
- Se bloquean 715 más: `cp` y `mv` hacia el proyecto o las fuentes, y `git -C` sobre las fuentes.
- De las órdenes reales del registro, las 115 que se conservan enteras siguen permitidas.

## Qué cambia en los resultados

Con los datos recibidos, nada: los 58 escenarios dan las mismas cifras y no sale ningún aviso. Con
otros datos:

- un CSV con alguna fila con campos de más o de menos se descarta, en lugar de dar cifras
  incorrectas, también si trae columnas extra;
- un fichero con BOM se lee, en lugar de descartarse; `fx_rates.csv` con BOM ya no detiene el
  pipeline;
- un carácter Unicode inválido en `refunds.json` ya no detiene el pipeline;
- si `fx_rates.csv` repite una moneda, los pedidos se convierten con la última fila, igual que las
  devoluciones: sus cifras en euros cambian;
- `rejected.csv` muestra sin redondear los importes con más de dos decimales;
- hay tres avisos nuevos al ejecutar: CSV sin salto de línea final, moneda con varios tipos y
  carpeta que no es una fecha. **Ningún control de `quality_report.json` los recoge**: hay que
  mirar la salida del programa.

## Comprobación final

| Orden | Resultado |
| --- | --- |
| `uv run python tasks.py run` | Código 0, sin avisos |
| `uv run python tasks.py test` | 866 en verde (737 antes de la revisión, 842 tras la primera ronda) |
| `uv run python tasks.py check` | Sin avisos |
| `uv run python tasks.py acceptance` | 46 de 46 y 12 de 12 |
| `mutants.py` de KIV-101 y KIV-102 | 26 de 26 y 11 de 11 roturas detectadas |

`mutants.py` falló en la primera ronda: los tests nuevos leen `settings.json` y su copia temporal
no lo incluía. Se corrigió en `ebbf921`.

## Qué no cubre

- El revisor usa el mismo modelo que escribió el código y puede compartir sus puntos ciegos.
- No revisó el historial de Git ni las sesiones exportadas.
- El efecto de las reglas de PowerShell no se ha probado en vivo; solo que existen y que coinciden
  con las de Bash.
- Tampoco se ha probado en vivo si el permiso `Read` impide que Grep lea `.env`.
- Los cambios de la segunda ronda no han pasado por otra revisión independiente. `guard.py` lo
  comprobó la misma sesión que lo escribió.

# Revisión del trabajo (fase 6)

_2026-12-25. Revisado el commit `624d282`._

## Cómo se hizo

1. **Revisión.** El subagente [`revisor`](../.claude/agents/revisor.md), que solo puede leer y no
   vio la sesión que escribió el código, contrastó el código, el SQL, los tests, `acceptance`, los
   hooks y la documentación con las especificaciones de KIV-101 y KIV-102. Dio 19 hallazgos,
   ninguno crítico.
2. **Comprobación.** La sesión principal reprodujo en carpetas temporales los que se podían
   ejecutar. El 8, el 9 y el 19 se comprobaron leyendo; el 10 y el 18, con la
   [documentación de permisos](https://code.claude.com/docs/en/permissions) de Claude Code.
3. **Decisión.** El agente propuso qué hacer con cada uno y decidió el responsable, que cambió
   cuatro propuestas (1, 16, 17 y la comprobación previa del 10 y el 18).
4. **Aplicación.** Un commit por hallazgo. Cada cambio de comportamiento tiene un test que falló
   antes de cambiar el código.

## Hallazgos

Los 19 los encontró el subagente `revisor`; la gravedad es la suya. «Documentar» significa que el
hallazgo es cierto, pero el comportamiento se mantiene y queda escrito.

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
comportamiento.

## Qué cambia en los resultados

Con los datos recibidos, nada: los 58 escenarios dan las mismas cifras y no sale ningún aviso. Con
otros datos:

- un fichero con campos de más se descarta, en lugar de dar cifras incorrectas;
- un fichero con BOM se lee, en lugar de descartarse;
- hay dos avisos nuevos al ejecutar: CSV sin salto de línea final y moneda con varios tipos.
  **Ningún control de `quality_report.json` los recoge**: hay que mirar la salida del programa.

## Comprobación final

| Orden | Resultado |
| --- | --- |
| `uv run python tasks.py run` | Código 0, sin avisos |
| `uv run python tasks.py test` | 842 en verde (737 antes de la revisión) |
| `uv run python tasks.py check` | Sin avisos |
| `uv run python tasks.py acceptance` | 46 de 46 y 12 de 12 |
| `mutants.py` de KIV-101 y KIV-102 | 26 de 26 y 11 de 11 roturas detectadas |

`mutants.py` falló en la primera pasada: los tests nuevos leen `settings.json` y su copia temporal
no lo incluía. Se corrigió en `ebbf921`.

## Qué no cubre

- El revisor usa el mismo modelo que escribió el código y puede compartir sus puntos ciegos.
- No revisó el historial de Git ni las sesiones exportadas.
- El efecto de las reglas de PowerShell no se ha probado en vivo; solo que existen y que coinciden
  con las de Bash.
- Los cambios de esta fase no han pasado por una segunda revisión independiente.

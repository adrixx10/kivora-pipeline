# Kivora pipeline

Pipeline diario de ventas de una tienda online. Carga los CSV de `data/inbox/`
en SQLite, los transforma con el SQL de `sql/` y escribe `daily_sales.csv` y
`top_customers.csv` en `output/`.

**Al empezar una sesión, lee [`docs/STATUS.md`](docs/STATUS.md); al terminar,
actualízalo.**

**Antes de tocar el pipeline, lee [`docs/analysis.md`](docs/analysis.md)**: cómo
funciona hoy, en qué incumple el contrato y qué no cubren los tests.

## Comandos

```bash
uv sync                         # instala el entorno
uv run python tasks.py run      # data/inbox/ -> output/
uv run python tasks.py test     # tests (pytest)
uv run python tasks.py check    # ficheros y columnas de output/, no las cifras
```

Así lanza el pipeline el equipo de Plataforma (valores por defecto):

```bash
uv run python -m kivora --inbox data/inbox --reference data/reference --out output
```

Evidencias del análisis; no modifican el repositorio:

```bash
uv run python docs/analysis/latent_cases.py         # casos sintéticos frente al contrato
uv run python docs/analysis/contract_reference.py   # cifras del contrato, días 1 a 3
uv run python docs/analysis/mutants.py              # qué roturas detectan los tests
```

## Dónde está cada cosa

- `kivora/`: carga, orquestación y exportación. `sql/`: transformaciones.
- `docs/sources.md`: formato de las fuentes. `docs/data-contracts/`: qué debe
  cumplir cada salida. `docs/tickets/`: peticiones.
- `assignment.md`: fases, entregables y sus rutas.

## No se toca

- `data/inbox/`, `data/reference/` y `deliveries/`: los problemas de los datos
  se resuelven en el pipeline.
- La interfaz de Plataforma: ni los nombres de las tres opciones ni sus valores
  por defecto.

## Reglas de trabajo

- Las entregas se reciben solo con `uv run python tasks.py deliver N`, en orden,
  y lo recibido va en un commit propio. No uses datos de `deliveries/` antes.
- Commits pequeños, con un solo propósito. Los que hace el agente conservan su
  línea `Co-Authored-By`.
- No se suben secretos ni configuración personal (`.env`,
  `.claude/settings.local.json`).
- No se reescribe la historia de Git: nada de `amend`, `rebase` ni `push --force`.
- Al cerrar cada fase, un tag `phase-N` en su último commit.
- Si un test contradice el contrato, no lo adaptes en silencio: decide y
  justifícalo.
- Los ficheros se editan solo con Edit/Write, para que el responsable vea el diff.
  Nada de Python en línea, `sed -i` ni redirecciones que escriban en el repositorio.
- Cada tarea del plan se cierra con el skill `cerrar-tarea` y un commit propio.

## Configuración del agente

`.claude/settings.json` fija los permisos y los hooks; el porqué está en
[`docs/report.md`](docs/report.md#2-configuración-del-agente).

- `guard.py` bloquea leer `deliveries/`, modificar las fuentes, lanzar entregas,
  editar desde el shell y reescribir la historia. Si te bloquea, no lo rodees:
  usa la alternativa que indica el motivo o pregunta.
- `gate.py` exige tests en verde y que ningún escenario de `acceptance` retroceda al
  hacer commit y al parar; el tag `phase-4` exige `acceptance` en verde. Guarda su
  estado en `.claude/state/` (no versionado).
- Las entregas las recibe el responsable con `! uv run python tasks.py deliver N`.

## Cuándo está terminado

- `run`, `test` y `check` terminan sin errores.
- Las cifras están contrastadas con el contrato: los tests en verde no bastan.
- Cada cambio de comportamiento tiene un test que falla con el código anterior.
- La documentación afectada está actualizada y `git status` no muestra cambios
  inesperados.

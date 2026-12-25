![Desarrollo asistido por agentes. Máster Big Data y Data Engineering](docs/images/banner-readme.png)

# Kivora · pipeline de ventas

> **Práctica final del módulo Desarrollo asistido por agentes.** El enunciado
> está en [`assignment.md`](assignment.md): léelo antes de empezar.

**Kivora** es una tienda online de moda y complementos con clientes en
España y en el resto de Europa, Reino Unido y Estados Unidos. Cada día, la
tienda deja en `data/inbox/` una carpeta con los pedidos, clientes, pagos y
devoluciones del día.

El **equipo de datos** transforma esas carpetas en tablas de negocio, que el
pipeline escribe en `output/`:

- `daily_sales`: ventas por día y país, para el cuadro de mando de
  Dirección Comercial. Su contrato está en
  [`docs/data-contracts/daily_sales.md`](docs/data-contracts/daily_sales.md).
- `top_customers`: los diez clientes que más han comprado.
- `daily_customer_metrics`: compras, devoluciones e importe neto por cliente y
  día, para Finanzas
  ([contrato](docs/data-contracts/daily_customer_metrics.md)).
- `rejected`: los pedidos y devoluciones que no se han podido usar, y por qué
  ([contrato](docs/data-contracts/rejected.md)).

También escribe `quality_report.json`, con siete controles de calidad. Un
control fallido no detiene el pipeline: hay que mirar el informe. Tres avisos
solo salen por pantalla
([cuáles](docs/tickets/KIV-102.md#actualización-tras-la-revisión-final)): guarda
también la salida del programa.

El equipo trabaja con agentes de código. La herramienta principal es
**Claude Code**.

## Estado actual

El pipeline procesa los datos que hay en `data/inbox/` (del 1 al 10 de
septiembre de 2026). El detalle está en [`docs/STATUS.md`](docs/STATUS.md), y
los tickets, en `docs/tickets/`:

- [KIV-100](docs/tickets/KIV-100.md): incorporación al pipeline.
- [KIV-101](docs/tickets/KIV-101.md): devoluciones y métricas diarias por
  cliente. Sigue esta [especificación](docs/specs/KIV-101/spec.md).
- [KIV-102](docs/tickets/KIV-102.md): nuevo formato de `refunds.json`, que convive
  con el anterior. Su [especificación](docs/specs/KIV-102/spec.md) recoge solo lo
  que cambia.

**Todavía no se debe poner en marcha:** falta enviar el
[aviso a Dirección Comercial](docs/tickets/KIV-101-aviso-comercial.md), que ya
está preparado, porque cambian las cifras de su cuadro de mando.

La tienda envía nuevas entregas de datos con su ticket. **Las dos que hay ya
están recibidas,** no hace falta volver a lanzarlas:

- entrega 1: días 4 a 7 y el ticket KIV-101;
- entrega 2: días 8 a 10 y el ticket KIV-102.

Cada una se recibe una sola vez y en orden, con `uv run python tasks.py deliver N`.
Los ficheros nuevos de `data/inbox/` y `docs/tickets/` se incorporan al
repositorio con un commit propio.

## Preparar el entorno

Se necesitan [uv](https://docs.astral.sh/uv/), Git y Claude Code. `uv`
descarga Python 3.12 si no está instalado.

```bash
uv sync
uv run python tasks.py setup
uv run python tasks.py run
uv run python tasks.py test
```

En Windows, macOS y Linux las órdenes son las mismas. Si prefieres activar
el entorno virtual (`.venv\Scripts\Activate.ps1` en PowerShell,
`source .venv/bin/activate` en macOS y Linux), puedes omitir `uv run`.

## Tareas

| Orden | Qué hace |
| --- | --- |
| `python tasks.py setup` | Comprueba la versión de Python y las dependencias |
| `python tasks.py run` | Ejecuta el pipeline sobre `data/inbox/` y escribe `output/` |
| `python tasks.py test` | Ejecuta los tests |
| `python tasks.py check` | Comprueba los ficheros, las columnas y el formato de `output/`, no las cifras |
| `python tasks.py acceptance` | Comprueba los escenarios de las especificaciones de KIV-101 y KIV-102, con sus cifras |
| `python tasks.py deliver N` | Recibe la entrega `N` de la tienda |
| `python tasks.py reset` | Borra `output/` |

Para comprobar que los tests detectan código roto (alrededor de un minuto cada
una; no modifican el repositorio):

```bash
uv run python docs/specs/KIV-101/mutants.py
uv run python docs/specs/KIV-102/mutants.py
```

## Trabajar con el agente

1. **Empezar.** Abre Claude Code en la raíz y pregunta «¿En qué punto estamos?».
   Lee [`CLAUDE.md`](CLAUDE.md), con las reglas, y
   [`docs/STATUS.md`](docs/STATUS.md), con lo que queda.
2. **Especificar antes de programar.** Cada ticket tiene su especificación y su
   plan en `docs/specs/`. El agente propone y el responsable decide. Conviene
   empezar en modo plan.
3. **Implementar por tareas.** Primero se revisan los tests y después se escribe
   el código. `/cerrar-tarea KIV-NNN Tn` hace las comprobaciones, registra la
   tarea y propone su commit.
4. **Revisar.** El subagente `revisor`, que solo puede leer, contrasta el
   proyecto con las especificaciones. Los hallazgos y las decisiones están en
   [`docs/review.md`](docs/review.md).
5. **Terminar.** Actualiza `docs/STATUS.md` antes de cerrar la sesión.

**Qué hace solo el responsable:** recibir las entregas, con
`! uv run python tasks.py deliver N`, y confirmar cada commit, tag y push.

**Protecciones.** Los permisos y hooks de `.claude/` evitan errores comunes, como
modificar los datos de entrada o hacer un commit con tests que han dejado de
pasar. No son seguridad completa: [qué no cubren](docs/report.md#qué-no-cubren).

**Con otra herramienta,** empieza por [`AGENTS.md`](AGENTS.md): allí esas
protecciones no se aplican.

## Interfaz de ejecución

El equipo de Plataforma lanza el pipeline así, y esta interfaz **no se
puede cambiar**:

```bash
uv run python -m kivora --inbox data/inbox --reference data/reference --out output
```

Las tres opciones tienen esos valores por defecto.

## Estructura

```text
kivora-pipeline/
├── kivora/                 código del pipeline
│   ├── __main__.py         punto de entrada (python -m kivora)
│   ├── ingest.py           carga las fuentes en SQLite sin limpiarlas
│   ├── values.py           fechas, importes y conversión a euros
│   ├── refunds.py          decide qué devoluciones se aceptan
│   ├── quality.py          controles de calidad (quality_report.json)
│   ├── pipeline.py         orquesta la carga, el SQL y la exportación
│   └── check.py            comprueba ficheros, columnas y formato de output/
├── sql/                    transformaciones en SQL (SQLite)
├── tests/                  tests (pytest)
├── acceptance/             escenarios de las especificaciones
├── data/
│   ├── inbox/              entregas de la tienda: no se modifican nunca
│   └── reference/          tablas de referencia (tipos de cambio)
├── deliveries/             entregas futuras, para python tasks.py deliver
├── docs/
│   ├── STATUS.md           en qué punto está el proyecto
│   ├── sources.md          formato de cada fuente
│   ├── data-contracts/     qué garantiza cada tabla de salida
│   ├── specs/              especificación y plan de cada ticket
│   ├── analysis.md         análisis del código de la fase 1
│   ├── report.md           memoria del proyecto
│   ├── review.md           hallazgos de la revisión y decisiones
│   ├── sessions/           sesiones exportadas del agente
│   └── tickets/            peticiones de negocio
├── .claude/                permisos, hooks, skill y subagente de Claude Code
├── CLAUDE.md               instrucciones del proyecto para el agente
├── AGENTS.md               qué cambia con otras herramientas
├── assignment.md           enunciado de la práctica
└── tasks.py                lanzador de tareas
```

Solo se usa la biblioteca estándar de Python (SQLite incluido), más
`tzdata` para las zonas horarias en Windows y `pytest` para los tests.

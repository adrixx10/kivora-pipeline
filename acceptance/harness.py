"""Mecánica del oráculo: preparar entradas, ejecutar el pipeline y comparar salidas.

No contiene cifras: las esperadas están en el módulo de cada ticket (kiv_101.py). El
pipeline se ejecuta como lo hace Plataforma y siempre sobre copias temporales, así que un
error suyo no puede modificar data/inbox/.
"""

import csv
import hashlib
import json
import os
import shutil
import subprocess
import sys
from collections import Counter, defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INBOX = ROOT / "data" / "inbox"
REFERENCE = ROOT / "data" / "reference"
TIMEOUT = 60  # segundos por ejecución
MAX_DETAILS = 10

METRICS, REJECTED = "daily_customer_metrics.csv", "rejected.csv"
DAILY, TOP, QUALITY = "daily_sales.csv", "top_customers.csv", "quality_report.json"
OUTPUTS = (METRICS, REJECTED, QUALITY, DAILY, TOP)
HEADERS = {
    METRICS: "metric_date,customer_id,country,orders_count,gross_amount,refunded_amount,"
             "net_amount,refunds_count,last_purchase_date",
    REJECTED: "source,record_id,reason,day,amount,currency",
    DAILY: "sales_date,country,orders_count,gross_amount",
    TOP: "customer_id,orders_count,gross_amount",
}
CHECKS = ("net_equals_gross_minus_refunded", "refunds_within_order_amount",
          "one_row_per_customer_and_day", "gross_matches_daily_sales",
          "all_refunds_used_or_rejected", "all_input_files_readable",
          "all_refunds_have_required_fields")
INPUT_COLUMNS = {
    "orders": ["order_id", "customer_id", "created_at", "updated_at", "status", "currency",
               "total_amount"],
    "customers": ["customer_id", "name", "country", "signup_date"],
    "payments": ["payment_id", "order_id", "paid_at", "method", "status", "amount"],
}


class Failed(Exception):
    """Una comprobación no se cumple. Cada argumento es una línea de detalle."""


def lines(text):
    """Las líneas de un bloque esperado, sin sangrado."""
    return [line.strip() for line in (text or "").strip().splitlines()]


# --- Ejecución --------------------------------------------------------------

def run_pipeline(inbox, out):
    """Ejecuta el pipeline con la interfaz de Plataforma: (código, stdout y stderr)."""
    process = subprocess.run(
        [sys.executable, "-m", "kivora", "--inbox", str(inbox), "--reference", str(REFERENCE),
         "--out", str(out)],
        cwd=ROOT, env={**os.environ, "PYTHONUTF8": "1"}, timeout=TIMEOUT,
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    return process.returncode, process.stdout + process.stderr


@dataclass(frozen=True)
class Execution:
    code: int
    output: str
    out: Path

    def require_ok(self):
        if self.code != 0:
            raise Failed(f"código de salida {self.code}", *self.output.strip().splitlines()[-3:])

    def require_warning(self, name):
        if name not in self.output.replace("\\", "/"):
            raise Failed(f"la salida del programa no nombra {name}")

    def content(self, name):
        path = self.out / name
        if not path.is_file():
            raise Failed(f"falta {name}")
        return path.read_bytes()

    def rows(self, name):
        """Filas de un CSV, como listas de texto. Exige la cabecera de la especificación."""
        rows = list(csv.reader(self.content(name).decode("utf-8").splitlines()))
        header = ",".join(rows[0]) if rows else "(vacío)"
        if header != HEADERS[name]:
            raise Failed(f"{name}: cabecera {header}")
        return rows[1:]

    def checks(self):
        """Controles de quality_report.json. Exige el formato y los nombres de R16."""
        try:
            report = json.loads(self.content(QUALITY).decode("utf-8"))
        except ValueError as error:
            raise Failed(f"{QUALITY}: no es JSON ({error})") from None
        checks = report.get("checks") if isinstance(report, dict) else None
        if not isinstance(checks, list) or not all(
                isinstance(c, dict) and set(c) == {"name", "passed", "failed_records"}
                and type(c["passed"]) is bool and type(c["failed_records"]) is int
                for c in checks):
            raise Failed(f"{QUALITY}: no sigue el formato del ticket")
        if (names := [c["name"] for c in checks]) != list(CHECKS):
            raise Failed(f"{QUALITY}: controles {', '.join(map(str, names)) or '(ninguno)'}")
        return checks


def snapshot(folder):
    """Nombre y hash de cada fichero de una carpeta."""
    return {path.relative_to(folder).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(folder.rglob("*")) if path.is_file()}


class Workspace:
    """Entradas temporales y sus ejecuciones. Cada una se ejecuta una sola vez."""

    def __init__(self, folder, execute=run_pipeline, source=INBOX):
        self.folder, self.execute, self.source = Path(folder), execute, Path(source)
        self.results, self.before = {}, {}

    def inbox(self, name):
        return self.folder / name / "inbox"

    def run(self, name, prepare, out="out"):
        """Prepara la entrada `name` si no existe y la ejecuta. Recuerda también el error."""
        key = (name, out)
        if key not in self.results:
            try:
                if name not in self.before:
                    prepare(self.inbox(name))
                    self.before[name] = snapshot(self.inbox(name))
                target = self.folder / name / out
                self.results[key] = Execution(*self.execute(self.inbox(name), target), target)
            except Exception as error:
                self.results[key] = error
        if isinstance(self.results[key], Exception):
            raise self.results[key]
        return self.results[key]

    def copy(self, name, days=None, change=None, out="out"):
        """Ejecuta sobre una copia de `days` (todos, si no se indican), tras `change(inbox)`."""
        def prepare(inbox):
            for day in days or sorted(p.name for p in self.source.iterdir() if p.is_dir()):
                shutil.copytree(self.source / day, inbox / day)
            if change:
                change(inbox)
        return self.run(name, prepare, out)

    def synthetic(self, name, records):
        """Ejecuta sobre un inbox con `records`: {fuente: [(carpeta, registro)]}."""
        return self.run(name, lambda inbox: write_inbox(inbox, records))


def write_inbox(inbox, records):
    """Una carpeta por día, con los tres CSV aunque estén vacíos: si faltan son ilegibles."""
    for day in sorted({day for source in records.values() for day, _ in source}):
        (inbox / day).mkdir(parents=True)
        for source, columns in INPUT_COLUMNS.items():
            with open(inbox / day / f"{source}.csv", "w", encoding="utf-8", newline="") as fh:
                writer = csv.DictWriter(fh, columns, lineterminator="\n")
                writer.writeheader()
                writer.writerows(row for folder, row in records[source] if folder == day)
        refunds = [row for folder, row in records["refunds"] if folder == day]
        if refunds:
            (inbox / day / "refunds.json").write_text(json.dumps(refunds, indent=2),
                                                      encoding="utf-8")


# --- Comparación ------------------------------------------------------------

def compare(name, expected, actual, ordered=True):
    if expected == actual or (not ordered and Counter(expected) == Counter(actual)):
        return
    missing, extra = Counter(expected) - Counter(actual), Counter(actual) - Counter(expected)
    raise Failed(*(f"{name}, falta: {line}" for line in missing.elements()),
                 *(f"{name}, sobra: {line}" for line in extra.elements()),
                 *([] if missing or extra else [f"{name}: mismas filas en otro orden"]))


def total(rows, column):
    return sum((Decimal(row[column]) for row in rows), Decimal(0))


def metric_totals(rows):
    """Totales de daily_customer_metrics, con los nombres de las tablas de la spec."""
    return {
        "Filas": len(rows),
        "Filas sin compras": sum(int(row[3]) == 0 for row in rows),
        "Filas con neto negativo": sum(Decimal(row[6]) < 0 for row in rows),
        "Suma de orders_count": total(rows, 3),
        "Suma de gross_amount": total(rows, 4),
        "Suma de refunded_amount": total(rows, 5),
        "Suma de net_amount": total(rows, 6),
        "Suma de refunds_count": total(rows, 7),
    }


def daily_totals(rows):
    """Ventas y bruto de daily_sales por día, y el total."""
    days = defaultdict(list)
    for row in rows:
        days[row[0]].append(row)
    return [f"{day},{total(group, 2)},{total(group, 3)}"
            for day, group in [*sorted(days.items()), ("Total", rows)]]


@dataclass(frozen=True)
class Scenario:
    """Un escenario y lo que se espera de él. Un campo a None no se comprueba.

    Los bloques de texto son las líneas de la especificación. Un bloque vacío ("")
    significa que se esperan cero filas.
    """

    id: str
    title: str
    run: Callable                       # Workspace -> Execution
    metrics: str | None = None
    customers: dict | None = None       # {cliente: días}; None: el fichero entero
    rejected: str | None = None
    rejected_ids: tuple | None = None   # None: el fichero entero
    daily: str | None = None            # filas concretas, por día y país
    daily_totals: str | None = None
    daily_rows: int | None = None
    totals: str | None = None           # "nombre,valor", de metric_totals
    checks: str | None = None           # los siete controles
    failing: str | None = None          # solo los que fallan: el resto tiene que pasar
    top: str | None = None
    changes: str | None = None          # lo compara `extra`
    warns: str | None = None            # fichero que debe nombrar el aviso
    extra: Callable | None = None       # (Scenario, Workspace, Execution): lanza Failed

    def comparisons(self, workspace, execution):
        """Las comprobaciones de este escenario, sin ejecutarlas."""
        if self.warns is not None:
            yield lambda: execution.require_warning(self.warns)
        if self.metrics is not None:
            yield lambda: self._metrics(execution)
        if self.rejected is not None:
            yield lambda: self._rejected(execution)
        if self.daily is not None:
            yield lambda: self._daily(execution)
        if self.daily_totals is not None:
            yield lambda: compare("totales", lines(self.daily_totals),
                                  daily_totals(execution.rows(DAILY)))
        if self.daily_rows is not None:
            yield lambda: compare("filas", [str(self.daily_rows)],
                                  [str(len(execution.rows(DAILY)))])
        if self.totals is not None:
            yield lambda: self._totals(execution)
        if self.checks is not None or self.failing is not None:
            yield lambda: self._checks(execution)
        if self.top is not None:
            yield lambda: compare("top", lines(self.top),
                                  [",".join(row) for row in execution.rows(TOP)])
        if self.extra is not None:
            yield lambda: self.extra(self, workspace, execution)

    def _metrics(self, execution):
        rows, whole = execution.rows(METRICS), self.customers is None
        compare("metrics", lines(self.metrics),
                [",".join(row) for row in rows
                 if whole or row[0] in self.customers.get(row[1], ())], ordered=whole)

    def _rejected(self, execution):
        rows, whole = execution.rows(REJECTED), self.rejected_ids is None
        compare("rejected", lines(self.rejected),
                [",".join(row) for row in rows if whole or row[1] in self.rejected_ids],
                ordered=whole)

    def _daily(self, execution):
        expected = lines(self.daily)
        keys = {tuple(line.split(",")[:2]) for line in expected}
        compare("daily_sales", expected,
                [",".join(row) for row in execution.rows(DAILY) if tuple(row[:2]) in keys])

    def _totals(self, execution):
        expected = lines(self.totals)
        actual = metric_totals(execution.rows(METRICS))
        names = [line.split(",")[0] for line in expected]
        compare("totales", expected, [f"{name},{actual.get(name)}" for name in names])

    def _checks(self, execution):
        if self.checks is not None:
            expected = [json.loads(line) for line in lines(self.checks)]
        else:
            failing = {c["name"]: c for c in map(json.loads, lines(self.failing))}
            expected = [failing.get(name, {"name": name, "passed": True, "failed_records": 0})
                        for name in CHECKS]
        compare("control", [json.dumps(c, sort_keys=True) for c in expected],
                [json.dumps(c, sort_keys=True) for c in execution.checks()])


# --- Evaluación e impresión --------------------------------------------------

def problems(function):
    """Detalles del fallo de una comprobación; lista vacía si se cumple.

    Cualquier excepción es un fallo de esa comprobación: las demás siguen.
    """
    try:
        function()
    except Failed as failure:
        return [str(line) for line in failure.args]
    except Exception as error:
        return [f"{type(error).__name__}: {error}"]
    return []


def evaluate(scenario, workspace):
    """Todos los problemas de un escenario, sin repetir. Vacío si pasa."""
    found = []

    def run():
        execution = scenario.run(workspace)
        execution.require_ok()
        for comparison in scenario.comparisons(workspace, execution):
            found.extend(problems(comparison))

    failure = problems(run)
    return list(dict.fromkeys(failure + found))


def report(name, title, details):
    """Imprime el resultado. El detalle va tras `|`: gate.py solo lee PASS y FAIL."""
    print(f"{'FAIL' if details else 'PASS'} {name} {title}", flush=True)
    detail_lines = [line for detail in details for line in detail.splitlines()]
    for line in detail_lines[:MAX_DETAILS]:
        print(f"     | {line}")
    if len(detail_lines) > MAX_DETAILS:
        print(f"     | … y {len(detail_lines) - MAX_DETAILS} más")
    return not details

"""¿Detectan los tests el código roto? (KIV-101, tarea T11)

    uv run python docs/specs/KIV-101/mutants.py

Copia el proyecto a carpetas temporales, aplica una rotura en cada una y ejecuta allí los
tests con pytest. El repositorio no se modifica.

- Primero, la suite completa sin roturas: si no pasa, lo demás no significa nada.
- Si la rotura tiene un test asignado, se ejecuta solo ese y tiene que fallar él. Si no,
  se ejecutan los tests del pipeline hasta el primero que falle.
- Solo cuenta un test que falla. Si no llega a ejecutarse, o si no se encuentra el texto
  que debe cambiar, es un error de este script y no una detección.

Termina con 0 solo si la suite pasa y se detectan todas las roturas. Las marcadas con
"fase 1" son las que pasaban los tests antiguos (docs/analysis.md, sección 4).
"""

import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[3]
COPIED = ["kivora", "sql", "tests", "acceptance", "data/inbox", "data/reference",
          "docs/specs", ".claude/hooks", ".claude/settings.json", "tasks.py", "pyproject.toml"]
# No ejecutan el pipeline: prueban los hooks y el propio oráculo.
NOT_PIPELINE = {"test_agent_hooks.py", "test_acceptance.py", "test_acceptance_kiv_102.py"}
WORKERS = max(2, min(6, (os.cpu_count() or 2) // 2))
TIMEOUT = 300  # segundos por ejecución de pytest

PIPELINE, VALUES = "kivora/pipeline.py", "kivora/values.py"
REFUNDS, QUALITY = "kivora/refunds.py", "kivora/quality.py"
STAGING, DAILY = "sql/staging.sql", "sql/daily_sales.sql"
TOP, METRICS = "sql/top_customers.sql", "sql/daily_customer_metrics.sql"


class Mutant(NamedTuple):
    title: str
    changes: list  # [(fichero, texto original, texto que lo sustituye)]
    test: str = ""  # "fichero::test" que debe fallar; vacío, cualquiera del pipeline
    phase_1: bool = False  # pasaba los tests de la fase 1


MUTANTS = [
    # Los casos que pide el enunciado (tabla de plan.md).
    Mutant("No elegir la última versión del pedido",
           [(STAGING, "WHERE CASE WHEN undated THEN by_arrival ELSE by_update END = 1",
             "WHERE 1")],
           "test_sales.py::test_repeated_order_counts_once"),
    Mutant("No deduplicar por refund_id",
           [(REFUNDS, "last[refund_id] = ", "last[refund_id, len(last)] = ")],
           "test_refunds.py::test_repeated_refund_counts_once"),
    Mutant("Dejar el país vacío",
           [(STAGING, "COALESCE(c.country, 'UNKNOWN')", "COALESCE(c.country, '')")],
           "test_sales.py::test_missing_country_is_unknown"),
    Mutant("Importe nulo como cero válido",
           [(REFUNDS, "if parse_amount(amount, allow_zero=False) is None:",
             "if parse_amount(amount or '0', allow_zero=True) is None:"),
            (REFUNDS, "value = parse_amount(amount, allow_zero=False)",
             "value = parse_amount(amount or '0', allow_zero=True)")],
           "test_refunds.py::test_null_refund_amount_is_rejected"),
    Mutant("Restar el importe del pedido entero",
           [(REFUNDS, "to_cents(amount, rates[currency])",
             "to_cents(order_amount, rates[currency])")],
           "test_metrics.py::test_partial_refund_subtracts_only_its_amount"),
    Mutant("Solo la primera devolución de cada pedido",
           [(REFUNDS, "if used[order_id] + value >",
             "if order_id in used or used[order_id] + value >")],
           "test_refunds.py::test_several_refunds_of_one_order_all_count"),
    Mutant("Descartar sin informar la devolución sin pedido",
           [(REFUNDS, "        if reason:\n",
             "        if reason == 'order_not_found':\n            continue\n"
             "        if reason:\n")],
           "test_refunds.py::test_refund_without_order_is_rejected"),
    Mutant("Sumar lo devuelto en vez de restarlo",
           [(METRICS, "SUM(gross) - SUM(refunded)", "SUM(gross) + SUM(refunded)")],
           "test_metrics.py::test_net_amount_is_gross_minus_refunded"),
    Mutant("Unir con pagos sin EXISTS",
           [(STAGING, "LEFT JOIN customer_countries c ON c.customer_id = o.customer_id",
             "LEFT JOIN customer_countries c ON c.customer_id = o.customer_id\n"
             "JOIN raw_payments p ON p.order_id = o.order_id AND p.status = 'captured'")],
           "test_sales.py::test_split_payments_do_not_duplicate_order"),
    Mutant("Unir pedidos y devoluciones antes de agregar",
           [(METRICS, "    FROM sales\n    GROUP BY sale_day, customer_id",
             "    FROM (SELECT s.* FROM sales s LEFT JOIN accepted_refunds r\n"
             "          ON r.customer_id = s.customer_id AND r.refund_day = s.sale_day)\n"
             "    GROUP BY sale_day, customer_id")],
           "test_metrics.py::test_orders_and_refunds_same_day_do_not_multiply"),

    # Otras del plan: basta con que falle algún test.
    Mutant("Fecha en UTC",
           [(VALUES, 'MADRID = ZoneInfo("Europe/Madrid")', "MADRID = timezone.utc")]),
    Mutant("Sin conversión de moneda",
           [(VALUES, "amount * Decimal(rate) * 100", "amount * 100")]),
    Mutant("Exceso comparado en EUR",
           [(REFUNDS, "value = parse_amount(amount, allow_zero=False)",
             "value = to_cents(amount, rates[currency])"),
            (REFUNDS, "> Decimal(order_amount):",
             "> to_cents(order_amount, rates[currency]):")]),
    Mutant("Sin filtro de cancelados",
           [(STAGING, "        WHEN status = 'cancelled' THEN 'order_cancelled'\n", "")],
           phase_1=True),

    # Las demás que pasaban los tests de la fase 1.
    Mutant("Fecha fija 1999-01-01",
           [(DAILY, "sale_day AS sales_date", "'1999-01-01' AS sales_date")], phase_1=True),
    Mutant("País fijo XX", [(DAILY, "    country,\n", "    'XX' AS country,\n")], phase_1=True),
    Mutant("orders_count siempre 1",
           [(DAILY, "COUNT(*) AS orders_count", "1 AS orders_count")], phase_1=True),
    Mutant("top_customers vacía", [(TOP, "LIMIT 10", "LIMIT 0")], phase_1=True),

    # Las de T10: sus tests pasaron desde el principio.
    Mutant("Filas en el orden de un conjunto",
           [(PIPELINE, "writer.writerows(cursor.fetchall())",
             "writer.writerows(set(cursor.fetchall()))")],
           "test_end_to_end.py::test_the_result_does_not_depend_on_the_hash_seed"),
    Mutant("Un inbox sin días da error",
           [(PIPELINE, ' if days else "Sin días."', "")],
           "test_end_to_end.py::test_inbox_without_days_gives_only_headers"),
    Mutant("Hora fija UTC+2",
           [(VALUES, 'MADRID = ZoneInfo("Europe/Madrid")',
             "MADRID = timezone(timedelta(hours=2))")],
           "test_end_to_end.py::test_the_same_data_in_december_follow_winter_time"),
    Mutant("Solo pedidos que empiezan por K-",
           [(STAGING, "WHERE o.problem IS NULL;",
             "WHERE o.problem IS NULL AND o.order_id LIKE 'K-%';")],
           "test_end_to_end.py::test_figures_do_not_depend_on_the_identifiers"),
    Mutant("Clientes cortados a cuatro letras",
           [(TOP, "    customer_id,\n", "    substr(customer_id, 1, 4) AS customer_id,\n")],
           "test_end_to_end.py::test_figures_do_not_depend_on_the_identifiers"),
    Mutant("Pedidos tratados como números",
           [(STAGING, "WHERE p.order_id = o.order_id",
             "WHERE CAST(p.order_id AS INTEGER) = o.order_id")],
           "test_end_to_end.py::test_figures_do_not_depend_on_the_identifiers"),
    Mutant("Una fecha escrita en el SQL",
           [(TOP, "FROM sales\n", "FROM sales WHERE sale_day >= '2026-09-01'\n")],
           "test_end_to_end.py::test_code_has_no_values_from_the_data"),

    # Un control que nunca falla no controla nada.
    Mutant("Controles de calidad que siempre pasan",
           [(QUALITY, '"passed": failed == 0', '"passed": True')],
           "test_quality.py::test_a_failed_check_does_not_stop_the_pipeline"),
]


class BadRun(Exception):
    """El script no ha podido hacer su trabajo: no es una detección."""


def copy_project(project):
    for name in COPIED:
        source, target = ROOT / name, project / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if source.is_dir():
            shutil.copytree(source, target, ignore=shutil.ignore_patterns("__pycache__"))
        else:
            shutil.copy(source, target)


def apply(project, changes):
    for name, old, new in changes:
        path = project / name
        text = path.read_text(encoding="utf-8")
        if text.count(old) != 1:
            raise BadRun(f"{name} ha cambiado: {old!r} aparece {text.count(old)} veces, y no 1")
        path.write_text(text.replace(old, new), encoding="utf-8", newline="\n")


def run_tests(project, *arguments):
    """Devuelve (cuántos pasan, nombres de los que fallan)."""
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "--tb=no", "-rfE", "-p", "no:cacheprovider",
         *arguments],
        cwd=project, env={**os.environ, "PYTHONUTF8": "1"}, timeout=TIMEOUT,
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    errors = re.findall(r"^ERROR (\S+)", result.stdout, re.M)
    # 0: todos pasan; 1: alguno falla; lo demás es que pytest no ha podido ejecutarlos.
    if result.returncode not in (0, 1) or errors:
        last = (result.stdout + result.stderr).strip().splitlines()[-1:]
        raise BadRun(f"pytest no ha podido ejecutar los tests: {' '.join(errors[:1] or last)}")
    passed = re.search(r"(\d+) passed", result.stdout)
    failed = re.findall(r"^FAILED [^:\s]+::(\w+)", result.stdout, re.M)
    return int(passed[1]) if passed else 0, list(dict.fromkeys(failed))


def in_copy(changes, *arguments):
    with tempfile.TemporaryDirectory() as folder:
        project = Path(folder) / "kivora-pipeline"
        copy_project(project)
        apply(project, changes)
        return run_tests(project, *arguments)


def try_mutant(mutant):
    """Devuelve (¿detectada?, línea que se imprime)."""
    if mutant.test:
        arguments = [f"tests/{mutant.test}"]
    else:
        arguments = ["-x", *(f"tests/{path.name}" for path in sorted(ROOT.glob("tests/test_*.py"))
                             if path.name not in NOT_PIPELINE)]
    before = " (fase 1: no detectada)" if mutant.phase_1 else ""
    try:
        _, failed = in_copy(mutant.changes, *arguments)
    except (BadRun, subprocess.TimeoutExpired) as error:
        return False, f"[ERROR] {mutant.title}: {error}"
    if not failed:
        return False, f"[NO DETECTADA] {mutant.title}{before}"
    return True, f"[DETECTADA] {mutant.title}{before}: falla {failed[0]}"


def check_clean(pool):
    """La suite completa, un fichero por proceso. Los más lentos, primero."""
    files = sorted((path.name for path in ROOT.glob("tests/test_*.py")),
                   key=lambda name: (name not in NOT_PIPELINE, name))
    passed, failed = 0, []
    for count, names in pool.map(lambda name: in_copy([], f"tests/{name}"), files):
        passed += count
        failed += names
    if failed or not passed:
        raise BadRun(f"la suite no pasa sin roturas: {', '.join(failed) or 'ningún test'}")
    return passed


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    with ThreadPoolExecutor(WORKERS) as pool:
        try:
            print(f"Código sin roturas: {check_clean(pool)} tests en verde\n", flush=True)
        except (BadRun, subprocess.TimeoutExpired) as error:
            print(f"[ERROR] {error}")
            return 1
        detected = 0
        for found, line in pool.map(try_mutant, MUTANTS):
            detected += found
            print(line, flush=True)
    old = sum(mutant.phase_1 for mutant in MUTANTS)
    print(f"\n{detected} de {len(MUTANTS)} roturas detectadas. "
          f"{old} de ellas pasaban los tests de la fase 1.")
    return 0 if detected == len(MUTANTS) else 1


if __name__ == "__main__":
    sys.exit(main())

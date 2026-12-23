"""¿Detectan los tests el código roto? (KIV-100)

    uv run python docs/analysis/mutants.py

Solo funciona con el código del tag `phase-1`. Para el código actual, usa
docs/specs/KIV-101/mutants.py.

Copia el proyecto a una carpeta temporal, aplica una rotura del SQL cada vez y
ejecuta allí los tests con pytest. El repositorio no se modifica. Una rotura
con "4 passed" es un fallo que los tests no detectan.

Las roturas sustituyen texto del SQL tal como estaba en la fase 1. Si el SQL
cambia y el texto ya no aparece, el script se detiene y lo dice.

Es una demostración, no un test: termina con código 0 aunque haya roturas sin
detectar.
"""

import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
COPIED = ["kivora", "sql", "tests", "data", "pyproject.toml"]

STAGING, DAILY, TOP = "staging.sql", "daily_sales.sql", "top_customers.sql"

# (título, [(fichero de sql/, texto original, texto que lo sustituye), ...])
MUTANTS = [
    ("Sin filtro de cancelados",
     [(DAILY, "WHERE o.status <> 'cancelled'\n", "")]),
    ("Fecha fija 1999-01-01",
     [(STAGING, "substr(created_at, 1, 10)", "'1999-01-01'")]),
    ("País fijo XX",
     [(DAILY, "c.country                     AS country", "'XX' AS country")]),
    ("orders_count siempre 1",
     [(DAILY, "COUNT(*)                      AS orders_count", "1 AS orders_count")]),
    ("top_customers vacía",
     [(TOP, "LIMIT 10", "LIMIT 0")]),
    ("Sin DISTINCT de pedidos",
     [(STAGING, "SELECT DISTINCT\n    order_id", "SELECT\n    order_id")]),
    ("Sin DISTINCT de clientes",
     [(STAGING, "SELECT DISTINCT\n    customer_id", "SELECT\n    customer_id")]),
    ("Sin filtro de pagos cobrados",
     [(DAILY, " AND p.status = 'captured'\n", "")]),
    ("Importe multiplicado por 2",
     [(DAILY, "ROUND(SUM(o.total_amount), 2)", "ROUND(SUM(o.total_amount), 2) * 2")]),
    ("daily_sales vacía",
     [(DAILY, "WHERE o.status", "WHERE 0 AND o.status")]),
]

# No es una rotura: aplica la conversión que pide el contrato. Si un test falla
# aquí, es el test el que contradice el contrato.
CURRENCY_FIX = [
    (DAILY, "SUM(o.total_amount)", "SUM(ROUND(o.total_amount * fx.rate_to_eur, 2))"),
    (DAILY, "WHERE o.status", "JOIN ref_fx_rates fx ON fx.currency = o.currency\nWHERE o.status"),
]


def apply(sql_dir, originals, changes):
    """Restaura el SQL original de la copia y aplica los cambios."""
    texts = dict(originals)
    for name, old, new in changes:
        if texts[name].count(old) != 1:
            sys.exit(f"sql/{name} ha cambiado: no se encuentra una sola vez {old!r}")
        texts[name] = texts[name].replace(old, new)
    for name, text in texts.items():
        (sql_dir / name).write_text(text, encoding="utf-8", newline="\n")


def run_tests(project):
    """Ejecuta pytest en la copia. Devuelve (resumen, tests que fallan, último assert)."""
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"],
        cwd=project, env={**os.environ, "PYTHONUTF8": "1"},
        capture_output=True, text=True, encoding="utf-8")
    lines = result.stdout.strip().splitlines()
    if not lines or not re.search(r"\d+ (passed|failed)", lines[-1]):
        sys.exit(f"pytest no ha podido ejecutarse:\n{result.stdout}{result.stderr}")
    summary = re.sub(r" in [\d.]+s.*", "", lines[-1])  # la duración varía
    failed = re.findall(r"^FAILED \S+::(\w+)", result.stdout, re.M)
    asserts = re.findall(r"^E\s+(assert .*)", result.stdout, re.M)
    return summary, failed, asserts[-1] if asserts else None


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    with tempfile.TemporaryDirectory() as tmp:
        project = Path(tmp) / "kivora-pipeline"
        project.mkdir()
        for name in COPIED:
            source = ROOT / name
            if source.is_dir():
                shutil.copytree(source, project / name,
                                ignore=shutil.ignore_patterns("__pycache__"))
            else:
                shutil.copy(source, project / name)
        sql_dir = project / "sql"
        originals = {name: (sql_dir / name).read_text(encoding="utf-8")
                     for name in (STAGING, DAILY, TOP)}

        print(f"Código sin cambios: {run_tests(project)[0]}\n")

        undetected = 0
        for title, changes in MUTANTS:
            apply(sql_dir, originals, changes)
            summary, failed, _ = run_tests(project)
            undetected += not failed
            print(f"[{'DETECTADA' if failed else 'NO DETECTADA'}] {title}: {summary}")
            for name in failed:
                print(f"    falla {name}")
        print(f"\n{undetected} de {len(MUTANTS)} roturas pasan todos los tests.\n")

        apply(sql_dir, originals, CURRENCY_FIX)
        summary, failed, last_assert = run_tests(project)
        print(f"Moneda corregida según el contrato: {summary}")
        for name in failed:
            print(f"    falla {name}: {last_assert}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

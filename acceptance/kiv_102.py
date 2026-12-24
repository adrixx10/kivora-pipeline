"""Escenarios de aceptación de KIV-102 (docs/specs/KIV-102/spec.md).

    uv run python tasks.py acceptance

Los 12 escenarios, E43 a E54, con las cifras transcritas de la especificación y nunca de la
salida del pipeline: tests/test_acceptance_kiv_102.py comprueba que coinciden. Los reales
usan copias de los días 1 a 10, así que no dependen de entregas posteriores.

Imprime lo mismo que kiv_101.py: `PASS <id>` o `FAIL <id>`, y 0 solo si todo pasa.
"""

import sys
import tempfile

from acceptance.harness import (INBOX, METRICS, Failed, Scenario, Workspace, compare, evaluate,
                                report, run_pipeline)
from acceptance.kiv_101 import WEEK, customer, order, paid

# --- Entradas con datos reales: copias de los días 1 a 10 --------------------

DAYS = [f"2026-09-{n:02}" for n in range(1, 11)]
RENAMED = "2026-09-09/refunds.json"
WEEK_ROWS = 126  # E46: filas hasta el día 7


def ten_days(workspace):
    return workspace.copy("ten-days", DAYS)


def rename_amount(inbox):
    content = (inbox / RENAMED).read_bytes()
    (inbox / RENAMED).write_bytes(content.replace(b'"refund_amount"', b'"importe"'))


def renamed_field(workspace):
    return workspace.copy("renamed", DAYS, rename_amount)


def same_week(_, workspace, after):
    """E46: las filas de los días 1 a 7, sin y con las carpetas posteriores."""
    before = workspace.copy("week", WEEK)
    before.require_ok()
    old, new = ([",".join(row) for row in execution.rows(METRICS) if row[0] <= WEEK[-1]]
                for execution in (before, after))
    if len(old) != WEEK_ROWS:
        raise Failed(f"{len(old)} filas hasta el {WEEK[-1]}, y no {WEEK_ROWS}")
    compare("días 1 a 7", old, new)


# --- Entradas sintéticas -----------------------------------------------------
# Siempre el pedido K1 de C1 (ES), de 10.00 EUR, cobrado, a las 12:00 UTC del 2026-12-15.

def refund(refund_id, folder="2026-12-16", without=(), **fields):
    """Devolución de K1 el día 16. Solo trae los importes que se indiquen en `fields`."""
    row = {"refund_id": refund_id, "order_id": "K1", "refunded_at": "2026-12-16T10:00:00Z",
           "currency": "EUR", **fields}
    return folder, {field: value for field, value in row.items() if field not in without}


def synthetic(id, title, *refunds, metrics, rejected="", failing=""):
    records = {"orders": [order("K1")], "payments": paid([order("K1")]),
               "customers": [customer()], "refunds": list(refunds)}
    return Scenario(id, title, lambda workspace: workspace.synthetic(id, records),
                    metrics="2026-12-15,C1,ES,1,10.00,0.00,10.00,0,2026-12-15\n" + metrics,
                    rejected=rejected, failing=failing)


# --- Escenarios --------------------------------------------------------------

SCENARIOS = [
    Scenario("E43", "Totales con los dos formatos", ten_days, failing="",
             totals="""
                 Filas,186
                 Filas sin compras,22
                 Filas con neto negativo,24
                 Suma de orders_count,213
                 Suma de gross_amount,25072.41
                 Suma de refunded_amount,1576.04
                 Suma de net_amount,23496.37
                 Suma de refunds_count,41
             """),
    Scenario("E44", "rejected.csv completo", ten_days,
             rejected="""
                 refunds,R-1003,order_not_found,2026-09-05,25.00,EUR
                 refunds,R-1005,order_cancelled,2026-09-05,75.00,EUR
                 refunds,R-1009,exceeds_order_amount,2026-09-07,50.00,USD
                 refunds,R-1034,order_not_found,2026-09-09,18.00,EUR
                 refunds,R-1035,exceeds_order_amount,2026-09-09,20.00,EUR
             """),
    Scenario("E45", "Devoluciones del formato nuevo", ten_days,
             customers={"C018": ["2026-09-08"], "C029": ["2026-09-08"], "C015": ["2026-09-09"],
                        "C023": ["2026-09-09"], "C031": ["2026-09-11"]},
             metrics="""
                 2026-09-08,C018,GB,0,0.00,36.86,-36.86,1,2026-09-05
                 2026-09-08,C029,DE,0,0.00,10.00,-10.00,1,2026-09-07
                 2026-09-09,C015,ES,0,0.00,35.00,-35.00,1,2026-09-08
                 2026-09-09,C023,ES,1,118.01,3.58,114.43,1,2026-09-09
                 2026-09-11,C031,ES,0,0.00,9.95,-9.95,1,2026-09-09
             """),
    Scenario("E46", "Los días 1 a 7 no cambian", ten_days, extra=same_week),
    Scenario("E47", "Otro cambio de nombre", renamed_field,
             totals="""
                 Suma de gross_amount,25072.41
                 Suma de refunded_amount,1473.17
                 Suma de net_amount,23599.24
                 Suma de refunds_count,37
             """,
             rejected_ids=("R-1032", "R-1034", "R-1035", "R-1041", "R-1042", "R-1043"),
             rejected="""
                 refunds,R-1032,invalid_amount,2026-09-09,,EUR
                 refunds,R-1034,invalid_amount,2026-09-09,,EUR
                 refunds,R-1035,invalid_amount,2026-09-09,,EUR
                 refunds,R-1041,invalid_amount,2026-09-09,,EUR
                 refunds,R-1042,invalid_amount,2026-09-09,,EUR
                 refunds,R-1043,invalid_amount,2026-09-09,,EUR
             """,
             failing="""
                 {"name": "all_refunds_have_required_fields", "passed": false, "failed_records": 6}
             """),
    synthetic("E48", "Un fichero con los dos formatos",
              refund("R1", amount=2.00), refund("R2", refund_amount=3.00, reason=7),
              metrics="2026-12-16,C1,ES,0,0.00,5.00,-5.00,2,2026-12-15"),
    synthetic("E49", "Los dos campos con el mismo valor",
              refund("R1", amount=4, refund_amount=4.00),
              metrics="2026-12-16,C1,ES,0,0.00,4.00,-4.00,1,2026-12-15"),
    synthetic("E50", "Los dos campos con valores distintos",
              refund("R1", amount=4.00, refund_amount=5.00),
              refund("R2", amount=3.00, refund_amount="abc"),
              metrics="",
              rejected="""
                  refunds,R1,amount_conflict,2026-12-16,5.00,EUR
                  refunds,R2,amount_conflict,2026-12-16,abc,EUR
              """),
    synthetic("E51", "Un campo a null",
              refund("R1", amount=None, refund_amount=4.00),
              refund("R2", amount=3.00, refund_amount=None),
              refund("R3", amount=None, refund_amount=None),
              metrics="2026-12-16,C1,ES,0,0.00,7.00,-7.00,2,2026-12-15",
              rejected="refunds,R3,invalid_amount,2026-12-16,,EUR"),
    synthetic("E52", "Campo ausente frente a campo a null",
              refund("R1"), refund("R2", refund_amount=5.00, without=["currency"]),
              refund("R3", refund_amount=None), refund("R4", refund_amount=4.00),
              metrics="2026-12-16,C1,ES,0,0.00,4.00,-4.00,1,2026-12-15",
              rejected="""
                  refunds,R1,invalid_amount,2026-12-16,,EUR
                  refunds,R2,unknown_currency,2026-12-16,5.00,
                  refunds,R3,invalid_amount,2026-12-16,,EUR
              """,
              failing="""
                  {"name": "all_refunds_have_required_fields", "passed": false, "failed_records": 2}
              """),
    synthetic("E53", "El mismo refund_id en los dos formatos",
              refund("R1", amount=5.00), refund("R2", refund_amount=2.00),
              refund("R1", folder="2026-12-17", refund_amount=7.00),
              refund("R2", folder="2026-12-17", amount=1.00),
              metrics="2026-12-16,C1,ES,0,0.00,8.00,-8.00,2,2026-12-15"),
    synthetic("E54", "Un importe vacío",
              refund("R1", amount="", refund_amount=4.00),
              refund("R2", amount=3.00, refund_amount=""),
              refund("R3", amount="", refund_amount=""),
              metrics="2026-12-16,C1,ES,0,0.00,7.00,-7.00,2,2026-12-15",
              rejected="refunds,R3,invalid_amount,2026-12-16,,EUR"),
]


def main(execute=run_pipeline, source=INBOX):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        workspace = Workspace(folder, execute, source)
        print("Escenarios de docs/specs/KIV-102/spec.md")
        results = [report(s.id, s.title, evaluate(s, workspace)) for s in SCENARIOS]
    print(f"{sum(results)} de {len(results)} en verde")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())

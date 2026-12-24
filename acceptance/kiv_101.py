"""Escenarios de aceptación de KIV-101 (docs/specs/KIV-101/spec.md).

    uv run python tasks.py acceptance

- Parte 1: los 42 escenarios, con las cifras de la especificación. Están transcritas de
  ella, nunca de la salida del pipeline; tests/test_acceptance.py comprueba que coinciden.
- Parte 2: data/inbox/ completo, con los días que haya. Sin cifras: solo comprueba lo que
  no depende de los días.

Imprime `PASS <id>` o `FAIL <id>` por comprobación (lo lee .claude/hooks/gate.py). Sale con
0 si todo pasa y con 1 si algo falla.
"""

import sys
import tempfile

from acceptance.harness import (DAILY, INBOX, METRICS, OUTPUTS, REJECTED, Failed, Scenario,
                                Workspace, compare, evaluate, lines, problems, report,
                                run_pipeline, snapshot, total)

# --- Entradas con datos reales: copias de los días 1 a 7 ---------------------

WEEK = [f"2026-09-0{n}" for n in range(1, 8)]
DAMAGED, ABSENT = "2026-09-05/refunds.json", "2026-09-05/payments.csv"


def week(workspace):
    return workspace.copy("week", WEEK)


def cut_in_half(inbox):
    content = (inbox / DAMAGED).read_bytes()
    (inbox / DAMAGED).write_bytes(content[:len(content) // 2])


def damaged_refunds(workspace):
    return workspace.copy("damaged", WEEK, cut_in_half)


def absent_payments(workspace):
    return workspace.copy("absent", WEEK, lambda inbox: (inbox / ABSENT).unlink())


def days(*numbers):
    return [f"2026-09-0{n}" for n in numbers]


def real(id, title, run=week, **expected):
    return Scenario(id, title, run, **expected)


# --- Entradas sintéticas -----------------------------------------------------
# Por defecto: cliente C1 (ES) y pedido K1, de 10.00 EUR, cobrado, a las 12:00 UTC del
# 2026-12-15. Cada registro va en la carpeta de su fecha, salvo que se indique `folder`.

NOON = "2026-12-15T12:00:00Z"


def order(order_id, amount="10.00", at=NOON, folder=None, **changes):
    return folder or at[:10], {
        "order_id": order_id, "customer_id": "C1", "created_at": at, "updated_at": at,
        "status": "confirmed", "currency": "EUR", "total_amount": amount, **changes}


def payment(order_id, amount="10.00", status="captured", at=NOON, folder=None):
    return folder or at[:10], {
        "payment_id": f"P-{order_id}", "order_id": order_id, "paid_at": at, "method": "card",
        "status": status, "amount": amount}


def customer(country="ES", folder="2026-12-15"):
    return folder, {"customer_id": "C1", "name": "Ana", "country": country,
                    "signup_date": "2025-01-01"}


def refund(refund_id, order_id, at, amount, currency="EUR", folder=None):
    return folder or at[:10], {
        "refund_id": refund_id, "order_id": order_id, "refunded_at": at, "amount": amount,
        "currency": currency}


def paid(orders):
    """Un pago cobrado por pedido, con el importe y la carpeta de su primera versión."""
    first = {}
    for folder, row in orders:
        if row["order_id"]:
            first.setdefault(row["order_id"], (folder, row))
    return [payment(order_id, row["total_amount"], at=row["created_at"], folder=folder)
            for order_id, (folder, row) in first.items()]


def synthetic(id, title, orders, refunds=(), payments=None, customers=None, *, metrics,
              rejected=""):
    records = {"orders": orders, "refunds": list(refunds),
               "payments": paid(orders) if payments is None else payments,
               "customers": customers or [customer()]}
    return Scenario(id, title, lambda workspace: workspace.synthetic(id, records),
                    metrics=metrics, rejected=rejected)


# --- Escenarios que comparan ejecuciones ---------------------------------------

def closed_days(scenario, workspace, after):
    """E21: filas de los días 1 a 4 que cambian al recibir los días 5 a 7."""
    before = workspace.copy("first-days", WEEK[:4])
    before.require_ok()
    old, new = ({",".join(row) for row in execution.rows(METRICS) if row[0] <= WEEK[3]}
                for execution in (before, after))
    compare("cambios", lines(scenario.changes),
            [f"antes:   {line}" for line in old - new]
            + [f"después: {line}" for line in new - old], ordered=False)


def same_outputs(first, second):
    second.require_ok()
    different = [name for name in OUTPUTS if first.content(name) != second.content(name)]
    if different:
        raise Failed(f"ficheros distintos: {', '.join(different)}")


def repeated(_, workspace, first):
    """E39: la misma entrada, con otra carpeta de salida."""
    same_outputs(first, workspace.copy("week", WEEK, out="out-again"))


def inbox_untouched(_, workspace, __):
    """E40: mismos ficheros y contenido que antes de la primera ejecución."""
    before, after = workspace.before["week"], snapshot(workspace.inbox("week"))
    changed = sorted(name for name in before.keys() | after.keys()
                     if before.get(name) != after.get(name))
    if changed:
        raise Failed(f"cambian en --inbox: {', '.join(changed)}")


def empty_list(_, workspace, without_file):
    """E41: un día sin refunds.json, frente al mismo día con una lista vacía."""
    def add_empty(inbox):
        (inbox / "2026-09-01" / "refunds.json").write_text("[]", encoding="utf-8")
    same_outputs(without_file, workspace.copy("empty-list", WEEK, add_empty))


def all_outputs_exist(_, __, execution):
    for name in OUTPUTS:
        execution.content(name)


# --- Parte 1: los escenarios de la especificación -------------------------------

UNREADABLE = '{"name": "all_input_files_readable", "passed": false, "failed_records": 1}'

SCENARIOS = [
    real("E1", "Varias devoluciones de un pedido",
         customers={"C011": days(3, 4, 6)},
         metrics="""
             2026-09-03,C011,ES,2,256.61,0.00,256.61,0,2026-09-03
             2026-09-04,C011,ES,1,49.04,20.00,29.04,1,2026-09-04
             2026-09-06,C011,ES,2,164.64,15.50,149.14,1,2026-09-06
         """),
    real("E2", "Devoluciones que superan el pedido",
         customers={"C022": days(4, 5, 7)},
         metrics="""
             2026-09-04,C022,US,3,325.17,0.00,325.17,0,2026-09-04
             2026-09-05,C022,US,2,85.59,55.20,30.39,1,2026-09-05
             2026-09-07,C022,US,1,56.19,0.00,56.19,0,2026-09-07
         """,
         rejected_ids=("R-1004", "R-1009"),
         rejected="refunds,R-1009,exceeds_order_amount,2026-09-07,50.00,USD"),
    real("E3", "Pedido modificado",
         customers={"C010": days(4)},
         metrics="2026-09-04,C010,ES,2,258.32,0.00,258.32,0,2026-09-04"),
    real("E4", "Pedido con dos pagos cobrados",
         customers={"C018": days(4), "C006": days(6)},
         metrics="""
             2026-09-04,C018,GB,1,245.70,0.00,245.70,0,2026-09-04
             2026-09-06,C006,ES,1,134.50,0.00,134.50,0,2026-09-06
         """),
    real("E5", "Devolución sin pedido",
         rejected_ids=("R-1003",),
         rejected="refunds,R-1003,order_not_found,2026-09-05,25.00,EUR"),
    real("E6", "Pedido cancelado con devolución",
         customers={"C014": days(4, 5)},  # el día 5 no tiene fila
         metrics="2026-09-04,C014,ES,2,244.19,0.00,244.19,0,2026-09-04",
         rejected_ids=("R-1005", "K-10149"),
         rejected="refunds,R-1005,order_cancelled,2026-09-05,75.00,EUR"),
    real("E7", "Devolución repetida",
         customers={"C028": days(5, 6)},  # el día 6 no tiene fila
         metrics="2026-09-05,C028,ES,1,39.21,12.00,27.21,1,2026-09-05",
         rejected_ids=("R-1006",), rejected=""),
    real("E8", "Devolución de madrugada",
         customers={"C020": days(5, 6, 7)},
         metrics="""
             2026-09-05,C020,ES,1,80.00,0.00,80.00,0,2026-09-05
             2026-09-06,C020,ES,1,64.02,0.00,64.02,0,2026-09-06
             2026-09-07,C020,ES,0,0.00,20.00,-20.00,1,2026-09-06
         """),
    real("E9", "Cliente modificado",
         customers={"C005": days(5)},
         metrics="2026-09-05,C005,ES,2,211.93,0.00,211.93,0,2026-09-05"),
    real("E10", "Cliente sin país",
         customers={"C032": days(4, 5, 7)},
         metrics="""
             2026-09-04,C032,UNKNOWN,1,139.44,0.00,139.44,0,2026-09-04
             2026-09-05,C032,UNKNOWN,1,42.00,0.00,42.00,0,2026-09-05
             2026-09-07,C032,UNKNOWN,1,188.72,0.00,188.72,0,2026-09-07
         """),
    real("E11", "Devolución total en otra moneda",
         customers={"C025": days(6, 7)},
         metrics="""
             2026-09-06,C025,GB,2,158.08,43.56,114.52,1,2026-09-06
             2026-09-07,C025,GB,0,0.00,42.59,-42.59,1,2026-09-06
         """),
    real("E12", "Pedido sin cobrar",
         customers={"C024": days(2)},
         metrics="2026-09-02,C024,ES,1,197.51,0.00,197.51,0,2026-09-02",
         rejected_ids=("K-10062",), rejected=""),
    real("E13", "Pedido repetido idéntico",
         customers={"C017": days(6)},
         metrics="2026-09-06,C017,ES,1,23.10,0.00,23.10,0,2026-09-06",
         rejected_ids=("K-10156",), rejected=""),
    real("E14", "Compras de madrugada",
         customers={"C002": days(4, 5), "C027": days(6, 7)},  # C027 no tiene fila el 6
         metrics="""
             2026-09-04,C002,ES,2,405.40,0.00,405.40,0,2026-09-04
             2026-09-05,C002,ES,2,263.75,0.00,263.75,0,2026-09-05
             2026-09-07,C027,ES,3,409.09,0.00,409.09,0,2026-09-07
         """),
    real("E15", "rejected.csv completo",
         rejected="""
             refunds,R-1003,order_not_found,2026-09-05,25.00,EUR
             refunds,R-1005,order_cancelled,2026-09-05,75.00,EUR
             refunds,R-1009,exceeds_order_amount,2026-09-07,50.00,USD
         """),
    real("E16", "Totales de daily_sales",
         daily_rows=35,
         daily_totals="""
             2026-09-01,22,2481.55
             2026-09-02,22,2760.80
             2026-09-03,22,2555.93
             2026-09-04,27,3354.34
             2026-09-05,20,2444.62
             2026-09-06,24,2642.32
             2026-09-07,19,2251.18
             Total,156,18490.74
         """),
    real("E17", "Filas concretas de daily_sales",
         daily="""
             2026-09-01,ES,14,1567.14
             2026-09-01,UNKNOWN,3,314.95
             2026-09-02,ES,11,1378.83
             2026-09-03,GB,1,67.08
         """),
    real("E18", "Totales de daily_customer_metrics",
         totals="""
             Filas,126
             Filas sin compras,11
             Filas con neto negativo,12
             Suma de orders_count,156
             Suma de gross_amount,18490.74
             Suma de refunded_amount,1264.19
             Suma de net_amount,17226.55
             Suma de refunds_count,28
         """),
    real("E19", "Controles de calidad",
         checks="""
             {"name": "net_equals_gross_minus_refunded", "passed": true, "failed_records": 0}
             {"name": "refunds_within_order_amount", "passed": true, "failed_records": 0}
             {"name": "one_row_per_customer_and_day", "passed": true, "failed_records": 0}
             {"name": "gross_matches_daily_sales", "passed": true, "failed_records": 0}
             {"name": "all_refunds_used_or_rejected", "passed": true, "failed_records": 0}
             {"name": "all_input_files_readable", "passed": true, "failed_records": 0}
             {"name": "all_refunds_have_required_fields", "passed": true, "failed_records": 0}
         """),
    real("E20", "top_customers",
         top="""
             C005,11,1540.18
             C027,7,1109.17
             C003,9,1082.40
             C025,7,978.80
             C014,8,905.12
             C004,7,871.88
             C021,5,818.00
             C006,6,817.67
             C002,5,743.10
             C011,7,673.83
         """),
    real("E21", "Cambios en días anteriores",
         extra=closed_days,
         changes="""
             antes:   2026-09-04,C010,ES,2,263.82,0.00,263.82,0,2026-09-04
             después: 2026-09-04,C010,ES,2,258.32,0.00,258.32,0,2026-09-04
             antes:   2026-09-04,C014,ES,3,319.19,0.00,319.19,0,2026-09-04
             después: 2026-09-04,C014,ES,2,244.19,0.00,244.19,0,2026-09-04
         """),
    real("E22", "refunds.json cortado a la mitad", damaged_refunds,
         warns=DAMAGED, failing=UNREADABLE,
         totals="""
             Suma de orders_count,156
             Suma de gross_amount,18490.74
             Suma de refunded_amount,905.91
             Suma de net_amount,17584.83
             Suma de refunds_count,22
         """,
         customers={"C028": days(5), "C022": days(5, 7)},
         metrics="""
             2026-09-05,C028,ES,1,39.21,12.00,27.21,1,2026-09-05
             2026-09-05,C022,US,2,85.59,0.00,85.59,0,2026-09-05
             2026-09-07,C022,US,1,56.19,46.00,10.19,1,2026-09-07
         """,
         rejected=""),
    real("E23", "Falta un payments.csv", absent_payments,
         warns=ABSENT, failing=UNREADABLE,
         totals="""
             Suma de orders_count,137
             Suma de gross_amount,16234.38
             Suma de refunded_amount,1200.63
             Suma de net_amount,15033.75
             Suma de refunds_count,26
         """,
         rejected="""
             refunds,R-1003,order_not_found,2026-09-05,25.00,EUR
             refunds,R-1005,order_cancelled,2026-09-05,75.00,EUR
             refunds,R-1008,order_not_paid,2026-09-06,20.00,EUR
             refunds,R-1009,exceeds_order_amount,2026-09-07,50.00,USD
             refunds,R-1028,order_not_paid,2026-09-06,37.23,GBP
         """),

    synthetic("E24", "Horario de invierno",
              orders=[order("K1", at="2026-12-15T22:30:00Z"),
                      order("K2", at="2026-12-15T23:30:00Z")],
              refunds=[refund("R1", "K1", "2026-12-16T22:30:00Z", 4),
                       refund("R2", "K2", "2026-12-16T23:30:00Z", 3)],
              metrics="""
                  2026-12-15,C1,ES,1,10.00,0.00,10.00,0,2026-12-15
                  2026-12-16,C1,ES,1,10.00,4.00,6.00,1,2026-12-16
                  2026-12-17,C1,ES,0,0.00,3.00,-3.00,1,2026-12-16
              """),
    synthetic("E25", "Devolución que cabe después de un exceso",
              orders=[order("K1")],
              refunds=[refund("R1", "K1", "2026-12-16T10:00:00Z", 6),
                       refund("R2", "K1", "2026-12-16T11:00:00Z", 5),
                       refund("R3", "K1", "2026-12-16T12:00:00Z", 4)],
              metrics="""
                  2026-12-15,C1,ES,1,10.00,0.00,10.00,0,2026-12-15
                  2026-12-16,C1,ES,0,0.00,10.00,-10.00,2,2026-12-15
              """,
              rejected="refunds,R2,exceeds_order_amount,2026-12-16,5.00,EUR"),
    synthetic("E26", "Pedido en moneda desconocida, con devolución",
              orders=[order("K1", "1000", currency="JPY")],
              refunds=[refund("R1", "K1", "2026-12-16T10:00:00Z", 5)],
              metrics="",
              rejected="""
                  orders,K1,unknown_currency,2026-12-15,1000.00,JPY
                  refunds,R1,order_rejected,2026-12-16,5.00,EUR
              """),
    synthetic("E27", "Devolución en otra moneda o anterior al pedido",
              orders=[order("K1")],
              refunds=[refund("R1", "K1", "2026-12-16T10:00:00Z", 5, "USD"),
                       refund("R2", "K1", "2026-12-14T10:00:00Z", 5)],
              metrics="2026-12-15,C1,ES,1,10.00,0.00,10.00,0,2026-12-15",
              rejected="""
                  refunds,R1,currency_mismatch,2026-12-16,5.00,USD
                  refunds,R2,refund_before_order,2026-12-14,5.00,EUR
              """),
    synthetic("E28", "Valores imposibles",
              orders=[order("K1"), order("K2", "")],
              refunds=[refund("R1", "K1", "2026-12-16T10:00:00Z", None),
                       refund("R2", "K1", "2026-12-16T10:00:00Z", -5),
                       refund("R3", "K1", "ayer", 5, folder="2026-12-16"),
                       refund("R4", "K2", "2026-12-16T10:00:00Z", 5)],
              metrics="2026-12-15,C1,ES,1,10.00,0.00,10.00,0,2026-12-15",
              rejected="""
                  orders,K2,invalid_amount,2026-12-15,,EUR
                  refunds,R1,invalid_amount,2026-12-16,,EUR
                  refunds,R2,invalid_amount,2026-12-16,-5,EUR
                  refunds,R3,invalid_date,2026-12-16,5.00,EUR
                  refunds,R4,order_rejected,2026-12-16,5.00,EUR
              """),
    synthetic("E29", "Cliente inexistente",
              orders=[order("K1", customer_id="C9")],
              metrics="2026-12-15,C9,UNKNOWN,1,10.00,0.00,10.00,0,2026-12-15"),
    synthetic("E30", "Cambio de país",
              orders=[order("K1")],
              customers=[customer("ES"), customer("FR", "2026-12-16"),
                         customer("", "2026-12-17")],
              metrics="2026-12-15,C1,FR,1,10.00,0.00,10.00,0,2026-12-15"),
    synthetic("E31", "Mismo refund_id con otro importe",
              orders=[order("K1")],
              refunds=[refund("R1", "K1", "2026-12-16T10:00:00Z", 5),
                       refund("R1", "K1", "2026-12-16T10:00:00Z", 7, folder="2026-12-17")],
              metrics="""
                  2026-12-15,C1,ES,1,10.00,0.00,10.00,0,2026-12-15
                  2026-12-16,C1,ES,0,0.00,7.00,-7.00,1,2026-12-15
              """),
    synthetic("E32", "Importes cero y negativos",
              orders=[order("K1", "0.00"), order("K2"), order("K3", "-10.00")],
              refunds=[refund("R1", "K2", "2026-12-16T10:00:00Z", 0)],
              metrics="2026-12-15,C1,ES,2,10.00,0.00,10.00,0,2026-12-15",
              rejected="""
                  orders,K3,invalid_amount,2026-12-15,-10.00,EUR
                  refunds,R1,invalid_amount,2026-12-16,0,EUR
              """),
    synthetic("E33", "Identificadores ausentes",
              orders=[order("K1", customer_id=""), order("", "20.00")],
              refunds=[refund(None, "K1", "2026-12-16T10:00:00Z", 5)],
              metrics="2026-12-15,UNKNOWN,UNKNOWN,1,10.00,0.00,10.00,0,2026-12-15",
              rejected="""
                  orders,,missing_id,2026-12-15,20.00,EUR
                  refunds,,missing_id,2026-12-16,5.00,EUR
              """),
    synthetic("E34", "Devolución de un pedido no cobrado",
              orders=[order("K1")], payments=[payment("K1", status="failed")],
              refunds=[refund("R1", "K1", "2026-12-16T10:00:00Z", 5)],
              metrics="",
              rejected="refunds,R1,order_not_paid,2026-12-16,5.00,EUR"),
    synthetic("E35", "Empate entre versiones",
              orders=[order("K1"), order("K1", "8.00")],
              metrics="2026-12-15,C1,ES,1,8.00,0.00,8.00,0,2026-12-15"),
    synthetic("E36", "Una versión válida seguida de otra imposible",
              orders=[order("K1"), order("K2"), order("K3"),
                      order("K1", "-8.00", folder="2026-12-16",
                            updated_at="2026-12-16T09:00:00Z"),
                      order("K2", "9.00", folder="2026-12-16", updated_at="ayer")],
              refunds=[refund("R1", "K1", "2026-12-16T10:00:00Z", 5)],
              metrics="2026-12-15,C1,ES,1,10.00,0.00,10.00,0,2026-12-15",
              rejected="""
                  orders,K1,invalid_amount,2026-12-16,-8.00,EUR
                  orders,K2,invalid_date,2026-12-16,9.00,EUR
                  refunds,R1,order_rejected,2026-12-16,5.00,EUR
              """),
    synthetic("E37", "Pedido cobrado en parte",
              orders=[order("K1")], payments=[payment("K1", "4.00")],
              metrics="2026-12-15,C1,ES,1,10.00,0.00,10.00,0,2026-12-15"),
    synthetic("E38", "Estados desconocidos",
              orders=[order("K1", status="on_hold"), order("K2", "20.00"),
                      order("K3", "30.00")],
              payments=[payment("K1"), payment("K2", "20.00", "pending"),
                        payment("K3", "30.00")],
              refunds=[refund("R1", "K1", "2026-12-16T10:00:00Z", 5)],
              metrics="""
                  2026-12-15,C1,ES,2,40.00,0.00,40.00,0,2026-12-15
                  2026-12-16,C1,ES,0,0.00,5.00,-5.00,1,2026-12-15
              """),

    real("E39", "Repetición", extra=repeated),
    real("E40", "Entrada intacta", extra=inbox_untouched),
    real("E41", "Lista vacía", extra=empty_list),
    real("E42", "Control fallido", damaged_refunds, failing=UNREADABLE,
         extra=all_outputs_exist),
]


# --- Parte 2: data/inbox/ completo -------------------------------------------------

def inbox_files(execution):
    found = [detail for read in (lambda: execution.rows(METRICS),
                                 lambda: execution.rows(REJECTED), execution.checks)
             for detail in problems(read)]
    if found:
        raise Failed(*found)


def inbox_quality(execution):
    failing = [f"{c['name']}: {c['failed_records']}" for c in execution.checks()
               if not c["passed"]]
    if failing:
        raise Failed(*failing)


def inbox_gross(execution):
    """Sumado desde los ficheros, sin fiarse del control gross_matches_daily_sales."""
    metrics, daily = total(execution.rows(METRICS), 4), total(execution.rows(DAILY), 3)
    if metrics != daily:
        raise Failed(f"{METRICS}: {metrics}; {DAILY}: {daily}")


INBOX_CHECKS = [
    ("inbox-exit-code", "El pipeline termina con 0", lambda execution: execution.require_ok()),
    ("inbox-files", "Salidas nuevas, con sus columnas y su formato", inbox_files),
    ("inbox-quality", "Los siete controles pasan", inbox_quality),
    ("inbox-gross", "El bruto coincide con daily_sales", inbox_gross),
]


def main(execute=run_pipeline, source=INBOX):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        workspace = Workspace(folder, execute, source)
        print("Parte 1: escenarios de docs/specs/KIV-101/spec.md")
        results = [report(s.id, s.title, evaluate(s, workspace)) for s in SCENARIOS]
        received = sorted(p.name for p in source.iterdir() if p.is_dir())
        print(f"Parte 2: data/inbox/ completo ({received[0]} .. {received[-1]})")
        for name, title, check in INBOX_CHECKS:
            details = problems(lambda: check(workspace.copy("full-inbox")))
            results.append(report(name, title, details))
    print(f"{sum(results)} de {len(results)} en verde")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())

"""Cifras esperadas de los escenarios de KIV-102 (docs/specs/KIV-102/spec.md).

    uv run python docs/specs/KIV-102/explore.py

Como el de KIV-101, aplica las reglas de la especificación a los ficheros de data/inbox/ sin
usar el código ni el SQL del proyecto. No escribe nada y no lee deliveries/.

Las reglas que no cambian salen de docs/specs/KIV-101/explore.py, del que carga su propia
copia. Aquí solo está lo nuevo: los dos campos de importe (R25 y R26), `amount_conflict`
(R15), los campos obligatorios (R28) y el séptimo control (R16).

Usa siempre las carpetas de los días 1 a 10 de septiembre de 2026.
"""

import importlib.util
import json
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

LAST_DAY = "2026-09-10"
AMOUNT_FIELDS = ("amount", "refund_amount")
OTHER_FIELDS = ("refund_id", "order_id", "refunded_at", "currency")
RENAMED_DAY = "2026-09-09"  # E47


def load_base():
    """Una copia propia de explore.py de KIV-101: cambiarla no afecta a otras."""
    path = Path(__file__).resolve().parents[1] / "KIV-101" / "explore.py"
    spec = importlib.util.spec_from_file_location("kiv_102_base", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


base = load_base()
read_csv_or_refunds, own_problem = base.read_rows, base.own_problem


# --- Lectura: las devoluciones, tal como llegan ------------------------------

def read_rows(source, content):
    """KIV-101 rellena con None los campos ausentes; aquí hay que saber cuáles faltan."""
    rows = read_csv_or_refunds(source, content)  # ValueError si es ilegible (R24)
    if source == "refunds":
        return json.loads(content.decode("utf-8"), parse_float=Decimal)
    return rows


base.read_rows = read_rows


# --- Lo nuevo ----------------------------------------------------------------

def has_value(value):
    return value is not None and value != ""  # Q5


def same_amount(first, second):
    """El mismo número, aunque se escriba distinto, o el mismo texto (Q1)."""
    try:
        numbers = Decimal(str(first)), Decimal(str(second))
        if all(n.is_finite() for n in numbers):
            return numbers[0] == numbers[1]
    except InvalidOperation:
        pass
    return str(first) == str(second)


def is_incomplete(row):
    """¿Falta algún campo obligatorio? Uno a null o vacío sí ha llegado (R28)."""
    return (any(field not in row for field in OTHER_FIELDS)
            or not any(field in row for field in AMOUNT_FIELDS))


def unify(row):
    """La devolución con un solo importe, en `amount`, como la espera KIV-101 (R26)."""
    old, new = (row.get(field) for field in AMOUNT_FIELDS)
    return {**dict.fromkeys(OTHER_FIELDS), **row,
            "amount": new if has_value(new) else old,
            "_conflict": has_value(old) and has_value(new) and not same_amount(old, new)}


def problem_with_conflict(row, source, date_field, amount_field, rates):
    """`amount_conflict` va entre `invalid_date` e `invalid_amount` (Q2)."""
    problem = own_problem(row, source, date_field, amount_field, rates)
    if source == "refunds" and row["_conflict"] and problem != "invalid_date":
        return "amount_conflict"
    return problem


base.own_problem = problem_with_conflict


def calculate(data, rates):
    result = base.calculate({**data, "refunds": [unify(row) for row in data["refunds"]]}, rates)
    result["incomplete"] = sum(map(is_incomplete, data["refunds"]))  # cada copia (Q3)
    return result


def quality_checks(result):
    """Los seis de KIV-101 y, al final, el nuevo."""
    failed = result["incomplete"]
    return [*base.quality_checks(result)[:6],
            {"name": "all_refunds_have_required_fields", "passed": failed == 0,
             "failed_records": failed}]


# --- Impresión ---------------------------------------------------------------

def failing_checks(result):
    failing = [json.dumps(c) for c in quality_checks(result) if not c["passed"]]
    return failing or [f"(pasan los {len(quality_checks(result))} controles)"]


def totals(result):
    rows = result["metrics"].values()
    return [f"Filas: {len(rows)}",
            f"Filas sin compras: {sum(r['orders'] == 0 for r in rows)}",
            f"Filas con neto negativo: {sum(r['net'] < 0 for r in rows)}",
            f"Suma de orders_count: {sum(r['orders'] for r in rows)}",
            f"Suma de gross_amount: {sum(r['gross'] for r in rows)}",
            f"Suma de refunded_amount: {sum(r['refunded'] for r in rows)}",
            f"Suma de net_amount: {sum(r['net'] for r in rows)}",
            f"Suma de refunds_count: {sum(r['refunds'] for r in rows)}"]


# --- Datos reales: E43 a E47 -------------------------------------------------

def rename_amount(row):
    """Como si la tienda volviera a cambiar el nombre del campo."""
    if row["_day"] != RENAMED_DAY:
        return row
    return {"importe" if field == "refund_amount" else field: value
            for field, value in row.items()}


def real_scenarios(rates):
    data = base.read_inbox(LAST_DAY)
    result = calculate(data, rates)
    rejected = [row for row in result["rejected"] if row[0] == "refunds"]
    base.show("E43 Totales con los dos formatos", totals(result),
              [f"devoluciones únicas: {result['refunds_received']}, usadas: "
               f"{len(result['refunds'])}, rechazadas: {len(rejected)}"],
              failing_checks(result))
    base.show("E44 rejected.csv completo", base.rejected_lines(result))
    base.show("E45 Devoluciones del formato nuevo", *(
        base.metric_lines(result, customer, [day]) for day, customer in (
            ("2026-09-08", "C018"), ("2026-09-08", "C029"), ("2026-09-09", "C015"),
            ("2026-09-09", "C023"), ("2026-09-11", "C031"))))

    week = calculate(base.read_inbox("2026-09-07"), rates)
    before, after = ([line for line in base.metric_lines(r) if line[:10] <= "2026-09-07"]
                     for r in (week, result))
    base.show("E46 Los días 1 a 7 no cambian",
              [f"filas con las carpetas 1 a 7: {len(before)}",
               f"filas con las carpetas 1 a 10: {len(after)}",
               "idénticas" if before == after else "DISTINTAS"])

    renamed = calculate({**data, "refunds": [rename_amount(r) for r in data["refunds"]]}, rates)
    base.show(f"E47 Otro cambio de nombre: {RENAMED_DAY}/refunds.json", totals(renamed),
              [line for line in base.rejected_lines(renamed) if RENAMED_DAY in line],
              failing_checks(renamed))


# --- Datos sintéticos: E48 a E54 ---------------------------------------------

def refund(refund_id, folder="2026-12-16", without=(), **fields):
    """Devolución de K1 el día 16. Solo trae los importes que se indiquen en `fields`."""
    row = {"refund_id": refund_id, "order_id": "K1", "refunded_at": "2026-12-16T10:00:00Z",
           "currency": "EUR", "_day": folder, **fields}
    return {field: value for field, value in row.items() if field not in without}


def synthetic(title, rates, *refunds):
    """K1 es de C1 (ES), de 10.00 EUR, cobrado, a las 12:00 UTC del 2026-12-15."""
    result = calculate({
        "orders": [base.order("K1", "C1", "2026-12-15T12:00:00Z")],
        "customers": [{"customer_id": "C1", "country": "ES"}],
        "payments": [{"order_id": "K1", "status": "captured", "amount": "10.00"}],
        "refunds": list(refunds)}, rates)
    base.show(title, ["metrics:"], base.metric_lines(result), ["rejected:"],
              base.rejected_lines(result), ["controles:"], failing_checks(result))


def synthetic_scenarios(rates):
    two, three, four, five, seven = map(Decimal, ("2.00", "3.00", "4.00", "5.00", "7.00"))
    synthetic("E48 Un fichero con los dos formatos", rates,
              refund("R1", amount=two), refund("R2", refund_amount=three, reason=7))
    synthetic("E49 Los dos campos con el mismo valor", rates,
              refund("R1", amount=4, refund_amount=four))
    synthetic("E50 Los dos campos con valores distintos", rates,
              refund("R1", amount=four, refund_amount=five),
              refund("R2", amount=three, refund_amount="abc"))
    synthetic("E51 Un campo a null", rates,
              refund("R1", amount=None, refund_amount=four),
              refund("R2", amount=three, refund_amount=None),
              refund("R3", amount=None, refund_amount=None))
    synthetic("E52 Campo ausente frente a campo a null", rates,
              refund("R1"), refund("R2", refund_amount=five, without=["currency"]),
              refund("R3", refund_amount=None), refund("R4", refund_amount=four))
    later = "2026-12-17"
    synthetic("E53 El mismo refund_id en los dos formatos", rates,
              refund("R1", amount=five), refund("R2", refund_amount=two),
              refund("R1", refund_amount=seven, folder=later),
              refund("R2", amount=Decimal("1.00"), folder=later))
    synthetic("E54 Un importe vacío", rates,
              refund("R1", amount="", refund_amount=four),
              refund("R2", amount=three, refund_amount=""),
              refund("R3", amount="", refund_amount=""))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    rates = base.read_rates()
    print(f"Datos reales: carpetas {base.FIRST_DAY} a {LAST_DAY}")
    print(f"daily_customer_metrics: {base.METRICS_HEADER}")
    print(f"rejected: {base.REJECTED_HEADER}")
    real_scenarios(rates)
    print("\nDatos sintéticos: reglas que los datos reales no activan")
    synthetic_scenarios(rates)
    return 0


if __name__ == "__main__":
    sys.exit(main())

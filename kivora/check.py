"""Checks on output/ (python tasks.py check): files, columns and format, not the figures."""

import csv
import json
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

OUTPUT = Path("output")
EXPECTED = {
    "daily_sales.csv": ["sales_date", "country", "orders_count", "gross_amount"],
    "top_customers.csv": ["customer_id", "orders_count", "gross_amount"],
    "daily_customer_metrics.csv": [
        "metric_date", "customer_id", "country", "orders_count", "gross_amount",
        "refunded_amount", "net_amount", "refunds_count", "last_purchase_date"],
    "rejected.csv": ["source", "record_id", "reason", "day", "amount", "currency"],
}
# `amount` in rejected.csv is not here: an impossible one is shown as it came.
AMOUNTS = ["gross_amount", "refunded_amount", "net_amount"]
CAN_BE_NEGATIVE = {"net_amount"}
QUALITY = "quality_report.json"
CONTROL = {"name": str, "passed": bool, "failed_records": int}


def amount_problem(column, text):
    try:
        amount = Decimal(text or "")
    except InvalidOperation:
        amount = Decimal("NaN")
    if not amount.is_finite():
        return f"{column} no es un número: {text!r}"
    if amount < 0 and column not in CAN_BE_NEGATIVE:
        return f"{column} negativo"
    return None


def csv_problems(path, columns):
    with open(path, encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        missing = [c for c in columns if c not in (reader.fieldnames or [])]
        if missing:
            return [f"{path.name}: faltan columnas {missing}"]
        return [f"{path.name}:{line}: {problem}"
                for line, row in enumerate(reader, start=2)
                for column in AMOUNTS if column in columns
                if (problem := amount_problem(column, row[column]))]


def read_controls(path):
    """The quality checks of the report. ValueError without the format of the ticket."""
    report = json.loads(path.read_text(encoding="utf-8"))
    controls = report.get("checks") if isinstance(report, dict) else None
    if not isinstance(controls, list) or not controls:
        raise ValueError("no trae ningún control en `checks`")
    for control in controls:
        # `type` and not `isinstance`: True is also an int.
        if not isinstance(control, dict) or any(
                type(control.get(field)) is not kind for field, kind in CONTROL.items()):
            raise ValueError(f"control sin el formato esperado: {control}")
    return controls


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    problems, warnings = [], []
    for name in [*EXPECTED, QUALITY]:
        path = OUTPUT / name
        if not path.exists():
            problems.append(f"falta {path}: ejecuta antes python tasks.py run")
        elif name in EXPECTED:
            problems += csv_problems(path, EXPECTED[name])
        else:
            try:
                warnings += [f"el control {c['name']} no pasa: {c['failed_records']} registros"
                             for c in read_controls(path) if not c["passed"]]
            except ValueError as error:
                problems.append(f"{name}: {error}")
    for warning in warnings:
        print(f"AVISO  {warning}")
    for problem in problems:
        print(f"FAIL  {problem}")
    if problems:
        return 1
    print("OK: output/ tiene los ficheros, las columnas y el formato esperados")
    return 0


if __name__ == "__main__":
    sys.exit(main())

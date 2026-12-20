"""Cifras de daily_sales según el contrato, junto a las del pipeline (KIV-100).

    uv run python docs/analysis/contract_reference.py

Calcula las ventas directamente desde los CSV, sin usar el SQL del proyecto, y
aplica docs/data-contracts/daily_sales.md. Para comparar, ejecuta el pipeline
real en una carpeta temporal. No escribe en output/.

Usa siempre los días 1 a 3 de septiembre, los analizados en KIV-100, para que
el resultado no cambie cuando lleguen más datos. Imprime una tabla Markdown.
"""

import contextlib
import csv
import io
import shutil
import sys
import tempfile
from collections import defaultdict
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))  # permite importar kivora desde docs/analysis/

from kivora.pipeline import run  # noqa: E402

INBOX = ROOT / "data" / "inbox"
REFERENCE = ROOT / "data" / "reference"
DAYS = ["2026-09-01", "2026-09-02", "2026-09-03"]
MADRID = ZoneInfo("Europe/Madrid")


def read_csv(path):
    with open(path, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def read_source(name):
    """Todos los registros de una fuente, en orden de entrega."""
    return [row for day in DAYS for row in read_csv(INBOX / day / f"{name}.csv")]


def contract_sales():
    """Devuelve {(día, país): [ventas, importe]} y los pedidos sin tipo de cambio."""
    rates = {r["currency"]: Decimal(r["rate_to_eur"])
             for r in read_csv(REFERENCE / "fx_rates.csv")}
    paid = {p["order_id"] for p in read_source("payments") if p["status"] == "captured"}
    # Al repetirse una clave se queda el último registro: la última entrega de
    # cada cliente y la versión de cada pedido con mayor updated_at.
    countries = {c["customer_id"]: c["country"] for c in read_source("customers")}
    orders = {o["order_id"]: o
              for o in sorted(read_source("orders"), key=lambda o: o["updated_at"])}

    sales = defaultdict(lambda: [0, Decimal("0.00")])
    unconverted = []
    for order in orders.values():
        if order["currency"] not in rates:
            unconverted.append(order["order_id"])
            continue
        if order["status"] == "cancelled" or order["order_id"] not in paid:
            continue
        created = datetime.fromisoformat(order["created_at"])  # UTC
        day = created.astimezone(MADRID).date().isoformat()
        # UNKNOWN también si el cliente no existe: propuesta, no regla del contrato.
        country = countries.get(order["customer_id"]) or "UNKNOWN"
        # Se redondea cada venta, para que la suma de filas sea la de las ventas.
        amount = (Decimal(order["total_amount"]) * rates[order["currency"]]).quantize(
            Decimal("0.01"), ROUND_HALF_UP)
        sales[day, country][0] += 1
        sales[day, country][1] += amount
    return sales, unconverted


def pipeline_sales():
    """Devuelve {(día, país): (ventas, importe)} tal como los escribe el pipeline."""
    with tempfile.TemporaryDirectory() as tmp:
        inbox, out = Path(tmp) / "inbox", Path(tmp) / "out"
        for day in DAYS:
            shutil.copytree(INBOX / day, inbox / day)
        with contextlib.redirect_stdout(io.StringIO()):  # oculta el resumen de run()
            run(inbox, REFERENCE, out)
        return {(r["sales_date"], r["country"]): (int(r["orders_count"]), r["gross_amount"])
                for r in read_csv(out / "daily_sales.csv")}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    expected, unconverted = contract_sales()
    actual = pipeline_sales()

    print("| Día | País | Pipeline: ventas | Pipeline: importe "
          "| Contrato: ventas | Contrato: importe | ¿Coincide? |")
    print("| --- | --- | ---: | ---: | ---: | ---: | --- |")
    correct = 0
    for key in sorted(set(actual) | set(expected)):
        count, gross = actual.get(key, ("–", "–"))
        contract_count, contract_gross = expected.get(key, ("–", "–"))
        # Compara valores: 201.0 y 201.00 coinciden, aunque el formato sea otro.
        matches = (key in actual and key in expected and count == contract_count
                   and Decimal(gross) == contract_gross)
        correct += matches
        print(f"| {key[0]} | {key[1] or '(vacío)'} | {count} | {gross} "
              f"| {contract_count} | {contract_gross} | {'Sí' if matches else 'No'} |")
    print(f"| **Total** | | **{sum(n for n, _ in actual.values())}** "
          f"| **{sum(Decimal(g) for _, g in actual.values()):.2f}** "
          f"| **{sum(n for n, _ in expected.values())}** "
          f"| **{sum(g for _, g in expected.values()):.2f}** | |")
    print(f"\nFilas del pipeline con valores correctos: {correct} de {len(actual)}.")
    print(f"Pedidos sin tipo de cambio: {', '.join(unconverted) or 'ninguno'}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

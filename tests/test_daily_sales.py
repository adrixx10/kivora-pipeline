"""daily_sales.csv según su contrato (KIV-101: R18; docs/data-contracts/daily_sales.md).

Qué es una venta se prueba en test_sales.py. Aquí, el fichero que recibe Dirección
Comercial: agrupación, redondeo y formato. Por defecto (acceptance/kiv_101.py), cliente C1
(ES) y pedido de 10.00 EUR, cobrado, a las 12:00 UTC del 2026-12-15.
"""

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from acceptance.harness import write_inbox
from acceptance.kiv_101 import customer, order, paid, payment
from kivora.pipeline import run

REFERENCE = Path(__file__).resolve().parent.parent / "data" / "reference"
HEADER = "sales_date,country,orders_count,gross_amount"


@pytest.fixture
def daily_sales(tmp_path):
    """Ejecuta el pipeline con estos registros y devuelve las líneas del fichero."""
    def build(orders, payments=None, customers=None):
        write_inbox(tmp_path / "inbox", {
            "orders": orders, "refunds": [],
            "payments": paid(orders) if payments is None else payments,
            "customers": [customer()] if customers is None else customers})
        run(tmp_path / "inbox", REFERENCE, tmp_path / "out")
        text = (tmp_path / "out" / "daily_sales.csv").read_bytes().decode("utf-8")
        assert text.endswith("\n") and "\r" not in text
        header, *rows = text.splitlines()
        assert header == HEADER
        return rows
    return build


def other_customer(customer_id, country):
    folder, row = customer(country)
    return folder, {**row, "customer_id": customer_id}


def test_one_row_per_day_and_country_in_order(daily_sales):
    orders = [order("K1", at="2026-12-15T23:30:00Z"),  # en Madrid, día 16
              order("K2", customer_id="C2"), order("K3", customer_id="C3"),
              order("K4", "2.50"), order("K5", customer_id="C9")]
    customers = [customer(), other_customer("C2", "DE"), other_customer("C3", "ES")]
    assert daily_sales(orders, customers=customers) == [
        "2026-12-15,DE,1,10.00",
        "2026-12-15,ES,2,12.50",
        "2026-12-15,UNKNOWN,1,10.00",
        "2026-12-16,ES,1,10.00",
    ]


def test_each_sale_is_converted_and_rounded_before_adding(daily_sales):
    """0.50 GBP son 0.585: dos ventas suman 1.18. Redondeando al final serían 1.17."""
    orders = [order("K1", "0.50", currency="GBP"), order("K2", "0.50", currency="GBP")]
    assert daily_sales(orders) == ["2026-12-15,ES,2,1.18"]


@pytest.mark.parametrize("amounts, shown", [
    (["201"], "201.00"),
    (["5.5"], "5.50"),
    (["0.05"], "0.05"),
    (["0.00"], "0.00"),
    (["0.10", "0.10", "0.10"], "0.30"),
    (["1234567.89"], "1234567.89"),
])
def test_amount_always_has_two_decimals(daily_sales, amounts, shown):
    orders = [order(f"K{n}", amount) for n, amount in enumerate(amounts)]
    assert daily_sales(orders) == [f"2026-12-15,ES,{len(amounts)},{shown}"]


def test_payments_and_customer_changes_do_not_multiply_the_sale(daily_sales):
    renamed = customer(folder="2026-12-16")
    renamed[1]["name"] = "Ana Gil"
    rows = daily_sales([order("K1")], [payment("K1", "4.00"), payment("K1", "6.00")],
                       [customer(), renamed])
    assert rows == ["2026-12-15,ES,1,10.00"]


def test_orders_that_are_not_sales_do_not_appear(daily_sales):
    orders = [order("K1", status="cancelled"), order("K2"), order("K3", currency="JPY")]
    payments = [payment("K1"), payment("K2", status="failed"), payment("K3")]
    assert daily_sales(orders, payments) == []


def test_total_is_the_total_of_the_sales(daily_sales, tmp_path):
    """Garantía del contrato: ninguna venta se pierde al agrupar."""
    orders = [order("K1", "57.33", currency="GBP"), order("K2", "3.33", customer_id="C9"),
              order("K3", "7.77", customer_id="", at="2026-12-15T23:30:00Z")]
    rows = [row.split(",") for row in daily_sales(orders)]
    with closing(sqlite3.connect(tmp_path / "out" / "warehouse.db")) as conn:
        count, cents = conn.execute("SELECT COUNT(*), SUM(gross_cents) FROM sales").fetchone()
    assert sum(int(row[2]) for row in rows) == count == 3
    assert sum(int(row[3].replace(".", "")) for row in rows) == cents == 7818

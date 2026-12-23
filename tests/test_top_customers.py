"""top_customers.csv y resumen del programa (KIV-101: R19).

Qué es una venta se prueba en test_sales.py. Aquí, el fichero: agrupación por cliente,
orden, límite y formato. Por defecto (acceptance/kiv_101.py), cliente C1 (ES) y pedido de
10.00 EUR, cobrado, a las 12:00 UTC del 2026-12-15.
"""

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from acceptance.harness import write_inbox
from acceptance.kiv_101 import customer, order, paid, payment
from kivora.pipeline import run

REFERENCE = Path(__file__).resolve().parent.parent / "data" / "reference"
HEADER = "customer_id,orders_count,gross_amount"


@pytest.fixture
def execute(tmp_path):
    """Ejecuta el pipeline con estos registros y devuelve la carpeta de salida."""
    def build(orders, payments=None, customers=None):
        write_inbox(tmp_path / "inbox", {
            "orders": orders, "refunds": [],
            "payments": paid(orders) if payments is None else payments,
            "customers": [customer()] if customers is None else customers})
        run(tmp_path / "inbox", REFERENCE, tmp_path / "out")
        return tmp_path / "out"
    return build


@pytest.fixture
def top_customers(execute):
    """Las líneas de top_customers.csv, sin la cabecera."""
    def build(*args, **kwargs):
        text = (execute(*args, **kwargs) / "top_customers.csv").read_bytes().decode("utf-8")
        assert text.endswith("\n") and "\r" not in text
        header, *rows = text.splitlines()
        assert header == HEADER
        return rows
    return build


# --- Orden y límite -----------------------------------------------------------------

def test_customers_are_ordered_by_amount_and_not_by_text_or_orders(top_customers):
    """Como texto, 9.00 iría delante de 100.00. C3 tiene más pedidos, pero menos importe."""
    orders = [order("K1", "9.00", customer_id="C1"), order("K2", "100.00", customer_id="C2"),
              order("K3", "2.00", customer_id="C3"), order("K4", "3.00", customer_id="C3")]
    assert top_customers(orders) == ["C2,1,100.00", "C1,1,9.00", "C3,2,5.00"]


def test_ties_are_ordered_by_customer_id(top_customers):
    orders = [order("K1", customer_id="C3"), order("K2", customer_id="C1"),
              order("K3", "4.00", customer_id="C2"), order("K4", "6.00", customer_id="C2")]
    assert top_customers(orders) == ["C1,1,10.00", "C2,2,10.00", "C3,1,10.00"]


def test_only_ten_customers_and_a_tie_at_the_limit_is_decided_by_customer_id(top_customers):
    """Doce clientes: C12 es el primero, y los otros once empatan por nueve plazas."""
    orders = [order(f"K{n:02}", customer_id=f"C{n:02}") for n in range(11, 0, -1)]
    orders.append(order("K12", "20.00", customer_id="C12"))
    assert top_customers(orders) == ["C12,1,20.00"] + [f"C{n:02},1,10.00" for n in range(1, 10)]


# --- Las mismas ventas e importes que daily_sales -------------------------------------

def test_amounts_are_compared_in_eur(top_customers):
    """100.00 GBP son más que 110.00 EUR: sin convertir, el orden sería el contrario."""
    orders = [order("K1", "110.00", customer_id="C1"),
              order("K2", "100.00", customer_id="C2", currency="GBP")]
    assert top_customers(orders) == ["C2,1,117.00", "C1,1,110.00"]


def test_each_sale_is_converted_and_rounded_before_adding(top_customers):
    """0.50 GBP son 0.585: dos ventas suman 1.18. Redondeando al final serían 1.17."""
    orders = [order("K1", "0.50", currency="GBP"), order("K2", "0.50", currency="GBP")]
    assert top_customers(orders) == ["C1,2,1.18"]


@pytest.mark.parametrize("amount, shown", [
    ("201", "201.00"), ("5.5", "5.50"), ("0.05", "0.05"), ("1234567.89", "1234567.89"),
])
def test_amount_always_has_two_decimals(top_customers, amount, shown):
    assert top_customers([order("K1", amount)]) == [f"C1,1,{shown}"]


def test_only_the_last_version_of_an_order_counts(top_customers):
    orders = [order("K1", "64.00"),
              order("K1", "58.50", updated_at="2026-12-16T12:00:00Z", folder="2026-12-16")]
    assert top_customers(orders) == ["C1,1,58.50"]


def test_split_payments_do_not_multiply_the_sale(top_customers):
    payments = [payment("K1", "4.00"), payment("K1", "6.00")]
    assert top_customers([order("K1")], payments) == ["C1,1,10.00"]


def test_a_customer_in_two_countries_has_one_row(top_customers):
    customers = [customer("ES"), customer("FR", "2026-12-16")]
    orders = [order("K1"), order("K2", at="2026-12-16T12:00:00Z")]
    assert top_customers(orders, customers=customers) == ["C1,2,20.00"]


def test_orders_that_are_not_sales_do_not_count(top_customers):
    orders = [order("K1", status="cancelled"), order("K2"), order("K3", currency="JPY")]
    payments = [payment("K1"), payment("K2", status="failed"), payment("K3")]
    assert top_customers(orders, payments) == []


def test_sales_without_a_known_customer_count(top_customers):
    """C9 no está en customers.csv y conserva su código. Sin código, es UNKNOWN (P5)."""
    orders = [order("K1", "30.00", customer_id=""), order("K2", "20.00", customer_id="C9"),
              order("K3")]
    assert top_customers(orders) == ["UNKNOWN,1,30.00", "C9,1,20.00", "C1,1,10.00"]


# --- Limpieza y resumen del programa --------------------------------------------------

def test_the_old_staging_tables_are_gone(execute):
    out = execute([order("K1")])
    with closing(sqlite3.connect(out / "warehouse.db")) as conn:
        tables = {name for (name,) in conn.execute("SELECT name FROM sqlite_master")}
    assert "sales" in tables
    assert {name for name in tables if name.startswith("stg_")} == set()


@pytest.mark.parametrize("sales", [0, 1, 3])
def test_summary_shows_the_number_of_sales(execute, capsys, sales):
    """Un pedido repetido, uno cancelado y uno sin cobrar no son ventas."""
    valid = [order(f"K{n}") for n in range(sales)]
    others = [order("X1", status="cancelled"), order("X2")]
    execute(valid + valid[:1] + others, paid(valid) + [payment("X1")])
    summary = capsys.readouterr().out.splitlines()
    assert f"Ventas: {sales}" in summary
    assert not any("staging" in line for line in summary)

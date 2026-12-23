"""daily_customer_metrics.csv (KIV-101: R3 a R5, R11, R12 y R21).

Qué es una venta se prueba en test_sales.py, y qué devoluciones se aceptan, en
test_refunds.py. Aquí, el fichero: una fila por cliente y día, importes, última compra y
orden. Por defecto (acceptance/kiv_101.py), cliente C1 (ES) y pedido de 10.00 EUR, cobrado,
a las 12:00 UTC del 2026-12-15. Los importes esperados se escriben como cifras: no se
calculan en el test.
"""

import csv
import shutil
from decimal import Decimal
from pathlib import Path

import pytest

from acceptance.harness import write_inbox
from acceptance.kiv_101 import customer, order, paid, payment, refund
from kivora.pipeline import run

ROOT = Path(__file__).resolve().parent.parent
REFERENCE = ROOT / "data" / "reference"
HEADER = ("metric_date,customer_id,country,orders_count,gross_amount,refunded_amount,"
          "net_amount,refunds_count,last_purchase_date")
SAME_DAY = "2026-12-15T15:00:00Z"


def noon(day):
    return f"2026-12-{day}T12:00:00Z"


@pytest.fixture
def metrics(tmp_path):
    """Ejecuta el pipeline con estos registros y devuelve las líneas del fichero."""
    def build(orders, refunds=(), payments=None, customers=None):
        write_inbox(tmp_path / "inbox", {
            "orders": orders, "refunds": list(refunds),
            "payments": paid(orders) if payments is None else payments,
            "customers": [customer()] if customers is None else customers})
        run(tmp_path / "inbox", REFERENCE, tmp_path / "out")
        text = (tmp_path / "out" / "daily_customer_metrics.csv").read_bytes().decode("utf-8")
        assert text.endswith("\n") and "\r" not in text
        header, *rows = text.splitlines()
        assert header == HEADER
        return rows
    return build


# --- Devoluciones e importe neto ----------------------------------------------------------

def test_partial_refund_subtracts_only_its_amount(metrics):
    """El bruto queda intacto y el pedido sigue contado."""
    rows = metrics([order("K1", "100.00")], [refund("R1", "K1", noon(16), 30)])
    assert rows == ["2026-12-15,C1,ES,1,100.00,0.00,100.00,0,2026-12-15",
                    "2026-12-16,C1,ES,0,0.00,30.00,-30.00,1,2026-12-15"]


def test_net_amount_is_gross_minus_refunded(metrics):
    """Un día con compra y devolución, y otro solo con devolución."""
    rows = metrics([order("K1", "100.00")],
                   [refund("R1", "K1", SAME_DAY, 30), refund("R2", "K1", noon(16), 20.5)])
    assert rows == ["2026-12-15,C1,ES,1,100.00,30.00,70.00,1,2026-12-15",
                    "2026-12-16,C1,ES,0,0.00,20.50,-20.50,1,2026-12-15"]


def test_orders_and_refunds_same_day_do_not_multiply(metrics):
    rows = metrics([order("K1", "10.00"), order("K2", "20.00")],
                   [refund("R1", "K1", SAME_DAY, 1), refund("R2", "K2", SAME_DAY, 2)])
    assert rows == ["2026-12-15,C1,ES,2,30.00,3.00,27.00,2,2026-12-15"]


@pytest.mark.parametrize("amount, refunded, net", [
    (0.05, "0.05", "-0.05"), (0.5, "0.50", "-0.50"), (1.05, "1.05", "-1.05"),
])
def test_small_negative_net_is_well_written(metrics, amount, refunded, net):
    rows = metrics([order("K1")], [refund("R1", "K1", noon(16), amount)])
    assert rows[1] == f"2026-12-16,C1,ES,0,0.00,{refunded},{net},1,2026-12-15"


def test_full_refund_on_the_same_day_leaves_zero(metrics):
    rows = metrics([order("K1")], [refund("R1", "K1", SAME_DAY, 10)])
    assert rows == ["2026-12-15,C1,ES,1,10.00,10.00,0.00,1,2026-12-15"]


def test_each_record_is_converted_and_rounded_before_adding(metrics):
    """1.00 GBP son 1.17, y cada 0.50 GBP, 0.59: el neto es -0.01 y no 0.00."""
    rows = metrics([order("K1", "1.00", currency="GBP")],
                   [refund("R1", "K1", SAME_DAY, 0.5, "GBP"),
                    refund("R2", "K1", SAME_DAY, 0.5, "GBP")])
    assert rows == ["2026-12-15,C1,ES,1,1.17,1.18,-0.01,2,2026-12-15"]


# --- Filas: cliente, día y orden (R11, R21) -------------------------------------------------

def test_one_row_per_customer_and_day_in_order(metrics):
    """Primero el día de Madrid y después el cliente, como texto: C10 va antes que C2."""
    orders = [order("K1", at="2026-12-15T23:30:00Z"),  # en Madrid, día 16
              order("K2", customer_id="C2"), order("K3", customer_id="C10"),
              order("K4", "2.50", customer_id="C2"), order("K5", customer_id="")]
    assert metrics(orders) == [
        "2026-12-15,C10,UNKNOWN,1,10.00,0.00,10.00,0,2026-12-15",
        "2026-12-15,C2,UNKNOWN,2,12.50,0.00,12.50,0,2026-12-15",
        "2026-12-15,UNKNOWN,UNKNOWN,1,10.00,0.00,10.00,0,2026-12-15",
        "2026-12-16,C1,ES,1,10.00,0.00,10.00,0,2026-12-16",
    ]


def test_refunds_go_to_the_customer_of_their_order(metrics):
    rows = metrics([order("K1"), order("K2", customer_id="C2")],
                   [refund("R1", "K2", SAME_DAY, 4)])
    assert rows == ["2026-12-15,C1,ES,1,10.00,0.00,10.00,0,2026-12-15",
                    "2026-12-15,C2,UNKNOWN,1,10.00,4.00,6.00,1,2026-12-15"]


def test_the_last_known_country_is_in_every_row(metrics):
    """También en la fila que solo tiene una devolución. El cambio no duplica filas."""
    rows = metrics([order("K1")], [refund("R1", "K1", noon(16), 4)],
                   customers=[customer("ES"), customer("FR", "2026-12-17")])
    assert rows == ["2026-12-15,C1,FR,1,10.00,0.00,10.00,0,2026-12-15",
                    "2026-12-16,C1,FR,0,0.00,4.00,-4.00,1,2026-12-15"]


def test_zero_amount_order_has_a_row(metrics):
    assert metrics([order("K1", "0.00")]) == ["2026-12-15,C1,ES,1,0.00,0.00,0.00,0,2026-12-15"]


def test_what_is_not_used_has_no_row(metrics):
    orders = [order("K1", status="cancelled"), order("K2", customer_id="C2"),
              order("K3", customer_id="C3", currency="JPY"), order("K4", customer_id="C4")]
    payments = [payment("K1"), payment("K2", status="failed"), payment("K3"), payment("K4")]
    refunds = [refund("R1", "K1", noon(16), 5), refund("R2", "K4", noon(16), 50)]
    assert metrics(orders, refunds, payments) == [
        "2026-12-15,C4,UNKNOWN,1,10.00,0.00,10.00,0,2026-12-15"]


def test_without_sales_there_is_only_a_header(metrics):
    assert metrics([order("K1", status="cancelled")]) == []


# --- Última compra (R12) ----------------------------------------------------------------------

def test_last_purchase_is_the_last_one_up_to_that_day(metrics):
    """Ni las compras posteriores ni las de otro cliente cuentan."""
    orders = [order("K1", at=noon(15)), order("K2", at=noon(17)), order("K3", at=noon(20)),
              order("K4", at=noon(16), customer_id="C2")]
    refunds = [refund("R1", "K1", noon(16), 1), refund("R2", "K1", noon(18), 1)]
    last = {row.split(",")[0]: row.split(",")[-1]
            for row in metrics(orders, refunds) if ",C1," in row}
    assert last == {"2026-12-15": "2026-12-15", "2026-12-16": "2026-12-15",
                    "2026-12-17": "2026-12-17", "2026-12-18": "2026-12-17",
                    "2026-12-20": "2026-12-20"}


# --- Con los datos reales -----------------------------------------------------------------------

def test_real_data_first_week(tmp_path):
    """Días 1 a 7. Cifras de E18, y el mismo bruto que daily_sales (E16)."""
    for n in range(1, 8):
        day = f"2026-09-0{n}"
        shutil.copytree(ROOT / "data" / "inbox" / day, tmp_path / "inbox" / day)
    run(tmp_path / "inbox", REFERENCE, tmp_path / "out")

    def read(name):
        with open(tmp_path / "out" / name, encoding="utf-8", newline="") as fh:
            return list(csv.DictReader(fh))

    def total(rows, column):
        return sum(Decimal(row[column]) for row in rows)

    rows = read("daily_customer_metrics.csv")
    assert len(rows) == len({(row["metric_date"], row["customer_id"]) for row in rows}) == 126
    assert {column: str(total(rows, column)) for column in (
        "orders_count", "gross_amount", "refunded_amount", "net_amount", "refunds_count")} == {
        "orders_count": "156", "gross_amount": "18490.74", "refunded_amount": "1264.19",
        "net_amount": "17226.55", "refunds_count": "28"}
    assert total(read("daily_sales.csv"), "gross_amount") == Decimal("18490.74")

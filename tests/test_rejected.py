"""rejected.csv (KIV-101: R13, R14 y R21).

Los motivos se prueban en test_sales.py y test_refunds.py. Aquí, el fichero que recibe
Finanzas: contenido, orden y formato. Por defecto (acceptance/kiv_101.py), cliente C1 (ES)
y pedido de 10.00 EUR, cobrado, a las 12:00 UTC del 2026-12-15.
"""

import csv
import shutil
from pathlib import Path

import pytest

from acceptance.harness import write_inbox
from acceptance.kiv_101 import customer, order, paid, payment, refund
from kivora.pipeline import run

ROOT = Path(__file__).resolve().parent.parent
REFERENCE = ROOT / "data" / "reference"
HEADER = "source,record_id,reason,day,amount,currency"
TEN = "2026-12-16T10:00:00Z"


def rejected_lines(out):
    text = (out / "rejected.csv").read_bytes().decode("utf-8")
    assert text.endswith("\n") and "\r" not in text
    header, *rows = text.splitlines()
    assert header == HEADER
    return rows


@pytest.fixture
def rejected(tmp_path):
    """Ejecuta el pipeline con estos registros y devuelve las líneas del fichero."""
    def build(orders, refunds=(), payments=None):
        write_inbox(tmp_path / "inbox", {
            "orders": orders, "refunds": list(refunds), "customers": [customer()],
            "payments": paid(orders) if payments is None else payments})
        run(tmp_path / "inbox", REFERENCE, tmp_path / "out")
        return rejected_lines(tmp_path / "out")
    return build


def test_rows_are_ordered_by_their_columns(rejected):
    """De izquierda a derecha y como texto: R10 va antes que R9. Sin id, decide el resto."""
    orders = [order("K2", currency="JPY"), order("K1", "-1"), order("K3")]
    refunds = [refund("R9", "K9", TEN, 5), refund("R10", "K3", TEN, 50),
               refund(None, "K3", TEN, 3), refund(None, "K3", TEN, 2, folder="2026-12-17"),
               refund(None, "K3", TEN, 2)]
    assert rejected(orders, refunds) == [
        "orders,K1,invalid_amount,2026-12-15,-1,EUR",
        "orders,K2,unknown_currency,2026-12-15,10.00,JPY",
        "refunds,,missing_id,2026-12-16,2.00,EUR",
        "refunds,,missing_id,2026-12-16,3.00,EUR",
        "refunds,,missing_id,2026-12-17,2.00,EUR",
        "refunds,R10,exceeds_order_amount,2026-12-16,50.00,EUR",
        "refunds,R9,order_not_found,2026-12-16,5.00,EUR",
    ]


def test_identical_rows_are_all_kept(rejected):
    """Sin identificador no se sabe si son el mismo registro: se informa de los dos."""
    assert rejected([order("K1")], [refund(None, "K1", TEN, 2)] * 2) == [
        "refunds,,missing_id,2026-12-16,2.00,EUR"] * 2


def test_an_impossible_amount_with_a_comma_does_not_break_the_file(rejected):
    rows = rejected([order("K1", "10,50")], [refund("R1", "K1", TEN, "5,00")])
    assert list(csv.reader(rows)) == [
        ["orders", "K1", "invalid_amount", "2026-12-15", "10,50", "EUR"],
        ["refunds", "R1", "invalid_amount", "2026-12-16", "5,00", "EUR"]]


def test_normal_business_is_not_rejected(rejected):
    """Repetidos, versiones antiguas, cancelados y no cobrados: el fichero, solo cabecera."""
    orders = [order("K1"), order("K1", "8.00", folder="2026-12-16", updated_at=TEN),
              order("K2", status="cancelled"), order("K3")]
    payments = [payment("K1"), payment("K2"), payment("K3", status="failed")]
    refunds = [refund("R1", "K1", TEN, 2), refund("R1", "K1", TEN, 2, folder="2026-12-17")]
    assert rejected(orders, refunds, payments) == []


def test_real_data_first_week(tmp_path):
    """Días 1 a 7: el fichero completo de E15."""
    for n in range(1, 8):
        day = f"2026-09-0{n}"
        shutil.copytree(ROOT / "data" / "inbox" / day, tmp_path / "inbox" / day)
    run(tmp_path / "inbox", REFERENCE, tmp_path / "out")
    assert rejected_lines(tmp_path / "out") == [
        "refunds,R-1003,order_not_found,2026-09-05,25.00,EUR",
        "refunds,R-1005,order_cancelled,2026-09-05,75.00,EUR",
        "refunds,R-1009,exceeds_order_amount,2026-09-07,50.00,USD",
    ]

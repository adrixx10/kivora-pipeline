"""Base común de ventas, sql/staging.sql (KIV-101: R1, R2, R3, R5, R13 y R15).

- `sales`: una fila por venta. De ella salirán las tres tablas de resultados.
- `order_status`: por qué cada otro pedido no es una venta (lo usarán las devoluciones).
- `rejected`: pedidos con un problema de datos, con las columnas de rejected.csv.

Por defecto (acceptance/kiv_101.py): cliente C1 (ES) y pedido de 10.00 EUR, cobrado, a las
12:00 UTC del 2026-12-15.
"""

import shutil
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from acceptance.harness import write_inbox
from acceptance.kiv_101 import customer, order, paid, payment
from kivora import ingest, values
from kivora.pipeline import run

ROOT = Path(__file__).resolve().parent.parent
REFERENCE = ROOT / "data" / "reference"
STAGING = ROOT / "sql" / "staging.sql"
NEXT_DAY = "2026-12-16"
LATER = "2026-12-16T09:00:00Z"


class Result:
    def __init__(self, conn):
        self.conn = conn

    def query(self, sql):
        return self.conn.execute(sql).fetchall()

    @property
    def sales(self):
        """{pedido: céntimos de euro}"""
        rows = self.query("SELECT order_id, gross_cents FROM sales")
        assert len(rows) == len(dict(rows)), "hay pedidos repetidos en sales"
        return dict(rows)

    @property
    def status(self):
        return dict(self.query("SELECT order_id, reason FROM order_status"))

    @property
    def rejected(self):
        return [",".join(row) for row in self.query(
            "SELECT source, record_id, reason, day, amount, currency FROM rejected ORDER BY 1, 2, 4")]

    @property
    def customers(self):
        return self.query("SELECT customer_id, country FROM sales ORDER BY order_id")


@pytest.fixture
def stage(tmp_path):
    """Carga un inbox con estos registros y ejecuta staging.sql."""
    with closing(sqlite3.connect(":memory:")) as conn:
        def build(orders, payments=None, customers=None):
            write_inbox(tmp_path / "inbox", {
                "orders": orders, "refunds": [],
                "payments": paid(orders) if payments is None else payments,
                "customers": [customer()] if customers is None else customers})
            ingest.load_inbox(conn, tmp_path / "inbox")
            ingest.load_reference(conn, REFERENCE)
            values.register(conn)
            conn.executescript(STAGING.read_text(encoding="utf-8"))
            return Result(conn)
        yield build


# --- Una venta ---------------------------------------------------------------

def test_sale_has_madrid_day_country_and_cents(stage):
    created = "2026-12-15T23:30:00Z"
    result = stage([order("K1", "57.33", at=created, currency="GBP")])
    assert result.query("SELECT order_id, customer_id, country, sale_day, created, amount, "
                        "currency, gross_cents FROM sales") == [
        ("K1", "C1", "ES", "2026-12-16", values.instant(created), "57.33", "GBP", 6708)]
    assert result.status == {}
    assert result.rejected == []


# --- Última versión (R1) --------------------------------------------------------

@pytest.mark.parametrize("folder", ["2026-12-15", NEXT_DAY])
def test_repeated_order_counts_once(stage, folder):
    assert stage([order("K1"), order("K1", folder=folder)]).sales == {"K1": 1000}


@pytest.mark.parametrize("versions, cents", [
    pytest.param([order("K1"), order("K1", "8.00", folder=NEXT_DAY, updated_at=LATER)], 800,
                 id="modificado"),
    pytest.param([order("K1", "8.00", updated_at=LATER), order("K1", folder=NEXT_DAY)], 800,
                 id="la-mas-reciente-llega-antes"),
    pytest.param([order("K1", "8.00", updated_at="2026-12-15T12:30:00Z"),
                  order("K1", updated_at="2026-12-15T13:00:00+01:00")], 800,
                 id="se-compara-el-momento-y-no-el-texto"),
    pytest.param([order("K1"), order("K1", "8.00")], 800, id="empate-en-la-carpeta"),
    pytest.param([order("K1"), order("K1", "9.00"), order("K1", "8.00", folder=NEXT_DAY)], 800,
                 id="empate-entre-carpetas"),
])
def test_last_version_is_used(stage, versions, cents):
    result = stage(versions, [payment("K1")])
    assert result.sales == {"K1": cents}
    assert result.rejected == []


def test_order_cancelled_later_is_not_a_sale(stage):
    result = stage([order("K1"), order("K1", folder=NEXT_DAY, updated_at=LATER,
                                       status="cancelled")])
    assert result.sales == {}
    assert result.status == {"K1": "order_cancelled"}
    assert result.rejected == []


def test_impossible_last_version_rejects_the_order(stage):
    result = stage([order("K1"), order("K1", "-8.00", folder=NEXT_DAY, updated_at=LATER)])
    assert result.sales == {}
    assert result.status == {"K1": "order_rejected"}
    assert result.rejected == ["orders,K1,invalid_amount,2026-12-16,-8.00,EUR"]


def test_impossible_old_version_does_not_matter(stage):
    result = stage([order("K1", "-8.00"), order("K1", folder=NEXT_DAY, updated_at=LATER)])
    assert result.sales == {"K1": 1000}
    assert result.rejected == []


@pytest.mark.parametrize("first, second", [("ayer", LATER), (LATER, "ayer"), ("", LATER)])
def test_any_unreadable_updated_at_rejects_the_order(stage, first, second):
    """No se sabe cuál es la última: se informa de la última recibida."""
    result = stage([order("K1", updated_at=first),
                    order("K1", "9.00", folder=NEXT_DAY, updated_at=second)])
    assert result.sales == {}
    assert result.status == {"K1": "order_rejected"}
    assert result.rejected == ["orders,K1,invalid_date,2026-12-16,9.00,EUR"]


# --- Qué es una venta (R2) --------------------------------------------------------

def test_split_payments_do_not_duplicate_order(stage):
    result = stage([order("K1")], [payment("K1", "4.00"), payment("K1", "6.00")])
    assert result.sales == {"K1": 1000}


@pytest.mark.parametrize("payments", [
    pytest.param([payment("K1", "4.00")], id="cobro-parcial"),
    pytest.param([payment("K1", status="failed"), payment("K1", folder=NEXT_DAY)],
                 id="cobrado-al-segundo-intento"),
])
def test_order_with_a_captured_payment_counts_whole(stage, payments):
    assert stage([order("K1")], payments).sales == {"K1": 1000}


@pytest.mark.parametrize("payments", [
    pytest.param([], id="sin-pagos"),
    pytest.param([payment("K1", status="failed"), payment("K1", status="failed")], id="fallidos"),
    pytest.param([payment("K1", status="pending")], id="estado-desconocido"),
    pytest.param([payment("K1", status="Captured")], id="no-es-exactamente-captured"),
    pytest.param([payment("K2")], id="de-otro-pedido"),
])
def test_order_without_a_captured_payment_is_not_a_sale(stage, payments):
    result = stage([order("K1")], payments)
    assert result.sales == {}
    assert result.status == {"K1": "order_not_paid"}
    assert result.rejected == []


@pytest.mark.parametrize("status", ["on_hold", ""])
def test_unknown_order_status_counts(stage, status):
    assert stage([order("K1", status=status)]).sales == {"K1": 1000}


def test_zero_amount_order_counts(stage):
    assert stage([order("K1", "0.00")]).sales == {"K1": 0}


# --- Rechazos (R13, R14, R15) -------------------------------------------------------

@pytest.mark.parametrize("changes, reason, amount, currency", [
    ({"created_at": "ayer"}, "invalid_date", "10.00", "EUR"),
    ({"created_at": ""}, "invalid_date", "10.00", "EUR"),
    ({"total_amount": ""}, "invalid_amount", "", "EUR"),
    ({"total_amount": "doce"}, "invalid_amount", "doce", "EUR"),
    ({"total_amount": "-10.00"}, "invalid_amount", "-10.00", "EUR"),
    ({"currency": "JPY", "total_amount": "1000"}, "unknown_currency", "1000.00", "JPY"),
    ({"currency": ""}, "unknown_currency", "10.00", ""),
    # Con varios problemas, solo el primero de R15.
    ({"created_at": "ayer", "total_amount": "-1", "currency": "JPY"}, "invalid_date", "-1", "JPY"),
    ({"total_amount": "-1", "currency": "JPY"}, "invalid_amount", "-1", "JPY"),
])
def test_order_with_a_data_problem_is_rejected_once(stage, changes, reason, amount, currency):
    result = stage([order("K1", **changes), order("K2")], [payment("K1"), payment("K2")])
    assert result.sales == {"K2": 1000}
    assert result.status == {"K1": "order_rejected"}
    assert result.rejected == [f"orders,K1,{reason},2026-12-15,{amount},{currency}"]


def test_every_order_without_id_is_rejected(stage):
    result = stage([order("", "20.00"), order("", "30.00", folder=NEXT_DAY), order("K1")])
    assert result.sales == {"K1": 1000}
    assert result.status == {}
    assert result.rejected == ["orders,,missing_id,2026-12-15,20.00,EUR",
                               "orders,,missing_id,2026-12-16,30.00,EUR"]


def test_cancelled_or_unpaid_orders_are_not_rejected(stage):
    """Aunque tengan un valor imposible: no son una venta perdida (R13)."""
    result = stage([order("K1", "-1", status="cancelled"), order("K2", "-1")],
                   [payment("K1"), payment("K2", status="failed")])
    assert result.status == {"K1": "order_cancelled", "K2": "order_not_paid"}
    assert result.rejected == []


# --- Cliente y país (R5) ---------------------------------------------------------------

def test_missing_country_is_unknown(stage):
    assert stage([order("K1")], customers=[customer("")]).customers == [("C1", "UNKNOWN")]


@pytest.mark.parametrize("countries, expected", [
    ([customer("ES"), customer("ES", NEXT_DAY)], "ES"),
    ([customer("ES"), customer("FR", NEXT_DAY)], "FR"),
    ([customer("ES"), customer("FR")], "FR"),
    ([customer("ES"), customer("FR", NEXT_DAY), customer("", "2026-12-17")], "FR"),
], ids=["repetido", "cambia", "cambia-en-la-misma-carpeta", "vacio-no-borra"])
def test_last_known_country_is_used_and_the_order_counts_once(stage, countries, expected):
    result = stage([order("K1")], customers=countries)
    assert result.customers == [("C1", expected)]


@pytest.mark.parametrize("customer_id, expected", [("C9", "C9"), ("", "UNKNOWN")])
def test_order_of_an_unknown_customer_counts(stage, customer_id, expected):
    no_id = customer("FR")
    no_id[1]["customer_id"] = ""  # no es el cliente de los pedidos sin cliente
    result = stage([order("K1", customer_id=customer_id)], customers=[customer(), no_id])
    assert result.customers == [(expected, "UNKNOWN")]
    assert result.sales == {"K1": 1000}
    assert result.rejected == []


# --- Con el pipeline y los datos reales ---------------------------------------------------

def test_real_data_first_week(tmp_path):
    """Días 1 a 7. Cifras de E16: 156 ventas y 18490.74 EUR."""
    for n in range(1, 8):
        day = f"2026-09-0{n}"
        shutil.copytree(ROOT / "data" / "inbox" / day, tmp_path / "inbox" / day)
    run(tmp_path / "inbox", REFERENCE, tmp_path / "out")
    with closing(sqlite3.connect(tmp_path / "out" / "warehouse.db")) as conn:
        assert conn.execute("SELECT COUNT(*), COUNT(DISTINCT order_id), SUM(gross_cents) "
                            "FROM sales").fetchone() == (156, 156, 1849074)
        assert conn.execute("SELECT * FROM rejected WHERE source = 'orders'").fetchall() == []

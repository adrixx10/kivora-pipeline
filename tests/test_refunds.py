"""Clasificación de devoluciones, kivora/refunds.py (KIV-101: R6 a R9, R13 y R15).

`refunds.classify(conn)` se ejecuta después de staging.sql:

- crea `accepted_refunds`: una fila por devolución aceptada, con refund_id, order_id,
  customer_id, refund_day (Madrid), amount y currency (los originales) y refund_cents (EUR);
- añade las demás a `rejected`, con un solo motivo.

Por defecto (acceptance/kiv_101.py): cliente C1 (ES), pedido K1 de 10.00 EUR, cobrado, a
las 12:00 UTC del 2026-12-15, y devoluciones del día siguiente.
"""

import shutil
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from acceptance.harness import write_inbox
from acceptance.kiv_101 import customer, order, paid, payment, refund
from kivora import ingest, values
from kivora.pipeline import run

ROOT = Path(__file__).resolve().parent.parent
REFERENCE = ROOT / "data" / "reference"
STAGING = ROOT / "sql" / "staging.sql"
TEN, ELEVEN, TWELVE = (f"2026-12-16T{hour}:00:00Z" for hour in (10, 11, 12))
BEFORE = "2026-12-14T10:00:00Z"


class Result:
    def __init__(self, conn):
        self.conn = conn

    def query(self, sql):
        return self.conn.execute(sql).fetchall()

    @property
    def accepted(self):
        """{devolución: céntimos de euro}"""
        rows = self.query("SELECT refund_id, refund_cents FROM accepted_refunds")
        assert len(rows) == len(dict(rows)), "hay devoluciones repetidas en accepted_refunds"
        return dict(rows)

    @property
    def rejected(self):
        """Todas las filas de `rejected`: también las de pedidos."""
        return [",".join(row) for row in self.query(
            "SELECT source, record_id, reason, day, amount, currency FROM rejected "
            "ORDER BY 1, 2, 3, 4, 5, 6")]


@pytest.fixture
def classify(tmp_path):
    """Carga un inbox con estos registros, ejecuta staging.sql y clasifica."""
    from kivora import refunds as module  # aquí, para que cada test falle por separado

    with closing(sqlite3.connect(":memory:")) as conn:
        def build(refunds, orders=None, payments=None):
            orders = [order("K1")] if orders is None else orders
            write_inbox(tmp_path / "inbox", {
                "orders": orders, "refunds": refunds, "customers": [customer()],
                "payments": paid(orders) if payments is None else payments})
            ingest.load_inbox(conn, tmp_path / "inbox")
            ingest.load_reference(conn, REFERENCE)
            values.register(conn)
            conn.executescript(STAGING.read_text(encoding="utf-8"))
            module.classify(conn)
            return Result(conn)
        yield build


# --- Una devolución aceptada (R3, R4) ---------------------------------------------------

def test_accepted_refund_has_customer_madrid_day_and_cents(classify):
    result = classify([refund("R1", "K1", "2026-12-16T23:30:00Z", 7.33, "GBP")],
                      [order("K1", "57.33", customer_id="C9", currency="GBP")])
    assert result.query("SELECT refund_id, order_id, customer_id, refund_day, amount, currency, "
                        "refund_cents FROM accepted_refunds") == [
        ("R1", "K1", "C9", "2026-12-17", "7.33", "GBP", 858)]
    assert result.rejected == []


def test_refund_of_an_order_without_customer_is_unknown(classify):
    result = classify([refund("R1", "K1", TEN, 5)], [order("K1", customer_id="")])
    assert result.query("SELECT customer_id FROM accepted_refunds") == [("UNKNOWN",)]


def test_without_refunds_the_table_is_empty(classify):
    result = classify([])
    assert result.accepted == {}
    assert result.rejected == []


# --- Duplicados (R6) --------------------------------------------------------------------

@pytest.mark.parametrize("last, cents", [
    pytest.param(refund("R1", "K1", TEN, 4), 400, id="igual-en-la-misma-carpeta"),
    pytest.param(refund("R1", "K1", TEN, 4, folder="2026-12-17"), 400, id="igual-otro-dia"),
    pytest.param(refund("R1", "K1", TEN, 7), 700, id="otro-importe-misma-carpeta"),
    pytest.param(refund("R1", "K1", TEN, 7, folder="2026-12-17"), 700, id="otro-importe-otro-dia"),
    # Gana la carpeta más reciente, no la fecha de la devolución.
    pytest.param(refund("R1", "K1", "2026-12-15T13:00:00Z", 7, folder="2026-12-17"), 700,
                 id="con-fecha-anterior"),
])
def test_repeated_refund_counts_once(classify, last, cents):
    result = classify([refund("R1", "K1", TEN, 4), last])
    assert result.accepted == {"R1": cents}
    assert result.rejected == []


def test_last_copy_is_used_even_if_it_is_impossible(classify):
    """No se vuelve a la anterior, y se informa una sola vez, con la carpeta de la última."""
    result = classify([refund("R1", "K1", TEN, 4),
                       refund("R1", "K1", TEN, -4, folder="2026-12-17")])
    assert result.accepted == {}
    assert result.rejected == ["refunds,R1,invalid_amount,2026-12-17,-4,EUR"]


# --- Motivos de rechazo (R7, R8, R13 a R15) -----------------------------------------------

def test_refund_without_order_is_rejected(classify):
    result = classify([refund("R1", "K9", TEN, 5), refund("R2", None, TEN, 5)])
    assert result.accepted == {}
    assert result.rejected == ["refunds,R1,order_not_found,2026-12-16,5.00,EUR",
                               "refunds,R2,order_not_found,2026-12-16,5.00,EUR"]


@pytest.mark.parametrize("amount", [None, ""])
def test_null_refund_amount_is_rejected(classify, amount):
    result = classify([refund("R1", "K1", TEN, amount)])
    assert result.accepted == {}
    assert result.rejected == ["refunds,R1,invalid_amount,2026-12-16,,EUR"]


@pytest.mark.parametrize("amount, shown", [(0, "0"), (-5, "-5"), ("cinco", "cinco")])
def test_impossible_amount_is_shown_as_it_came(classify, amount, shown):
    result = classify([refund("R1", "K1", TEN, amount)])
    assert result.accepted == {}
    assert result.rejected == [f"refunds,R1,invalid_amount,2026-12-16,{shown},EUR"]


@pytest.mark.parametrize("at", ["ayer", "", None, "2026-12-16T10:00:00"])
def test_unreadable_date_is_rejected(classify, at):
    result = classify([refund("R1", "K1", at, 5, folder="2026-12-16")])
    assert result.accepted == {}
    assert result.rejected == ["refunds,R1,invalid_date,2026-12-16,5.00,EUR"]


@pytest.mark.parametrize("currency, shown", [("JPY", "JPY"), ("", ""), (None, "")])
def test_unknown_currency_is_rejected(classify, currency, shown):
    result = classify([refund("R1", "K1", TEN, 5, currency)])
    assert result.accepted == {}
    assert result.rejected == [f"refunds,R1,unknown_currency,2026-12-16,5.00,{shown}"]


def test_every_refund_without_id_is_rejected(classify):
    """No se pueden comparar entre sí, así que no son duplicados."""
    result = classify([refund(None, "K1", TEN, 2), refund("", "K1", TEN, 2)])
    assert result.accepted == {}
    assert result.rejected == ["refunds,,missing_id,2026-12-16,2.00,EUR"] * 2


def test_refund_of_a_rejected_order_is_rejected_and_the_order_stays(classify):
    result = classify([refund("R1", "K1", TEN, 5)], [order("K1", "1000", currency="JPY")])
    assert result.accepted == {}
    assert result.rejected == ["orders,K1,unknown_currency,2026-12-15,1000.00,JPY",
                               "refunds,R1,order_rejected,2026-12-16,5.00,EUR"]


def test_refund_of_a_cancelled_order_is_rejected(classify):
    result = classify([refund("R1", "K1", TEN, 5)], [order("K1", status="cancelled")])
    assert result.accepted == {}
    assert result.rejected == ["refunds,R1,order_cancelled,2026-12-16,5.00,EUR"]


def test_refund_of_an_unpaid_order_is_rejected(classify):
    result = classify([refund("R1", "K1", TEN, 5)], payments=[payment("K1", status="failed")])
    assert result.accepted == {}
    assert result.rejected == ["refunds,R1,order_not_paid,2026-12-16,5.00,EUR"]


def test_refund_in_another_currency_is_rejected(classify):
    result = classify([refund("R1", "K1", TEN, 5, "USD")])
    assert result.accepted == {}
    assert result.rejected == ["refunds,R1,currency_mismatch,2026-12-16,5.00,USD"]


@pytest.mark.parametrize("at, reason", [
    ("2026-12-15T11:59:59Z", "refund_before_order"),
    ("2026-12-15T12:30:00+01:00", "refund_before_order"),  # 11:30 UTC, aunque el texto sea mayor
    ("2026-12-15T12:00:00Z", None),  # en el mismo instante no es anterior
    ("2026-12-15T11:30:00-01:00", None),  # 12:30 UTC, aunque el texto sea menor
])
def test_refund_before_its_order_is_rejected(classify, at, reason):
    result = classify([refund("R1", "K1", at, 5)])
    assert result.accepted == ({} if reason else {"R1": 500})
    assert result.rejected == ([f"refunds,R1,{reason},2026-12-15,5.00,EUR"] if reason else [])


@pytest.mark.parametrize("record, state, reason", [
    (refund("", "K9", "ayer", 5, folder="2026-12-16"), {}, "missing_id"),
    (refund("R1", "K9", "ayer", -5, folder="2026-12-16"), {}, "invalid_date"),
    (refund("R1", "K9", TEN, -5, "JPY"), {}, "invalid_amount"),
    (refund("R1", "K9", TEN, 5, "JPY"), {}, "unknown_currency"),
    (refund("R1", "K1", TEN, 5, "USD"), {"status": "cancelled"}, "order_cancelled"),
    (refund("R1", "K1", BEFORE, 5, "USD"), {}, "currency_mismatch"),
    (refund("R1", "K1", BEFORE, 50), {}, "refund_before_order"),
])
def test_only_the_first_reason_is_given(classify, record, state, reason):
    """Cada caso tiene, al menos, dos motivos de R15."""
    result = classify([record], [order("K1", **state)])
    assert result.accepted == {}
    assert [row.split(",")[2] for row in result.rejected] == [reason]


# --- Límite del pedido (R9) ---------------------------------------------------------------

def test_several_refunds_of_one_order_all_count(classify):
    result = classify([refund("R1", "K1", TEN, 2), refund("R2", "K1", ELEVEN, 3.5)])
    assert result.accepted == {"R1": 200, "R2": 350}
    assert result.rejected == []


def test_full_refund_is_accepted(classify):
    assert classify([refund("R1", "K1", TEN, 10)]).accepted == {"R1": 1000}


def test_excess_is_rejected_whole_and_a_later_one_that_fits_is_accepted(classify):
    result = classify([refund("R1", "K1", TEN, 6), refund("R2", "K1", ELEVEN, 5),
                       refund("R3", "K1", TWELVE, 4)])
    assert result.accepted == {"R1": 600, "R3": 400}
    assert result.rejected == ["refunds,R2,exceeds_order_amount,2026-12-16,5.00,EUR"]


def test_refunds_are_accepted_by_moment_and_not_by_arrival_or_text(classify):
    """R2 llega después y su texto es mayor, pero ocurrió antes: 09:30 UTC."""
    result = classify([refund("R1", "K1", TEN, 6),
                       refund("R2", "K1", "2026-12-16T10:30:00+01:00", 6, folder="2026-12-17")])
    assert result.accepted == {"R2": 600}
    assert result.rejected == ["refunds,R1,exceeds_order_amount,2026-12-16,6.00,EUR"]


def test_ties_are_decided_by_refund_id(classify):
    """El mismo instante, escrito de dos formas."""
    result = classify([refund("R2", "K1", TEN, 6),
                       refund("R1", "K1", "2026-12-16T11:00:00+01:00", 6)])
    assert result.accepted == {"R1": 600}
    assert result.rejected == ["refunds,R2,exceeds_order_amount,2026-12-16,6.00,EUR"]


def test_each_order_has_its_own_limit(classify):
    result = classify([refund("R1", "K1", TEN, 10), refund("R2", "K2", ELEVEN, 10)],
                      [order("K1"), order("K2")])
    assert result.accepted == {"R1": 1000, "R2": 1000}


def test_rejected_and_repeated_refunds_do_not_use_up_the_order(classify):
    result = classify([refund("R1", "K1", TEN, 5, "USD"), refund("R2", "K1", TEN, 10),
                       refund("R2", "K1", TEN, 10, folder="2026-12-17")])
    assert result.accepted == {"R2": 1000}
    assert result.rejected == ["refunds,R1,currency_mismatch,2026-12-16,5.00,USD"]


def test_limit_is_the_amount_of_the_last_version(classify):
    result = classify([refund("R1", "K1", TEN, 6)],
                      [order("K1"), order("K1", "5.00", folder="2026-12-16",
                                          updated_at="2026-12-16T09:00:00Z")])
    assert result.accepted == {}
    assert result.rejected == ["refunds,R1,exceeds_order_amount,2026-12-16,6.00,EUR"]


def test_limit_is_compared_in_the_currency_of_the_order(classify):
    """Cada 0.50 GBP son 0.59 EUR: suman 1.18, más que el pedido (1.17), pero en GBP caben."""
    result = classify([refund("R1", "K1", TEN, 0.5, "GBP"), refund("R2", "K1", ELEVEN, 0.5, "GBP")],
                      [order("K1", "1.00", currency="GBP")])
    assert result.accepted == {"R1": 59, "R2": 59}
    assert result.rejected == []


def test_limit_is_exact(classify):
    """Con números binarios, 0.10 + 0.20 supera 0.30."""
    result = classify([refund("R1", "K1", TEN, 0.1), refund("R2", "K1", ELEVEN, 0.2)],
                      [order("K1", "0.30")])
    assert result.accepted == {"R1": 10, "R2": 20}


# --- Los dos formatos (KIV-102: R6, R14, R25 a R27) ------------------------------------------

def received(refund_id="R1", at=TEN, folder="2026-12-16", order_id="K1", currency="EUR", **fields):
    """Una devolución que solo trae los importes y el `reason` que se indiquen."""
    return folder, {"refund_id": refund_id, "order_id": order_id, "refunded_at": at,
                    "currency": currency, **fields}


@pytest.mark.parametrize("extra", [
    {}, {"reason": None}, {"reason": "talla incorrecta"}, {"reason": 7}, {"reason": {"a": [1]}},
], ids=["sin-reason", "null", "texto", "numero", "objeto"])
def test_new_format_is_accepted_whatever_the_reason(classify, extra):
    result = classify([received(refund_amount=7.33, currency="GBP", **extra)],
                      [order("K1", "57.33", currency="GBP")])
    assert result.query("SELECT refund_id, amount, currency, refund_cents "
                        "FROM accepted_refunds") == [("R1", "7.33", "GBP", 858)]
    assert result.rejected == []


@pytest.mark.parametrize("first, second", [("amount", "refund_amount"),
                                           ("refund_amount", "amount")])
def test_one_file_can_mix_both_formats(classify, first, second):
    result = classify([received("R1", **{first: 2}), received("R2", **{second: 3})])
    assert result.accepted == {"R1": 200, "R2": 300}
    assert result.rejected == []


@pytest.mark.parametrize("empty", [None, ""], ids=["null", "vacio"])
@pytest.mark.parametrize("used, other", [("amount", "refund_amount"),
                                         ("refund_amount", "amount")])
def test_a_field_without_a_value_does_not_count(classify, used, other, empty):
    result = classify([received(**{used: 4, other: empty})])
    assert result.accepted == {"R1": 400}
    assert result.rejected == []


@pytest.mark.parametrize("amounts", [
    {"refund_amount": None}, {"refund_amount": ""}, {"amount": None, "refund_amount": None},
    {"amount": "", "refund_amount": ""}, {"amount": None, "refund_amount": ""}, {},
], ids=["null", "vacio", "dos-null", "dos-vacios", "null-y-vacio", "ninguno"])
def test_without_any_value_the_amount_is_invalid(classify, amounts):
    result = classify([received(**amounts)])
    assert result.accepted == {}
    assert result.rejected == ["refunds,R1,invalid_amount,2026-12-16,,EUR"]


@pytest.mark.parametrize("amount, shown", [(0, "0"), (-5, "-5"), ("cinco", "cinco")])
def test_impossible_new_amount_is_shown_as_it_came(classify, amount, shown):
    result = classify([received(refund_amount=amount)])
    assert result.accepted == {}
    assert result.rejected == [f"refunds,R1,invalid_amount,2026-12-16,{shown},EUR"]


def test_rejected_new_refund_shows_its_amount_and_not_the_reason_of_the_shop(classify):
    result = classify([received(order_id="K9", refund_amount=5, reason="talla incorrecta")])
    assert result.rejected == ["refunds,R1,order_not_found,2026-12-16,5.00,EUR"]


@pytest.mark.parametrize("first, second", [("amount", "refund_amount"),
                                           ("refund_amount", "amount")])
def test_both_formats_share_the_limit_of_the_order(classify, first, second):
    result = classify([received("R1", TEN, **{first: 6}), received("R2", ELEVEN, **{second: 5}),
                       received("R3", TWELVE, **{first: 4})])
    assert result.accepted == {"R1": 600, "R3": 400}
    assert result.rejected == ["refunds,R2,exceeds_order_amount,2026-12-16,5.00,EUR"]


@pytest.mark.parametrize("folder", ["2026-12-16", "2026-12-17"], ids=["misma-carpeta", "otro-dia"])
@pytest.mark.parametrize("first, last", [("amount", "refund_amount"),
                                         ("refund_amount", "amount")])
def test_last_copy_is_used_whatever_its_format(classify, first, last, folder):
    """El orden de llegada decide, no el formato (D5)."""
    result = classify([received(**{first: 5}), received(folder=folder, **{last: 7})])
    assert result.accepted == {"R1": 700}
    assert result.rejected == []


def test_last_copy_in_the_new_format_is_used_even_if_it_is_impossible(classify):
    """P16: no se vuelve a la copia anterior, aunque sea del otro formato."""
    result = classify([received(amount=4), received(folder="2026-12-17", refund_amount=-4)])
    assert result.accepted == {}
    assert result.rejected == ["refunds,R1,invalid_amount,2026-12-17,-4,EUR"]


# --- Dos importes en la misma devolución (KIV-102: R14, R15 y R26) ---------------------------

@pytest.mark.parametrize("old, new, shown", [
    (4, 5, "5.00"), (5, 4, "4.00"), (4, 4.01, "4.01"),
    (4, "abc", "abc"), ("abc", 4, "4.00"), (4, -5, "-5"), (4, 0, "0"),
    (4, "1e999999", "1e999999"),  # desmesurado: se rechaza y no detiene el pipeline (R20)
])
def test_different_amounts_are_a_conflict_and_the_new_one_is_shown(classify, old, new, shown):
    result = classify([received(amount=old, refund_amount=new)])
    assert result.accepted == {}
    assert result.rejected == [f"refunds,R1,amount_conflict,2026-12-16,{shown},EUR"]


@pytest.mark.parametrize("old, new", [(4, 4.00), ("4", 4), (4, "4.00")])
def test_equal_amounts_count_once(classify, old, new):
    result = classify([received(amount=old, refund_amount=new)])
    assert result.accepted == {"R1": 400}
    assert result.rejected == []


@pytest.mark.parametrize("old, new, shown", [
    (-5, -5.0, "-5.0"), ("abc", "abc", "abc"), (0, 0.0, "0.0"),
    ("1e999999", "1e999999", "1e999999")])
def test_equal_but_impossible_amounts_are_invalid_and_not_a_conflict(classify, old, new, shown):
    result = classify([received(amount=old, refund_amount=new)])
    assert result.accepted == {}
    assert result.rejected == [f"refunds,R1,invalid_amount,2026-12-16,{shown},EUR"]


@pytest.mark.parametrize("changes, reason", [
    ({"refund_id": ""}, "missing_id"),
    ({"at": "ayer"}, "invalid_date"),
    ({"currency": "JPY"}, "amount_conflict"),
    ({"order_id": "K9"}, "amount_conflict"),
    ({"currency": "USD"}, "amount_conflict"),
    ({"at": BEFORE}, "amount_conflict"),
], ids=["sin-id", "fecha", "moneda-desconocida", "sin-pedido", "otra-moneda", "anterior"])
def test_conflict_goes_after_the_date_and_before_the_rest(classify, changes, reason):
    """Q2: un solo motivo. Los dos importes, además, superan el pedido."""
    result = classify([received(**changes, amount=40, refund_amount=50)])
    assert result.accepted == {}
    assert [row.split(",")[2] for row in result.rejected] == [reason]


def test_conflict_in_an_old_copy_does_not_matter(classify):
    result = classify([received(amount=4, refund_amount=5),
                       received(folder="2026-12-17", refund_amount=5)])
    assert result.accepted == {"R1": 500}
    assert result.rejected == []


def test_conflict_in_the_last_copy_rejects_the_refund(classify):
    """No se recupera la anterior, aunque fuera correcta (P16)."""
    result = classify([received(amount=4),
                       received(folder="2026-12-17", amount=4, refund_amount=5)])
    assert result.accepted == {}
    assert result.rejected == ["refunds,R1,amount_conflict,2026-12-17,5.00,EUR"]


def test_conflict_does_not_use_up_the_order(classify):
    result = classify([received("R1", TEN, amount=4, refund_amount=5),
                       received("R2", ELEVEN, refund_amount=10)])
    assert result.accepted == {"R2": 1000}
    assert result.rejected == ["refunds,R1,amount_conflict,2026-12-16,5.00,EUR"]


# --- Con el pipeline y los datos reales ---------------------------------------------------

def test_real_data_with_both_formats(tmp_path):
    """Días 1 a 10: 46 devoluciones únicas, 41 aceptadas (1576.04 EUR, E43) y 5 rechazadas."""
    for n in range(1, 11):
        day = f"2026-09-{n:02}"
        shutil.copytree(ROOT / "data" / "inbox" / day, tmp_path / "inbox" / day)
    run(tmp_path / "inbox", REFERENCE, tmp_path / "out")
    with closing(sqlite3.connect(tmp_path / "out" / "warehouse.db")) as conn:
        result = Result(conn)
        assert result.query("SELECT COUNT(DISTINCT refund_id) FROM raw_refunds") == [(46,)]
        assert len(result.accepted) == 41
        assert sum(result.accepted.values()) == 157604
        assert len(result.rejected) == 5


def test_real_data_first_week(tmp_path):
    """Días 1 a 7: 31 devoluciones únicas, 28 aceptadas (1264.19 EUR, E18) y 3 rechazadas."""
    for n in range(1, 8):
        day = f"2026-09-0{n}"
        shutil.copytree(ROOT / "data" / "inbox" / day, tmp_path / "inbox" / day)
    run(tmp_path / "inbox", REFERENCE, tmp_path / "out")
    with closing(sqlite3.connect(tmp_path / "out" / "warehouse.db")) as conn:
        result = Result(conn)
        assert result.query("SELECT COUNT(DISTINCT refund_id) FROM raw_refunds") == [(31,)]
        assert len(result.accepted) == 28
        assert sum(result.accepted.values()) == 126419
        assert result.rejected == [
            "refunds,R-1003,order_not_found,2026-09-05,25.00,EUR",
            "refunds,R-1005,order_cancelled,2026-09-05,75.00,EUR",
            "refunds,R-1009,exceeds_order_amount,2026-09-07,50.00,USD",
        ]

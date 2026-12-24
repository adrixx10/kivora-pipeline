"""Controles de calidad, kivora/quality.py y quality_report.json (KIV-101: R16, R17 y R24).

`quality.checks(conn)` devuelve los siete controles, en el orden de R16. Los cinco primeros
se miden sobre las tablas finales; los dos últimos (el séptimo es de KIV-102), sobre la entrada. Un control que nunca falla no controla nada: aquí se altera una tabla ya
calculada y se exige que falle su control, con el número exacto de registros, y ninguno más.

Los datos de partida están en `INBOX`. Todos los controles pasan con ellos.
"""

import json
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from acceptance.harness import CHECKS, write_inbox
from acceptance.kiv_101 import customer, order, paid, refund
from kivora.__main__ import main
from kivora.pipeline import run

REFERENCE = Path(__file__).resolve().parent.parent / "data" / "reference"
NET, LIMIT, ONE_ROW, GROSS, REFUNDS, FILES, *_ = CHECKS
D16, D17 = "2026-12-16T10:00:00Z", "2026-12-17T10:00:00Z"

ORDERS = [order("K1"), order("K2", "1.00", customer_id="C2", currency="GBP")]
INBOX = {
    "orders": ORDERS, "payments": paid(ORDERS), "customers": [customer()],
    # Aceptadas: R1, R2 y R5. Rechazadas: R3 (sin pedido) y la que no tiene refund_id.
    "refunds": [refund("R1", "K1", D16, 4), refund("R2", "K1", D17, 3),
                refund("R3", "K9", D16, 5), refund(None, "K1", D16, 2),
                refund("R5", "K2", D16, 0.5, "GBP")],
}
REFUND_ONLY_ROW = "metric_date = '2026-12-16' AND customer_id = 'C1'"


@pytest.fixture(scope="module")
def warehouse(tmp_path_factory):
    folder = tmp_path_factory.mktemp("quality")
    write_inbox(folder / "inbox", INBOX)
    run(folder / "inbox", REFERENCE, folder / "out")
    return folder / "out" / "warehouse.db"


@pytest.fixture
def failing(warehouse):
    """{control: registros} de los que fallan, tras alterar una copia de las tablas."""
    from kivora import quality  # aquí, para que cada test falle por separado

    def check(*changes):
        with closing(sqlite3.connect(":memory:")) as conn:
            with closing(sqlite3.connect(warehouse)) as source:
                source.backup(conn)
            for sql in changes:
                assert conn.execute(sql).rowcount > 0, f"no altera nada: {sql}"
            result = quality.checks(conn)
        assert [c["name"] for c in result] == list(CHECKS)
        assert all(c["passed"] is (c["failed_records"] == 0) for c in result)
        return {c["name"]: c["failed_records"] for c in result if not c["passed"]}
    return check


def test_every_check_passes_with_the_real_result(failing):
    assert failing() == {}


# --- Cada control sabe fallar --------------------------------------------------------------

@pytest.mark.parametrize("change, records", [
    (f"UPDATE daily_customer_metrics SET net_amount = '-3.99' WHERE {REFUND_ONLY_ROW}", 1),
    (f"UPDATE daily_customer_metrics SET net_amount = '4.00' WHERE {REFUND_ONLY_ROW}", 1),
    ("UPDATE daily_customer_metrics SET net_amount = '99.99'", 5),
], ids=["un-centimo", "signo", "todas-las-filas"])
def test_wrong_net_is_detected(failing, change, records):
    assert failing(change) == {NET: records}


@pytest.mark.parametrize("change, orders", [
    ("UPDATE accepted_refunds SET amount = '10.01' WHERE refund_id = 'R1'", 1),
    ("UPDATE accepted_refunds SET amount = '7.01' WHERE refund_id = 'R1'", 1),
    ("UPDATE accepted_refunds SET amount = '1.01' WHERE refund_id = 'R5'", 1),
    ("UPDATE accepted_refunds SET amount = '50.00'", 2),
    ("UPDATE accepted_refunds SET order_id = 'K9' WHERE refund_id = 'R1'", 1),
], ids=["una-sola", "sumadas", "en-la-moneda-del-pedido", "cuenta-pedidos", "sin-venta"])
def test_refunds_over_the_order_are_detected(failing, change, orders):
    """1.01 GBP superan 1.00 GBP. Tres devoluciones excesivas de dos pedidos cuentan 2."""
    assert failing(change) == {LIMIT: orders}


def test_refunds_equal_to_the_order_pass(failing):
    assert failing("UPDATE accepted_refunds SET amount = '7.00' WHERE refund_id = 'R1'") == {}


@pytest.mark.parametrize("country, copies", [("country", 1), ("country", 2), ("'FR'", 1)],
                         ids=["repetida", "dos-veces", "con-otro-pais"])
def test_repeated_rows_are_detected(failing, country, copies):
    """Cuenta las filas que sobran. La fila repetida no tiene ventas: el bruto no cambia."""
    copy = ("INSERT INTO daily_customer_metrics SELECT metric_date, customer_id, "
            f"{country}, orders_count, gross_amount, refunded_amount, net_amount, "
            "refunds_count, last_purchase_date FROM daily_customer_metrics "
            f"WHERE {REFUND_ONLY_ROW} LIMIT 1")
    assert failing(*[copy] * copies) == {ONE_ROW: copies}


@pytest.mark.parametrize("change", [
    "UPDATE daily_sales SET gross_amount = '10.01' WHERE country = 'ES'",
    "DELETE FROM daily_sales WHERE country = 'ES'",
    "DELETE FROM daily_sales",
], ids=["un-centimo", "falta-una-fila", "vacia"])
def test_different_gross_is_detected(failing, change):
    assert failing(change) == {GROSS: 1}


@pytest.mark.parametrize("changes, refunds", [
    (["DELETE FROM accepted_refunds WHERE refund_id = 'R1'"], 1),
    (["DELETE FROM rejected WHERE record_id = 'R3'"], 1),
    (["DELETE FROM rejected WHERE record_id = ''"], 1),
    (["DELETE FROM rejected"], 2),
    (["INSERT INTO rejected SELECT 'refunds', refund_id, 'x', '', '', '' "
      "FROM accepted_refunds WHERE refund_id = 'R1'"], 1),
    # Falta R3, y un pedido rechazado con el mismo código no la sustituye.
    (["UPDATE rejected SET source = 'orders' WHERE record_id = 'R3'"], 1),
    # Falta R1 y sobra R3: el número total coincide, pero hay dos diferencias.
    (["DELETE FROM accepted_refunds WHERE refund_id = 'R1'",
      "INSERT INTO rejected SELECT * FROM rejected WHERE record_id = 'R3'"], 2),
], ids=["falta-aceptada", "falta-rechazada", "falta-sin-id", "faltan-dos",
        "usada-y-rechazada", "es-un-pedido", "falta-una-y-sobra-otra"])
def test_lost_or_repeated_refunds_are_detected(failing, changes, refunds):
    assert failing(*changes) == {REFUNDS: refunds}


def test_unreadable_files_are_counted(failing):
    assert failing("INSERT INTO unreadable_files VALUES ('2026-12-15/orders.csv'), "
                   "('2026-12-16/refunds.json')") == {FILES: 2}


# --- El fichero --------------------------------------------------------------------------------

def execute(folder):
    code = main(["--inbox", str(folder / "inbox"), "--reference", str(REFERENCE),
                 "--out", str(folder / "out")])
    return code, (folder / "out" / "quality_report.json").read_bytes().decode("utf-8")


def expected(**failed):
    return {"checks": [{"name": name, "passed": name not in failed,
                        "failed_records": failed.get(name, 0)} for name in CHECKS]}


def test_report_has_the_format_of_the_ticket(tmp_path):
    write_inbox(tmp_path / "inbox", INBOX)
    code, text = execute(tmp_path)
    assert code == 0
    assert text.endswith("\n") and "\r" not in text
    assert json.loads(text) == expected()


def test_without_any_record_every_check_passes(tmp_path):
    write_inbox(tmp_path / "inbox", {"orders": [], "payments": [], "refunds": [],
                                     "customers": [customer()]})
    assert json.loads(execute(tmp_path)[1]) == expected()


def test_a_failed_check_does_not_stop_the_pipeline(tmp_path, monkeypatch):
    """Se simula un error del pipeline: se pierde una devolución al clasificarlas."""
    from kivora import refunds
    classify = refunds.classify

    def lose_one(conn):
        classify(conn)
        conn.execute("DELETE FROM rejected WHERE record_id = 'R3'")

    monkeypatch.setattr(refunds, "classify", lose_one)
    write_inbox(tmp_path / "inbox", INBOX)
    code, text = execute(tmp_path)
    assert code == 0
    assert json.loads(text) == expected(all_refunds_used_or_rejected=1)
    for name in ("daily_sales", "top_customers", "daily_customer_metrics", "rejected"):
        assert (tmp_path / "out" / f"{name}.csv").is_file()


def test_damaged_and_missing_files_are_reported(tmp_path):
    write_inbox(tmp_path / "inbox", INBOX)
    (tmp_path / "inbox" / "2026-12-17" / "refunds.json").write_text('[{"refund_id"',
                                                                   encoding="utf-8")
    (tmp_path / "inbox" / "2026-12-16" / "customers.csv").unlink()
    code, text = execute(tmp_path)
    assert code == 0
    assert json.loads(text) == expected(all_input_files_readable=2)


# --- Campos obligatorios de las devoluciones (KIV-102: R16 y R28) ------------------------------

FIELDS = "all_refunds_have_required_fields"
OLD = {"refund_id": "R1", "order_id": "K1", "refunded_at": D16, "amount": 4, "currency": "EUR"}
NEW = {"refund_id": "R2", "order_id": "K1", "refunded_at": D16, "refund_amount": 3,
       "currency": "EUR", "reason": "talla incorrecta"}
EVERY_FIELD = [*((OLD, field) for field in OLD), (NEW, "refund_amount")]


def without(row, *fields):
    return {field: value for field, value in row.items() if field not in fields}


@pytest.fixture
def failing_with(tmp_path):
    """{control: registros} de los que fallan con unas devoluciones: {carpeta: [registros]}.

    Exige que el control nuevo exista y sea el último: si no, "no falla" no probaría nada.
    """
    def check(refunds, change=lambda inbox: None):
        write_inbox(tmp_path / "inbox", {
            **INBOX, "refunds": [(day, row) for day, rows in refunds.items() for row in rows]})
        change(tmp_path / "inbox")
        code, text = execute(tmp_path)
        assert code == 0
        checks = json.loads(text)["checks"]
        assert [c["name"] for c in checks] == [NET, LIMIT, ONE_ROW, GROSS, REFUNDS, FILES, FIELDS]
        assert all(c["passed"] is (c["failed_records"] == 0) for c in checks)
        return {c["name"]: c["failed_records"] for c in checks if not c["passed"]}
    return check


@pytest.mark.parametrize("row, field", EVERY_FIELD, ids=[field for _, field in EVERY_FIELD])
def test_a_missing_field_is_detected(failing_with, row, field):
    """Dos devoluciones sin el campo y una completa cuentan 2, y no falla ningún otro."""
    second = without({**row, "refund_id": "R8"}, field)
    complete = {**NEW, "refund_id": "R9", "refund_amount": 1}
    assert failing_with({"2026-12-16": [without(row, field), second, complete]}) == {FIELDS: 2}


def test_a_renamed_amount_is_detected(failing_with):
    """El caso de KIV-102: la tienda cambia el nombre del campo."""
    assert failing_with({"2026-12-16": [
        {**without(OLD, "amount"), "importe": 4}]}) == {FIELDS: 1}


def test_a_refund_without_several_fields_counts_once(failing_with):
    assert failing_with({"2026-12-16": [{"refund_id": "R1"}, {}]}) == {FIELDS: 2}


@pytest.mark.parametrize("row", [
    OLD, NEW, {**OLD, "refund_amount": 4}, without(NEW, "reason"), {**NEW, "reason": None},
], ids=["formato-antiguo", "formato-nuevo", "los-dos-importes", "sin-reason", "reason-null"])
def test_a_complete_refund_passes(failing_with, row):
    assert failing_with({"2026-12-16": [row]}) == {}


@pytest.mark.parametrize("value", [None, ""], ids=["null", "vacio"])
@pytest.mark.parametrize("row, field", EVERY_FIELD, ids=[field for _, field in EVERY_FIELD])
def test_a_field_without_a_value_is_not_missing(failing_with, row, field, value):
    """El campo ha llegado (D4 y Q5): se rechaza la devolución, pero el formato es bueno."""
    assert failing_with({"2026-12-16": [{**row, field: value}]}) == {}


def test_every_copy_received_is_counted(failing_with):
    """Q3: también una copia antigua a la que sustituye otra completa."""
    incomplete = without(OLD, "amount")
    assert failing_with({"2026-12-16": [incomplete, incomplete],
                         "2026-12-17": [OLD]}) == {FIELDS: 2}


def test_refunds_of_an_unreadable_file_are_not_counted(failing_with):
    """No se usa ninguna fila suya (R24): solo falla el control de ficheros."""
    def spoil(inbox):
        (inbox / "2026-12-17" / "refunds.json").write_text('[{"refund_id": "R7"}, 7]',
                                                           encoding="utf-8")
    assert failing_with({"2026-12-16": [OLD], "2026-12-17": [NEW]}, spoil) == {FILES: 1}

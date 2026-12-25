"""Carga de las fuentes en las tablas raw_* (KIV-101: R6, R10, R22 y R24).

La carga no limpia ni interpreta nada: guarda el texto original, la carpeta (`_day`) y la
posición en el fichero (`_row`, desde 1). Un fichero que no se puede leer entero no aporta
ninguna fila y queda anotado en `unreadable_files`.
"""

import json
import sqlite3
from contextlib import closing

import pytest

from kivora import ingest
from kivora.__main__ import main

DAY_1, DAY_2 = "2026-12-15", "2026-12-16"

ORDERS = """order_id,customer_id,created_at,updated_at,status,currency,total_amount
K1,C1,2026-12-15T10:00:00Z,2026-12-15T10:00:00Z,confirmed,EUR,10.00
K2,C1,2026-12-15T11:00:00Z,2026-12-15T11:00:00Z,confirmed,EUR,20.00
"""
CUSTOMERS = """customer_id,name,country,signup_date
C1,Begoña,ES,2025-01-01
C2,Luis,FR,2025-01-01
"""
PAYMENTS = """payment_id,order_id,paid_at,method,status,amount
P1,K1,2026-12-15T10:01:00Z,card,captured,10.00
P2,K2,2026-12-15T11:01:00Z,card,captured,20.00
"""
REFUNDS = """[
  {"refund_id": "R1", "order_id": "K1", "refunded_at": "2026-12-16T10:00:00Z",
   "amount": 4.0, "currency": "EUR"},
  {"refund_id": "R2", "order_id": "K2", "refunded_at": "2026-12-16T11:00:00Z",
   "amount": 5.0, "currency": "EUR"}
]"""
FILES = {"orders.csv": ORDERS, "customers.csv": CUSTOMERS, "payments.csv": PAYMENTS,
         "refunds.json": REFUNDS}
MISSING = None


@pytest.fixture
def inbox(tmp_path):
    """Dos días iguales, con dos registros en cada fichero."""
    for day in (DAY_1, DAY_2):
        (tmp_path / "inbox" / day).mkdir(parents=True)
        for name, text in FILES.items():
            (tmp_path / "inbox" / day / name).write_bytes(text.encode("utf-8"))
    return tmp_path / "inbox"


@pytest.fixture
def load(inbox):
    """Carga el inbox y devuelve una función para consultar las tablas."""
    with closing(sqlite3.connect(":memory:")) as conn:
        def query(sql):
            return conn.execute(sql).fetchall()

        def load_inbox():
            ingest.load_inbox(conn, inbox)
            return query
        yield load_inbox


def replace_file(inbox, name, content):
    """Cambia un fichero del segundo día, o lo borra si `content` es MISSING."""
    path = inbox / DAY_2 / name
    if content is MISSING:
        path.unlink()
    else:
        path.write_bytes(content)


def rows_per_file(query):
    """Filas cargadas de cada fichero: {(carpeta, fuente): filas}."""
    return {(day, source): count
            for source in ("orders", "customers", "payments", "refunds")
            for day, count in query(f"SELECT _day, COUNT(*) FROM raw_{source} GROUP BY _day")}


def run_pipeline(inbox, tmp_path, capsys, rates="EUR,1.0\n", encoding="utf-8"):
    """Ejecuta el programa: (código de salida, lo que muestra)."""
    reference = tmp_path / "reference"
    reference.mkdir()
    (reference / "fx_rates.csv").write_text("currency,rate_to_eur\n" + rates, encoding=encoding)
    code = main(["--inbox", str(inbox), "--reference", str(reference),
                 "--out", str(tmp_path / "out")])
    captured = capsys.readouterr()
    return code, captured.out + captured.err


# --- Devoluciones ------------------------------------------------------------

def test_refunds_are_loaded_with_folder_and_position(load):
    query = load()
    assert query("SELECT refund_id, order_id, refunded_at, amount, currency, _day, _row "
                 "FROM raw_refunds WHERE _day = '2026-12-16' ORDER BY _row") == [
        ("R1", "K1", "2026-12-16T10:00:00Z", "4.0", "EUR", DAY_2, 1),
        ("R2", "K2", "2026-12-16T11:00:00Z", "5.0", "EUR", DAY_2, 2),
    ]


def test_repeated_refund_keeps_every_appearance(load):
    """R6 se resuelve después: la carga conserva las dos, con lo necesario para elegir."""
    query = load()
    assert query("SELECT _day, _row FROM raw_refunds WHERE refund_id = 'R1' ORDER BY _day") == [
        (DAY_1, 1), (DAY_2, 1)]


@pytest.mark.parametrize("original, stored", [
    ("20.0", "20.0"),
    ("36.40", "36.40"),  # como float perdería el cero
    ("0.1234567890123456789", "0.1234567890123456789"),
    ("5", "5"),
    ("-5", "-5"),
    ("0", "0"),
    ('"doce"', "doce"),
    ("true", "true"),
    ('{"valor": "x"}', '{"valor": "x"}'),  # imposible, pero no rompe la carga (R20)
    ("null", None),
])
def test_refund_amount_keeps_its_original_text(inbox, load, original, stored):
    text = REFUNDS.replace("4.0", original)
    replace_file(inbox, "refunds.json", text.encode("utf-8"))
    query = load()
    assert query("SELECT amount, typeof(amount) FROM raw_refunds "
                 "WHERE _day = '2026-12-16' AND refund_id = 'R1'") == [
        (stored, "null" if stored is None else "text")]


@pytest.mark.parametrize("fields, stored", [
    ('"refund_amount": 36.40', (None, "36.40")),
    ('"refund_amount": null', (None, None)),
    ('"refund_amount": ""', (None, "")),
    ('"amount": 4.0, "refund_amount": 5', ("4.0", "5")),
    ('"amount": null, "refund_amount": 36.40, "reason": null', (None, "36.40")),
    ('"refund_amount": 36.40, "reason": {"nota": [1, "x"]}', (None, "36.40")),
], ids=["nuevo", "null", "vacio", "los-dos", "antiguo-null", "reason-objeto"])
def test_both_amount_fields_keep_their_original_text(inbox, load, fields, stored):
    """KIV-102, R25: la carga no elige entre los dos campos ni los convierte."""
    replace_file(inbox, "refunds.json", REFUNDS.replace('"amount": 4.0', fields).encode("utf-8"))
    query = load()
    assert query("SELECT amount, refund_amount FROM raw_refunds "
                 "WHERE _day = '2026-12-16' ORDER BY _row") == [stored, ("5.0", None)]
    assert query("SELECT * FROM unreadable_files") == []


def test_refund_without_a_field_is_loaded_as_null(inbox, load):
    """Falla el registro, no el fichero: lo rechazará R15 y el resto cuenta."""
    refunds = json.loads(REFUNDS)
    del refunds[0]["currency"]
    replace_file(inbox, "refunds.json", json.dumps(refunds).encode("utf-8"))
    query = load()
    assert query("SELECT refund_id, currency FROM raw_refunds "
                 "WHERE _day = '2026-12-16' ORDER BY _row") == [("R1", None), ("R2", "EUR")]
    assert query("SELECT * FROM unreadable_files") == []


@pytest.mark.parametrize("field", ["refund_id", "order_id", "refunded_at", "amount", "currency"])
def test_invalid_unicode_in_a_refund_does_not_stop_the_pipeline(inbox, load, tmp_path, capsys,
                                                                field):
    r"""R20: "\ud83d" es JSON válido, pero no se puede guardar en UTF-8. Queda escapado."""
    refunds = json.loads(REFUNDS)
    refunds[0][field] = "\ud83d"
    replace_file(inbox, "refunds.json", json.dumps(refunds).encode("ascii"))
    query = load()
    assert query(f"SELECT {field} FROM raw_refunds WHERE _day = '2026-12-16' "
                 "ORDER BY _row")[0] == (r"\ud83d",)
    assert query("SELECT * FROM unreadable_files") == []
    code, _ = run_pipeline(inbox, tmp_path, capsys)
    assert code == 0


@pytest.mark.parametrize("content", [MISSING, b"[]"], ids=["ausente", "lista-vacia"])
def test_day_without_refunds_is_normal(inbox, load, tmp_path, capsys, content):
    replace_file(inbox, "refunds.json", content)
    query = load()
    loaded = rows_per_file(query)
    assert (DAY_2, "refunds") not in loaded
    assert loaded[DAY_1, "refunds"] == 2
    assert query("SELECT * FROM unreadable_files") == []
    code, output = run_pipeline(inbox, tmp_path, capsys)
    assert code == 0
    assert "refunds.json" not in output


# --- Posición de las filas ---------------------------------------------------

@pytest.mark.parametrize("source, key", [
    ("orders", "order_id"), ("customers", "customer_id"), ("payments", "payment_id")])
def test_csv_rows_keep_folder_and_position(load, source, key):
    first, second = {"orders": ("K1", "K2"), "customers": ("C1", "C2"),
                     "payments": ("P1", "P2")}[source]
    query = load()
    assert query(f"SELECT {key}, _day, _row FROM raw_{source} ORDER BY _day, _row") == [
        (first, DAY_1, 1), (second, DAY_1, 2), (first, DAY_2, 1), (second, DAY_2, 2)]


# --- Ficheros ilegibles o ausentes -------------------------------------------

UNREADABLE = [
    pytest.param("refunds.json", REFUNDS.encode()[:len(REFUNDS) // 2], id="json-cortado"),
    pytest.param("refunds.json", b"", id="json-vacio"),
    pytest.param("refunds.json", b'{"refund_id": "R1"}', id="json-no-es-lista"),
    pytest.param("refunds.json", REFUNDS.replace("\n]", ",\n  7\n]").encode(),
                 id="json-con-un-elemento-que-no-es-objeto"),  # P11
    pytest.param("refunds.json", REFUNDS.replace("K2", "Kñ").encode("latin-1"),
                 id="json-no-utf8"),
    pytest.param("orders.csv", ORDERS.replace(",currency", ",moneda").encode(),
                 id="csv-sin-una-columna"),
    pytest.param("payments.csv", b"", id="csv-vacio"),
    # La primera fila es válida: tampoco se puede usar.
    pytest.param("customers.csv", CUSTOMERS.replace("Luis", "Íñigo").encode("latin-1"),
                 id="csv-no-utf8"),
    pytest.param("orders.csv", ORDERS.encode()[:-20], id="csv-cortado-en-la-ultima-fila"),
    pytest.param("orders.csv", ORDERS.replace(",EUR,10.00", ",EUR").encode(),
                 id="csv-con-una-fila-corta-en-mitad"),  # P24
    # Una coma sin comillas desplaza los valores: 10,50 contaría como 10 (docs/review.md, 2).
    pytest.param("orders.csv", ORDERS.replace("EUR,10.00", "EUR,10,50").encode(),
                 id="csv-con-coma-decimal"),
    pytest.param("customers.csv", CUSTOMERS.replace("Begoña", "García, Begoña").encode(),
                 id="csv-con-una-coma-en-el-nombre"),
    # A P2 le falta `status`, y la columna que no se usa lo tapa (docs/review.md, ronda 2, 1).
    pytest.param("payments.csv", (
        "payment_id,order_id,paid_at,method,status,amount,fee\n"
        "P1,K1,2026-12-15T10:01:00Z,card,captured,10.00,0.30\n"
        "P2,K2,2026-12-15T11:01:00Z,card,20.00,0.30\n").encode(),
                 id="csv-con-una-columna-extra-y-una-fila-corta"),
    pytest.param("orders.csv", MISSING, id="orders-ausente"),
    pytest.param("customers.csv", MISSING, id="customers-ausente"),
    pytest.param("payments.csv", MISSING, id="payments-ausente"),
]


@pytest.mark.parametrize("name, content", UNREADABLE)
def test_unreadable_file_gives_no_rows_and_the_rest_is_loaded(inbox, load, name, content):
    replace_file(inbox, name, content)
    query = load()
    expected = {(day, source): 2 for day in (DAY_1, DAY_2)
                for source in ("orders", "customers", "payments", "refunds")}
    del expected[DAY_2, name.split(".")[0]]
    assert rows_per_file(query) == expected
    assert query("SELECT name FROM unreadable_files") == [(f"{DAY_2}/{name}",)]


def test_extra_column_with_complete_rows_is_ignored(inbox, load):
    content = "".join(f"{line},x\n" for line in PAYMENTS.splitlines())
    replace_file(inbox, "payments.csv", content.encode())
    query = load()
    assert query("SELECT * FROM unreadable_files") == []
    assert query("SELECT status, amount FROM raw_payments WHERE _day = '2026-12-16' "
                 "ORDER BY _row") == [("captured", "10.00"), ("captured", "20.00")]


@pytest.mark.parametrize("name, content", UNREADABLE)
def test_unreadable_file_is_named_once_and_exit_code_is_0(inbox, tmp_path, capsys, name,
                                                          content):
    replace_file(inbox, name, content)
    code, output = run_pipeline(inbox, tmp_path, capsys)
    assert code == 0
    assert output.count(f"{DAY_2}/{name}") == 1
    assert f"{DAY_1}/" not in output


def test_every_unreadable_file_is_named(inbox, load, tmp_path, capsys):
    replace_file(inbox, "refunds.json", b"[")
    replace_file(inbox, "payments.csv", MISSING)
    names = [f"{DAY_2}/payments.csv", f"{DAY_2}/refunds.json"]
    assert load()("SELECT name FROM unreadable_files ORDER BY name") == [(n,) for n in names]
    _, output = run_pipeline(inbox, tmp_path, capsys)
    assert all(name in output for name in names)


# --- UTF-8 con BOM: lo que guarda Excel (P21) --------------------------------------------

@pytest.mark.parametrize("name", FILES)
def test_file_with_bom_is_read_like_the_same_file_without_it(inbox, load, name):
    source = name.split(".")[0]
    first = f"SELECT * FROM raw_{source} WHERE _day = '2026-12-16' ORDER BY _row"
    expected = load()(first)
    replace_file(inbox, name, FILES[name].encode("utf-8-sig"))
    query = load()
    assert query("SELECT * FROM unreadable_files") == []
    assert query(first) == expected


def test_rates_file_with_bom_does_not_stop_the_pipeline(inbox, tmp_path, capsys):
    code, output = run_pipeline(inbox, tmp_path, capsys, encoding="utf-8-sig")
    assert code == 0
    assert "Ventas: 2" in output
    assert (tmp_path / "out" / "rejected.csv").read_text(encoding="utf-8").count("\n") == 1


# --- CSV sin salto de línea final: puede estar cortado (P19) -----------------------------

@pytest.mark.parametrize("cut, last_amount", [(1, "20.00"), (4, "20")],
                         ids=["completo", "cortado-en-el-importe"])
def test_csv_without_final_newline_is_used_with_a_warning(inbox, load, tmp_path, capsys, cut,
                                                          last_amount):
    replace_file(inbox, "orders.csv", ORDERS.encode()[:-cut])
    query = load()
    assert query("SELECT total_amount FROM raw_orders WHERE _day = '2026-12-16' "
                 "ORDER BY _row") == [("10.00",), (last_amount,)]
    assert query("SELECT * FROM unreadable_files") == []
    code, output = run_pipeline(inbox, tmp_path, capsys)
    warnings = [line for line in output.splitlines() if line.startswith("AVISO")]
    assert code == 0
    assert len(warnings) == 1
    assert f"{DAY_2}/orders.csv no acaba en salto de línea" in warnings[0]


def test_no_warning_if_every_csv_ends_in_newline(inbox, tmp_path, capsys):
    """También con saltos de Windows. A refunds.json no le hace falta: cortado no se lee."""
    replace_file(inbox, "orders.csv", ORDERS.replace("\n", "\r\n").encode())
    _, output = run_pipeline(inbox, tmp_path, capsys)
    assert "AVISO" not in output


# --- Carpeta que no es una fecha (P25) --------------------------------------------------

@pytest.mark.parametrize("name", ["2026-9-08", "20261216", "2026-13-01", "2026-12-16 copia"])
def test_folder_that_is_not_a_date_is_used_with_a_warning(inbox, tmp_path, capsys, name):
    """Sus ventas cuentan, pero el orden de llegada sale del nombre: hay que avisar."""
    (inbox / DAY_2).rename(inbox / name)
    (inbox / name / "orders.csv").write_bytes(ORDERS.replace("K1", "K8").replace("K2", "K9").encode())
    (inbox / name / "payments.csv").write_bytes(PAYMENTS.replace("K1", "K8").replace("K2", "K9").encode())
    code, output = run_pipeline(inbox, tmp_path, capsys)
    warnings = [line for line in output.splitlines() if line.startswith("AVISO")]
    assert code == 0
    assert len(warnings) == 1
    assert name in warnings[0] and "AAAA-MM-DD" in warnings[0]
    assert "Ventas: 4" in output


# --- Moneda repetida en fx_rates.csv (P22) ----------------------------------------------

@pytest.mark.parametrize("rates, gross, refunded, warned", [
    ("GBP,1.17\nEUR,1.0\nGBP,2.00\n", "20.00", "8.00", True),
    ("GBP,2.00\nGBP,1.17\nGBP,2.00\n", "20.00", "8.00", True),
    ("GBP,2.00\nGBP,2.0\n", "20.00", "8.00", False),  # el mismo tipo: nada que avisar
], ids=["dos-tipos", "vuelve-al-primero", "mismo-tipo"])
def test_repeated_currency_uses_the_last_rate_for_orders_and_refunds(
        inbox, tmp_path, capsys, rates, gross, refunded, warned):
    for day in (DAY_1, DAY_2):
        (inbox / day / "orders.csv").write_text(
            "".join(ORDERS.replace("EUR", "GBP").splitlines(keepends=True)[:2]), encoding="utf-8")
        (inbox / day / "refunds.json").write_text(
            json.dumps([{**json.loads(REFUNDS)[0], "currency": "GBP"}]), encoding="utf-8")
    code, output = run_pipeline(inbox, tmp_path, capsys, rates)
    assert code == 0
    metrics = (tmp_path / "out" / "daily_customer_metrics.csv").read_text(encoding="utf-8")
    assert metrics.splitlines()[1:] == [
        f"2026-12-15,C1,ES,1,{gross},0.00,{gross},0,2026-12-15",
        f"2026-12-16,C1,ES,0,0.00,{refunded},-{refunded},1,2026-12-15"]
    warnings = [line for line in output.splitlines() if line.startswith("AVISO")]
    assert len(warnings) == warned
    assert all("GBP" in line and "fx_rates.csv" in line for line in warnings)


# --- Entrada intacta (R22) ----------------------------------------------------

def test_input_is_not_modified(inbox, tmp_path, capsys):
    replace_file(inbox, "refunds.json", b"[")

    def content():
        return {path: path.read_bytes() for path in inbox.rglob("*") if path.is_file()}

    before = content()
    code, _ = run_pipeline(inbox, tmp_path, capsys)
    assert code == 0
    assert content() == before

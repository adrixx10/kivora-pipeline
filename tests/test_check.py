"""`python tasks.py check`, kivora/check.py (KIV-101: T12).

Comprueba que en output/ están los cinco ficheros, con sus columnas y su formato. No
comprueba las cifras: de eso se encargan los tests y `acceptance`.
"""

import csv
import json
import shutil
from pathlib import Path

import pytest

from acceptance.harness import HEADERS, OUTPUTS, write_inbox
from acceptance.kiv_101 import customer, order, paid, refund
from kivora import check
from kivora.pipeline import run

REFERENCE = Path(__file__).resolve().parent.parent / "data" / "reference"
METRICS, REJECTED, QUALITY, DAILY, TOP = OUTPUTS
CONTROL = {"name": "un_control", "passed": True, "failed_records": 0}


@pytest.fixture(scope="module")
def generated(tmp_path_factory):
    """La salida real del pipeline, con un neto negativo y dos rechazos."""
    folder = tmp_path_factory.mktemp("check")
    orders = [order("K1"), order("K2", "-1")]
    write_inbox(folder / "inbox", {
        "orders": orders, "payments": paid(orders), "customers": [customer()],
        "refunds": [refund("R1", "K1", "2026-12-16T10:00:00Z", 4),
                    refund("R2", "K1", "2026-12-16T10:00:00Z", "cinco")]})
    run(folder / "inbox", REFERENCE, folder / "output")
    return folder / "output"


@pytest.fixture
def output(generated, tmp_path, monkeypatch):
    """Una copia que cada test puede estropear. `check` lee output/ de la carpeta actual."""
    shutil.copytree(generated, tmp_path / "output")
    monkeypatch.chdir(tmp_path)
    return tmp_path / "output"


@pytest.fixture
def result(output, capsys):
    """Ejecuta `check`: (código, líneas que imprime)."""
    def execute():
        capsys.readouterr()
        return check.main(), capsys.readouterr().out.splitlines()
    return execute


def change_csv(path, change):
    """Aplica `change(filas)` a un CSV. La primera fila es la cabecera."""
    with open(path, encoding="utf-8", newline="") as fh:
        rows = list(csv.reader(fh))
    change(rows)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        csv.writer(fh, lineterminator="\n").writerows(rows)


def set_value(path, column, value):
    """Cambia el valor de la primera fila de datos: la línea 2 del fichero."""
    def change(rows):
        rows[1][rows[0].index(column)] = value
    change_csv(path, change)


# --- Lo que es correcto ----------------------------------------------------------------

def test_the_output_of_the_pipeline_is_correct(output, result):
    """Con un neto negativo, y rechazos con su importe original aunque no sea un número."""
    assert ",-4.00," in (output / METRICS).read_text(encoding="utf-8")
    assert ",cinco," in (output / REJECTED).read_text(encoding="utf-8")
    code, lines = result()
    assert code == 0
    assert [line[:3] for line in lines] == ["OK:"]


def test_files_with_only_a_header_are_correct(output, result):
    for name in HEADERS:
        change_csv(output / name, lambda rows: rows.__delitem__(slice(1, None)))
    assert result()[0] == 0


def test_extra_columns_are_correct(output, result):
    """El ticket pide esas columnas "como mínimo"."""
    for name in HEADERS:
        change_csv(output / name, lambda rows: [row.append("x") for row in rows])
    assert result()[0] == 0


# --- Lo que no lo es ---------------------------------------------------------------------

@pytest.mark.parametrize("name", OUTPUTS)
def test_a_missing_file_is_reported(output, result, name):
    (output / name).unlink()
    code, lines = result()
    assert code == 1
    assert len(lines) == 1 and lines[0].startswith("FAIL") and name in lines[0]


@pytest.mark.parametrize("name, column", [
    (name, column) for name, header in HEADERS.items() for column in header.split(",")])
def test_a_missing_column_is_reported(output, result, name, column):
    change_csv(output / name, lambda rows: rows[0].__setitem__(rows[0].index(column), "otra"))
    code, lines = result()
    assert code == 1
    assert len(lines) == 1 and lines[0].startswith("FAIL")
    assert name in lines[0] and column in lines[0]


AMOUNTS = [(DAILY, "gross_amount"), (TOP, "gross_amount"), (METRICS, "gross_amount"),
           (METRICS, "refunded_amount")]


@pytest.mark.parametrize("name, column", AMOUNTS)
def test_a_negative_amount_is_reported_with_its_line(output, result, name, column):
    set_value(output / name, column, "-0.01")
    code, lines = result()
    assert code == 1
    assert len(lines) == 1 and f"{name}:2" in lines[0] and column in lines[0]


@pytest.mark.parametrize("value", ["", "diez", "NaN"])
@pytest.mark.parametrize("name, column", [*AMOUNTS, (METRICS, "net_amount")])
def test_an_amount_that_is_not_a_number_is_reported(output, result, name, column, value):
    set_value(output / name, column, value)
    code, lines = result()
    assert code == 1
    assert len(lines) == 1 and f"{name}:2" in lines[0] and column in lines[0]


@pytest.mark.parametrize("content", [
    '{"checks": [', "[]", "{}", '{"checks": {}}', '{"checks": []}', '{"checks": [1]}',
    json.dumps({"checks": [{"name": "un_control", "passed": True}]}),
    json.dumps({"checks": [{**CONTROL, "passed": "true"}]}),
    json.dumps({"checks": [{**CONTROL, "failed_records": "0"}]}),
], ids=["cortado", "lista", "sin-checks", "checks-no-es-lista", "sin-controles",
        "control-no-es-objeto", "falta-un-campo", "passed-es-texto", "registros-es-texto"])
def test_a_report_without_the_format_of_the_ticket_is_reported(output, result, content):
    (output / QUALITY).write_text(content, encoding="utf-8")
    code, lines = result()
    assert code == 1
    assert len(lines) == 1 and lines[0].startswith("FAIL") and QUALITY in lines[0]


def test_every_problem_is_reported(output, result):
    (output / TOP).unlink()
    (output / QUALITY).unlink()
    set_value(output / DAILY, "gross_amount", "-1")
    code, lines = result()
    assert code == 1
    assert [line[:4] for line in lines] == ["FAIL"] * 3


# --- Un control de calidad fallido -----------------------------------------------------------

def test_a_failed_quality_check_is_a_warning(output, result):
    """El fichero es correcto y se avisa, pero no es un error (como en R17)."""
    (output / QUALITY).write_text(json.dumps({"checks": [
        CONTROL, {"name": "otro_control", "passed": False, "failed_records": 3}]}),
        encoding="utf-8")
    code, lines = result()
    assert code == 0
    warnings = [line for line in lines if line.startswith("AVISO")]
    assert len(warnings) == 1 and "otro_control" in warnings[0] and "3" in warnings[0]

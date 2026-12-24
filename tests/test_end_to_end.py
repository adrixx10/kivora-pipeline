"""El pipeline de extremo a extremo (KIV-101: R17 y R20 a R23).

Se ejecuta como lo hace Plataforma, con `python -m kivora`. Los datos son los reales de los
días 1 a 7, o una transformación suya con un efecto conocido: otra época del año u otros
identificadores.
"""

import csv
import importlib.util
import json
import re
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

import pytest

from acceptance.harness import (CHECKS, HEADERS, INBOX, INPUT_COLUMNS, OUTPUTS, ROOT,
                                run_pipeline)

WEEK = [f"2026-09-0{n}" for n in range(1, 8)]
METRICS, REJECTED, QUALITY, DAILY, TOP = OUTPUTS
FILES = {"orders": "orders.csv", "customers": "customers.csv", "payments": "payments.csv",
         "refunds": "refunds.json"}


def read_week():
    """{(día, fuente): registros} de los días 1 a 7."""
    records = {}
    for day in WEEK:
        for source, name in FILES.items():
            path = INBOX / day / name
            if path.suffix == ".json" and path.exists():
                records[day, source] = json.loads(path.read_text(encoding="utf-8"))
            elif path.exists():
                with open(path, encoding="utf-8", newline="") as fh:
                    records[day, source] = list(csv.DictReader(fh))
    return records


def write_week(inbox, records):
    for (day, source), rows in records.items():
        (inbox / day).mkdir(parents=True, exist_ok=True)
        with open(inbox / day / FILES[source], "w", encoding="utf-8", newline="") as fh:
            if source == "refunds":
                json.dump(rows, fh, ensure_ascii=False)
            else:
                writer = csv.DictWriter(fh, INPUT_COLUMNS[source], lineterminator="\n")
                writer.writeheader()
                writer.writerows(rows)


def execute(inbox, out):
    """{fichero: contenido} de las cinco salidas."""
    code, output = run_pipeline(inbox, out)
    assert code == 0, output
    return {name: (out / name).read_bytes().decode("utf-8") for name in OUTPUTS}


def rows(text):
    return [tuple(row) for row in csv.reader(text.splitlines())][1:]


@pytest.fixture(scope="module")
def week(tmp_path_factory):
    folder = tmp_path_factory.mktemp("week")
    write_week(folder / "inbox", read_week())
    return folder / "inbox"


@pytest.fixture(scope="module")
def original(week):
    return execute(week, week.parent / "out")


def test_the_result_does_not_depend_on_the_hash_seed(week, tmp_path, monkeypatch):
    """Python ordena los conjuntos de otra forma con cada semilla (R21)."""
    results = []
    for seed in ("1", "2"):
        monkeypatch.setenv("PYTHONHASHSEED", seed)
        results.append(execute(week, tmp_path / seed))
    assert results[0] == results[1]


def test_inbox_without_days_gives_only_headers(tmp_path):
    (tmp_path / "inbox").mkdir()
    result = execute(tmp_path / "inbox", tmp_path / "out")
    assert {name: result[name] for name in HEADERS} == {
        name: f"{header}\n" for name, header in HEADERS.items()}
    assert json.loads(result[QUALITY]) == {"checks": [
        {"name": name, "passed": True, "failed_records": 0} for name in CHECKS]}


def test_code_has_no_values_from_the_data():
    """Ni fechas ni identificadores de los ficheros recibidos."""
    found = [f"{path.name}:{n}: {line}"
             for folder, pattern in (("kivora", "*.py"), ("sql", "*.sql"))
             for path in sorted((ROOT / folder).glob(pattern))
             for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1)
             if re.search(r"2026-|K-1|R-1|P-3|C0", line)]
    assert found == []


# --- Los mismos datos en invierno (R4) ------------------------------------------------------

def in_december(value):
    """91 días después: del 1 de septiembre al 1 de diciembre, a la misma hora UTC."""
    if not isinstance(value, str):
        return value
    return re.sub(r"^\d{4}-\d{2}-\d{2}(?=T|$)",
                  lambda m: (date.fromisoformat(m[0]) + timedelta(days=91)).isoformat(), value)


def reference(inbox):
    """Lo que calcula docs/specs/KIV-101/explore.py, que no usa el pipeline."""
    spec = importlib.util.spec_from_file_location(
        "explore_december", ROOT / "docs" / "specs" / "KIV-101" / "explore.py")
    explore = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(explore)
    explore.INBOX = inbox
    result = explore.calculate(explore.read_inbox(last_day="9999-12-31"), explore.read_rates())
    return {METRICS: explore.metric_lines(result), REJECTED: explore.rejected_lines(result)}


def test_the_same_data_in_december_follow_winter_time(tmp_path, original):
    """En Madrid, a las 22:30 UTC es el día siguiente en septiembre, pero no en diciembre."""
    records = {(in_december(day), source): [
        {field: in_december(value) for field, value in row.items()} for row in batch]
        for (day, source), batch in read_week().items()}
    write_week(tmp_path / "inbox", records)
    result = execute(tmp_path / "inbox", tmp_path / "out")

    expected = reference(tmp_path / "inbox")
    assert result[METRICS].splitlines()[1:] == expected[METRICS]
    assert result[REJECTED].splitlines()[1:] == expected[REJECTED]
    # El cambio de hora mueve ventas de día, pero ni las quita ni cambia su importe.
    moved = [(in_december(day), *rest) for day, *rest in rows(original[DAILY])]
    assert rows(result[DAILY]) != moved
    assert result[TOP] == original[TOP]


# --- Los mismos datos con el otro formato de devoluciones (KIV-102, R25) ---------------------

def in_new_format(row):
    """`amount` pasa a `refund_amount`, y aparece `reason`."""
    renamed = {"refund_amount" if field == "amount" else field: value
               for field, value in row.items()}
    return {**renamed, "reason": "talla incorrecta"}


@pytest.mark.parametrize("step", [1, 2], ids=["todas", "una-de-cada-dos"])
def test_the_format_of_the_refunds_does_not_change_the_result(tmp_path, original, step):
    """Los cinco ficheros, idénticos. Con `step` 2, cada fichero mezcla los dos formatos."""
    records = {(day, source): [in_new_format(row) if source == "refunds" and n % step == 0 else row
                               for n, row in enumerate(batch)]
               for (day, source), batch in read_week().items()}
    changed = [row for (_, source), batch in records.items() if source == "refunds"
               for row in batch if "refund_amount" in row]
    assert changed and all("amount" not in row for row in changed)
    write_week(tmp_path / "inbox", records)
    assert execute(tmp_path / "inbox", tmp_path / "out") == original


# --- Los mismos datos con otros identificadores ---------------------------------------------

ID_FIELDS = {"order_id": "orders", "customer_id": "customers", "payment_id": "payments",
             "refund_id": "refunds"}
# Sin prefijo, longitud ni alfabeto en común con los reales. Los de pedido parecen números
# con ceros delante, y los de cliente llevan espacio, coma y eñe.
NEW_IDS = {"orders": "{:07}", "customers": "cliente ñ, {}", "payments": "{:x}/pago",
           "refunds": "dev_{:03}.b"}


def new_identifiers(records):
    """{tipo: {código real: código nuevo}}, en orden inverso para que ordenen al revés."""
    found = {kind: set() for kind in NEW_IDS}
    for batch in records.values():
        for row in batch:
            for field, kind in ID_FIELDS.items():
                if row.get(field):  # un código ausente sigue ausente
                    found[kind].add(row[field])
    return {kind: {old: NEW_IDS[kind].format(n)
                   for n, old in enumerate(sorted(codes, reverse=True), start=1)}
            for kind, codes in found.items()}


def test_figures_do_not_depend_on_the_identifiers(tmp_path, original):
    """Mismas cifras, fila a fila, al deshacer el cambio de códigos."""
    records = read_week()
    new = new_identifiers(records)
    assert all(len(set(codes.values())) == len(codes) > 0 for codes in new.values())
    write_week(tmp_path / "inbox", {key: [
        {field: new[ID_FIELDS[field]].get(value, value) if field in ID_FIELDS else value
         for field, value in row.items()} for row in batch] for key, batch in records.items()})
    result = execute(tmp_path / "inbox", tmp_path / "out")

    old = {kind: {after: before for before, after in codes.items()}
           for kind, codes in new.items()}
    metrics = [(day, old["customers"][who], *rest) for day, who, *rest in rows(result[METRICS])]
    rejected = [(source, old[source][code], *rest)
                for source, code, *rest in rows(result[REJECTED])]
    top = [(old["customers"][who], *rest) for who, *rest in rows(result[TOP])]

    # Estos dos ficheros se ordenan por código, así que su orden sí cambia.
    assert Counter(metrics) == Counter(rows(original[METRICS]))
    assert Counter(rejected) == Counter(rows(original[REJECTED]))
    assert top == rows(original[TOP])
    assert result[DAILY] == original[DAILY]
    assert result[QUALITY] == original[QUALITY]

"""Pruebas del oráculo de KIV-101 (acceptance/).

`acceptance` nace en rojo, porque el pipeline todavía no cumple la especificación. Un
inbox sintético mal escrito pasaría inadvertido hasta el final. Aquí se sustituye el
pipeline por una referencia: docs/specs/KIV-101/explore.py, que lee los mismos ficheros
que escribe `acceptance`. Con ella tiene que pasar todo.
"""

import importlib.util
import json
import re
import shutil
from dataclasses import replace
from pathlib import Path

import pytest

from acceptance import harness, kiv_101

ROOT = Path(__file__).resolve().parent.parent
SPEC = ROOT / "docs" / "specs" / "KIV-101" / "spec.md"
WEEK = [f"2026-09-0{n}" for n in range(1, 8)]
BLOCKS = ("metrics", "rejected", "daily", "daily_totals", "totals", "checks", "failing",
          "top", "changes")
INBOX_IDS = ["inbox-exit-code", "inbox-files", "inbox-quality", "inbox-gross"]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


explore = load("kiv_101_explore", ROOT / "docs" / "specs" / "KIV-101" / "explore.py")
gate = load("acceptance_gate", ROOT / ".claude" / "hooks" / "gate.py")


# --- La referencia: explore.py en lugar del pipeline ------------------------

def reference(inbox, out):
    explore.INBOX = inbox
    result = explore.calculate(explore.read_inbox(last_day="9999-12-31"), explore.read_rates())
    return write_outputs(result, explore.quality_checks(result), out)


def write_outputs(result, checks, out):
    """Las cinco salidas, a partir de lo que calcula explore.py. También para KIV-102."""
    out.mkdir(parents=True, exist_ok=True)
    files = {
        "daily_customer_metrics.csv": [explore.METRICS_HEADER, *explore.metric_lines(result)],
        "rejected.csv": [explore.REJECTED_HEADER, *explore.rejected_lines(result)],
        "daily_sales.csv": ["sales_date,country,orders_count,gross_amount",
                            *(f"{day},{country},{n},{gross}"
                              for (day, country), (n, gross) in result["daily"].items())],
        "top_customers.csv": ["customer_id,orders_count,gross_amount",
                              *(f"{who},{n},{gross}" for who, (n, gross) in result["top"])],
        "quality_report.json": [json.dumps({"checks": checks})],
    }
    for name, content in files.items():
        (out / name).write_text("\n".join(content) + "\n", encoding="utf-8")
    return 0, "\n".join(f"AVISO: no se puede leer {name}" for name in result["unreadable"])


@pytest.fixture(scope="module")
def week(tmp_path_factory):
    """Los días 1 a 7: las pruebas no dependen de entregas posteriores."""
    inbox = tmp_path_factory.mktemp("week") / "inbox"
    for day in WEEK:
        shutil.copytree(ROOT / "data" / "inbox" / day, inbox / day)
    return inbox


@pytest.fixture(scope="module")
def workspace(week, tmp_path_factory):
    """Compartido: cada entrada se ejecuta una sola vez con la referencia."""
    return harness.Workspace(tmp_path_factory.mktemp("work"), reference, week)


def verdicts(output):
    return re.findall(r"^(PASS|FAIL) (\S+)", output, re.MULTILINE)


# --- Con la referencia, todo en verde ---------------------------------------

def test_everything_passes_with_the_reference(week, capsys):
    code = kiv_101.main(reference, week)
    output = capsys.readouterr().out
    assert [v for v in verdicts(output) if v[0] == "FAIL"] == [], output
    assert [name for _, name in verdicts(output)] == [f"E{n}" for n in range(1, 43)] + INBOX_IDS
    assert code == 0
    assert gate.parse_acceptance(code, output)["status"] == "ok"


def test_reference_reads_a_csv_with_the_rules_of_the_spec():
    """explore.py aplica P18, P21 y P24, igual que el pipeline."""
    header = "customer_id,name,country,signup_date"
    good = f"{header}\nC1,Ana,ES,2025-01-01\n"
    assert explore.read_rows("customers", good.encode("utf-8-sig")) == [
        {"customer_id": "C1", "name": "Ana", "country": "ES", "signup_date": "2025-01-01"}]
    for bad in (f"{header}\nC1,García, Ana,ES,2025-01-01\n",
                f"{header},extra\nC1,Ana,2025-01-01,x\n"):
        with pytest.raises(ValueError):
            explore.read_rows("customers", bad.encode())


# --- Las cifras son las de la especificación ---------------------------------

def spec_sections(spec=SPEC):
    """Líneas de cada escenario de spec.md: bloques de texto y filas de tablas."""
    sections, current, fenced = {}, None, False
    for line in spec.read_text(encoding="utf-8").splitlines():
        if title := re.match(r"\*\*(E\d+)\. ", line):
            current = sections.setdefault(title[1], {"prose": "", "fences": [], "table": []})
        elif line.startswith("#"):
            current = None
        if current is None:
            continue
        current["prose"] += line + "\n"
        if line.startswith("```"):
            fenced = not fenced
        elif fenced:
            current["fences"].append(line.strip())
        elif line.startswith("|"):
            current["table"].append([c.strip(" *`").replace("`", "")
                                     for c in line.strip("|").split("|")])
    return sections


SECTIONS = spec_sections()


def test_spec_has_the_42_scenarios():
    assert list(SECTIONS) == [s.id for s in kiv_101.SCENARIOS] == [f"E{n}" for n in range(1, 43)]


@pytest.mark.parametrize("scenario", kiv_101.SCENARIOS, ids=lambda s: s.id)
def test_expected_figures_are_those_in_the_spec(scenario):
    section = SECTIONS[scenario.id]
    in_fences = ["metrics", "rejected", "daily", "checks", "top", "changes"]
    if scenario.id == "E22":  # E23 y E42 remiten a esta línea sin repetirla
        in_fences.append("failing")
    expected = [line for block in in_fences for line in harness.lines(getattr(scenario, block))]
    assert sorted(expected) == sorted(section["fences"])

    rows = section["table"][2:]  # sin cabecera ni separador
    if scenario.daily_totals:
        table, block = [",".join(row) for row in rows], scenario.daily_totals
        assert f"{scenario.daily_rows} filas" in section["prose"]
    else:  # en E22 y E23 la última columna es la del fichero dañado
        table, block = [f"{row[0]},{row[-1]}" for row in rows], scenario.totals
    assert harness.lines(block) == table


# --- El oráculo sabe fallar --------------------------------------------------

def altered(scenario):
    """El mismo escenario con un dígito cambiado en cada bloque, uno cada vez."""
    for block in BLOCKS:
        text = getattr(scenario, block)
        if text and re.search(r"\d", text):
            start = re.search(r"\d(?=\D*$)", text).start()
            digit = str((int(text[start]) + 1) % 10)
            yield block, replace(scenario, **{block: text[:start] + digit + text[start + 1:]})


ALTERED = [pytest.param(new, id=f"{s.id}-{block}")
           for s in kiv_101.SCENARIOS for block, new in altered(s)]


@pytest.mark.parametrize("scenario", ALTERED)
def test_an_altered_figure_fails(scenario, workspace):
    assert harness.evaluate(scenario, workspace) != []


def test_only_the_altered_scenario_fails(workspace):
    changed = [next(altered(s))[1] if s.id == "E25" else s for s in kiv_101.SCENARIOS]
    assert [s.id for s in changed if harness.evaluate(s, workspace)] == ["E25"]


def spoiled(change):
    """La referencia con una salida estropeada por `change(inbox, out)`."""
    def execute(inbox, out):
        result = reference(inbox, out)
        return change(inbox, out) or result
    return execute


def append(name, line):
    def change(_, out):
        with open(out / name, "a", encoding="utf-8") as fh:
            fh.write(line + "\n")
    return change


def different_each_time(inbox, out):
    run = f"{out.parent.name}-{out.name}"  # distinto en cada ejecución
    append("rejected.csv", f"refunds,{run},x,2026-09-05,1.00,EUR")(inbox, out)


def write_in_inbox(inbox, _):
    (inbox / "2026-09-01" / "extra.txt").write_text("x", encoding="utf-8")


@pytest.mark.parametrize("change, expected", [
    (different_each_time, {"E39", "E41"}),
    (write_in_inbox, {"E40"}),
    (lambda inbox, out: (3, "Traceback"), {"E1", "E24", "E39", "E41", "E42", "inbox-exit-code"}),
    (lambda inbox, out: (0, "sin avisos"), {"E22", "E23"}),
    (append("daily_customer_metrics.csv", "2026-12-31,C1,ES,1,1.00,0.00,1.00,0,2026-12-31"),
     {"E18", "E24", "inbox-gross"}),
    (append("quality_report.json", "}"), {"E19", "E42", "inbox-files", "inbox-quality"}),
], ids=["no-determinista", "escribe-en-inbox", "codigo-3", "sin-aviso", "fila-de-mas", "json-roto"])
def test_a_wrong_pipeline_is_detected(change, expected, week, capsys):
    assert kiv_101.main(spoiled(change), week) == 1
    failed = {name for verdict, name in verdicts(capsys.readouterr().out) if verdict == "FAIL"}
    assert expected <= failed


# --- Salida y código, aunque el pipeline se rompa -----------------------------

def no_output(inbox, out):
    return 0, "PASS E1 esto lo escribe el pipeline, no el oráculo"


def crash(inbox, out):
    raise RuntimeError("PASS E1\nPASS E2")


@pytest.mark.parametrize("execute, passed", [
    (no_output, {"E40", "inbox-exit-code"}),
    (crash, set()),
])
def test_a_broken_pipeline_gives_46_results_and_code_1(execute, passed, week, capsys):
    code = kiv_101.main(execute, week)
    output = capsys.readouterr().out
    assert code == 1
    assert len(verdicts(output)) == 46
    result = gate.parse_acceptance(code, output)
    assert result["status"] == "red"
    assert result["passed"] == passed
    assert len(result["failed"]) == 46 - len(passed)

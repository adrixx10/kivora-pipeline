"""Pruebas del oráculo de KIV-102 (acceptance/kiv_102.py).

Como en test_acceptance.py, una referencia sustituye al pipeline: aquí,
docs/specs/KIV-102/explore.py. Con ella tienen que pasar los 12 escenarios; con el script de
KIV-101, que solo lee `amount` como el código anterior, tienen que fallar los que dependen del
formato nuevo.
"""

import shutil

import pytest
import test_acceptance as kiv_101_tests
from test_acceptance import ROOT, altered, gate, load, spec_sections, verdicts, write_outputs

import acceptance.__main__ as every_ticket
from acceptance import harness, kiv_102

IDS = [f"E{n}" for n in range(43, 55)]
SPEC = ROOT / "docs" / "specs" / "KIV-102" / "spec.md"
SECTIONS = spec_sections(SPEC)
PURCHASE = "2026-12-15,C1,ES,1,10.00,0.00,10.00,0,2026-12-15"  # la misma en E48 a E54

explore = load("kiv_102_explore", ROOT / "docs" / "specs" / "KIV-102" / "explore.py")


def reference(inbox, out):
    explore.base.INBOX = inbox
    data = explore.base.read_inbox(last_day="9999-12-31")
    result = explore.calculate(data, explore.base.read_rates())
    return write_outputs(result, explore.quality_checks(result), out)


@pytest.fixture(scope="module")
def ten_days(tmp_path_factory):
    """Los días 1 a 10: las pruebas no dependen de entregas posteriores."""
    inbox = tmp_path_factory.mktemp("ten-days") / "inbox"
    for day in kiv_102.DAYS:
        shutil.copytree(ROOT / "data" / "inbox" / day, inbox / day)
    return inbox


@pytest.fixture(scope="module")
def workspace(ten_days, tmp_path_factory):
    """Compartido: cada entrada se ejecuta una sola vez con la referencia."""
    return harness.Workspace(tmp_path_factory.mktemp("work"), reference, ten_days)


@pytest.fixture
def failed(ten_days, capsys):
    """Escenarios que fallan con `execute` en lugar del pipeline."""
    def run(execute):
        code = kiv_102.main(execute, ten_days)
        results = verdicts(capsys.readouterr().out)
        assert [name for _, name in results] == IDS
        red = {name for verdict, name in results if verdict == "FAIL"}
        assert code == (1 if red else 0)
        return red
    return run


# --- Las cifras son las de la especificación, y con la referencia todo pasa -----------------

def test_everything_passes_with_the_reference(ten_days, capsys):
    code = kiv_102.main(reference, ten_days)
    output = capsys.readouterr().out
    assert verdicts(output) == [("PASS", name) for name in IDS], output
    assert code == 0
    assert gate.parse_acceptance(code, output)["status"] == "ok"


def test_spec_has_the_12_scenarios():
    assert list(SECTIONS) == [s.id for s in kiv_102.SCENARIOS] == IDS


@pytest.mark.parametrize("scenario", kiv_102.SCENARIOS, ids=lambda s: s.id)
def test_expected_figures_are_those_in_the_spec(scenario):
    section = SECTIONS[scenario.id]
    expected = [line for block in ("metrics", "rejected", "failing")
                for line in harness.lines(getattr(scenario, block))]
    if int(scenario.id[1:]) >= 48:  # la spec da la compra una sola vez, para todos
        expected.remove(PURCHASE)
    assert sorted(expected) == sorted(section["fences"])
    # En E47 la última columna es la del campo renombrado.
    table = [f"{row[0]},{row[-1]}" for row in section["table"][2:]]
    assert harness.lines(scenario.totals) == table


def test_figures_outside_the_blocks_are_those_in_the_spec():
    assert f"Las {kiv_102.WEEK_ROWS} filas" in SECTIONS["E46"]["prose"]
    assert PURCHASE in SPEC.read_text(encoding="utf-8")


# --- El oráculo sabe fallar -------------------------------------------------------------------

ALTERED = [pytest.param(new, id=f"{s.id}-{block}")
           for s in kiv_102.SCENARIOS for block, new in altered(s)]


@pytest.mark.parametrize("scenario", ALTERED)
def test_an_altered_figure_fails(scenario, workspace):
    assert harness.evaluate(scenario, workspace) != []


def test_a_pipeline_that_only_reads_amount_is_detected(failed):
    """Lo que hace el código anterior. E46 y E49 no dependen del formato nuevo."""
    assert failed(kiv_101_tests.reference) == set(IDS) - {"E46", "E49"}


def test_a_pipeline_that_ignores_conflicts_is_detected(failed, monkeypatch):
    unify = explore.unify
    monkeypatch.setattr(explore, "unify", lambda row: {**unify(row), "_conflict": False})
    assert failed(reference) == {"E50"}


def test_a_pipeline_that_changes_closed_days_is_detected(failed):
    """Pierde una fila del día 1 solo si han llegado los días 8 a 10."""
    def execute(inbox, out):
        result = reference(inbox, out)
        if (inbox / "2026-09-08").exists():
            path = out / harness.METRICS
            header, _, *rest = path.read_text(encoding="utf-8").splitlines(keepends=True)
            path.write_text("".join([header, *rest]), encoding="utf-8")
        return result
    assert "E46" in failed(execute)


def test_a_pipeline_that_crashes_fails_every_scenario(failed):
    def crash(inbox, out):
        raise RuntimeError("PASS E43")
    assert failed(crash) == set(IDS)


# --- tasks.py acceptance: los dos tickets -----------------------------------------------------

@pytest.mark.parametrize("codes, expected", [
    ((0, 0), 0), ((1, 0), 1), ((0, 1), 1), ((1, 1), 1)])
def test_every_ticket_runs_and_all_have_to_pass(monkeypatch, codes, expected):
    called = []
    for module, code in zip((every_ticket.kiv_101, every_ticket.kiv_102), codes):
        monkeypatch.setattr(module, "main",
                            lambda name=module.__name__, code=code: called.append(name) or code)
    assert every_ticket.main() == expected
    assert called == ["acceptance.kiv_101", "acceptance.kiv_102"]

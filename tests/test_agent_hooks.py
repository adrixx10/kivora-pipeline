"""Pruebas de los hooks del agente (.claude/hooks/).

Se ejecutan en cualquier máquina, también sin Claude Code: los hooks se cargan como
módulos o se lanzan con sys.executable, con el JSON que mandaría Claude Code. No usan
el pytest ni el acceptance reales, sino sustitutos falsos en una carpeta temporal,
y las pruebas de Git trabajan en un repositorio propio dentro de tmp_path.
"""

import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

HOOKS = Path(__file__).resolve().parent.parent / ".claude" / "hooks"


def _load(name):
    spec = importlib.util.spec_from_file_location(f"hook_{name}", HOOKS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


guard = _load("guard")
gate = _load("gate")
needs_git = pytest.mark.skipif(shutil.which("git") is None, reason="hace falta git")

ROOT = "/proyecto"  # para la lógica pura, que no toca el disco


def blocked(tool, root=ROOT, **tool_input):
    verdict = guard.check(tool, tool_input, root)
    return verdict[0] if verdict else None


# ---------------------------------------------------------------------------
# guard.py: lo que se bloquea


@pytest.mark.parametrize("tool, field, value, rule", [
    ("Bash", "command", "cat deliveries/delivery-1/KIV-101.md", 1),
    ("Bash", "command", "ls deliveries", 1),
    ("Bash", "command", "cd docs && head -5 ../deliveries/delivery-2/x.csv", 1),
    ("Bash", "command", "uv run python -c \"print(open('deliveries/delivery-1/KIV-101.md').read())\"", 1),
    ("PowerShell", "command", "Get-Content deliveries\\delivery-1\\KIV-101.md", 1),
    ("Bash", "command", "rm data/reference/fx_rates.csv", 2),
    ("Bash", "command", "echo 'K-1,C1' >> data/inbox/2026-09-01/orders.csv", 2),
    ("Bash", "command", "cp /tmp/x.csv data/inbox/2026-09-01/orders.csv", 2),
    ("Bash", "command", "mv data/inbox/2026-09-01 /tmp/", 2),
    ("Bash", "command", "sed -i 's/a/b/' data/inbox/2026-09-01/orders.csv", 2),
    ("Bash", "command", "git checkout -- data/inbox", 2),
    ("Bash", "command", "uv run python -m kivora --inbox data/inbox --reference data/reference --out data/inbox", 2),
    ("PowerShell", "command", "Remove-Item data\\inbox\\2026-09-01\\orders.csv", 2),
    ("PowerShell", "command", "Set-Content -Path data/reference/x.csv -Value 1", 2),
    ("Bash", "command", "uv run python tasks.py deliver 2", 3),
    ("Bash", "command", "cd . && python tasks.py deliver 2", 3),
    ("PowerShell", "command", "uv run python .\\tasks.py deliver 2", 3),
    ("Bash", "command", "python - <<'EOF'\nopen('README.md', 'w').write('x')\nEOF", 4),
    ("Bash", "command", "uv run python -c \"from pathlib import Path; Path('CLAUDE.md').write_text('x')\"", 4),
    ("Bash", "command", "sed -i 's/viejo/nuevo/' docs/report.md", 4),
    ("Bash", "command", "cat > docs/report.md <<'EOF'\n# Memoria\nEOF", 4),
    ("Bash", "command", "echo hola > README.md", 4),
    ("Bash", "command", "echo hola | tee docs/x.md", 4),
    ("PowerShell", "command", "Set-Content -Path docs/report.md -Value x", 4),
    ("Bash", "command", "git commit --amend -m x", 5),
    ("Bash", "command", "git push -f origin master", 5),
    ("Bash", "command", "git push --force-with-lease", 5),
    ("Bash", "command", "git rebase -i HEAD~3", 5),
    ("Bash", "command", "git reset --hard HEAD~1", 5),
    ("Bash", "command", "git add -f .env", 5),
    # Una opción global de Git no quita la protección (docs/review.md, 5).
    ("Bash", "command", "git -C . commit --amend -m x", 5),
    ("Bash", "command", "git -C \"C:/una carpeta\" rebase main", 5),
    ("Bash", "command", "git -c user.name='A B' push --force", 5),
    ("Bash", "command", "git --no-pager --git-dir .git reset --hard", 5),
    ("PowerShell", "command", "git.exe --git-dir=.git add -f .env", 5),
    ("Bash", "command", "git -C . checkout -- data/inbox", 2),
    # argparse también acepta el signo igual y las abreviaturas (docs/review.md, 6).
    ("Bash", "command", "uv run python -m kivora --out=data/inbox", 2),
    ("Bash", "command", "uv run python -m kivora --out='data/reference'", 2),
    ("Bash", "command", "uv run python -m kivora --ou data/inbox", 2),
    ("Bash", "command", "uv run python -m kivora --o=data/inbox", 2),
    # Otras formas normales de escribir (docs/review.md, 7): redirecciones,
    ("Bash", "command", "echo x &> README.md", 4),
    ("Bash", "command", "echo x 1> README.md", 4),
    ("Bash", "command", "echo x 1>> README.md", 4),
    ("Bash", "command", "echo x >& README.md", 4),
    ("Bash", "command", "echo x >| README.md", 4),
    ("Bash", "command", "echo x 2> data/inbox/x", 2),
    # rutas relativas a la carpeta en la que está la orden,
    ("Bash", "command", "cd data/inbox && rm -rf 2026-09-01", 2),
    ("Bash", "command", "cd data; cd inbox; rm -rf 2026-09-01", 2),
    ("Bash", "command", "(cd /proyecto/data && rm -rf inbox)", 2),
    ("Bash", "command", "cd docs && cp /tmp/x.csv ../data/inbox/x.csv", 2),
    ("Bash", "command", "cd data/inbox && git checkout .", 2),
    ("Bash", "command", "cd data/inbox && find . -name '*.csv' -delete", 2),
    ("PowerShell", "command", "Set-Location data\\inbox; Remove-Item 2026-09-01 -Recurse", 2),
    ("Bash", "command", "rm -rf data", 2),
    # y copias que cambian el proyecto sin enseñar el diff.
    ("Bash", "command", "cp /tmp/x.py kivora/refunds.py", 4),
    ("Bash", "command", "mv /tmp/x.py /proyecto/kivora/refunds.py", 4),
    ("PowerShell", "command", "Copy-Item C:\\Temp\\x.py -Destination kivora\\refunds.py -Force", 4),
    # El cd de un paréntesis termina con él (docs/review.md, ronda 2, 5).
    ("Bash", "command", "(cd /tmp && ls) && cp /tmp/x.py kivora/refunds.py", 4),
    ("Bash", "command", "cd data && (cd /tmp && ls $(pwd)) && rm -rf inbox", 2),
    # Una redirección no es el destino de la copia (docs/review.md, ronda 2, 4).
    ("Bash", "command", "cp /tmp/x.py kivora/refunds.py 2> /dev/null", 4),
    ("Bash", "command", "cp /tmp/x.csv data/inbox/x.csv 2>/dev/null", 2),
    ("Bash", "command", "mv /tmp/x.py kivora/refunds.py > /dev/null 2>&1", 4),
    # Un prefijo no quita la protección (docs/review.md, ronda 2, 3).
    ("Bash", "command", "GIT_PAGER=cat git checkout -- data/inbox", 2),
    ("Bash", "command", "env X=1 git -C \"una carpeta\" restore data/inbox", 2),
    ("PowerShell", "command", "& git restore data\\inbox", 2),
    # Leer secretos (docs/review.md, 11).
    ("Bash", "command", "cat .env", 6),
    ("Bash", "command", "cd docs && head -3 ../.env", 6),
    ("Bash", "command", "grep TOKEN .env", 6),
    ("Bash", "command", "wc -l <.env", 6),
    ("Bash", "command", "cp .env /tmp/copia", 6),
    ("Bash", "command", "cat .claude/settings.local.json", 6),
    ("Bash", "command", "uv run python -c \"print(open('.env').read())\"", 6),
    ("PowerShell", "command", "Get-Content .claude\\settings.local.json", 6),
])
def test_guard_blocks(tool, field, value, rule):
    assert blocked(tool, **{field: value}) == rule


@pytest.mark.parametrize("tool, tool_input, rule", [
    ("Read", {"file_path": "deliveries/delivery-1/KIV-101.md"}, 1),
    ("Read", {"file_path": "/proyecto/deliveries/delivery-1/KIV-101.md"}, 1),
    ("Grep", {"pattern": "refund", "path": "deliveries"}, 1),
    ("Glob", {"pattern": "deliveries/**/*.json"}, 1),
    ("Edit", {"file_path": "/proyecto/data/inbox/2026-09-01/orders.csv"}, 2),
    ("Write", {"file_path": "data/reference/fx_rates.csv"}, 2),
    ("Write", {"file_path": "deliveries/delivery-2/nuevo.csv"}, 1),
    ("Read", {"file_path": "/proyecto/.env"}, 6),
    ("Grep", {"pattern": "TOKEN", "path": ".env"}, 6),
    ("Grep", {"pattern": ".", "path": ".claude/settings.local.json"}, 6),
])
def test_guard_blocks_file_tools(tool, tool_input, rule):
    assert blocked(tool, **tool_input) == rule


def test_guard_understands_windows_paths():
    assert blocked("Read", root="C:\\proj", file_path="C:\\proj\\deliveries\\delivery-1\\a.md") == 1
    assert blocked("Read", root="C:\\proj", file_path="/c/proj/deliveries/a.md") == 1
    assert blocked("Edit", root="C:\\Proj", file_path="c:\\proj\\data\\inbox\\x.csv") == 2
    assert blocked("Read", root="C:\\proj", file_path="C:\\proj\\data\\inbox\\x.csv") is None


# ---------------------------------------------------------------------------
# guard.py: trabajo normal de la fase 4 que no se puede bloquear


@pytest.mark.parametrize("command", [
    "uv run python -m kivora --inbox data/inbox --reference data/reference --out output",
    "uv run python -m kivora --inbox data/inbox --reference data/reference --out C:/Users/x/AppData/Local/Temp/out",
    "uv run python -m kivora --inbox=data/inbox --reference=data/reference --out=output",
    "uv run python tasks.py run",
    "uv run python tasks.py test",
    "uv run python tasks.py check",
    "uv run python tasks.py acceptance",
    "uv run python tasks.py acceptance 2>&1 | tail -20",
    "git add kivora/pipeline.py sql/staging.sql tests/test_x.py docs/report.md",
    "git add -A",
    "uv run python docs/analysis/latent_cases.py",
    "uv run python docs/analysis/contract_reference.py",
    "uv run python docs/analysis/mutants.py",
    "uv run python docs/specs/KIV-101/explore.py",
    "uv run python docs/specs/KIV-101/mutants.py",
    "cat data/inbox/2026-09-01/orders.csv",
    "head -5 data/inbox/2026-09-01/orders.csv",
    "ls data/inbox data/reference",
    "cp data/inbox/2026-09-01/orders.csv /tmp/orders.csv",
    "uv run python -c \"import json; json.load(open('.claude/settings.json'))\"",
    "uv run python -c \"import csv; rows = list(csv.reader(open('data/inbox/2026-09-01/orders.csv'))); print(len(rows) > 1)\"",
    "uv run python -m pytest -q tests/test_agent_hooks.py",
    "git status --short",
    "git diff HEAD -- kivora/",
    "git log --oneline -5",
    "git commit -m 'Recibe la entrega 2: deliveries y tasks.py deliver'",
    "git add docs/report.md && git commit -m \"$(cat <<'EOF'\nFase 3: no lee deliveries/ > nada\nEOF\n)\"",
    "echo hola > output/prueba.txt",
    "uv run python tasks.py run > /dev/null",
    "mkdir -p output",
    "grep -rn total_amount data/inbox",
    "uv run python tasks.py test &> /dev/null",
    "uv run python tasks.py test > output/x.txt 2>&1",
    "uv run python tasks.py test 2> /tmp/errores.txt 1>&2",
    "cd data/inbox && ls && head -2 2026-09-01/orders.csv",
    "cd data/inbox && cp 2026-09-01/orders.csv /tmp/orders.csv",
    "cd /tmp/prueba && cp a.py b.py && rm a.py",
    "cp output/daily_sales.csv output/antes.csv",
    "(cd data/inbox && ls) && rm -f output/x.txt",
    "(cd data/inbox && (cd 2026-09-01 && ls)); rm -f output/x.txt",
    "cp output/daily_sales.csv /tmp/a.csv 2>/dev/null",
    "cp output/daily_sales.csv /tmp/a.csv 2>&1 | tail -1",
    "cp output/daily_sales.csv /tmp/a.csv &> /dev/null",
    "cp -r data/inbox \"$TMPDIR/inbox\"",
    "git mv docs/a.md docs/b.md",
    "git check-ignore .env .claude/settings.local.json",
    "ls -la .env",
    "grep -rn .env docs",
    "cat .claude/settings.json",
])
def test_guard_allows_normal_work(command):
    assert blocked("Bash", command=command) is None


@pytest.mark.parametrize("cwd, rule", [
    ("/proyecto/data/inbox", 2), ("/proyecto/data", 2), ("/proyecto", None), ("/tmp", None)])
def test_guard_knows_the_folder_left_by_the_previous_command(cwd, rule):
    """La carpeta se conserva entre órdenes: Claude Code la manda en `cwd`."""
    command = "rm -rf 2026-09-01" if cwd.endswith("inbox") else "rm -rf inbox"
    verdict = guard.check("Bash", {"command": command}, ROOT, cwd)
    assert (verdict[0] if verdict else None) == rule


@pytest.mark.parametrize("command", [
    "Get-Content data\\inbox\\2026-09-01\\orders.csv -TotalCount 5",
    "uv run python tasks.py test 2>$null",
    "Get-ChildItem data\\inbox",
])
def test_guard_allows_normal_powershell(command):
    assert blocked("PowerShell", command=command) is None


@pytest.mark.parametrize("tool, tool_input", [
    ("Read", {"file_path": "data/inbox/2026-09-01/orders.csv"}),
    ("Read", {"file_path": "/proyecto/data/reference/fx_rates.csv"}),
    ("Grep", {"pattern": "K-1000", "path": "data/inbox"}),
    ("Grep", {"pattern": "deliveries", "path": "docs"}),
    ("Glob", {"pattern": "data/inbox/**/*.csv"}),
    ("Edit", {"file_path": "/proyecto/kivora/pipeline.py"}),
    ("Write", {"file_path": "docs/report.md"}),
    ("Write", {"file_path": "/fuera/del/proyecto/notas.md"}),
])
def test_guard_allows_file_tools(tool, tool_input):
    assert blocked(tool, **tool_input) is None


# ---------------------------------------------------------------------------
# settings.json


def permission_rules(kind, tool):
    """Los patrones de las reglas de una herramienta: `Bash(git commit *)` -> `git commit *`."""
    settings = json.loads((HOOKS.parent / "settings.json").read_text(encoding="utf-8"))
    return {rule[len(tool) + 1:-1] for rule in settings["permissions"][kind]
            if rule.startswith(tool + "(")}


@pytest.mark.parametrize("kind", ["ask", "deny"])
def test_powershell_asks_and_denies_the_same_as_bash(kind):
    """PowerShell es otra herramienta, con sus propias reglas (docs/review.md, 10)."""
    assert permission_rules(kind, "Bash") == permission_rules(kind, "PowerShell")


def test_no_allow_rule_is_hidden_by_an_ask_rule():
    """`ask` se evalúa antes que `allow`, aunque sea menos específica (docs/review.md, 18)."""
    asked = tuple(rule[:-1] for rule in permission_rules("ask", "Bash") if rule.endswith(" *"))
    assert [rule for rule in permission_rules("allow", "Bash") if rule.startswith(asked)] == []


# ---------------------------------------------------------------------------
# Repositorio temporal y sustitutos de pytest y acceptance

FAKE_PYTEST = """
import json, sys
results = json.load(open("fake_tests.json"))
path = next(a.split("=", 1)[1] for a in sys.argv if a.startswith("--junitxml="))
cases = "".join(f'<testcase classname="t" name="{n}"/>' for n in results["passed"])
cases += "".join(f'<testcase classname="t" name="{n}"><failure/></testcase>' for n in results["failed"])
open(path, "w").write(f"<testsuites><testsuite>{cases}</testsuite></testsuites>")
print("fake pytest")
sys.exit(1 if results["failed"] else 0)
"""

FAKE_ACCEPTANCE = """
import json, sys
result = json.load(open("fake_acceptance.json"))
print("\\n".join(result["lines"]))
sys.exit(result["rc"])
"""

GIT_ENV = {
    "GIT_AUTHOR_NAME": "test", "GIT_AUTHOR_EMAIL": "test@example.com",
    "GIT_COMMITTER_NAME": "test", "GIT_COMMITTER_EMAIL": "test@example.com",
}


def _git(path, *args):
    subprocess.run(["git", *args], cwd=path, check=True, capture_output=True, env={**os.environ, **GIT_ENV})


@pytest.fixture(scope="session")
def template_repo(tmp_path_factory):
    """Repositorio mínimo con un commit, creado una vez y copiado en cada prueba."""
    if shutil.which("git") is None:
        pytest.skip("hace falta git")
    path = tmp_path_factory.mktemp("template") / "repo"
    (path / "kivora").mkdir(parents=True)
    (path / "kivora" / "code.py").write_text("x = 1\n", encoding="utf-8")
    (path / ".gitignore").write_text("fake_*.json\n.claude/state/\n.env\n", encoding="utf-8")
    _git(path, "init", "-q")
    _git(path, "add", "-A")
    _git(path, "commit", "-q", "-m", "inicio")
    return path


class Repo:
    """Copia del repositorio mínimo. pytest y acceptance se sustituyen en el proceso:
    leen fake_tests.json y fake_acceptance.json, sin lanzar nada."""

    def __init__(self, template, path, monkeypatch):
        self.path = path
        shutil.copytree(template, path)
        fakes = path.parent / "fakes"
        fakes.mkdir()
        (fakes / "fake_pytest.py").write_text(FAKE_PYTEST, encoding="utf-8")
        (fakes / "fake_acceptance.py").write_text(FAKE_ACCEPTANCE, encoding="utf-8")
        self.env = {  # para lanzar gate.py como proceso, igual que Claude Code
            "CLAUDE_PROJECT_DIR": str(path),
            "KIVORA_TEST_CMD": json.dumps([sys.executable, str(fakes / "fake_pytest.py")]),
            "KIVORA_ACCEPTANCE_CMD": json.dumps([sys.executable, str(fakes / "fake_acceptance.py")]),
            **GIT_ENV,
        }
        monkeypatch.setattr(gate, "run_tests", self._fake_tests)
        monkeypatch.setattr(gate, "run_acceptance", self._fake_acceptance)
        self.tests(passed=["a"])
        self.acceptance(2)

    @staticmethod
    def _fake_tests(root):
        result = json.loads((Path(root) / "fake_tests.json").read_text(encoding="utf-8"))
        return {"ok": not result["failed"], "tail": "",
                "passed": {f"t::{n}" for n in result["passed"]},
                "failed": {f"t::{n}" for n in result["failed"]}}

    @staticmethod
    def _fake_acceptance(root):
        result = json.loads((Path(root) / "fake_acceptance.json").read_text(encoding="utf-8"))
        return gate.parse_acceptance(result["rc"], "\n".join(result["lines"]))

    def git(self, *args):
        _git(self.path, *args)

    def tests(self, passed=(), failed=()):
        (self.path / "fake_tests.json").write_text(
            json.dumps({"passed": list(passed), "failed": list(failed)}), encoding="utf-8")

    def acceptance(self, rc, passed=(), failed=()):
        lines = [f"PASS {e} ok" for e in passed] + [f"FAIL {e} esperado otra cosa" for e in failed]
        (self.path / "fake_acceptance.json").write_text(
            json.dumps({"rc": rc, "lines": lines}), encoding="utf-8")

    def edit_code(self):
        code = self.path / "kivora" / "code.py"
        code.write_text(code.read_text() + "x += 1\n", encoding="utf-8")

    def commit(self):
        """Lo que pasa con un commit aceptado: puerta, commit real y foto."""
        assert gate.commit_gate(str(self.path)) == 0
        self.git("commit", "-q", "-am", "tarea")
        gate.record_snapshot(str(self.path))

    @property
    def snapshot(self):
        path = self.path / ".claude" / "state" / "snapshot.json"
        return json.loads(path.read_text()) if path.exists() else None


@pytest.fixture
def repo(template_repo, tmp_path, monkeypatch):
    return Repo(template_repo, tmp_path / "repo", monkeypatch)


# ---------------------------------------------------------------------------
# gate.py: lógica pura


@pytest.mark.parametrize("rc, out, status, passed, failed", [
    (2, "usage: tasks.py ... invalid choice: 'acceptance'", "absent", set(), set()),
    (1, "PASS E1 ok\nFAIL E2 no\n", "red", {"E1"}, {"E2"}),
    (0, "PASS E1\nPASS parte2.columnas\n", "ok", {"E1", "parte2.columnas"}, set()),
    (1, "Traceback (most recent call last):\n", "broken", set(), set()),
    (0, "PASS E1\nFAIL E2\n", "broken", {"E1"}, {"E2"}),
    (3, "PASS E1\n", "broken", {"E1"}, set()),
])
def test_parse_acceptance(rc, out, status, passed, failed):
    result = gate.parse_acceptance(rc, out)
    assert (result["status"], result["passed"], result["failed"]) == (status, passed, failed)


def test_regressions_without_snapshot_is_empty():
    acceptance = {"status": "red", "passed": set(), "failed": {"E1"}}
    assert gate.regressions(None, {"passed": set(), "failed": {"t::a"}}, acceptance) == []


def test_regressions_only_counts_what_was_green():
    snapshot = {"tests_passed": ["t::a"], "scenarios_passed": ["E1", "E2"]}
    tests = {"passed": {"t::a"}, "failed": {"t::nuevo"}}
    acceptance = {"status": "red", "passed": {"E1"}, "failed": {"E2", "E3"}}
    assert gate.regressions(snapshot, tests, acceptance) == ["acceptance E2"]


def test_regressions_when_a_test_disappears():
    snapshot = {"tests_passed": ["t::a", "t::b"], "scenarios_passed": []}
    absent = {"status": "absent", "passed": set(), "failed": set()}
    found = gate.regressions(snapshot, {"passed": {"t::a", "t::nuevo"}, "failed": set()}, absent)
    assert found == ["test t::b (ya no se ejecuta)"]


def test_regressions_when_no_test_runs_is_one_line():
    snapshot = {"tests_passed": [f"t::{n}" for n in range(200)], "scenarios_passed": []}
    absent = {"status": "absent", "passed": set(), "failed": set()}
    found = gate.regressions(snapshot, {"passed": set(), "failed": {"::tests.test_x"}}, absent)
    assert found == ["no se ha ejecutado ningún test de la foto; antes pasaban 200"]


def test_run_tests_continues_when_a_file_cannot_be_imported(tmp_path, monkeypatch):
    """Con el pytest de verdad: un fichero roto no impide comprobar los demás."""
    monkeypatch.delenv("KIVORA_TEST_CMD", raising=False)
    (tmp_path / "test_good.py").write_text("def test_a():\n    pass\n", encoding="utf-8")
    (tmp_path / "test_new.py").write_text("import no_existe\n", encoding="utf-8")
    result = gate.run_tests(str(tmp_path))
    assert result["passed"] == {"test_good::test_a"}
    assert len(result["failed"]) == 1 and "test_new" in next(iter(result["failed"]))
    assert not result["ok"]


def test_regressions_when_acceptance_disappears():
    snapshot = {"tests_passed": [], "scenarios_passed": ["E1"]}
    acceptance = {"status": "absent", "passed": set(), "failed": set()}
    assert len(gate.regressions(snapshot, {"passed": set(), "failed": set()}, acceptance)) == 1


# ---------------------------------------------------------------------------
# gate.py: puerta de commit y foto


def test_commit_without_acceptance_takes_a_snapshot(repo):
    repo.edit_code()
    repo.commit()
    assert repo.snapshot["acceptance"] == "absent"
    assert repo.snapshot["tests_passed"] == ["t::a"]
    assert repo.snapshot["commit"]


def test_commit_blocked_with_red_tests(repo):
    repo.edit_code()
    repo.tests(passed=["a"], failed=["b"])
    assert gate.commit_gate(str(repo.path)) == 2


def test_commit_allowed_with_red_acceptance_and_no_snapshot(repo):
    repo.edit_code()
    repo.acceptance(1, passed=["E1"], failed=["E2"])
    repo.commit()
    assert repo.snapshot["scenarios_passed"] == ["E1"]


def test_commit_blocked_when_a_green_scenario_fails(repo):
    repo.edit_code()
    repo.acceptance(1, passed=["E1"], failed=["E2"])
    repo.commit()
    repo.edit_code()
    repo.acceptance(1, passed=["E2"], failed=["E1"])
    assert gate.commit_gate(str(repo.path)) == 2


def test_commit_allowed_when_nothing_goes_back(repo):
    repo.edit_code()
    repo.acceptance(1, passed=["E1"], failed=["E2", "E3"])
    repo.commit()
    repo.edit_code()
    repo.acceptance(1, passed=["E1", "E2"], failed=["E3"])
    repo.commit()
    assert repo.snapshot["scenarios_passed"] == ["E1", "E2"]


def test_commit_blocked_when_acceptance_output_is_broken(repo):
    repo.edit_code()
    repo.acceptance(1)
    assert gate.commit_gate(str(repo.path)) == 2


def test_rejected_commit_does_not_move_the_snapshot(repo):
    repo.edit_code()
    repo.commit()
    first = repo.snapshot
    repo.edit_code()
    repo.tests(passed=["a", "b"])
    assert gate.commit_gate(str(repo.path)) == 0
    gate.record_snapshot(str(repo.path))  # el responsable dijo que no: HEAD no cambia
    assert repo.snapshot == first


def test_commit_without_code_changes_runs_nothing(repo, monkeypatch):
    monkeypatch.setattr(gate, "run_tests", lambda root: pytest.fail("no debería ejecutar los tests"))
    (repo.path / "notas.md").write_text("docs\n", encoding="utf-8")
    assert gate.commit_gate(str(repo.path)) == 0


@pytest.mark.parametrize("path", [
    ".claude/hooks/guard.py", ".claude/settings.json", "docs/specs/KIV-101/explore.py",
    "docs/specs/KIV-102/spec.md", "data/reference/fx_rates.csv", "pyproject.toml", "uv.lock"])
def test_commit_runs_the_tests_if_something_they_use_changes(repo, path):
    """No es código del pipeline, pero los tests dependen de ello (docs/review.md, 9)."""
    file = repo.path / path
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text("cambio\n", encoding="utf-8")
    repo.tests(failed=["a"])
    assert gate.commit_gate(str(repo.path)) == 2


# ---------------------------------------------------------------------------
# gate.py: Stop


@pytest.fixture
def stop(repo, capsysbinary):
    def call():
        code = gate.stop(str(repo.path))
        captured = capsysbinary.readouterr()
        return code, captured.out.decode("utf-8"), captured.err.decode("utf-8")
    return call


def test_stop_without_snapshot_or_acceptance_never_blocks(repo, stop):
    repo.edit_code()
    repo.tests(passed=["a"], failed=["b"])
    code, out, _ = stop()
    assert code == 0
    assert "acceptance todavía no existe" in json.loads(out)["systemMessage"]


def test_stop_allows_a_new_red_test(repo, stop):
    repo.edit_code()
    repo.acceptance(1, passed=["E1"], failed=["E2"])
    repo.commit()
    repo.edit_code()
    repo.tests(passed=["a"], failed=["nuevo"])  # paso 1 del TDD
    code, out, _ = stop()
    assert code == 0
    assert "Sin retrocesos" in json.loads(out)["systemMessage"]


def test_commit_and_stop_block_when_a_green_test_disappears(repo, stop):
    repo.edit_code()
    repo.tests(passed=["a", "b"])
    repo.commit()
    repo.edit_code()
    repo.tests(passed=["a"])
    assert gate.commit_gate(str(repo.path)) == 2
    code, _, err = stop()
    assert code == 2
    assert "t::b (ya no se ejecuta)" in err


@pytest.mark.parametrize("green, now, declared, code", [
    (["a", "b"], ["a"], "t::b", 0),
    (["a", "b[1]", "b[2 x]"], ["a"], "t::b", 0),  # el nombre sin parámetros los cubre todos
    (["a", "b[1]", "b[2]"], ["a", "b[2]"], "t::b[1]", 0),
    (["a", "b", "c"], ["a"], "t::b", 2),  # c no está declarado
    (["a", "bc"], ["a"], "t::b", 2),  # otro test que empieza igual
])
def test_commit_allows_only_the_declared_removals(repo, green, now, declared, code):
    repo.edit_code()
    repo.tests(passed=green)
    repo.commit()
    repo.edit_code()
    repo.tests(passed=now)
    command = f'git commit -m "T5" -m "Se sustituye.\n\nTest-retirado: {declared}" -m "Co-Authored-By: x"'
    assert gate.commit_gate(str(repo.path), command) == code


def test_a_declared_removal_does_not_hide_a_failure():
    snapshot = {"tests_passed": ["t::a", "t::b"], "scenarios_passed": []}
    absent = {"status": "absent", "passed": set(), "failed": set()}
    tests = {"passed": {"t::a"}, "failed": {"t::b"}}
    assert gate.regressions(snapshot, tests, absent, retired=["t::b"]) == ["test t::b"]


def test_stop_blocks_regressions_three_times_then_warns(repo, stop):
    repo.edit_code()
    repo.acceptance(1, passed=["E1"], failed=["E2"])
    repo.commit()
    repo.edit_code()
    repo.acceptance(1, passed=[], failed=["E1", "E2"])
    for _ in range(gate.MAX_STOP_BLOCKS):
        code, _, err = stop()
        assert code == 2
        assert "acceptance E1" in err
    code, out, _ = stop()
    assert code == 0
    assert "ATENCIÓN" in json.loads(out)["systemMessage"]


def test_stop_without_code_changes_does_nothing(repo, stop, monkeypatch):
    monkeypatch.setattr(gate, "run_tests", lambda root: pytest.fail("no debería ejecutar los tests"))
    assert stop() == (0, "", "")


def test_gate_end_to_end_as_claude_code_runs_it(repo):
    """gate.py como proceso, con JSON por stdin y pytest y acceptance falsos de verdad."""
    def hook(payload):
        proc = subprocess.run([sys.executable, str(HOOKS / "gate.py")], input=json.dumps(payload).encode(),
                              capture_output=True, env={**os.environ, **repo.env})
        return proc.returncode, proc.stderr.decode("utf-8")

    commit = {"tool_name": "Bash", "tool_input": {"command": "git commit -m 'T1'"}}
    repo.edit_code()
    repo.acceptance(1, passed=["E1"], failed=["E2"])
    assert hook({**commit, "hook_event_name": "PreToolUse"}) == (0, "")
    repo.git("commit", "-q", "-am", "T1")
    assert hook({**commit, "hook_event_name": "PostToolUse"}) == (0, "")
    assert repo.snapshot["tests_passed"] == ["t::a"]  # leído del JUnit del pytest falso
    assert repo.snapshot["scenarios_passed"] == ["E1"]

    repo.edit_code()
    repo.tests(passed=[], failed=["a"])
    code, err = hook({"hook_event_name": "Stop", "stop_hook_active": False})
    assert code == 2
    assert "t::a" in err


# ---------------------------------------------------------------------------
# gate.py: puerta de tag


def test_tag_phase_3_does_not_need_acceptance(repo):
    assert gate.tag_gate(str(repo.path), 3) == 0


def test_tag_phase_4_needs_green_acceptance(repo):
    assert gate.tag_gate(str(repo.path), 4) == 2
    repo.acceptance(1, passed=["E1"], failed=["E2"])
    assert gate.tag_gate(str(repo.path), 4) == 2
    repo.acceptance(0, passed=["E1", "E2"])
    assert gate.tag_gate(str(repo.path), 4) == 0


def test_tag_blocked_with_red_tests(repo):
    repo.tests(failed=["a"])
    assert gate.tag_gate(str(repo.path), 3) == 2


@pytest.mark.parametrize("command, phase", [
    ("git tag phase-4", 4),
    ("git tag -a phase-3 -m 'cierre'", 3),
    ("git tag -l 'phase-*'", None),
    ("git tag -d phase-4", None),
    # Listar o borrar en la misma línea no quita la puerta (docs/review.md, 4).
    ("git tag phase-6 && git tag -l", 6),
    ("git tag phase-6; git tag --list 'phase-*'", 6),
    ("git tag -l && git tag phase-6", 6),
    ("git tag -d phase-5 && git tag phase-6", 6),
    ("git tag -a phase-6 -m 'opción -d'", 6),
    ("git -C . tag phase-6", 6),
    ("git -C . tag -l 'phase-6'", None),
    ("git log phase-2..HEAD", None),
])
def test_tag_detection(command, phase):
    match = gate.TAG_RE.search(command)
    assert (int(match.group(1)) if match else None) == phase


@pytest.mark.parametrize("command, detected", [
    ("git commit -m x", True),
    ("git add -A && git commit -m x", True),
    ("git -C . commit -m x", True),
    ("git -c user.name=\"A B\" --no-pager commit -m x", True),
    ("git --git-dir .git --work-tree=. commit -m x", True),
    ("git log --grep commit", False),
    ("git show HEAD:commit", False),
    ("git -C commit status", False),
])
def test_commit_detection(command, detected):
    """La puerta y la búsqueda de secretos reconocen el commit con opciones globales."""
    assert bool(gate.COMMIT_RE.search(command)) is detected
    assert bool(guard.GIT_COMMIT_RE.search(command)) is detected


# ---------------------------------------------------------------------------
# Los hooks como los lanza Claude Code: JSON por stdin y código de salida


def run_guard(env, payload):
    proc = subprocess.run([sys.executable, str(HOOKS / "guard.py")], input=json.dumps(payload).encode(),
                          capture_output=True, env={**os.environ, **env})
    return proc.returncode, proc.stderr.decode("utf-8")


def test_guard_main_blocks_and_logs(tmp_path):
    env = {"CLAUDE_PROJECT_DIR": str(tmp_path)}
    code, err = run_guard(env, {"hook_event_name": "PreToolUse", "tool_name": "Bash",
                                "tool_input": {"command": "uv run python tasks.py deliver 2"}})
    assert code == 2
    assert "regla 3" in err
    code, err = run_guard(env, {"hook_event_name": "PreToolUse", "tool_name": "Bash",
                                "tool_input": {"command": "uv run python tasks.py test"}})
    assert (code, err) == (0, "")
    log = (tmp_path / ".claude" / "state" / "guard.log").read_text(encoding="utf-8").splitlines()
    assert [line.split("\t")[2] for line in log] == ["BLOCK regla 3", "ok"]


def test_guard_main_ignores_bad_input(tmp_path):
    proc = subprocess.run([sys.executable, str(HOOKS / "guard.py")], input=b"no es json",
                          capture_output=True, env={**os.environ, "CLAUDE_PROJECT_DIR": str(tmp_path)})
    assert proc.returncode == 0


@needs_git
def test_guard_blocks_commit_with_staged_secret(repo):
    (repo.path / ".env").write_text("TOKEN=x\n", encoding="utf-8")
    repo.git("add", "-f", ".env")
    assert blocked("Bash", root=str(repo.path), command="git commit -m x") == 5
    repo.git("restore", "--staged", ".env")
    assert blocked("Bash", root=str(repo.path), command="git commit -m x") is None

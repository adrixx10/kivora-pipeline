"""Señal de parada: tests y acceptance en el commit, en el tag y al final del turno.

Un solo script para tres eventos de Claude Code (el JSON llega por stdin):

- PreToolUse de `git commit` (puerta de commit). Si hay cambios en el código, exige
  todos los tests en verde y que ningún escenario de acceptance que estaba en verde
  en la foto falle ahora. Si todo va bien, deja el resultado en pending.json.
- PostToolUse de `git commit` (foto). Si HEAD ha cambiado, pending.json pasa a ser
  la foto (snapshot.json). Un commit que el responsable rechaza no mueve la foto.
- PreToolUse de `git tag phase-N` (puerta de tag). Tests en verde siempre; a partir
  de phase-4, además acceptance con código 0.
- Stop. Si hay cambios en el código, compara con la foto y bloquea solo si algo que
  estaba en verde (un test o un escenario) falla ahora. Tras tres bloqueos seguidos
  deja parar y avisa al responsable.

Un test o un escenario de la foto que ya no se ejecuta cuenta como retroceso, igual que
si fallara: no se sabe si sigue en verde. Para retirar un test a propósito, el mensaje del
commit lleva una línea `Test-retirado: <nombre>`; el Stop avisa hasta ese commit.

Sin foto, o si acceptance no existía en la foto (tasks.py responde con 2), compara lo
que haya y no bloquea por lo que falta. acceptance tiene que imprimir una línea `PASS <id>` o
`FAIL <id>` por comprobación.

KIVORA_TEST_CMD y KIVORA_ACCEPTANCE_CMD (lista JSON o texto) sustituyen a pytest y a
tasks.py acceptance: los usan tests/test_agent_hooks.py. Solo biblioteca estándar.
"""

import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

# El código y lo demás que usan los tests: si cambia, hay que ejecutarlos.
CODE_PATHS = ("kivora/", "sql/", "tests/", "tasks.py", "acceptance/", ".claude/hooks/",
              ".claude/settings.json", "docs/specs/", "data/", "pyproject.toml", "uv.lock")
MAX_STOP_BLOCKS = 3
# `git` con sus opciones globales (-C ruta, -c clave=valor, --no-pager…). Igual que en guard.py.
GIT = (r"\bgit(?:\.exe)?(?:\s+(?:(?:-[Cc]|--git-dir|--work-tree|--namespace)\s+(?:\"[^\"]*\"|'[^']*'|[^\s\"'])+"
       r"|(?!(?:-[Cc]|--git-dir|--work-tree|--namespace)\s)-[\w-]+(?:=(?:\"[^\"]*\"|'[^']*'|[^\s\"'])*)?))*\s+")
COMMIT_RE = re.compile(GIT + r"commit\b")
# Listar o borrar solo cuenta justo detrás de ese `git tag`: más adelante puede ser otra orden.
TAG_RE = re.compile(GIT + r"tag\b(?!\s+(?:-l|--list|-d|--delete)\b)[^\n]*?\bphase-(\d+)\b")
RETIRED_RE = re.compile(r"\bTest-retirado:[ \t]*([^\n\"']+)")
RESULT_RE =re.compile(r"^\s*(PASS|FAIL)\s+(\S+)", re.MULTILINE)


# ---------------------------------------------------------------------------
# Lógica pura (se prueba sin subprocesos)


def parse_acceptance(returncode, output):
    """Resultado de acceptance: estado ('absent', 'ok', 'red', 'broken') y conjuntos."""
    if returncode == 2:
        return {"status": "absent", "passed": set(), "failed": set()}
    passed, failed = set(), set()
    for verdict, name in RESULT_RE.findall(output):
        (passed if verdict == "PASS" else failed).add(name)
    passed -= failed
    if returncode not in (0, 1) or not (passed or failed):
        return {"status": "broken", "passed": passed, "failed": failed}
    if returncode == 0 and failed:
        return {"status": "broken", "passed": passed, "failed": failed}
    return {"status": "ok" if returncode == 0 else "red", "passed": passed, "failed": failed}


def parse_junit(path):
    """Tests en verde y en rojo de un informe JUnit de pytest."""
    passed, failed = set(), set()
    try:
        root = ET.parse(path).getroot()
    except (OSError, ET.ParseError):
        return passed, failed
    for case in root.iter("testcase"):
        name = f"{case.get('classname', '')}::{case.get('name', '')}"
        tags = {child.tag for child in case}
        if tags & {"failure", "error"}:
            failed.add(name)
        elif "skipped" not in tags:
            passed.add(name)
    return passed, failed


def is_retired(test, retired):
    """El nombre sin parámetros cubre todos los casos de un test parametrizado."""
    return any(test == name or test.startswith(f"{name}[") for name in retired)


def regressions(snapshot, tests, acceptance, retired=()):
    """Lo que estaba en verde en la foto y ahora falla o ya no se ejecuta. Sin foto, nada.

    `retired` son los tests cuya retirada declara el commit: solo disculpa que no se
    ejecuten, no que fallen.
    """
    if not snapshot:
        return []
    ran = tests["passed"] | tests["failed"]
    green = {t for t in snapshot.get("tests_passed", []) if t in ran or not is_retired(t, retired)}
    if green and not green & ran:
        found = [f"no se ha ejecutado ningún test de la foto; antes pasaban {len(green)}"]
    else:
        found = [f"test {t}" for t in sorted(green & tests["failed"])]
        found += [f"test {t} (ya no se ejecuta)" for t in sorted(green - ran)]
    before = set(snapshot.get("scenarios_passed", []))
    if before and acceptance["status"] in ("absent", "broken") and not acceptance["passed"]:
        found.append(f"acceptance ya no da resultados ({acceptance['status']}); antes pasaban {len(before)}")
    else:
        found += [f"acceptance {s}" for s in sorted(before & acceptance["failed"])]
        found += [f"acceptance {s} (ha desaparecido)" for s in sorted(before - acceptance["passed"] - acceptance["failed"])]
    return found


def summary(tests, acceptance, snapshot):
    total = len(tests["passed"]) + len(tests["failed"])
    text = f"tests {len(tests['passed'])}/{total} en verde"
    if acceptance["status"] == "absent":
        text += "; acceptance todavía no existe"
    else:
        done = len(acceptance["passed"])
        text += f"; acceptance {done}/{done + len(acceptance['failed'])} ({acceptance['status']})"
    reference = snapshot.get("commit", "")[:7] if snapshot else ""
    return text + (f"; foto de {reference}" if reference else "; sin foto todavía")


# ---------------------------------------------------------------------------
# Ejecución


def _command(variable, default):
    value = os.environ.get(variable)
    if not value:
        return default
    return json.loads(value) if value.lstrip().startswith("[") else shlex.split(value)


def _env():
    return {**os.environ, "PYTHONUTF8": "1"}


def run_tests(root):
    with tempfile.TemporaryDirectory() as tmp:
        junit = Path(tmp) / "junit.xml"
        # Sin --continue-on-collection-errors, un fichero que no se importa deja sin ejecutar los demás.
        cmd = _command("KIVORA_TEST_CMD", [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                                           "--continue-on-collection-errors"])
        proc = subprocess.run(cmd + [f"--junitxml={junit}"], cwd=root, env=_env(),
                              capture_output=True, text=True, encoding="utf-8", errors="replace")
        passed, failed = parse_junit(junit)
    if proc.returncode != 0 and not failed:
        failed.add("(pytest no terminó: error de recogida o de configuración)")
    tail = "\n".join((proc.stdout + proc.stderr).strip().splitlines()[-15:])
    return {"ok": proc.returncode == 0, "passed": passed, "failed": failed, "tail": tail}


def run_acceptance(root):
    cmd = _command("KIVORA_ACCEPTANCE_CMD", [sys.executable, "tasks.py", "acceptance"])
    proc = subprocess.run(cmd, cwd=root, env=_env(), capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    return parse_acceptance(proc.returncode, proc.stdout)


def _git(root, *args):
    proc = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    return proc.stdout.rstrip() if proc.returncode == 0 else ""  # sin lstrip: porcelain empieza con espacio


def code_changed(root):
    for line in _git(root, "status", "--porcelain", "--untracked-files=all").splitlines():
        path = line[3:].strip().strip('"').split(" -> ")[-1]
        if path.startswith(CODE_PATHS):
            return True
    return False


def _state(root):
    path = Path(root) / ".claude" / "state"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _load(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _save(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True), encoding="utf-8")


def _block(message):
    sys.stderr.buffer.write(f"Bloqueado por .claude/hooks/gate.py: {message}\n".encode("utf-8"))
    return 2


def _tell_user(message):
    sys.stdout.buffer.write(json.dumps({"systemMessage": message}, ensure_ascii=False).encode("utf-8"))
    return 0


def _failures(tests):
    names = sorted(tests["failed"])
    shown = "\n".join(f"  - {n}" for n in names[:10])
    more = f"\n  … y {len(names) - 10} más" if len(names) > 10 else ""
    return f"{shown}{more}\n{tests['tail']}"


# ---------------------------------------------------------------------------
# Eventos


def commit_gate(root, command=""):
    state = _state(root)
    pending = state / "pending.json"
    pending.unlink(missing_ok=True)
    if not code_changed(root):
        return 0
    tests = run_tests(root)
    if not tests["ok"]:
        return _block("una tarea no se cierra con tests en rojo. Fallan:\n" + _failures(tests))
    acceptance = run_acceptance(root)
    if acceptance["status"] == "broken":
        return _block("acceptance no sigue el formato (código 0 o 1 y una línea PASS/FAIL por comprobación)")
    snapshot = _load(state / "snapshot.json")
    retired = [name.strip() for name in RETIRED_RE.findall(command)]
    lost = regressions(snapshot, tests, acceptance, retired)
    if lost:
        return _block("esto estaba en verde en la foto y ahora falla o ya no se ejecuta:\n"
                      + "\n".join(f"  - {x}" for x in lost)
                      + "\nSi un test se retira a propósito, el mensaje del commit lo declara con una línea"
                        " `Test-retirado: <nombre>` y explica por qué.")
    _save(pending, {
        "head": _git(root, "rev-parse", "HEAD"),
        "tests_passed": sorted(tests["passed"]),
        "scenarios_passed": sorted(acceptance["passed"]),
        "acceptance": acceptance["status"],
    })
    return 0


def tag_gate(root, phase):
    tests = run_tests(root)
    if not tests["ok"]:
        return _block(f"phase-{phase} no se crea con tests en rojo. Fallan:\n" + _failures(tests))
    if phase >= 4:
        acceptance = run_acceptance(root)
        if acceptance["status"] != "ok":
            failing = ", ".join(sorted(acceptance["failed"])[:15])
            return _block(f"phase-{phase} exige acceptance con código 0 (estado: {acceptance['status']}). {failing}")
    return 0


def record_snapshot(root):
    state = _state(root)
    pending = _load(state / "pending.json")
    if not pending:
        return 0
    head = _git(root, "rev-parse", "HEAD")
    if head and head != pending["head"]:
        pending["commit"] = head
        del pending["head"]
        _save(state / "snapshot.json", pending)
    (state / "pending.json").unlink(missing_ok=True)
    return 0


def stop(root):
    state = _state(root)
    counter = state / "stop_blocks"
    if not code_changed(root):
        counter.unlink(missing_ok=True)
        return 0
    snapshot = _load(state / "snapshot.json")
    tests, acceptance = run_tests(root), run_acceptance(root)
    lost = regressions(snapshot, tests, acceptance)
    text = summary(tests, acceptance, snapshot)
    if not lost:
        counter.unlink(missing_ok=True)
        return _tell_user(f"Sin retrocesos: {text}.")
    blocks = int(counter.read_text() or 0) + 1 if counter.exists() else 1
    if blocks > MAX_STOP_BLOCKS:
        counter.unlink(missing_ok=True)
        return _tell_user(f"ATENCIÓN: el agente para con retrocesos tras {MAX_STOP_BLOCKS} avisos: "
                          + "; ".join(lost) + f". {text}.")
    counter.write_text(str(blocks))
    return _block("no pares todavía: esto estaba en verde en la foto y ahora falla:\n"
                  + "\n".join(f"  - {x}" for x in lost)
                  + f"\n({text}). Arréglalo, o explica al responsable por qué no se puede.")


def main():
    try:
        data = json.loads(sys.stdin.buffer.read().decode("utf-8") or "{}")
    except ValueError:
        return 0
    root = os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd()
    event = data.get("hook_event_name", "")
    if event == "Stop":
        return stop(root)
    command = (data.get("tool_input") or {}).get("command") or ""
    if data.get("tool_name") not in ("Bash", "PowerShell"):
        return 0
    if event == "PreToolUse":
        tag = TAG_RE.search(command)
        if tag:
            return tag_gate(root, int(tag.group(1)))
        if COMMIT_RE.search(command) and "--amend" not in command:
            return commit_gate(root, command)
    if event == "PostToolUse" and COMMIT_RE.search(command):
        return record_snapshot(root)
    return 0


if __name__ == "__main__":
    sys.exit(main())

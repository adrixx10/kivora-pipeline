"""PreToolUse: protecciones del repositorio que los permisos no pueden expresar.

Claude Code pasa la llamada en JSON por stdin. Si una regla se incumple, el hook
sale con 2 y el motivo en stderr: Claude Code bloquea la llamada y le enseña el
motivo al agente. Si no, sale con 0 sin escribir nada.

Reglas (las mismas que la tabla de protecciones de docs/report.md):
  1. deliveries/ no se lee ni se toca.
  2. data/inbox/ y data/reference/ no se modifican (leerlas sí se puede).
  3. El agente no lanza entregas (tasks.py deliver).
  4. No se editan ficheros desde el shell: se usan Edit/Write, que enseñan el diff.
  5. No se reescribe la historia ni se suben secretos.
  6. Los secretos (.env, .claude/settings.local.json) no se leen.

Las órdenes `git commit` solo pasan por la regla 5: así un mensaje que menciona
deliveries o deliver no se bloquea. Busca patrones: protege de errores, no de
alguien que quiera saltárselo (ver "Qué no cubren" en docs/report.md).

Solo usa la biblioteca estándar y funciona igual en Windows, macOS y Linux.
"""

import json
import os
import posixpath
import re
import shlex
import subprocess
import sys
from datetime import datetime
from pathlib import Path

READ_ONLY_DIRS = ("data/inbox", "data/reference")
FORBIDDEN_DIR = "deliveries"

DELIVERIES_RE = re.compile(r"(?<![\w-])deliveries(?![\w-])", re.IGNORECASE)
PROTECTED_RE = re.compile(r"(?<![\w-])data[/\\]+(?:inbox|reference)(?![\w-])", re.IGNORECASE)
DELIVER_RE = re.compile(r"tasks\.py['\"]?\s+deliver\b", re.IGNORECASE)
# `git` con sus opciones globales (-C ruta, -c clave=valor, --no-pager…). Igual que en gate.py.
GIT = (r"\bgit(?:\.exe)?(?:\s+(?:(?:-[Cc]|--git-dir|--work-tree|--namespace)\s+(?:\"[^\"]*\"|'[^']*'|[^\s\"'])+"
       r"|(?!(?:-[Cc]|--git-dir|--work-tree|--namespace)\s)-[\w-]+(?:=(?:\"[^\"]*\"|'[^']*'|[^\s\"'])*)?))*\s+")
GIT_COMMIT_RE = re.compile(GIT + r"commit\b")

GIT_RULES = [
    (re.compile(GIT + r"commit\b[^\n]*--amend\b"), "no se reescribe la historia: nada de `git commit --amend`"),
    (re.compile(GIT + r"rebase\b"), "no se reescribe la historia: nada de `git rebase`"),
    (re.compile(GIT + r"push\b[^\n]*(?:\s-f\b|\s--force)"), "no se reescribe la historia: nada de `git push --force`"),
    (re.compile(GIT + r"reset\b[^\n]*--hard\b"), "`git reset --hard` borra trabajo sin vuelta atrás"),
    (re.compile(GIT + r"add\b[^\n]*(?:\s-f\b|\s--force\b)"), "`git add -f` saltaría .gitignore, que protege los secretos"),
]
SECRET_FILES = (".env", ".claude/settings.local.json")
SECRET_PATH_RE = re.compile(r"(?:.*/)?(?:\.env\*?|settings\.local\.json)", re.IGNORECASE)
SECRET_IN_CODE_RE = re.compile(r"['\"/\\](?:\.env|settings\.local\.json)['\"]", re.IGNORECASE)
NAMES_ONLY_VERBS = {"git", "ls", "test", "["}  # nombran el fichero, pero no enseñan su contenido
SECRET_REASON = ".env y .claude/settings.local.json no se leen: si hace falta un dato, pídelo al responsable"

INLINE_PYTHON_RE = re.compile(
    r"\bpython[\d.]*(?:\.exe)?\s+(?:-[A-Za-z]+\s+)*-[A-Za-z]*c\b"  # python -c ...
    r"|\bpython[\d.]*(?:\.exe)?\b[^\n]*<<",  # python - <<EOF
    re.IGNORECASE,
)
PYTHON_WRITE_RE = re.compile(
    r"(?<!stdout)(?<!stderr)\.write\("
    r"|write_(?:text|bytes)\("
    r"|\bopen\([^)]*,\s*['\"][^'\"]*[wax+][^'\"]*['\"]"
    r"|\bmode\s*=\s*['\"][^'\"]*[wax+]"
    r"|\.open\(\s*['\"][^'\"]*[wax+]"
    r"|\bshutil\.|\bos\.(?:remove|unlink|rename|replace|rmdir)\("
    r"|\.(?:unlink|rename|touch|rmdir)\(|\.to_csv\("
)
IN_PLACE_RE = re.compile(r"\bsed\b[^\n|;&]*\s(?:-i\S*|--in-place)\b|\bperl\s+-\w*i", re.IGNORECASE)

# Órdenes que modifican sus argumentos. cp y ln solo modifican el último.
WRITE_VERBS = {
    "rm", "rmdir", "mv", "touch", "mkdir", "truncate", "dd", "chmod", "tee", "unlink",
    "remove-item", "move-item", "rename-item", "new-item", "clear-content",
    "set-content", "add-content", "out-file", "del", "erase", "ren", "rd", "move",
}
COPY_VERBS = {"cp", "ln", "copy-item", "copy", "xcopy", "robocopy"}
MOVE_VERBS = {"mv", "move", "move-item"}
CD_VERBS = {"cd", "chdir", "pushd", "set-location", "sl", "push-location"}
POWERSHELL_WRITERS = {"set-content", "add-content", "out-file", "new-item", "clear-content"}
GIT_WRITE_RE = re.compile(GIT + r"(rm|mv|restore|checkout|clean|stash|apply)\b")
OUT_RE = re.compile(r"(?<!\S)--o(?:ut?)?[=\s]\s*(\S+)")  # argparse acepta --out=x y abreviaturas
PREFIXES = {"sudo", "env", "command", "builtin", "nohup", "time", "xargs", "&", "."}

# >, >>, 2>, &>, >& y >|, pero no 2>&1, que no escribe en un fichero.
REDIRECT_RE = re.compile(r"(?<![=\-<>])>>?(?!&\s*[\d-]|>)[&|]?\s*")
# La redirección entera, con su destino, también 2>&1: no es un argumento de la orden.
REDIRECTION_RE = re.compile(r"(?:(?<!\S)\d+|&)?(?<![=\-<>])>>?"
                            r"(?:&\s*[\d-]+|[&|]?\s*(?:\"[^\"]*\"|'[^']*'|[^\s;&|)]*))")
HEREDOC_RE =re.compile(r"<<-?\s*(['\"]?)(\w+)\1[^\n]*\n(.*?)\n[ \t]*\2[ \t]*(?=\n|$|\))", re.DOTALL)
NULL_TARGETS = {"/dev/null", "$null", "nul", "nul:"}


# ---------------------------------------------------------------------------
# Rutas


def _slash(path):
    path = str(path).replace("\\", "/")
    drive = re.match(r"^/([A-Za-z])/", path)  # /c/Users/... de Git Bash
    if drive:
        path = f"{drive.group(1)}:/{path[3:]}"
    return path


def relative(path, root):
    """Ruta relativa al proyecto, con barras /, o None si está fuera."""
    path, base = _slash(path).strip().strip("'\""), _slash(root).rstrip("/")
    if path.lower().startswith(base.lower() + "/"):
        path = path[len(base) + 1:]
    elif path.lower() == base.lower():
        return ""
    elif re.match(r"^(?:[A-Za-z]:)?/", path) or path.startswith("~"):
        return None
    while path.startswith("./"):
        path = path[2:]
    return path


def _inside(rel, directory):
    return rel is not None and (rel.lower() == directory or rel.lower().startswith(directory + "/"))


def _resolve(path, cwd, root):
    """Ruta relativa al proyecto de una escrita desde `cwd` (también relativa al proyecto).

    None si está fuera o no se puede saber: con una variable, o si `cwd` es None.
    """
    rel = relative(path, root)
    if rel is None or "$" in path:
        return None
    if not re.match(r"^(?:[A-Za-z]:)?/", _slash(path)):
        if cwd is None:
            return None
        rel = posixpath.join(cwd, rel)
    rel = posixpath.normpath(rel) if rel else "."
    return None if rel == ".." or rel.startswith("../") else "" if rel == "." else rel


def _in_sources(rel):
    return any(_inside(rel, d) for d in READ_ONLY_DIRS)


def _holds_sources(rel):
    """La ruta es una de las fuentes o una carpeta que las contiene."""
    return rel is not None and (not rel or _in_sources(rel)
                                or any(d.startswith(rel.lower() + "/") for d in READ_ONLY_DIRS))


def _allowed_target(target, root):
    """Destinos de escritura que no son ficheros del proyecto: output/ y temporales."""
    t = _slash(target).strip("'\"").lower()
    if t in NULL_TARGETS or t.startswith("/dev/"):
        return True
    if t.startswith(("/tmp", "$tmp", "${tmp", "$temp", "${temp", "$env:tmp", "$env:temp")):
        return True
    if "/temp/" in t or "/tmp/" in t or "scratchpad" in t:
        return True
    rel = relative(target, root)
    return _inside(rel, "output")


# ---------------------------------------------------------------------------
# Comandos de shell


def _mask(command):
    """Sustituye por espacios el interior de comillas y heredocs, sin mover posiciones."""
    chars = list(command)
    for match in HEREDOC_RE.finditer(command):
        start, end = match.span(3)
        chars[start:end] = [c if c == "\n" else " " for c in command[start:end]]
    masked = "".join(chars)
    out, quote = [], None
    for ch in masked:
        if quote:
            if ch == quote:
                quote = None
                out.append(ch)
            else:
                out.append(ch if ch == "\n" else " ")
        elif ch in "'\"":
            quote = ch
            out.append(ch)
        else:
            out.append(ch)
    return "".join(out)


def _segments(command):
    """Partes de una línea de órdenes, separadas por && || ; | y saltos de línea."""
    masked = _mask(command)
    pieces, start = [], 0
    for match in re.finditer(r"&&|\|\||[;|\n]", masked):
        pieces.append(command[start:match.start()])
        start = match.end()
    pieces.append(command[start:])
    return [p.strip() for p in pieces if p.strip()]


def _tokens(segment):
    try:
        tokens = shlex.split(segment.replace("\\", "/"), posix=True)
    except ValueError:
        tokens = segment.replace("\\", "/").split()
    while tokens and (tokens[0].lower() in PREFIXES or re.match(r"^\w+=", tokens[0])):
        tokens = tokens[1:]
    return tokens


def _redirect_targets(command):
    masked = _mask(command)
    targets = []
    for match in REDIRECT_RE.finditer(masked):
        pos = match.end()
        if pos >= len(command):
            continue
        if command[pos] in "'\"":
            end = command.find(command[pos], pos + 1)
            targets.append(command[pos + 1:end if end > 0 else None])
        else:
            targets.append(re.match(r"[^\s;&|)]*", command[pos:]).group(0))
    return [t for t in targets if t]


def _without_redirections(segment):
    chars = list(segment)
    for match in REDIRECTION_RE.finditer(_mask(segment)):
        chars[match.start():match.end()] = " " * (match.end() - match.start())
    return "".join(chars).strip()


def _check_shell(command, root, cwd):
    """`cwd`: la carpeta de la orden, relativa al proyecto, o None si está fuera."""
    if GIT_COMMIT_RE.search(command):
        return None  # solo regla 5

    if DELIVERIES_RE.search(command):
        return 1, "deliveries/ no se lee ni se toca: las entregas las recibe el responsable con tasks.py deliver"

    if DELIVER_RE.search(command):
        return 3, "las entregas las recibe el responsable, en orden y en un commit propio; el agente no lanza `tasks.py deliver`"

    for target in _redirect_targets(command):
        if PROTECTED_RE.search(target):
            return 2, f"data/inbox/ y data/reference/ no se modifican (redirección a {target})"
        if not _allowed_target(target, root):
            return 4, f"no se escriben ficheros con redirecciones (`> {target}`): usa Edit/Write para que el responsable vea el diff"

    outer, closed = [], 0  # carpetas de fuera de cada paréntesis abierto, y los que cerró la orden anterior
    for segment in map(_without_redirections, _segments(command)):
        for _ in range(min(closed, len(outer))):
            cwd = outer.pop()
        masked = _mask(segment)
        opened = masked.count("(") - masked.count(")")
        outer += [cwd] * opened
        closed = max(0, -opened)
        tokens = _tokens(segment)
        if not tokens:
            continue
        verb = tokens[0].lower().lstrip("({")
        args = [t.rstrip(")}") for t in tokens[1:] if not t.startswith("-")]
        if verb in CD_VERBS:
            cwd = _resolve(args[0], cwd, root) if args else None
            continue
        # En grep, el primer argumento es lo que se busca.
        named = args[1:] if verb in ("grep", "rg", "select-string") else [verb, *args]
        if verb not in NAMES_ONLY_VERBS and any(
                SECRET_PATH_RE.fullmatch(_slash(name).lstrip("<")) for name in named):
            return 6, SECRET_REASON
        targets = [_resolve(a, cwd, root) for a in args]
        git_write = GIT_WRITE_RE.match(shlex.join([verb, *tokens[1:]]))  # sin prefijos, como `X=1`
        if ((verb in WRITE_VERBS and any(_holds_sources(t) for t in targets))
                or (verb in COPY_VERBS and targets and _in_sources(targets[-1]))
                or (_in_sources(cwd) and (git_write or "-delete" in tokens))):
            return 2, f"data/inbox/ y data/reference/ no se modifican (`{verb}`)"
        if (verb in COPY_VERBS | MOVE_VERBS and len(args) > 1 and targets[-1] is not None
                and not _inside(targets[-1], "output") and not _allowed_target(args[-1], root)):
            return 4, (f"no se cambian ficheros del proyecto con `{tokens[0]}`: usa Edit/Write para que el "
                       "responsable vea el diff, o `git mv` para mover uno")
        if PROTECTED_RE.search(segment):
            if verb in WRITE_VERBS:
                return 2, f"data/inbox/ y data/reference/ no se modifican (`{verb}`)"
            if verb in COPY_VERBS and args and PROTECTED_RE.search(args[-1]):
                return 2, f"data/inbox/ y data/reference/ no se modifican (`{verb}` hacia ellas)"
            if git_write:
                return 2, f"data/inbox/ y data/reference/ no se modifican (`git {git_write.group(1)}`)"
            if "-delete" in tokens or IN_PLACE_RE.search(segment):
                return 2, "data/inbox/ y data/reference/ no se modifican"
            if any(PROTECTED_RE.search(value) for value in OUT_RE.findall(" ".join(tokens))):
                return 2, "el pipeline no escribe su salida en data/inbox/ ni en data/reference/"
        if verb in POWERSHELL_WRITERS and not any(_allowed_target(a, root) for a in args):
            return 4, f"no se editan ficheros con `{tokens[0]}`: usa Edit/Write para que el responsable vea el diff"
        if verb == "tee" and not all(_allowed_target(a, root) for a in args):
            return 4, "no se escriben ficheros con `tee`: usa Edit/Write para que el responsable vea el diff"

    if IN_PLACE_RE.search(command):
        return 4, "no se editan ficheros con `sed -i` ni `perl -i`: usa Edit para que el responsable vea el diff"
    if INLINE_PYTHON_RE.search(command) and SECRET_IN_CODE_RE.search(command):
        return 6, SECRET_REASON
    if INLINE_PYTHON_RE.search(command) and PYTHON_WRITE_RE.search(command):
        return 4, ("no se escriben ficheros con Python en línea: usa Edit/Write para que el responsable "
                   "vea el diff (el Python en línea de solo lectura sí se puede)")
    return None


def _staged_secrets(root):
    try:
        result = subprocess.run(
            ["git", "diff", "--cached", "--name-only"],
            cwd=root, capture_output=True, text=True, timeout=20,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    names = [line.strip() for line in result.stdout.splitlines()]
    return [n for n in names if n in SECRET_FILES or n.endswith("/.env")]


def _check_git(command, root):
    for pattern, reason in GIT_RULES:
        if pattern.search(command):
            return 5, reason
    if GIT_COMMIT_RE.search(command):
        secrets = _staged_secrets(root)
        if secrets:
            return 5, f"hay secretos en el índice ({', '.join(secrets)}): sácalos con `git restore --staged`"
    return None


# ---------------------------------------------------------------------------
# Herramientas


def check(tool_name, tool_input, root, cwd=None):
    """Devuelve (regla, motivo) si la llamada se bloquea, o None.

    `cwd` es la carpeta en la que se ejecutará; si no se indica, la del proyecto.
    """
    tool_input = tool_input or {}
    if tool_name in ("Bash", "PowerShell"):
        command = tool_input.get("command") or ""
        return _check_git(command, root) or _check_shell(command, root, relative(cwd or root, root))

    if tool_name in ("Read", "Edit", "Write", "NotebookEdit"):
        path = tool_input.get("file_path") or tool_input.get("notebook_path") or ""
        rel = relative(path, root)
        if _inside(rel, FORBIDDEN_DIR):
            return 1, "deliveries/ no se lee ni se toca: las entregas las recibe el responsable con tasks.py deliver"
        if tool_name != "Read" and any(_inside(rel, d) for d in READ_ONLY_DIRS):
            return 2, "data/inbox/ y data/reference/ no se modifican: los problemas de los datos se resuelven en el pipeline"
        if rel in SECRET_FILES:
            return 6, SECRET_REASON
        return None

    if tool_name in ("Grep", "Glob"):
        for key in ("path", "pattern", "glob"):
            value = tool_input.get(key)
            if not value:
                continue
            if key == "path" and _inside(relative(value, root), FORBIDDEN_DIR):
                return 1, "deliveries/ no se lee ni se toca"
            if key == "path" and relative(value, root) in SECRET_FILES:
                return 6, SECRET_REASON
            if key != "pattern" or tool_name == "Glob":
                if DELIVERIES_RE.search(str(value)):
                    return 1, "deliveries/ no se lee ni se toca"
    return None


def _log(root, tool_name, tool_input, verdict):
    try:
        state = Path(root) / ".claude" / "state"
        state.mkdir(parents=True, exist_ok=True)
        detail = tool_input.get("command") or tool_input.get("file_path") or tool_input.get("path") or ""
        detail = " ".join(str(detail).split())[:160]
        status = f"BLOCK regla {verdict[0]}" if verdict else "ok"
        stamp = datetime.now().isoformat(timespec="seconds")
        with open(state / "guard.log", "a", encoding="utf-8") as log:
            log.write(f"{stamp}\t{tool_name}\t{status}\t{detail}\n")
    except OSError:
        pass


def main():
    try:
        data = json.loads(sys.stdin.buffer.read().decode("utf-8") or "{}")
    except ValueError:
        return 0  # sin entrada válida no se bloquea nada
    root = os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd()
    tool_name, tool_input = data.get("tool_name", ""), data.get("tool_input") or {}
    verdict = check(tool_name, tool_input, root, data.get("cwd"))
    _log(root, tool_name, tool_input, verdict)
    if verdict:
        rule, reason = verdict
        sys.stderr.buffer.write(f"Bloqueado por .claude/hooks/guard.py (regla {rule}): {reason}.\n".encode("utf-8"))
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())

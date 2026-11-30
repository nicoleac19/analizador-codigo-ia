"""Adaptador Python: ast (sintaxis), Ruff, Pylint, Bandit."""
import ast
import json
import os

from .models import Raw
from .util import run, CONFIG

RUFF_SELECT = "F,B006,BLE001,C901,E712,E722,N802,N803,N806,PLR0913,PLR0915,PLR2004"
PYLINT_ENABLE = "E,F,W0611,W0612,W0603,W0702,W0718,C0103,R0912,R0913,R0915,R1732"


def analyze(files, workdir):
    """files: [(nombre_visible, ruta)]. Devuelve (raw, warnings, tools_ran, syntax_failed)."""
    raw, warn, ran = [], [], []
    syntax_failed = False
    ok_files = []
    for name, path in files:
        src = open(path, encoding="utf-8").read()
        try:
            ast.parse(src)
            ok_files.append((name, path))
        except SyntaxError as e:
            syntax_failed = True
            raw.append(Raw("ast", "SYNTAX", name, e.lineno or 1, e.lineno or 1, e.msg))
    ran.append("ast")
    if not ok_files:
        return raw, warn, ran, syntax_failed
    paths = [p for _n, p in ok_files]
    names = {os.path.abspath(p): n for n, p in ok_files}

    # Ruff
    c, o, e = run(["ruff", "check", "--isolated", "--no-cache", "--select", RUFF_SELECT,
                   "--config", "lint.mccabe.max-complexity = 10",
                   "--config", "lint.pylint.max-args = 5",
                   "--output-format", "json"] + paths, cwd=workdir)
    if c is None:
        warn.append(f"Ruff no se pudo ejecutar ({e}).")
    else:
        ran.append("ruff")
        try:
            for x in json.loads(o or "[]"):
                raw.append(Raw("ruff", x["code"], names.get(os.path.abspath(x["filename"]), x["filename"]),
                               x["location"]["row"], x["end_location"]["row"], x["message"]))
        except (ValueError, KeyError):
            warn.append("Ruff devolvió una salida no interpretable.")

    # Pylint
    c, o, e = run(["pylint", "--disable=all", f"--enable={PYLINT_ENABLE}", "--max-args=5",
                   "--output-format=json", "--persistent=n"] + paths, cwd=workdir)
    if c is None:
        warn.append(f"Pylint no se pudo ejecutar ({e}).")
    else:
        ran.append("pylint")
        try:
            for x in json.loads(o or "[]"):
                raw.append(Raw("pylint", x["message-id"], names.get(os.path.abspath(x["path"]) if os.path.isabs(x["path"]) else os.path.abspath(os.path.join(workdir, x["path"])), x["path"]),
                               x["line"], x.get("endLine") or x["line"], x["message"]))
        except (ValueError, KeyError):
            warn.append("Pylint devolvió una salida no interpretable.")

    # Bandit
    c, o, e = run(["bandit", "-q", "-f", "json"] + paths, cwd=workdir)
    if c is None:
        warn.append(f"Bandit no se pudo ejecutar ({e}).")
    else:
        ran.append("bandit")
        try:
            for x in json.loads(o or "{}").get("results", []):
                raw.append(Raw("bandit", x["test_id"], names.get(os.path.abspath(x["filename"]), x["filename"]),
                               x["line_number"], x["line_number"], x["issue_text"]))
        except (ValueError, KeyError):
            warn.append("Bandit devolvió una salida no interpretable.")
    return raw, warn, ran, syntax_failed

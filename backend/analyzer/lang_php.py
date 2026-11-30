"""Adaptador PHP: php -l (sintaxis), PHPStan (errores), PHP_CodeSniffer (mantenibilidad)."""
import json
import os
import re

from .models import Raw
from .util import run, PHPSTAN, PHPCS, CONFIG


def analyze(files, workdir):
    raw, warn, ran = [], [], []
    syntax_failed = False
    ok = []
    for name, path in files:
        c, o, e = run(["php", "-l", path], cwd=workdir)
        if c is None:
            warn.append(f"php -l no se pudo ejecutar ({e}).")
            ok.append((name, path))
            continue
        ran_flag = "php-l"
        if ran_flag not in ran:
            ran.append(ran_flag)
        if c != 0:
            syntax_failed = True
            m = re.search(r"on line (\d+)", o + e)
            msg = re.search(r"(?:PHP )?Parse error:\s*(.*?) in ", o + e)
            ln = int(m.group(1)) if m else 1
            raw.append(Raw("php-l", "SYNTAX", name, ln, ln, msg.group(1) if msg else "Error de sintaxis"))
        else:
            ok.append((name, path))
    if not ok:
        return raw, warn, ran, syntax_failed
    paths = [p for _n, p in ok]
    names = {os.path.abspath(p): n for n, p in ok}

    c, o, e = run(["php", PHPSTAN, "analyse", "--no-progress", "--error-format=json", "-l", "5",
                   "--memory-limit=256M"] + paths, cwd=workdir, env_extra={"TMPDIR": workdir})
    if c is None:
        warn.append(f"PHPStan no se pudo ejecutar ({e}).")
    else:
        ran.append("phpstan")
        try:
            d = json.loads(o[o.find("{"):] if "{" in o else "{}")
            for fpath, v in d.get("files", {}).items():
                for m in v.get("messages", []):
                    raw.append(Raw("phpstan", m.get("identifier") or "unknown",
                                   names.get(os.path.abspath(fpath), os.path.basename(fpath)),
                                   m.get("line") or 1, m.get("line") or 1, m["message"]))
        except ValueError:
            warn.append("PHPStan devolvió una salida no interpretable.")

    c, o, e = run(["php", PHPCS, f"--standard={os.path.join(CONFIG, 'phpcs_lab.xml')}",
                   "--report=json"] + paths, cwd=workdir)
    if c is None:
        warn.append(f"PHP_CodeSniffer no se pudo ejecutar ({e}).")
    else:
        ran.append("phpcs")
        try:
            d = json.loads(o[o.find("{"):] if "{" in o else "{}")
            for fpath, v in d.get("files", {}).items():
                for m in v.get("messages", []):
                    raw.append(Raw("phpcs", m["source"], names.get(os.path.abspath(fpath), os.path.basename(fpath)),
                                   m["line"], m["line"], m["message"]))
        except ValueError:
            warn.append("PHP_CodeSniffer devolvió una salida no interpretable.")
    return raw, warn, ran, syntax_failed

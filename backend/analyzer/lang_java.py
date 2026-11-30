"""Adaptador Java: javac (errores), SpotBugs (bugs en bytecode), PMD y Checkstyle (mantenibilidad)."""
import os
import re
import xml.etree.ElementTree as ET

from .models import Raw
from .util import run, PMD, CHECKSTYLE, SPOTBUGS, CONFIG

SYNTAX_HINTS = ("expected", "illegal start", "class, interface, enum, or record expected",
                "class, interface, or enum expected", "not a statement", "reached end of file",
                "unclosed", "orphaned", "invalid method declaration", "<identifier> expected")


def _parse_javac(stderr, workdir):
    errs, cur = [], None
    for line in stderr.splitlines():
        m = re.match(r"^(.*\.java):(\d+): error: (.*)$", line)
        if m:
            cur = {"file": os.path.basename(m.group(1)), "line": int(m.group(2)), "msg": m.group(3), "detail": ""}
            errs.append(cur)
        elif cur is not None:
            cur["detail"] += line + "\n"
    return errs


def _classify(e):
    msg, det = e["msg"], e["detail"]
    if any(h in msg for h in SYNTAX_HINTS):
        return "syntax"
    if "cannot find symbol" in msg:
        return "class-missing" if re.search(r"symbol:\s+class\s", det) else "symbol-not-found"
    if "does not exist" in msg and "package" in msg:
        return "class-missing"
    if "incompatible types" in msg or "bad operand" in msg or "cannot be converted" in msg:
        return "type-error"
    if "missing return statement" in msg:
        return "missing-return"
    return "other"


def analyze(files, workdir):
    raw, warn, ran = [], [], []
    src_dir = os.path.join(workdir, "src")
    cls_dir = os.path.join(workdir, "classes")
    os.makedirs(cls_dir, exist_ok=True)
    paths = [p for _n, p in files]
    names = {os.path.basename(p): n for n, p in files}

    c, o, e = run(["javac", "-Xlint:none", "-encoding", "UTF-8", "-d", cls_dir] + paths, cwd=workdir)
    compiled_ok = c == 0
    syntax_failed = False
    if c is None:
        warn.append(f"javac no se pudo ejecutar ({e}).")
    else:
        ran.append("javac")
        for er in _parse_javac(e, workdir):
            kind = _classify(er)
            if kind == "syntax":
                syntax_failed = True
            raw.append(Raw("javac", kind, names.get(er["file"], er["file"]), er["line"], er["line"], er["msg"]))
    if syntax_failed:
        return raw, warn, ran, True

    # PMD
    c, o, e = run([PMD, "check", "-d", src_dir, "-R", os.path.join(CONFIG, "pmd_lab.xml"),
                   "-f", "xml", "--no-progress", "--no-cache"], cwd=workdir, env_extra={"JAVA_OPTS": "-Xmx192m"})
    if c is None:
        warn.append(f"PMD no se pudo ejecutar ({e}).")
    else:
        ran.append("pmd")
        try:
            root = ET.fromstring(o[o.find("<?xml"):] if "<?xml" in o else o)
            for f in root.iter():
                if f.tag.endswith("file"):
                    fn = names.get(os.path.basename(f.get("name", "")), os.path.basename(f.get("name", "")))
                    for v in f:
                        if v.tag.endswith("violation"):
                            raw.append(Raw("pmd", v.get("rule"), fn, int(v.get("beginline")),
                                           int(v.get("endline") or v.get("beginline")), (v.text or "").strip()))
        except ET.ParseError:
            warn.append("PMD devolvió una salida no interpretable.")

    # Checkstyle
    c, o, e = run(["java", "-Xmx128m", "-jar", CHECKSTYLE, "-c", os.path.join(CONFIG, "checkstyle_lab.xml"),
                   "-f", "xml"] + paths, cwd=workdir)
    if c is None:
        warn.append(f"Checkstyle no se pudo ejecutar ({e}).")
    else:
        ran.append("checkstyle")
        try:
            root = ET.fromstring(o[o.find("<?xml"):] if "<?xml" in o else o)
            for f in root.iter("file"):
                fn = names.get(os.path.basename(f.get("name", "")), os.path.basename(f.get("name", "")))
                for er in f.iter("error"):
                    rule = er.get("source", "").split(".")[-1].replace("Check", "")
                    ln = int(er.get("line", "1"))
                    raw.append(Raw("checkstyle", rule, fn, ln, ln, er.get("message", "")))
        except ET.ParseError:
            warn.append("Checkstyle devolvió una salida no interpretable.")

    # SpotBugs (requiere bytecode)
    if compiled_ok:
        out_xml = os.path.join(workdir, "spotbugs.xml")
        c, o, e = run([SPOTBUGS, "-textui", "-effort:default", "-low", "-xml", "-output", out_xml, cls_dir],
                      cwd=workdir, env_extra={"JAVA_OPTS": "-Xmx256m"})
        if c is None:
            warn.append(f"SpotBugs no se pudo ejecutar ({e}).")
        else:
            ran.append("spotbugs")
            try:
                root = ET.parse(out_xml).getroot()
                for bi in root.iter("BugInstance"):
                    sl = None
                    for s in bi.iter("SourceLine"):
                        if s.get("start"):
                            sl = s
                            break
                    if sl is None:
                        sl = next(bi.iter("SourceLine"), None)
                    src = (sl.get("sourcefile") if sl is not None else "") or ""
                    ln = int(sl.get("start")) if sl is not None and sl.get("start") else 1
                    en = int(sl.get("end")) if sl is not None and sl.get("end") else ln
                    msg = (bi.findtext("LongMessage") or bi.get("type"))
                    raw.append(Raw("spotbugs", bi.get("type"), names.get(src, src), ln, en, msg,
                                   "medio" if bi.get("type", "").startswith("IL_") else ""))
            except (ET.ParseError, FileNotFoundError):
                warn.append("SpotBugs no generó una salida interpretable.")
    else:
        warn.append("SpotBugs se omitió porque el código no compila (necesita el bytecode).")
    return raw, warn, ran, False

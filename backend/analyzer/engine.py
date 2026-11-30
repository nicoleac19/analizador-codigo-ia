"""Orquestador: valida, ejecuta adaptadores por lenguaje + reglas propias, aplica el catalogo,
deduplica y arma el resultado de los tres modulos. NUNCA ejecuta el codigo analizado."""
import os
import re
import shutil
import tempfile
import threading
import time
import logging
from collections import Counter

from . import ai_module, catalog, custom_rules, lang_java, lang_php, lang_python
from .models import Finding, Raw
from .util import tool_versions

log = logging.getLogger("lab")
ADAPTERS = {"python": lang_python, "php": lang_php, "java": lang_java}
SEV_ORDER = {"critico": 0, "alto": 1, "medio": 2, "bajo": 3}
_LOCK = threading.Semaphore(1)       # un analisis a la vez (memoria limitada del hosting gratuito)
LOCK_WAIT = int(os.environ.get("LOCK_WAIT", "25"))
_VERSIONS = None


class Busy(Exception):
    pass


def versions():
    global _VERSIONS
    if _VERSIONS is None:
        _VERSIONS = tool_versions()
    return _VERSIONS


def _snippet(src_lines, a, b):
    a = max(1, a)
    b = min(len(src_lines), max(a, min(b, a + 2)))
    return "\n".join(src_lines[a - 1:b])


def _to_finding(raw, language, src_lines):
    hit = catalog.lookup(raw.tool, raw.rule)
    if hit is None:
        return None
    canon, info = hit
    return Finding(module=info["module"], canon=canon, tool=raw.tool, rule=raw.rule, language=language,
                   file=raw.file, line=raw.line, end_line=max(raw.line, raw.end_line), title=info["title"],
                   category=info["category"], severity=raw.severity or info["severity"],
                   description=raw.message or info["title"], consequence=info["consequence"],
                   recommendation=info["recommendation"], fix_example=info["fix"],
                   snippet=_snippet(src_lines, raw.line, raw.end_line))


def analyze(language, files, modules=("ia", "errores", "malas_practicas")):
    """files: [(nombre, texto)] ya validados."""
    t0 = time.time()
    warnings, texts = [], dict(files)
    if language == "php":
        keep = []
        for n, s in files:
            if re.search(r"<\?(?:php|=)", s):
                keep.append((n, s))
            else:
                warnings.append(f"«{n}» no contiene código PHP (no se encontró «<?php»). Se omitió: no hay nada que analizar.")
        files = keep
    if not files:
        return _empty(language, warnings, time.time() - t0)

    if not _LOCK.acquire(timeout=LOCK_WAIT):
        raise Busy()
    workdir = tempfile.mkdtemp(prefix="lab_")
    try:
        base = os.path.join(workdir, "src") if language == "java" else workdir
        os.makedirs(base, exist_ok=True)
        paths = []
        for n, s in files:
            p = os.path.join(base, n)
            with open(p, "w", encoding="utf-8") as fh:
                fh.write(s)
            paths.append((n, p))
        need_tools = "errores" in modules or "malas_practicas" in modules
        raw, tw, ran, syntax_failed = ([], [], [], False)
        if need_tools:
            raw, tw, ran, syntax_failed = ADAPTERS[language].analyze(paths, workdir)
        warnings += tw
        if language == "php" and any(r.rule == "SYNTAX" for r in raw):
            warnings.append("Nota: el análisis usa " + versions().get("php", "PHP")
                            + ". Construcciones de versiones más nuevas de PHP pueden reportarse como error de sintaxis aunque sean válidas allí.")
        bad_syntax = {r.file for r in raw if r.rule in ("SYNTAX", "syntax")}
        if bad_syntax:
            warnings.append("Hay errores de sintaxis en " + ", ".join(sorted(bad_syntax))
                            + ": se detuvo el análisis profundo de esos archivos (no pueden analizarse hasta corregirlos).")
        if need_tools:
            for n, s in files:
                if n not in bad_syntax:
                    raw += custom_rules.run_custom(language, n, s)
            ran.append("reglas propias")

        findings, omitted, index = [], Counter(), {}
        for r in raw:
            f = _to_finding(r, language, texts.get(r.file, "").splitlines())
            if f is None:
                omitted[r.tool] += 1
                continue
            key = (f.canon, f.file, f.line)
            if key in index:
                prev = index[key]
                if r.tool not in prev.tool.split(", "):
                    prev.tool += ", " + r.tool
                if SEV_ORDER[f.severity] < SEV_ORDER[prev.severity]:
                    prev.severity = f.severity
                continue
            index[key] = f
            findings.append(f)
        findings.sort(key=lambda f: (SEV_ORDER[f.severity], f.file, f.line))
        ia = ai_module.analyze(language, [(n, s) for n, s in files if n not in bad_syntax] or files) if "ia" in modules else None
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
        _LOCK.release()
    return _build(language, files, findings, omitted, ia, warnings, ran, time.time() - t0, modules)


def _group(findings, module):
    fs = [f for f in findings if f.module == module]
    return {"total": len(fs),
            "por_severidad": {k: sum(1 for f in fs if f.severity == k) for k in SEV_ORDER},
            "por_categoria": dict(Counter(f.category for f in fs)),
            "hallazgos": [f.to_dict() for f in fs]}


def _build(language, files, findings, omitted, ia, warnings, ran, dur, modules):
    err = _group(findings, "errores")
    bp = _group(findings, "malas_practicas")
    ctx = [f.to_dict() for f in findings if f.module == "contexto"]
    return {
        "lenguaje": language, "archivos": [n for n, _s in files], "advertencias": warnings,
        "herramientas_ejecutadas": sorted(set(ran)), "versiones": versions(),
        "modulo1_ia": ia, "modulo2_errores": err if "errores" in modules else None,
        "modulo3_malas_practicas": bp if "malas_practicas" in modules else None,
        "contexto_no_disponible": ctx,
        "reglas_fuera_del_catalogo_omitidas": dict(omitted),
        "resumen": {"errores": err["total"], "malas_practicas": bp["total"],
                    "indicios_ia": None if not ia else {"porcentaje": ia["porcentaje"], "nivel": ia["nivel"]},
                    "contexto": len(ctx)},
        "duracion_s": round(dur, 2),
    }


def _empty(language, warnings, dur):
    zero = {"total": 0, "por_severidad": {k: 0 for k in SEV_ORDER}, "por_categoria": {}, "hallazgos": []}
    return {"lenguaje": language, "archivos": [], "advertencias": warnings, "herramientas_ejecutadas": [],
            "versiones": versions(), "modulo1_ia": None, "modulo2_errores": zero, "modulo3_malas_practicas": zero,
            "contexto_no_disponible": [], "reglas_fuera_del_catalogo_omitidas": {},
            "resumen": {"errores": 0, "malas_practicas": 0, "indicios_ia": None, "contexto": 0},
            "duracion_s": round(dur, 2)}

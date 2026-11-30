"""Evaluacion del analizador contra el manifiesto de defectos sembrados.
Una semilla cuenta como DETECTADA solo si hay un hallazgo del MISMO modulo, de un tipo (canon) esperado
y en el rango de lineas de la semilla. Asi se evita contar coincidencias de linea de reglas no relacionadas."""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from analyzer import engine

ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "corpus") + os.sep
EXPECT = {
    "E-PY-00": {"syntax"}, "E-PY-01": {"undefined-name"}, "E-PY-02": {"dangerous-eval"}, "E-PY-03": {"sql-injection"},
    "E-PY-04": {"no-member"}, "E-PY-05": {"unused-variable"},
    "B-PY-01": {"hardcoded-credential"}, "B-PY-02": {"non-descriptive-name"}, "B-PY-03": {"deep-nesting"},
    "B-PY-04": {"duplicate-code"}, "B-PY-05": {"bare-except"},
    "E-PHP-00": {"syntax"}, "E-PHP-01": {"undefined-name"}, "E-PHP-02": {"sql-injection"},
    "E-PHP-03": {"function-not-found"}, "E-PHP-04": {"invalid-operation"},
    "B-PHP-01": {"hardcoded-credential"}, "B-PHP-02": {"non-descriptive-name"}, "B-PHP-03": {"deep-nesting"},
    "B-PHP-04": {"duplicate-code"}, "B-PHP-05": {"redundant-bool-compare"},
    "E-JAVA-00": {"syntax"}, "E-JAVA-01": {"type-error"}, "E-JAVA-02": {"type-error"},
    "E-JAVA-03": {"symbol-not-found"}, "E-JAVA-04": {"missing-return"},
    "B-JAVA-01": {"hardcoded-credential"}, "B-JAVA-02": {"non-descriptive-name"}, "B-JAVA-03": {"deep-nesting"},
    "B-JAVA-04": {"duplicate-code"}, "B-JAVA-05": {"empty-catch"},
}
MOD = {"E": "errores", "B": "malas_practicas"}


def main():
    manifest = json.load(open(ROOT + "manifest_resuelto.json"))
    rows, extras, per_file, ia_rows = [], [], {}, []
    for caso in manifest["casos"]:
        path = ROOT + caso["archivo"]
        name = os.path.basename(path)
        src = open(path, encoding="utf-8").read()
        t = time.time()
        res = engine.analyze(caso["lenguaje"], [(name, src)])
        hall = [dict(h, modulo=("errores" if h["module"] == "errores" else "malas_practicas"))
                for h in res["modulo2_errores"]["hallazgos"] + res["modulo3_malas_practicas"]["hallazgos"]]
        used = set()
        for s in caso["semillas"]:
            lo, hi = s["linea"], s.get("linea_fin", s["linea"])
            tol = 1 if "syntax" in EXPECT[s["id"]] else 0
            hit = None
            for i, h in enumerate(hall):
                if h["module"] == MOD[s["id"][0]] and h["canon"] in EXPECT[s["id"]] and lo - tol <= h["line"] <= hi + tol:
                    hit = h; used.add(i); break
            rows.append({"id": s["id"], "archivo": caso["archivo"], "modulo": s["modulo"], "detectado": bool(hit),
                         "regla": hit["canon"] if hit else None, "herramientas": hit["tool"] if hit else None,
                         "linea_semilla": [lo, hi], "linea_reportada": hit["line"] if hit else None, "desc": s["desc"]})
        for i, h in enumerate(hall):
            if i not in used:
                extras.append({"archivo": caso["archivo"], "tipo_caso": caso["tipo"], "modulo": h["module"],
                               "canon": h["canon"], "linea": h["line"], "herramienta": h["tool"], "gravedad": h["severity"]})
        per_file[caso["archivo"]] = {"tipo": caso["tipo"], "errores": res["resumen"]["errores"],
                                     "malas_practicas": res["resumen"]["malas_practicas"],
                                     "segundos": round(time.time() - t, 1)}
        ia = res["modulo1_ia"]
        ia_rows.append({"archivo": caso["archivo"], "tipo": caso["tipo"], "procedencia": caso["procedencia"],
                        "porcentaje": ia["porcentaje"] if ia else None, "nivel": ia["nivel"] if ia else None})
        print(f"  ok {caso['archivo']:34s} {per_file[caso['archivo']]}", flush=True)
    out = {"semillas": rows, "extras_no_sembrados": extras, "por_archivo": per_file, "ia": ia_rows}
    json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "resultados_corpus.json"), "w"),
              indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()

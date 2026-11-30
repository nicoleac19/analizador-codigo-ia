"""Modulo 1: indicios de generacion o asistencia de IA.
IMPORTANTE: es una ESTIMACION basada en rasgos observables; no prueba autoria. Codigo humano
tambien puede presentar estos rasgos y codigo de IA puede no presentarlos.
Los pesos y umbrales son PROVISIONALES (ver evaluacion en el articulo)."""
import ast
import io
import re
import tokenize

from .custom_rules import (mask_c_like, functions_c_like, functions_python,
                           norm_tokens_c_like, norm_tokens_python, KEYWORDS)
import difflib

WEIGHTS = {"comentarios_obvios": 0.35, "densidad_comentarios": 0.15, "nombres_genericos": 0.15,
           "uniformidad": 0.20, "estilo_mixto": 0.05, "incoherencia": 0.10}
BANDS = ((60, "alto"), (30, "medio"), (0, "bajo"))
MIN_CODE_LINES = 12
STOP = {"the", "a", "an", "of", "to", "in", "for", "and", "or", "is", "are", "this", "that", "with", "from",
        "el", "la", "los", "las", "un", "una", "de", "del", "en", "para", "y", "o", "que", "con", "por", "se"}
TRIVIAL = re.compile(r"^(?:define|initialize|initialise|create|set|get|call|loop|iterate|return|print|import|check|"
                     r"append|add|open|read|parse|process|declare|instantiate|increment|assign|convert|"
                     r"definir|inicializar|crear|obtener|llamar|recorrer|retornar|devolver|imprimir|importar|"
                     r"verificar|comprobar|agregar|abrir|leer|asignar)\b", re.I)
GENERIC = {"data", "result", "results", "item", "items", "value", "values", "temp", "tmp", "obj", "object", "res",
           "output", "input", "info", "list", "lst", "arr", "array", "var", "foo", "bar", "element", "elements",
           "response", "thing", "stuff"}
LIMITACIONES = ("Este indicador es una estimación basada en rasgos observables del código. No demuestra autoría: "
                "el código escrito por personas también puede presentar estos rasgos (por ejemplo, comentarios "
                "didácticos en trabajos de curso) y el código generado por IA puede no presentarlos, sobre todo "
                "si fue revisado o reescrito. Los pesos y umbrales son provisionales y se calibraron con un "
                "corpus pequeño; no debe usarse como única evidencia para decisiones académicas o disciplinarias.")


def words(text):
    out = []
    for w in re.findall(r"[A-Za-z]+", text):
        parts = re.sub(r"([a-z])([A-Z])", r"\1 \2", w).split()
        out += [p.lower() for p in parts if len(p) >= 2]
    return out


def comments_python(src):
    res = []
    lines = src.splitlines()
    try:
        for t in tokenize.generate_tokens(io.StringIO(src).readline):
            if t.type == tokenize.COMMENT:
                ln = t.start[0]
                inline = bool(lines[ln - 1][:t.start[1]].strip())
                res.append((ln, t.string.lstrip("# ").strip(), inline))
    except (tokenize.TokenError, IndentationError):
        pass
    return res


def comments_c_like(src, hash_c):
    res, i, n, line = [], 0, len(src), 1
    line_start = 0
    while i < n:
        c, d = src[i], src[i + 1] if i + 1 < n else ""
        if c == "\n":
            line += 1; line_start = i + 1; i += 1
        elif (c == "/" and d == "/") or (hash_c and c == "#"):
            j = src.find("\n", i)
            j = n if j < 0 else j
            text = src[i + (2 if c == "/" else 1):j].strip()
            res.append((line, text, bool(src[line_start:i].strip())))
            i = j
        elif c == "/" and d == "*":
            j = src.find("*/", i + 2)
            j = n if j < 0 else j
            block = src[i + 2:j]
            inline = bool(src[line_start:i].strip())
            for k, bl in enumerate(block.split("\n")):
                t = bl.strip().lstrip("*").strip()
                if t:
                    res.append((line + k, t, inline))
            line += block.count("\n"); i = j + 2
        elif c in "\"'":
            q = c; i += 1
            while i < n and src[i] != q:
                if src[i] == "\\": i += 1
                if i < n and src[i] == "\n": line += 1; line_start = i + 1
                i += 1
            i += 1
        else:
            i += 1
    return res


def analyze_file(language, name, src):
    lines = src.splitlines()
    if language == "python":
        comments = comments_python(src)
        code_lines = [(i + 1, l) for i, l in enumerate(lines) if l.strip() and not l.strip().startswith("#")]
        masked = None
    else:
        comments = comments_c_like(src, hash_c=(language == "php"))
        masked = mask_c_like(src, hash_comments=(language == "php"))
        code_lines = [(i + 1, l) for i, l in enumerate(masked.splitlines()) if l.strip()]
    n_code = len(code_lines)
    code_by_line = dict(code_lines)
    if n_code < MIN_CODE_LINES:
        return {"archivo": name, "lineas_codigo": n_code, "porcentaje": None, "nivel": "insuficiente",
                "explicacion": f"El archivo tiene {n_code} líneas de código; se requieren al menos {MIN_CODE_LINES} para estimar.",
                "rasgos": [], "limitaciones": LIMITACIONES}
    code_nums = sorted(code_by_line)

    def next_code_line(ln):
        for k in code_nums:
            if k > ln:
                return k
        return None

    # ---- f1 comentarios obvios
    evid1, total_c, obvious = [], 0, 0
    for ln, text, inline in comments:
        ct = [w for w in words(text) if w not in STOP]
        if not ct:
            continue
        total_c += 1
        target = ln if inline and ln in code_by_line else next_code_line(ln)
        if target is None:
            continue
        codet = set(words(code_by_line[target]))
        ratio = len([w for w in ct if w in codet]) / len(ct)
        if ratio >= 0.5 or (TRIVIAL.match(text) and ratio >= 0.25):
            obvious += 1
            if len(evid1) < 5:
                evid1.append({"linea": ln, "fragmento": f"// {text}  →  {code_by_line[target].strip()}"[:140]})
    r1 = obvious / total_c if total_c >= 3 else 0.0
    f1 = {"id": "comentarios_obvios", "nombre": "Comentarios que repiten el código",
          "valor": f"{obvious} de {total_c} comentarios", "puntaje": min(1.0, r1 / 0.6),
          "explicacion": "Comentarios que solo reformulan la instrucción siguiente (p. ej. «Return the data» sobre un return).",
          "evidencia": evid1}

    # ---- f2 densidad de comentarios
    c_lines = len({ln for ln, _t, _i in comments})
    dens = c_lines / n_code
    evid2 = [{"linea": ln, "fragmento": t[:100]} for ln, t, _i in comments[:3]] if dens > 0.2 else []
    f2 = {"id": "densidad_comentarios", "nombre": "Densidad de comentarios",
          "valor": f"{dens:.2f} líneas de comentario por línea de código",
          "puntaje": max(0.0, min(1.0, (dens - 0.2) / 0.5)),
          "explicacion": "Densidad muy alta de comentarios en relación con el código.", "evidencia": evid2}

    # ---- identificadores y funciones
    if language == "python":
        try:
            tree = ast.parse(src)
        except SyntaxError:
            tree = ast.parse("")
        funcs = functions_python(tree, src)
        idents = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)} | {f[0] for f in funcs}
        idents |= {a.arg for f in funcs for a in f[1].args.args}
        ftoks = [(f[0], f[2], f[3], norm_tokens_python(f[4])) for f in funcs]
        fstarts = [(f[0], f[2], ast.get_docstring(f[1]) is not None) for f in funcs]
    else:
        fl = functions_c_like(masked, language)
        idents = set(re.findall(r"[A-Za-z_$][\w$]*", masked.replace("->", " ").replace("::", " "))) - KEYWORDS
        idents = {i.lstrip("$") for i in idents} | {f[0] for f in fl}
        ftoks = [(f[0], f[2], f[3], norm_tokens_c_like(f[4])) for f in fl]
        fstarts = [(f[0], f[2], False) for f in fl]

    # ---- f3 nombres genericos
    cleaned = {i for i in idents if len(i) > 1}
    gen = sorted(i for i in cleaned if set(words(i)) & GENERIC and len(words(i)) <= 2)
    ratio3 = len(gen) / max(1, len(cleaned))
    ev3 = [{"linea": next((k for k, l in code_lines if re.search(r"\b" + re.escape(g) + r"\b", l)), 1),
            "fragmento": g} for g in gen[:5]]
    f3 = {"id": "nombres_genericos", "nombre": "Nombres genéricos",
          "valor": f"{len(gen)} de {len(cleaned)} identificadores ({ratio3:.0%})",
          "puntaje": min(1.0, ratio3 / 0.35),
          "explicacion": "Identificadores como data, result, item, value, temp usados de forma sistemática.",
          "evidencia": ev3}

    # ---- f4 uniformidad
    comment_lines_set = {ln for ln, _t, inl in comments if not inl}
    doc_cov = 0.0
    if len(fstarts) >= 3:
        have = 0
        for nme, ln, has_doc in fstarts:
            above = ln - 1
            while above > 0 and not lines[above - 1].strip():
                above -= 1
            if has_doc or above in comment_lines_set:
                have += 1
        doc_cov = have / len(fstarts)
    sim_funcs, ev4 = 0, []
    for k, (n1, a1, b1, t1) in enumerate(ftoks):
        if len(t1) < 20:
            continue
        for k2, (n2, a2, b2, t2) in enumerate(ftoks):
            if k2 != k and len(t2) >= 20 and difflib.SequenceMatcher(None, t1, t2, autojunk=False).ratio() >= 0.8:
                sim_funcs += 1
                if len(ev4) < 3:
                    ev4.append({"linea": a1, "fragmento": f"'{n1}' tiene estructura casi idéntica a '{n2}'"})
                break
    sim_frac = sim_funcs / len(ftoks) if len(ftoks) >= 2 else 0.0
    if len(fstarts) >= 3 and doc_cov >= 0.9:
        ev4.append({"linea": fstarts[0][1], "fragmento": f"{int(doc_cov * 100)}% de las funciones tienen comentario/documentación inmediata"})
    f4 = {"id": "uniformidad", "nombre": "Estructura uniforme",
          "valor": f"cobertura documental {doc_cov:.0%}; funciones casi idénticas {sim_frac:.0%}",
          "puntaje": 0.5 * (1.0 if (len(fstarts) >= 3 and doc_cov >= 0.9) else 0.0) + 0.5 * sim_frac,
          "explicacion": "Todas las funciones documentadas de la misma forma y/o funciones con estructura casi idéntica.",
          "evidencia": ev4}

    # ---- f5 estilo mixto
    snake = {i for i in cleaned if re.fullmatch(r"[a-z][a-z0-9]*(_[a-z0-9]+)+", i)}
    camel = {i for i in cleaned if re.fullmatch(r"[a-z]+[a-z0-9]*([A-Z][a-z0-9]+)+", i)}
    mixed = len(snake) >= 2 and len(camel) >= 2
    f5 = {"id": "estilo_mixto", "nombre": "Estilo de nomenclatura inconsistente",
          "valor": f"{len(snake)} snake_case y {len(camel)} camelCase", "puntaje": 1.0 if mixed else 0.0,
          "explicacion": "Mezcla de convenciones de nombres en un mismo archivo.",
          "evidencia": ([{"linea": 1, "fragmento": "snake_case: " + ", ".join(sorted(snake)[:3]) + " | camelCase: " + ", ".join(sorted(camel)[:3])}] if mixed else [])}

    # ---- f6 incoherencia comentario-codigo
    code_text = " ".join(code_by_line.values())
    code_ids = set(re.findall(r"[A-Za-z_$][\w$]*", code_text))
    incons = []
    for ln, text, _i in comments:
        for tok in re.findall(r"\b[A-Za-z]+(?:_[A-Za-z0-9]+)+\b|\b[a-z]+(?:[A-Z][a-z0-9]+)+\b", text):
            if len(tok) >= 5 and tok not in code_ids and tok.lstrip("$") not in code_ids:
                incons.append({"linea": ln, "fragmento": f"el comentario menciona «{tok}» que no aparece en el código"})
    f6 = {"id": "incoherencia", "nombre": "Comentarios que mencionan elementos inexistentes",
          "valor": f"{len(incons)} menciones", "puntaje": min(1.0, len(incons) / 3),
          "explicacion": "Comentarios que citan funciones o variables que no existen en el archivo.",
          "evidencia": incons[:5]}

    feats = [f1, f2, f3, f4, f5, f6]
    total = 0.0
    for f in feats:
        f["peso"] = WEIGHTS[f["id"]]
        f["aporte"] = round(f["peso"] * f["puntaje"] * 100, 1)
        f["puntaje"] = round(f["puntaje"], 2)
        total += f["aporte"]
    pct = round(total)
    nivel = next(label for thr, label in BANDS if pct >= thr)
    top = [f["nombre"].lower() for f in sorted(feats, key=lambda x: -x["aporte"]) if f["aporte"] >= 5][:3]
    expl = (f"Estimación de {pct}% (indicios {nivel}). "
            + ("Rasgos que más aportan: " + ", ".join(top) + "." if top else "No se observaron rasgos destacados."))
    return {"archivo": name, "lineas_codigo": n_code, "porcentaje": pct, "nivel": nivel,
            "explicacion": expl, "rasgos": feats, "limitaciones": LIMITACIONES}


def analyze(language, files):
    """files: [(nombre, texto)]. Devuelve resultado global y por archivo."""
    per = [analyze_file(language, n, s) for n, s in files]
    scored = [p for p in per if p["porcentaje"] is not None]
    if not scored:
        return {"porcentaje": None, "nivel": "insuficiente", "archivos": per, "limitaciones": LIMITACIONES,
                "explicacion": per[0]["explicacion"] if per else ""}
    wsum = sum(p["lineas_codigo"] for p in scored)
    pct = round(sum(p["porcentaje"] * p["lineas_codigo"] for p in scored) / wsum)
    nivel = next(label for thr, label in BANDS if pct >= thr)
    return {"porcentaje": pct, "nivel": nivel, "archivos": per, "limitaciones": LIMITACIONES,
            "explicacion": per[0]["explicacion"] if len(per) == 1 else f"Promedio ponderado por líneas de código: {pct}% (indicios {nivel})."}

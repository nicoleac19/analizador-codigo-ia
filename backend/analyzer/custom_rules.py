"""Reglas propias. Cubren lo que las herramientas estandar NO detectan en su configuracion
por defecto (ver evaluacion de linea base): credenciales, nombres poco descriptivos,
anidamiento profundo, duplicacion, longitud de funcion, comparaciones booleanas e
inyeccion SQL en PHP/Java. Son heuristicas documentadas, no analisis de flujo completo."""
import ast
import difflib
import io
import re
import tokenize

from .models import Raw

MAX_NEST = 3          # profundidad permitida de estructuras de control
MAX_FUNC_LINES = 40
DUP_MIN_TOKENS = 30
DUP_RATIO = 0.90
ALLOW_SHORT = {"i", "j", "k", "n", "x", "y", "z", "e", "f", "_", "self", "cls"}

CONTROL_KW = {"if", "else", "elif", "elseif", "for", "foreach", "while", "switch", "try",
              "catch", "finally", "do", "case", "match", "with"}
KEYWORDS = CONTROL_KW | {"return", "function", "def", "class", "public", "private", "protected",
                         "static", "final", "new", "throw", "break", "continue", "echo", "print",
                         "true", "false", "null", "None", "True", "False", "and", "or", "not",
                         "in", "is", "void", "int", "double", "string", "float", "bool", "boolean",
                         "var", "const", "import", "from", "as", "lambda", "yield", "raise", "pass",
                         "global", "isset", "empty", "array", "this", "use", "namespace", "extends",
                         "implements", "interface", "abstract"}


# ---------------------------------------------------------------- utilidades de texto
def mask_c_like(src, hash_comments=False):
    """Reemplaza comentarios y contenido de cadenas por espacios, conservando saltos de linea
    y posiciones, para poder analizar estructura sin falsos positivos por texto."""
    out, i, n = [], 0, len(src)
    while i < n:
        c, d = src[i], src[i + 1] if i + 1 < n else ""
        if c == "/" and d == "/" or (hash_comments and c == "#"):
            while i < n and src[i] != "\n":
                out.append(" "); i += 1
        elif c == "/" and d == "*":
            out.append("  "); i += 2
            while i < n and not (src[i] == "*" and i + 1 < n and src[i + 1] == "/"):
                out.append("\n" if src[i] == "\n" else " "); i += 1
            out.append("  "); i += 2
        elif c in "\"'":
            q = c
            out.append(q); i += 1
            while i < n and src[i] != q:
                if src[i] == "\\" and i + 1 < n:
                    out.append("  "); i += 2; continue
                out.append("\n" if src[i] == "\n" else " "); i += 1
            out.append(q); i += 1
        else:
            out.append(c); i += 1
    return "".join(out)


def line_of(text, pos):
    return text.count("\n", 0, pos) + 1


def split_params(s):
    parts, depth, cur = [], 0, ""
    for ch in s:
        if ch in "<([": depth += 1
        elif ch in ">)]": depth -= 1
        if ch == "," and depth == 0:
            parts.append(cur.strip()); cur = ""
        else:
            cur += ch
    if cur.strip():
        parts.append(cur.strip())
    return parts


def match_brace(masked, open_pos):
    depth = 0
    for i in range(open_pos, len(masked)):
        if masked[i] == "{": depth += 1
        elif masked[i] == "}":
            depth -= 1
            if depth == 0:
                return i
    return len(masked) - 1


# ---------------------------------------------------------------- extraccion de funciones
def functions_c_like(masked, lang):
    """Devuelve [(nombre, params[], linea_ini, linea_fin, cuerpo_enmascarado)]."""
    res = []
    if lang == "php":
        rx = re.compile(r"\bfunction\s+&?(\w+)\s*\(([^)]*)\)[^{;]*\{")
    else:
        rx = re.compile(
            r"(?m)^[ \t]*(?:(?:public|private|protected|static|final|abstract|synchronized)\s+)*"
            r"(?:<[^>]+>\s*)?[\w<>\[\],.?]+(?:\s*<[^>]*>)?\s+(\w+)\s*\(([^)]*)\)\s*(?:throws\s+[\w.,\s]+)?\{")
    for m in rx.finditer(masked):
        name = m.group(1)
        if name in CONTROL_KW or name in ("new", "return"):
            continue
        open_pos = m.end() - 1
        end = match_brace(masked, open_pos)
        res.append((name, split_params(m.group(2)), line_of(masked, m.start()),
                    line_of(masked, end), masked[open_pos:end + 1]))
    return res


def norm_tokens_c_like(body):
    toks = re.findall(r"[A-Za-z_$][\w$]*|\d+(?:\.\d+)?|\S", body)
    out = []
    for t in toks:
        if re.match(r"[A-Za-z_$]", t):
            out.append(t if t in KEYWORDS else "ID")
        elif re.match(r"\d", t):
            out.append("N")
        else:
            out.append(t)
    return out


def functions_python(tree, src):
    res = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            seg = ast.get_source_segment(src, node) or ""
            res.append((node.name, node, node.lineno, node.end_lineno, seg))
    return sorted(res, key=lambda r: r[2])


def norm_tokens_python(seg):
    out = []
    try:
        for t in tokenize.generate_tokens(io.StringIO(seg).readline):
            if t.type == tokenize.NAME:
                out.append(t.string if t.string in KEYWORDS else "ID")
            elif t.type == tokenize.NUMBER:
                out.append("N")
            elif t.type == tokenize.STRING:
                out.append("S")
            elif t.type == tokenize.OP:
                out.append(t.string)
    except (tokenize.TokenError, IndentationError):
        pass
    return out


# ---------------------------------------------------------------- reglas
def rule_cred(src, fname):
    rx = re.compile(r"(?i)(?P<n>[\w$]*(?:passw(?:or)?d|pwd|secret|api[_-]?key|apikey|token|contrase[nñ]a|clave_?secreta)[\w$]*)"
                    r"\s*(?:=>|=|:)\s*[\"'](?P<v>[^\"']{4,})[\"']")
    res = []
    for no, line in enumerate(src.splitlines(), 1):
        s = line.strip()
        if s.startswith(("#", "//", "*", "/*", "<!--")):
            continue
        m = rx.search(line)
        if m and not m.group("v").startswith(("${", "%(", "{{")):
            res.append(Raw("custom", "CRED", fname, no, no,
                           f"'{m.group('n')}' se asigna a un literal de texto en el código."))
    return res


def rule_boolcmp(masked, fname):
    res = []
    rx = re.compile(r"(?:[!=]==?\s*(?:true|false)\b)|(?:\b(?:true|false)\s*[!=]==?)", re.I)
    for no, line in enumerate(masked.splitlines(), 1):
        if rx.search(line):
            res.append(Raw("custom", "BOOLCMP", fname, no, no, "Comparación explícita con true/false."))
    return res


def rule_sqli(src, masked, fname, lang):
    res = []
    tainted = set(re.findall(r"\$(\w+)\s*=\s*\$_(?:GET|POST|REQUEST|COOKIE)", src)) if lang == "php" else set()
    kw = r"\b(?:select|insert\s+into|update|delete\s+from)\b"
    for no, line in enumerate(src.splitlines(), 1):
        s = line.strip()
        if s.startswith(("//", "#", "*", "/*")):
            continue
        if lang == "php":
            concat = re.search(r"[\"'][^\"']*" + kw + r"[^\"']*[\"']\s*\.\s*(\$\w+|\$_(?:GET|POST|REQUEST))", line, re.I)
            interp = re.search(r"\"[^\"]*" + kw + r"[^\"]*\$\w+[^\"]*\"", line, re.I)
            if concat or interp:
                var = concat.group(1).lstrip("$") if concat else ""
                direct = re.search(r"\$_(?:GET|POST|REQUEST)", line)
                crit = bool(direct) or var in tainted
                res.append(Raw("custom", "SQLI", fname, no, no,
                               "Consulta SQL concatenada con "
                               + ("datos de la petición (GET/POST)" if crit else "una variable")
                               + ".", "critico" if crit else "medio"))
        else:
            if re.search(r"[\"'][^\"']*" + kw + r"[^\"']*[\"']\s*\+\s*\w+", line, re.I) and \
               re.search(r"(?i)execute|prepareStatement|createStatement|Statement|query", line + src):
                res.append(Raw("custom", "SQLI", fname, no, no, "Consulta SQL concatenada con una variable.", "alto"))
    return res


def _fn_lines(res, fname, funcs):
    for name, _p, a, b, _body in funcs:
        if b - a + 1 > MAX_FUNC_LINES:
            res.append(Raw("custom", "FUNCLEN", fname, a, b,
                           f"La función '{name}' tiene {b - a + 1} líneas (máximo recomendado {MAX_FUNC_LINES})."))


def _dup(res, fname, funcs_tokens):
    seen = []
    for name, a, b, toks in funcs_tokens:
        if len(toks) < DUP_MIN_TOKENS:
            continue
        for pname, pa, pb, ptoks in seen:
            r = difflib.SequenceMatcher(None, toks, ptoks, autojunk=False).ratio()
            if r >= DUP_RATIO:
                res.append(Raw("custom", "DUP", fname, a, b,
                               f"'{name}' es {int(r * 100)}% similar a '{pname}' (línea {pa}) tras normalizar identificadores."))
                break
        seen.append((name, a, b, toks))


# ---------------------------------------------------------------- Python
def python_rules(src, fname):
    res = rule_cred(src, fname) + rule_boolcmp(src, fname)  # boolcmp: ruff E712 ya cubre; se deduplica por canon
    res = [r for r in res if r.rule != "BOOLCMP"]
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return res
    funcs = functions_python(tree, src)
    # nombres
    for name, node, a, b, _seg in funcs:
        bad = []
        if len(name) <= 2 and not name.startswith("__"):
            bad.append(f"función '{name}'")
        params = [x.arg for x in node.args.args + node.args.kwonlyargs]
        shorts = [p for p in params if len(p) == 1 and p not in ALLOW_SHORT]
        if shorts:
            bad.append("parámetros " + ", ".join(f"'{p}'" for p in shorts))
        if bad:
            res.append(Raw("custom", "NAME", fname, a, a, "Nombres de una letra o demasiado cortos: " + "; ".join(bad) + "."))
    _fn_lines(res, fname, [(n, [], a, b, s) for n, _nd, a, b, s in funcs])
    _dup(res, fname, [(n, a, b, norm_tokens_python(s)) for n, _nd, a, b, s in funcs])
    # anidamiento
    def walk(node, depth, reported):
        for child in ast.iter_child_nodes(node):
            is_ctrl = isinstance(child, (ast.If, ast.For, ast.While, ast.Try, ast.With, ast.AsyncFor, ast.AsyncWith))
            d = depth
            if is_ctrl:
                is_elif = isinstance(child, ast.If) and isinstance(node, ast.If) and node.orelse == [child]
                d = depth if is_elif else depth + 1
                if d > MAX_NEST and not reported:
                    res.append(Raw("custom", "NEST", fname, child.lineno, child.lineno,
                                   f"Estructuras de control anidadas a {d} niveles (máximo recomendado {MAX_NEST})."))
                    reported = True
            walk(child, d, reported)
    for name, node, a, b, _s in funcs:
        walk(node, 0, False)
    return res


# ---------------------------------------------------------------- PHP / Java
def nesting_c_like(masked, fname):
    res, stack, seg_start, reported_fn = [], [], 0, set()
    ctrl_rx = re.compile(r"^\s*(?:\}\s*)?(?:else\s+if|elseif|else|if|for|foreach|while|switch|try|catch|finally|do)\b")
    last_depth = 0
    for i, ch in enumerate(masked):
        if ch == "{":
            seg = masked[seg_start:i]
            stack.append(bool(ctrl_rx.match(seg)))
            depth = sum(stack)
            if depth > MAX_NEST and last_depth <= MAX_NEST:
                ln = line_of(masked, seg_start + (len(seg) - len(seg.lstrip())))
                res.append(Raw("custom", "NEST", fname, ln, ln,
                               f"Estructuras de control anidadas a {depth} niveles (máximo recomendado {MAX_NEST})."))
            last_depth = depth
            seg_start = i + 1
        elif ch == "}":
            if stack:
                stack.pop()
            last_depth = sum(stack)
            seg_start = i + 1
        elif ch == ";":
            seg_start = i + 1
    return res


def c_like_rules(src, fname, lang):
    masked = mask_c_like(src, hash_comments=(lang == "php"))
    res = rule_cred(src, fname) + rule_boolcmp(masked, fname) + rule_sqli(src, masked, fname, lang)
    funcs = functions_c_like(masked, lang)
    for name, params, a, b, _body in funcs:
        bad = []
        if len(name) <= 2:
            bad.append(f"función '{name}'")
        shorts = []
        for p in params:
            pn = re.findall(r"[\w$]+", p)
            pn = pn[-1].lstrip("$") if pn else ""
            if len(pn) == 1 and pn not in ALLOW_SHORT:
                shorts.append(pn)
        if shorts:
            bad.append("parámetros " + ", ".join(f"'{p}'" for p in shorts))
        if bad:
            res.append(Raw("custom", "NAME", fname, a, a, "Nombres de una letra o demasiado cortos: " + "; ".join(bad) + "."))
    _fn_lines(res, fname, funcs)
    _dup(res, fname, [(n, a, b, norm_tokens_c_like(body)) for n, _p, a, b, body in funcs])
    res += nesting_c_like(masked, fname)
    return res


def run_custom(language, fname, src):
    if language == "python":
        return python_rules(src, fname)
    return c_like_rules(src, fname, language)

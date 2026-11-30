"""Pruebas de QA de la API. Cada prueba lleva un identificador CP-xxx usado en el documento de casos de prueba."""
import io
import os
import sys

os.environ["RATE_LIMIT"] = "100000 per minute"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pytest
from app import app
from analyzer import engine

CORPUS = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "corpus") + os.sep
C = app.test_client()


def post_json(**body):
    return C.post("/api/analyze", json=body)


def post_files(language, files, **form):
    data = {"language": language, **form}
    data["files"] = [(io.BytesIO(raw), name) for name, raw in files]
    return C.post("/api/analyze", data=data, content_type="multipart/form-data")


def code(r):
    return r.get_json()["error"]["codigo"]


# ------------------------------------------------------------------ disponibilidad
def test_cp001_ping():
    r = C.get("/api/ping"); assert r.status_code == 200 and r.get_json()["ok"] is True

def test_cp002_health_versiones():
    j = C.get("/api/health").get_json()
    assert j["estado"] == "ok" and all(k in j["herramientas"] for k in ("ruff", "pylint", "phpstan", "pmd", "spotbugs"))

def test_cp003_catalogo_reglas():
    j = C.get("/api/rules").get_json(); assert j["total"] >= 40

def test_cp004_ruta_inexistente_json():
    r = C.get("/api/nope"); assert r.status_code == 404 and code(r) == "NO_ENCONTRADO"

def test_cp005_metodo_no_permitido():
    r = C.get("/api/analyze"); assert r.status_code == 405 and code(r) == "METODO_NO_PERMITIDO"

def test_cp006_cors_origen():
    r = C.get("/api/ping", headers={"Origin": "https://nicoleac19.github.io"})
    assert r.headers.get("Access-Control-Allow-Origin") in ("*", "https://nicoleac19.github.io")


# ------------------------------------------------------------------ validacion de entradas
def test_cp010_lenguaje_no_soportado():
    r = post_json(language="ruby", code="puts 1"); assert r.status_code == 400 and code(r) == "LENGUAJE_NO_SOPORTADO"

def test_cp011_sin_lenguaje():
    r = post_json(code="x=1"); assert code(r) == "LENGUAJE_NO_SOPORTADO"

def test_cp012_sin_codigo():
    r = post_json(language="python"); assert code(r) == "SIN_CODIGO"

def test_cp013_codigo_vacio_o_espacios():
    r = post_json(language="python", code="   \n\t  "); assert code(r) == "ARCHIVO_VACIO"

def test_cp014_json_invalido():
    r = C.post("/api/analyze", data="{no es json", content_type="application/json"); assert r.status_code == 400

def test_cp015_extension_no_coincide():
    r = post_files("python", [("a.php", b"<?php echo 1;")]); assert r.status_code == 400 and code(r) == "EXTENSION_NO_COINCIDE"

def test_cp016_nombre_invalido():
    r = post_files("python", [("a;rm -rf.py", b"x = 1\n")]); assert code(r) == "NOMBRE_INVALIDO"

def test_cp017_path_traversal_se_neutraliza():
    r = post_files("python", [("../../etc/passwd.py", b"x = 1\n")])
    assert r.status_code == 200 and r.get_json()["archivos"] == ["passwd.py"]

def test_cp018_binario():
    r = post_files("python", [("a.py", b"\x00\x01\x02binario")]); assert code(r) == "ARCHIVO_BINARIO"

def test_cp019_codificacion_no_utf8():
    r = post_files("python", [("a.py", "print('año')".encode("latin-1"))]); assert code(r) == "CODIFICACION_INVALIDA"

def test_cp020_archivo_muy_grande():
    r = post_files("python", [("a.py", b"x = 1\n" * 40000)]); assert r.status_code == 413 and code(r) == "ARCHIVO_MUY_GRANDE"

def test_cp021_peticion_enorme():
    r = post_files("python", [("a.py", b"#" * 1_100_000)]); assert r.status_code == 413

def test_cp022_demasiados_archivos():
    r = post_files("python", [(f"f{i}.py", b"x = 1\n") for i in range(7)]); assert code(r) == "DEMASIADOS_ARCHIVOS"

def test_cp023_nombres_duplicados():
    r = post_files("python", [("a.py", b"x = 1\n"), ("A.py", b"y = 2\n")]); assert code(r) == "NOMBRE_DUPLICADO"

def test_cp024_modulo_invalido():
    r = post_json(language="python", code="x = 1\n", modules=["magia"]); assert code(r) == "MODULO_INVALIDO"


# ------------------------------------------------------------------ comportamiento funcional
def test_cp030_python_resultado_completo():
    r = post_json(language="python", code="import os\n\ndef f():\n    return sumaa\n")
    j = r.get_json()
    assert r.status_code == 200 and j["modulo2_errores"]["total"] >= 1
    assert any(h["canon"] == "undefined-name" for h in j["modulo2_errores"]["hallazgos"])
    assert set(j) >= {"modulo1_ia", "modulo2_errores", "modulo3_malas_practicas", "versiones", "resumen"}

def test_cp031_error_sintaxis_python_detiene_analisis():
    j = post_json(language="python", code="def f(:\n  pass\n").get_json()
    assert [h["canon"] for h in j["modulo2_errores"]["hallazgos"]] == ["syntax"]
    assert any("sintaxis" in a for a in j["advertencias"]) and j["modulo3_malas_practicas"]["total"] == 0

def test_cp032_php_sin_codigo_php_avisa():
    j = post_files("php", [("a.php", b"<div>solo html</div>")]).get_json()
    assert j["resumen"]["errores"] == 0 and any("no contiene código PHP" in a for a in j["advertencias"])

def test_cp033_php_sintaxis():
    j = post_json(language="php", code="<?php\nfunction f() {\n  $x = 1\n  return $x;\n}\n").get_json()
    assert j["modulo2_errores"]["hallazgos"][0]["canon"] == "syntax" and any("PHP" in a for a in j["advertencias"])

def test_cp034_java_pegado_toma_nombre_de_clase():
    j = post_json(language="java", code="public class Hola {\n  public static void main(String[] a) { System.out.println(1); }\n}\n").get_json()
    assert j["archivos"] == ["Hola.java"] and "javac" in j["herramientas_ejecutadas"]

def test_cp035_java_dependencia_faltante_es_contexto_no_error():
    src = open(CORPUS + "externo/java_multi/Main.java").read()
    j = post_json(language="java", code=src, filename="Main.java").get_json()
    assert j["resumen"]["contexto"] >= 1 and j["modulo2_errores"]["total"] == 0

def test_cp036_java_multiarchivo_compila_junto():
    d = CORPUS + "externo/java_multi/"
    files = [(n, open(d + n, "rb").read()) for n in ("Main.java", "Student.java", "Universitaet.java")]
    j = post_files("java", files).get_json()
    assert j["resumen"]["contexto"] == 0 and not any(h["canon"] in ("syntax", "compile-error", "symbol-not-found")
                                                     for h in j["modulo2_errores"]["hallazgos"])

def test_cp037_seleccion_de_modulos():
    j = post_json(language="python", code="x = 1\n", modules=["errores"]).get_json()
    assert j["modulo1_ia"] is None and j["modulo3_malas_practicas"] is None and j["modulo2_errores"] is not None

def test_cp038_archivo_corto_ia_insuficiente():
    j = post_json(language="python", code="x = 1\n").get_json()
    assert j["modulo1_ia"]["nivel"] == "insuficiente" and j["modulo1_ia"]["porcentaje"] is None

def test_cp039_modulos_diferenciados():
    j = post_json(language="python", code=open(CORPUS + "python/py_malas_practicas.py").read()).get_json()
    e = {h["canon"] for h in j["modulo2_errores"]["hallazgos"]}
    m = {h["canon"] for h in j["modulo3_malas_practicas"]["hallazgos"]}
    assert not (e & m) and "hardcoded-credential" in m and "hardcoded-credential" not in e

def test_cp040_ia_incluye_limitaciones_y_evidencia():
    src = open(CORPUS + "python/py_estilo_ia.py").read()
    ia = post_json(language="python", code=src).get_json()["modulo1_ia"]
    f = ia["archivos"][0]
    assert "no demuestra autoría" in ia["limitaciones"].lower() and f["nivel"] in ("bajo", "medio", "alto")
    assert any(r["evidencia"] for r in f["rasgos"]) and all(0 <= r["puntaje"] <= 1 for r in f["rasgos"])


# ------------------------------------------------------------------ seguridad: NO se ejecuta el codigo analizado
@pytest.mark.parametrize("lang,fname,src,marker", [
    ("python", "x.py", "import os\nos.system('touch /tmp/lab_pwn_py')\nopen('/tmp/lab_pwn_py2','w').write('x')\n", "/tmp/lab_pwn_py"),
    ("php", "x.php", "<?php\nfile_put_contents('/tmp/lab_pwn_php', 'x');\nsystem('touch /tmp/lab_pwn_php2');\n", "/tmp/lab_pwn_php"),
    ("java", "Pwn.java", "public class Pwn {\n static { try { new java.io.FileWriter(\"/tmp/lab_pwn_java\").close(); } catch (Exception e) {} }\n public static void main(String[] a) {}\n}\n", "/tmp/lab_pwn_java"),
])
def test_cp050_codigo_malicioso_no_se_ejecuta(lang, fname, src, marker):
    for m in (marker, marker + "2"):
        if os.path.exists(m): os.remove(m)
    r = post_files(lang, [(fname, src.encode())])
    assert r.status_code == 200
    assert not os.path.exists(marker) and not os.path.exists(marker + "2")

def test_cp051_directorio_temporal_se_elimina():
    import glob
    antes = set(glob.glob("/tmp/lab_*"))
    post_json(language="python", code="x = 1\n")
    assert set(glob.glob("/tmp/lab_*")) - antes == set()


# ------------------------------------------------------------------ robustez
def test_cp060_servidor_ocupado_503():
    engine.LOCK_WAIT = 1
    engine._LOCK.acquire()
    try:
        r = post_json(language="python", code="x = 1\n")
        assert r.status_code == 503 and code(r) == "SERVIDOR_OCUPADO" and r.headers.get("Retry-After")
    finally:
        engine._LOCK.release(); engine.LOCK_WAIT = 25

def test_cp061_herramienta_caida_degrada_con_aviso(monkeypatch):
    from analyzer import lang_python
    real = lang_python.run
    monkeypatch.setattr(lang_python, "run", lambda cmd, **kw: (None, "", "NOT_FOUND") if cmd[0] == "ruff" else real(cmd, **kw))
    r = post_json(language="python", code="def f():\n    return sumaa\n")
    j = r.get_json()
    assert r.status_code == 200 and any("Ruff no se pudo ejecutar" in a for a in j["advertencias"])
    assert any(h["canon"] == "undefined-name" for h in j["modulo2_errores"]["hallazgos"])  # pylint sigue funcionando

def test_cp062_timeout_degrada(monkeypatch):
    from analyzer import lang_python
    real = lang_python.run
    monkeypatch.setattr(lang_python, "run", lambda cmd, **kw: (None, "", "TIMEOUT") if cmd[0] == "bandit" else real(cmd, **kw))
    j = post_json(language="python", code="x = 1\n").get_json()
    assert any("Bandit no se pudo ejecutar" in a for a in j["advertencias"])

def test_cp063_error_interno_no_filtra_detalles(monkeypatch):
    monkeypatch.setattr(engine, "analyze", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("secreto interno /etc/x")))
    r = post_json(language="python", code="x = 1\n")
    assert r.status_code == 500 and code(r) == "ERROR_INTERNO" and "secreto" not in r.get_data(as_text=True)

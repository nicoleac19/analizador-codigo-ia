"""API Flask del analizador de codigo. Solo analisis estatico: nunca se ejecuta codigo del usuario."""
import logging
import os

from flask import Flask, jsonify, request
from flask_cors import CORS
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from werkzeug.middleware.proxy_fix import ProxyFix

from analyzer import catalog, engine
from analyzer.validation import LANGS, MAX_FILE_BYTES, MAX_FILES, ValidationError, validate

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("lab")

app = Flask(__name__)
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1)
app.config["MAX_CONTENT_LENGTH"] = 1_000_000
app.json.ensure_ascii = False

origins = [o.strip() for o in os.environ.get("ALLOWED_ORIGINS", "*").split(",") if o.strip()]
CORS(app, resources={r"/api/*": {"origins": origins}})
limiter = Limiter(get_remote_address, app=app, default_limits=[os.environ.get("RATE_LIMIT", "40 per minute")],
                  storage_uri="memory://")


def err(code, message, status=400, **extra):
    r = jsonify({"error": {"codigo": code, "mensaje": message, **extra}})
    r.status_code = status
    return r


@app.errorhandler(ValidationError)
def _val(e):
    return err(e.code, e.message, e.status)


@app.errorhandler(404)
def _404(e):
    return err("NO_ENCONTRADO", "Ruta no encontrada.", 404)


@app.errorhandler(405)
def _405(e):
    return err("METODO_NO_PERMITIDO", "Método no permitido para esta ruta.", 405)


@app.errorhandler(413)
def _413(e):
    return err("PETICION_MUY_GRANDE", "La petición supera el tamaño máximo permitido.", 413)


@app.errorhandler(429)
def _429(e):
    return err("DEMASIADAS_PETICIONES", "Demasiadas peticiones. Espera un momento e inténtalo de nuevo.", 429)


@app.errorhandler(Exception)
def _500(e):
    log.exception("Error interno")
    return err("ERROR_INTERNO", "Ocurrió un error interno al procesar el análisis. Inténtalo de nuevo.", 500)


@app.get("/api/ping")
@limiter.exempt
def ping():
    """Respuesta inmediata: la interfaz lo usa para detectar si el servidor ya despertó."""
    return jsonify({"ok": True})


@app.get("/api/health")
def health():
    return jsonify({"estado": "ok", "lenguajes": list(LANGS), "limites": {"max_archivos": MAX_FILES, "max_bytes_por_archivo": MAX_FILE_BYTES},
                    "herramientas": engine.versions()})


@app.get("/api/rules")
def rules():
    out = [{"id": k, "modulo": v["module"], "categoria": v["category"], "gravedad": v["severity"], "titulo": v["title"]}
           for k, v in catalog.CANON.items()]
    return jsonify({"reglas": out, "total": len(out)})


@app.post("/api/analyze")
def analyze():
    modules = ("ia", "errores", "malas_practicas")
    if request.is_json:
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            raise ValidationError("JSON_INVALIDO", "El cuerpo debe ser un objeto JSON.")
        language = (body.get("language") or "").lower()
        code = body.get("code")
        if not isinstance(code, str):
            raise ValidationError("SIN_CODIGO", "Falta el campo «code» (texto).")
        name = body.get("filename") or None
        items = [(name, code.encode("utf-8"))]
        sel = body.get("modules")
    else:
        language = (request.form.get("language") or "").lower()
        items = [(f.filename, f.read()) for f in request.files.getlist("files")]
        code = request.form.get("code")
        if code:
            items.append((None, code.encode("utf-8")))
        sel = request.form.getlist("modules") or None
    if sel:
        if not isinstance(sel, list) or any(s not in ("ia", "errores", "malas_practicas") for s in sel):
            raise ValidationError("MODULO_INVALIDO", "Módulos válidos: ia, errores, malas_practicas.")
        modules = tuple(sel)
    files, _w = validate(language, items)
    try:
        result = engine.analyze(language, files, modules)
    except engine.Busy:
        r = err("SERVIDOR_OCUPADO", "El servidor está procesando otro análisis. Inténtalo de nuevo en unos segundos.", 503)
        r.headers["Retry-After"] = "10"
        return r
    return jsonify(result)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "8000")))

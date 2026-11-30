"""Validacion de entradas. Cada rechazo tiene un codigo estable (usado por las pruebas de QA)."""
import os
import re

LANGS = {"python": ".py", "php": ".php", "java": ".java"}
MAX_FILE_BYTES = int(os.environ.get("MAX_FILE_BYTES", 200_000))
MAX_FILES = int(os.environ.get("MAX_FILES", 6))
MAX_TOTAL_BYTES = int(os.environ.get("MAX_TOTAL_BYTES", 500_000))


class ValidationError(Exception):
    def __init__(self, code, message, status=400):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status


def safe_name(name):
    base = os.path.basename((name or "").replace("\\", "/"))
    if not base or base in (".", "..") or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.\- ]{0,99}", base):
        raise ValidationError("NOMBRE_INVALIDO", f"Nombre de archivo no permitido: «{name}».")
    return base


def decode(raw, name):
    if b"\x00" in raw:
        raise ValidationError("ARCHIVO_BINARIO", f"«{name}» parece un archivo binario (contiene bytes nulos).")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise ValidationError("CODIFICACION_INVALIDA", f"«{name}» no está en UTF-8. Guárdalo con codificación UTF-8.")
    return text.lstrip("\ufeff")


def java_filename(text, idx=0):
    m = re.search(r"\bpublic\s+(?:final\s+|abstract\s+|sealed\s+)*(?:class|interface|enum|record)\s+(\w+)", text)
    if m:
        return m.group(1) + ".java"
    m = re.search(r"\b(?:class|interface|enum|record)\s+(\w+)", text)
    return (m.group(1) if m else ("Main" if idx == 0 else f"Main{idx}")) + ".java"


def validate(language, items):
    """items: [(nombre_o_None, bytes)]. Devuelve ([(nombre, texto)], advertencias)."""
    if language not in LANGS:
        raise ValidationError("LENGUAJE_NO_SOPORTADO", "Lenguaje no soportado. Usa python, php o java.")
    if not items:
        raise ValidationError("SIN_CODIGO", "No se recibió código ni archivos.")
    if len(items) > MAX_FILES:
        raise ValidationError("DEMASIADOS_ARCHIVOS", f"Máximo {MAX_FILES} archivos por análisis.")
    total = sum(len(b) for _n, b in items)
    if total > MAX_TOTAL_BYTES:
        raise ValidationError("TAMANO_TOTAL_EXCEDIDO", f"El tamaño total supera {MAX_TOTAL_BYTES // 1000} KB.", 413)
    out, warns, seen = [], [], set()
    for idx, (name, raw) in enumerate(items):
        if len(raw) > MAX_FILE_BYTES:
            raise ValidationError("ARCHIVO_MUY_GRANDE", f"«{name or 'código pegado'}» supera {MAX_FILE_BYTES // 1000} KB.", 413)
        label = name or "código pegado"
        text = decode(raw, label)
        if not text.strip():
            raise ValidationError("ARCHIVO_VACIO", f"«{label}» está vacío.")
        if name:
            fname = safe_name(name)
            ext = os.path.splitext(fname)[1].lower()
            if ext != LANGS[language]:
                raise ValidationError("EXTENSION_NO_COINCIDE",
                                      f"«{fname}» no coincide con el lenguaje {language} (se esperaba {LANGS[language]}).")
        else:
            fname = java_filename(text, idx) if language == "java" else f"codigo{LANGS[language]}"
        if fname.lower() in seen:
            raise ValidationError("NOMBRE_DUPLICADO", f"Hay dos archivos con el nombre «{fname}».")
        seen.add(fname.lower())
        out.append((fname, text))
    return out, warns

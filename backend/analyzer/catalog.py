import os
import yaml

_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rules.yaml")
with open(_PATH, encoding="utf-8") as _f:
    _DATA = yaml.safe_load(_f)

CANON = _DATA["canon"]
MAP = _DATA["map"]


def lookup(tool, rule):
    """Devuelve (canon, info) o None si la regla no esta en el catalogo (se omite)."""
    c = MAP.get(f"{tool}:{rule}")
    if c is None:
        return None
    return c, CANON[c]

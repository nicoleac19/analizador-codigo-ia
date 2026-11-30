"""Utilidades: ejecucion segura de herramientas externas con limites."""
import os
import resource
import subprocess

TOOLS = os.environ.get("TOOLS_DIR", "/opt/tools")
CONFIG = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config")

PHPSTAN = os.path.join(TOOLS, "phpstan.phar")
PHPCS = os.path.join(TOOLS, "phpcs.phar")
CHECKSTYLE = os.path.join(TOOLS, "checkstyle.jar")
PMD = os.path.join(TOOLS, "pmd-bin-7.30.0", "bin", "pmd")
SPOTBUGS = os.path.join(TOOLS, "spotbugs-4.10.5", "bin", "spotbugs")

TIMEOUT = int(os.environ.get("TOOL_TIMEOUT", "60"))


def run(cmd, cwd=None, timeout=TIMEOUT, env_extra=None):
    """Ejecuta un comando SIN shell. Devuelve (codigo, stdout, stderr).
    codigo es None si hubo timeout o el programa no existe (degradacion controlada)."""
    env = dict(os.environ)
    env.update(env_extra or {})

    def limits():
        resource.setrlimit(resource.RLIMIT_CPU, (timeout + 5, timeout + 5))
        resource.setrlimit(resource.RLIMIT_FSIZE, (50_000_000, 50_000_000))

    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True,
                           timeout=timeout, env=env, preexec_fn=limits)
        return p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired:
        return None, "", "TIMEOUT"
    except FileNotFoundError:
        return None, "", "NOT_FOUND"


def tool_versions():
    """Versiones reales de cada herramienta (para mostrar en la interfaz y el reporte)."""
    def first(cmd, pick=lambda s: s):
        c, o, e = run(cmd, timeout=30)
        txt = (o or e).strip().splitlines()
        txt = [t for t in txt if not t.startswith("Picked up")]
        return pick(txt[0]) if txt else "no disponible"
    return {
        "python": first(["python3", "--version"]),
        "ruff": first(["ruff", "--version"]),
        "pylint": first(["pylint", "--version"]),
        "bandit": first(["bandit", "--version"]),
        "php": first(["php", "-v"], lambda s: s.split(" (")[0]),
        "phpstan": first(["php", PHPSTAN, "--version"]),
        "phpcs": first(["php", PHPCS, "--version"]),
        "javac": first(["javac", "-version"]),
        "pmd": first([PMD, "--version"], lambda s: s),
        "checkstyle": first(["java", "-jar", CHECKSTYLE, "--version"]),
        "spotbugs": first([SPOTBUGS, "-version"]),
    }

from dataclasses import dataclass, asdict


@dataclass
class Raw:
    """Hallazgo bruto tal como lo reporta una herramienta (antes del catalogo)."""
    tool: str
    rule: str
    file: str
    line: int
    end_line: int
    message: str = ""
    severity: str = ""      # opcional: sobreescribe la del catalogo


@dataclass
class Finding:
    module: str
    canon: str
    tool: str
    rule: str
    language: str
    file: str
    line: int
    end_line: int
    title: str
    category: str
    severity: str
    description: str
    consequence: str
    recommendation: str
    fix_example: str
    snippet: str = ""

    def to_dict(self):
        return asdict(self)

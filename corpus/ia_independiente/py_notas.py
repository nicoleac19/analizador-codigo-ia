"""Gestor simple de notas de estudiantes."""

from __future__ import annotations

from dataclasses import dataclass, field
from statistics import mean


@dataclass
class Estudiante:
    """Representa a un estudiante y sus notas."""

    nombre: str
    notas: list[float] = field(default_factory=list)

    def agregar_nota(self, nota: float) -> None:
        """Agrega una nota válida (entre 0 y 20)."""
        if not 0 <= nota <= 20:
            raise ValueError("La nota debe estar entre 0 y 20")
        self.notas.append(nota)

    def promedio(self) -> float:
        """Devuelve el promedio de notas, o 0.0 si no hay notas."""
        return mean(self.notas) if self.notas else 0.0


class GestorNotas:
    """Administra una colección de estudiantes."""

    def __init__(self) -> None:
        self._estudiantes: dict[str, Estudiante] = {}

    def registrar(self, nombre: str) -> Estudiante:
        """Registra un estudiante nuevo o devuelve el existente."""
        return self._estudiantes.setdefault(nombre, Estudiante(nombre))

    def mejor_estudiante(self) -> Estudiante | None:
        """Devuelve el estudiante con mayor promedio."""
        if not self._estudiantes:
            return None
        return max(self._estudiantes.values(), key=lambda e: e.promedio())


def main() -> None:
    gestor = GestorNotas()
    ana = gestor.registrar("Ana")
    ana.agregar_nota(18)
    ana.agregar_nota(16.5)
    luis = gestor.registrar("Luis")
    luis.agregar_nota(14)
    mejor = gestor.mejor_estudiante()
    if mejor is not None:
        print(f"Mejor promedio: {mejor.nombre} ({mejor.promedio():.2f})")


if __name__ == "__main__":
    main()

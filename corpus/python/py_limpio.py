"""Utilidades para calcular estadísticas simples de ventas."""

from dataclasses import dataclass
from typing import Iterable

IGV = 0.18


@dataclass(frozen=True)
class Venta:
    producto: str
    monto: float


def total_ventas(ventas: Iterable[Venta]) -> float:
    """Suma los montos de las ventas recibidas."""
    return sum(venta.monto for venta in ventas)


def total_con_igv(ventas: Iterable[Venta]) -> float:
    """Devuelve el total de ventas incluyendo el IGV."""
    return total_ventas(ventas) * (1 + IGV)

"""Cálculos sobre las series del BCRA.

No todas las series se comparan igual:

- Una inflación mensual se acumula de forma compuesta. Tres meses de 2 % dan
  6,12 %, no 6 %.
- Un saldo, un tipo de cambio o un índice se compara como variación
  porcentual entre el primer y el último valor.
- Una tasa de interés o una variación interanual ya están en porcentaje, así
  que se compara la diferencia en puntos.
"""

from __future__ import annotations

import math
import unicodedata
from typing import Any, Literal

from .client import Punto, Variable

Metodo = Literal["compuesta", "porcentual", "puntos", "no_aplica"]

_PORCENTUAL = {"saldos", "tipo de cambio", "indice", "unidad de cuenta", "saldos a fin de mes", "monto"}
_PUNTOS = {"tasa de interes", "margen", "cociente", "plazo"}


def normalizar(texto: str) -> str:
    """Minúsculas y sin tildes, para comparar textos."""
    sin_tildes = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return sin_tildes.lower().strip()


def metodo_variacion(v: Variable) -> Metodo:
    tipo = normalizar(v.tipo_serie)
    descripcion = normalizar(v.descripcion)
    if tipo == "variacion":
        if "mensual" in descripcion and v.periodicidad == "M":
            return "compuesta"
        return "puntos"
    if tipo in _PORCENTUAL:
        return "porcentual"
    if tipo in _PUNTOS:
        return "puntos"
    return "no_aplica"


def calcular_variacion(v: Variable, puntos: list[Punto]) -> dict[str, Any]:
    """Variación de una serie en el período que cubren los puntos (ordenados por fecha)."""
    metodo = metodo_variacion(v)
    base: dict[str, Any] = {
        "id_variable": v.id,
        "descripcion": v.descripcion,
        "metodo": metodo,
    }
    if metodo == "no_aplica":
        return base | {
            "error": f"Las series de tipo '{v.tipo_serie}' son flujos sueltos y no tiene sentido calcularles una "
            "variación. Usá serie_variable para ver los valores."
        }
    if not puntos:
        return base | {"error": "No hay datos de esta variable en el período pedido."}

    primero, ultimo = puntos[0], puntos[-1]
    base |= {"desde": primero.fecha.isoformat(), "hasta": ultimo.fecha.isoformat(), "datos_usados": len(puntos)}

    if metodo == "compuesta":
        acumulada = (math.prod(1 + p.valor / 100 for p in puntos) - 1) * 100
        return base | {
            "variacion": round(acumulada, 2),
            "unidad": "% acumulado",
            "explicacion": (
                f"Inflación compuesta de {len(puntos)} meses, de {primero.fecha:%m/%Y} a {ultimo.fecha:%m/%Y}."
            ),
        }

    if len(puntos) < 2:
        return base | {"error": "Hace falta al menos dos datos en el período para calcular una variación."}

    if metodo == "porcentual":
        if primero.valor == 0:
            return base | {"error": "El valor inicial es cero, así que la variación porcentual no está definida."}
        return base | {
            "valor_inicial": primero.valor,
            "valor_final": ultimo.valor,
            "variacion": round((ultimo.valor / primero.valor - 1) * 100, 2),
            "unidad": "%",
            "explicacion": f"Variación porcentual entre {primero.fecha} y {ultimo.fecha}.",
        }

    return base | {
        "valor_inicial": primero.valor,
        "valor_final": ultimo.valor,
        "variacion": round(ultimo.valor - primero.valor, 2),
        "unidad": "puntos porcentuales",
        "explicacion": (
            f"Diferencia en puntos entre {primero.fecha} y {ultimo.fecha}, porque la serie ya está en porcentaje."
        ),
    }


def buscar(variables: list[Variable], texto: str, limite: int) -> list[Variable]:
    """Variables cuya descripción o categoría contiene todas las palabras buscadas.

    Primero aparecen las de 'Principales Variables', que son las más consultadas.
    """
    palabras = normalizar(texto).split()
    encontradas = [v for v in variables if all(p in normalizar(f"{v.descripcion} {v.categoria}") for p in palabras)]
    encontradas.sort(key=lambda v: (v.categoria != "Principales Variables", v.id))
    return encontradas[:limite]

from datetime import date

import pytest

from bcra_mcp.analysis import buscar, calcular_variacion, metodo_variacion
from bcra_mcp.client import Punto, Variable

from .conftest import CATALOGO

VARIABLES = {d["idVariable"]: Variable.desde_api(d) for d in CATALOGO}


def puntos(*pares):
    return [Punto(date.fromisoformat(f), v) for f, v in pares]


@pytest.mark.parametrize(
    ("id_variable", "esperado"),
    [(1, "porcentual"), (5, "porcentual"), (7, "puntos"), (27, "compuesta"), (60, "no_aplica")],
)
def test_metodo_segun_tipo_de_serie(id_variable, esperado):
    assert metodo_variacion(VARIABLES[id_variable]) == esperado


def test_inflacion_se_acumula_de_forma_compuesta():
    r = calcular_variacion(VARIABLES[27], puntos(("2026-08-31", 2.0), ("2026-09-30", 2.0), ("2026-10-31", 2.0)))
    assert r["variacion"] == 6.12  # no 6.0
    assert r["unidad"] == "% acumulado"


def test_tipo_de_cambio_variacion_porcentual():
    r = calcular_variacion(VARIABLES[5], puntos(("2026-09-01", 1500.0), ("2026-10-31", 1590.0)))
    assert r["variacion"] == 6.0
    assert r["valor_inicial"] == 1500.0


def test_tasa_en_puntos():
    r = calcular_variacion(VARIABLES[7], puntos(("2026-09-01", 30.0), ("2026-10-31", 31.5)))
    assert r["variacion"] == 1.5
    assert r["unidad"] == "puntos porcentuales"


def test_flujos_no_se_comparan():
    assert "error" in calcular_variacion(VARIABLES[60], puntos(("2026-09-01", 1.0), ("2026-09-02", 2.0)))


def test_sin_datos_o_un_solo_dato():
    assert "error" in calcular_variacion(VARIABLES[5], [])
    assert "error" in calcular_variacion(VARIABLES[5], puntos(("2026-09-01", 1500.0)))


def test_busqueda_sin_tildes_ni_mayusculas():
    assert [v.id for v in buscar(list(VARIABLES.values()), "INFLACION", 10)] == [27]
    assert [v.id for v in buscar(list(VARIABLES.values()), "tipo cambio", 10)] == [5]
    assert buscar(list(VARIABLES.values()), "petróleo", 10) == []

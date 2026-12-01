"""Respuestas simuladas de la API del BCRA, con la misma forma que las reales."""

from __future__ import annotations

import httpx
import pytest
import respx

from bcra_mcp.client import BASE_URL, CAMBIARIAS, MONETARIAS, BCRAClient

CATALOGO = [
    {
        "idVariable": 1,
        "descripcion": "Reservas internacionales",
        "categoria": "Principales Variables",
        "tipoSerie": "Saldos",
        "periodicidad": "D",
        "unidadExpresion": "En millones de USD",
        "primerFechaInformada": "1996-01-03",
        "ultFechaInformada": "2026-11-27",
        "ultValorInformado": 48706.0,
    },
    {
        "idVariable": 5,
        "descripcion": "Tipo de cambio mayorista de referencia",
        "categoria": "Principales Variables",
        "tipoSerie": "Tipo de cambio",
        "periodicidad": "D",
        "unidadExpresion": "Pesos argentinos por dólar estadounidense",
        "primerFechaInformada": "2002-03-04",
        "ultFechaInformada": "2026-11-28",
        "ultValorInformado": 1605.0,
    },
    {
        "idVariable": 7,
        "descripcion": "Tasa de interés BADLAR de bancos privados",
        "categoria": "Principales Variables",
        "tipoSerie": "Tasa de interés",
        "periodicidad": "D",
        "unidadExpresion": "En porcentaje nominal anual",
        "primerFechaInformada": "2003-01-02",
        "ultFechaInformada": "2026-11-27",
        "ultValorInformado": 31.5,
    },
    {
        "idVariable": 27,
        "descripcion": "Inflación mensual.",
        "categoria": "Principales Variables",
        "tipoSerie": "Variación",
        "periodicidad": "M",
        "unidadExpresion": "En porcentaje",
        "primerFechaInformada": "1943-01-31",
        "ultFechaInformada": "2026-10-31",
        "ultValorInformado": 2.2,
    },
    {
        "idVariable": 60,
        "descripcion": "Variación diaria de la base monetaria",
        "categoria": "Base monetaria",
        "tipoSerie": "Variación diaria de saldos",
        "periodicidad": "D",
        "unidadExpresion": "En millones de ARS",
        "primerFechaInformada": "2003-01-02",
        "ultFechaInformada": "2026-11-27",
        "ultValorInformado": 100.0,
    },
]

SERIES = {
    5: [("2026-09-01", 1500.0), ("2026-09-30", 1560.0), ("2026-10-31", 1590.0)],
    27: [("2026-08-31", 1.7), ("2026-09-30", 1.9), ("2026-10-31", 2.2)],
    7: [("2026-09-01", 30.0), ("2026-10-31", 31.5)],
}

COTIZACIONES_USD = [("2026-11-27", 1605.0), ("2026-11-26", 1601.5), ("2026-11-25", 1604.0)]


def _serie(request: httpx.Request, id_variable: int) -> httpx.Response:
    desde = request.url.params.get("desde")
    hasta = request.url.params.get("hasta")
    detalle = [{"fecha": f, "valor": v} for f, v in reversed(SERIES.get(id_variable, [])) if desde <= f <= hasta]
    return httpx.Response(200, json={"status": 200, "results": [{"idVariable": id_variable, "detalle": detalle}]})


def _cotizaciones(request: httpx.Request, moneda: str) -> httpx.Response:
    desde = request.url.params.get("fechadesde")
    hasta = request.url.params.get("fechahasta")
    datos = COTIZACIONES_USD if moneda == "USD" else []
    results = [
        {
            "fecha": f,
            "detalle": [{"codigoMoneda": moneda, "descripcion": "DOLAR E.E.U.U.", "tipoPase": 0, "tipoCotizacion": v}],
        }
        for f, v in datos
        if desde <= f <= hasta
    ]
    return httpx.Response(200, json={"status": 200, "results": results})


@pytest.fixture
def api():
    with respx.mock(base_url=BASE_URL, assert_all_called=False) as mock:
        mock.get(MONETARIAS).respond(200, json={"status": 200, "results": CATALOGO})
        mock.get(url__regex=rf"{MONETARIAS}/(?P<id_variable>\d+)").mock(
            side_effect=lambda request, id_variable: _serie(request, int(id_variable))
        )
        mock.get(f"{CAMBIARIAS}/Maestros/Divisas").respond(
            200,
            json={
                "status": 200,
                "results": [
                    {"codigo": "USD", "denominacion": "DOLAR E.E.U.U."},
                    {"codigo": "EUR", "denominacion": "EURO"},
                ],
            },
        )
        mock.get(url__regex=rf"{CAMBIARIAS}/Cotizaciones/(?P<moneda>[A-Z]+)").mock(
            side_effect=lambda request, moneda: _cotizaciones(request, moneda)
        )
        yield mock


@pytest.fixture
async def cliente(api):
    c = BCRAClient()
    yield c
    await c.aclose()

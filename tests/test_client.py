from datetime import date

import pytest
import respx

from bcra_mcp.client import BASE_URL, MONETARIAS, BCRAClient, BCRAError


async def test_catalogo_y_cache(cliente, api):
    variables = await cliente.variables()
    assert [v.id for v in variables] == [1, 5, 7, 27, 60]
    assert variables[3].descripcion == "Inflación mensual"  # sin el punto final

    await cliente.variables()
    assert api.calls.call_count == 1  # la segunda vez sale de la caché


async def test_variable_inexistente(cliente):
    with pytest.raises(BCRAError, match="buscar_variables"):
        await cliente.variable(99999)


async def test_serie_ordenada_y_filtrada(cliente):
    puntos = await cliente.serie(27, date(2026, 9, 1), date(2026, 10, 31))
    assert [(p.fecha.isoformat(), p.valor) for p in puntos] == [("2026-09-30", 1.9), ("2026-10-31", 2.2)]


async def test_serie_con_fechas_invertidas(cliente):
    with pytest.raises(BCRAError, match="anterior"):
        await cliente.serie(27, date(2026, 10, 1), date(2026, 9, 1))


async def test_cotizacion_en_fin_de_semana_usa_el_ultimo_dia_habil(cliente):
    punto = await cliente.cotizacion_en("usd", date(2026, 11, 29))
    assert punto.fecha == date(2026, 11, 27)
    assert punto.valor == 1605.0


async def test_cotizacion_de_moneda_desconocida(cliente):
    with pytest.raises(BCRAError, match="bcra://monedas"):
        await cliente.cotizacion_en("XYZ", date(2026, 11, 27))


async def test_error_de_la_api_se_traduce():
    with respx.mock(base_url=BASE_URL) as mock:
        mock.get(MONETARIAS).respond(400, json={"status": 400, "errorMessages": ["Parámetro inválido"]})
        c = BCRAClient()
        with pytest.raises(BCRAError, match="Parámetro inválido"):
            await c.variables()
        await c.aclose()


async def test_limite_de_trafico():
    with respx.mock(base_url=BASE_URL) as mock:
        mock.get(MONETARIAS).respond(429, json={"status": 429})
        c = BCRAClient()
        with pytest.raises(BCRAError, match="tráfico"):
            await c.variables()
        await c.aclose()


async def test_cotizaciones_respetan_el_limite_de_la_api_cambiaria(cliente, api):
    # La API cambiaria rechaza limit fuera de 10..1000 (se vio contra la API real).
    await cliente.cotizaciones("USD", date(2026, 11, 20), date(2026, 11, 27))
    pedido = next(c.request for c in api.calls if "/Cotizaciones/" in str(c.request.url))
    assert 10 <= int(pedido.url.params["limit"]) <= 1000

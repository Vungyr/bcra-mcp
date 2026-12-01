"""Pruebas de punta a punta: un cliente MCP en memoria habla con el servidor."""

import json
from contextlib import asynccontextmanager

from mcp.client import Client

from bcra_mcp import server


@asynccontextmanager
async def conectar(cliente):
    """Cliente MCP en memoria conectado al servidor, con la API del BCRA simulada.

    Se abre dentro de cada test (no en un fixture) porque el cliente usa un task group de anyio
    que tiene que abrirse y cerrarse en la misma tarea.
    """
    server.usar_cliente(cliente)
    async with Client(server.mcp) as c:
        yield c


def _json(resultado):
    if resultado.structured_content is not None:
        return resultado.structured_content
    return json.loads(resultado.content[0].text)


async def test_lista_las_cuatro_tools(cliente):
    async with conectar(cliente) as mcp_client:
        tools = {t.name: t for t in (await mcp_client.list_tools()).tools}
        assert set(tools) == {"buscar_variables", "serie_variable", "cotizacion_moneda", "comparar_variaciones"}
        assert all(t.annotations.read_only_hint for t in tools.values())
        assert "id_variable" in tools["serie_variable"].input_schema["properties"]


async def test_buscar_variables(cliente):
    async with conectar(cliente) as mcp_client:
        r = await mcp_client.call_tool("buscar_variables", {"texto": "inflacion"})
        assert not r.is_error
        datos = _json(r)
        assert datos["resultados"][0]["id_variable"] == 27
        assert "BCRA" in datos["fuente"]


async def test_buscar_sin_resultados_es_error_de_tool(cliente):
    async with conectar(cliente) as mcp_client:
        r = await mcp_client.call_tool("buscar_variables", {"texto": "petroleo"})
        assert r.is_error
        assert "otras palabras" in r.content[0].text


async def test_comparar_dolar_contra_inflacion(cliente):
    async with conectar(cliente) as mcp_client:
        r = await mcp_client.call_tool(
            "comparar_variaciones", {"ids_variables": [5, 27], "desde": "2026-09-01", "hasta": "2026-10-31"}
        )
        assert not r.is_error
        dolar, inflacion = _json(r)["variaciones"]
        assert dolar["variacion"] == 6.0
        assert inflacion["metodo"] == "compuesta"
        assert inflacion["datos_usados"] == 2  # septiembre y octubre


async def test_fecha_mal_formada_es_error_de_tool(cliente):
    async with conectar(cliente) as mcp_client:
        r = await mcp_client.call_tool("serie_variable", {"id_variable": 27, "desde": "ayer", "hasta": "2026-10-31"})
        assert r.is_error


async def test_cotizacion_aclara_fin_de_semana(cliente):
    async with conectar(cliente) as mcp_client:
        r = await mcp_client.call_tool("cotizacion_moneda", {"moneda": "USD", "fecha": "2026-11-29"})
        datos = _json(r)
        assert datos["fecha_cotizacion"] == "2026-11-27"
        assert "aclaracion" in datos


async def test_resources(cliente):
    async with conectar(cliente) as mcp_client:
        principales = await mcp_client.read_resource("bcra://variables/principales")
        assert len(json.loads(principales.contents[0].text)) == 4

        ficha = await mcp_client.read_resource("bcra://variables/27")
        assert json.loads(ficha.contents[0].text)["periodicidad"] == "mensual"

        glosario = await mcp_client.read_resource("bcra://glosario")
        assert "compuesta" in glosario.contents[0].text


async def test_prompts(cliente):
    async with conectar(cliente) as mcp_client:
        nombres = {p.name for p in (await mcp_client.list_prompts()).prompts}
        assert nombres == {"resumen_mensual", "dolar_vs_inflacion"}
        prompt = await mcp_client.get_prompt("dolar_vs_inflacion", {"desde": "2026-01-01", "hasta": "2026-10-31"})
        assert "comparar_variaciones" in prompt.messages[0].content.text

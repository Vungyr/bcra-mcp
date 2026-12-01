"""Servidor MCP con datos económicos públicos del BCRA."""

from __future__ import annotations

import argparse
import json
from datetime import date
from importlib import resources as pkg_resources
from typing import Annotated, Any

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

from . import __version__
from .analysis import buscar, calcular_variacion
from .client import BCRAClient, BCRAError, Variable

FUENTE = "Banco Central de la República Argentina (BCRA), API pública"
MAX_PUNTOS = 500
SOLO_LECTURA = ToolAnnotations(readOnlyHint=True, openWorldHint=True)

mcp = MCPServer(
    name="bcra-mcp",
    title="Datos económicos del BCRA",
    version=__version__,
    instructions=(
        "Datos oficiales del Banco Central de la República Argentina: tipo de cambio, cotizaciones de "
        "monedas, inflación, tasas, reservas y más de 4.000 series. Si no sabés el número de una variable, "
        "buscala primero con buscar_variables. Citá siempre al BCRA como fuente."
    ),
)

_cliente: BCRAClient | None = None


def cliente() -> BCRAClient:
    global _cliente
    if _cliente is None:
        _cliente = BCRAClient()
    return _cliente


def usar_cliente(c: BCRAClient) -> None:
    """Permite inyectar otro cliente, por ejemplo en los tests."""
    global _cliente
    _cliente = c


def _resumen(v: Variable) -> dict[str, Any]:
    return {
        "id_variable": v.id,
        "descripcion": v.descripcion,
        "categoria": v.categoria,
        "tipo_serie": v.tipo_serie,
        "periodicidad": {"D": "diaria", "M": "mensual"}.get(v.periodicidad, v.periodicidad),
        "unidad": v.unidad,
        "primera_fecha": v.primera_fecha.isoformat() if v.primera_fecha else None,
        "ultima_fecha": v.ultima_fecha.isoformat() if v.ultima_fecha else None,
        "ultimo_valor": v.ultimo_valor,
    }


# ---------------------------------------------------------------- tools


@mcp.tool(annotations=SOLO_LECTURA)
async def buscar_variables(
    texto: Annotated[str, Field(description="Palabras a buscar, por ejemplo 'inflación', 'reservas' o 'badlar'.")],
    limite: Annotated[int, Field(ge=1, le=50, description="Cantidad máxima de resultados.")] = 10,
) -> dict[str, Any]:
    """Busca series del BCRA por texto y devuelve su número de variable, unidad, periodicidad y último dato.

    Usala primero cuando no sepas el id_variable que necesitan las otras herramientas.
    Busca sin importar mayúsculas ni tildes, y muestra primero las variables principales.
    """
    try:
        encontradas = buscar(await cliente().variables(), texto, limite)
    except BCRAError as e:
        raise ToolError(str(e)) from e
    if not encontradas:
        raise ToolError(f"No encontré variables que coincidan con '{texto}'. Probá con otras palabras o con menos.")
    return {"resultados": [_resumen(v) for v in encontradas], "fuente": FUENTE}


@mcp.tool(annotations=SOLO_LECTURA)
async def serie_variable(
    id_variable: Annotated[
        int, Field(description="Número de variable del BCRA, por ejemplo 27 para inflación mensual.")
    ],
    desde: Annotated[date, Field(description="Fecha inicial en formato AAAA-MM-DD.")],
    hasta: Annotated[date, Field(description="Fecha final en formato AAAA-MM-DD.")],
) -> dict[str, Any]:
    """Devuelve los valores de una serie del BCRA entre dos fechas.

    Si el período tiene más de 500 datos, devuelve los 500 más recientes y avisa. Para series diarias
    largas conviene pedir períodos más cortos o usar comparar_variaciones.
    """
    try:
        variable = await cliente().variable(id_variable)
        puntos = await cliente().serie(id_variable, desde, hasta)
    except BCRAError as e:
        raise ToolError(str(e)) from e
    if not puntos:
        raise ToolError(
            f"No hay datos de '{variable.descripcion}' entre {desde} y {hasta}. "
            f"La serie tiene datos desde {variable.primera_fecha} hasta {variable.ultima_fecha}."
        )
    recortada = len(puntos) > MAX_PUNTOS
    puntos = puntos[-MAX_PUNTOS:]
    respuesta: dict[str, Any] = {
        "variable": _resumen(variable),
        "datos": [{"fecha": p.fecha.isoformat(), "valor": p.valor} for p in puntos],
        "fuente": FUENTE,
    }
    if recortada:
        respuesta["aviso"] = f"El período tenía más de {MAX_PUNTOS} datos. Se muestran los {MAX_PUNTOS} más recientes."
    return respuesta


@mcp.tool(annotations=SOLO_LECTURA)
async def cotizacion_moneda(
    moneda: Annotated[str, Field(description="Código ISO de la moneda, por ejemplo USD, EUR o BRL.")] = "USD",
    fecha: Annotated[date | None, Field(description="Fecha en formato AAAA-MM-DD. Si no se indica, usa hoy.")] = None,
) -> dict[str, Any]:
    """Cotización oficial de una moneda en pesos publicada por el BCRA para una fecha.

    Los fines de semana y feriados no hay cotización nueva. En esos casos devuelve la del último
    día hábil anterior y lo aclara.
    """
    pedida = fecha or date.today()
    try:
        punto = await cliente().cotizacion_en(moneda, pedida)
    except BCRAError as e:
        raise ToolError(str(e)) from e
    respuesta: dict[str, Any] = {
        "moneda": moneda.strip().upper(),
        "fecha_pedida": pedida.isoformat(),
        "fecha_cotizacion": punto.fecha.isoformat(),
        "pesos_por_unidad": punto.valor,
        "fuente": FUENTE,
    }
    if punto.fecha != pedida:
        respuesta["aclaracion"] = (
            f"No hubo cotización el {pedida}, posiblemente por fin de semana o feriado. "
            f"Es la del último día hábil, {punto.fecha}."
        )
    return respuesta


@mcp.tool(annotations=SOLO_LECTURA)
async def comparar_variaciones(
    ids_variables: Annotated[
        list[int],
        Field(min_length=1, max_length=5, description="De 1 a 5 números de variable, por ejemplo [5, 27]."),
    ],
    desde: Annotated[date, Field(description="Fecha inicial en formato AAAA-MM-DD.")],
    hasta: Annotated[date, Field(description="Fecha final en formato AAAA-MM-DD.")],
) -> dict[str, Any]:
    """Calcula cuánto varió cada serie en un período, con el método correcto para cada tipo.

    La inflación mensual se acumula de forma compuesta. Los saldos, tipos de cambio e índices se
    comparan como variación porcentual. Las tasas y variaciones interanuales, como diferencia en
    puntos. Sirve, por ejemplo, para comparar el dólar mayorista (5) contra la inflación (27).
    """
    if desde > hasta:
        raise ToolError("La fecha 'desde' tiene que ser anterior o igual a 'hasta'.")
    resultados = []
    try:
        for id_variable in ids_variables:
            variable = await cliente().variable(id_variable)
            inicio = desde
            if variable.periodicidad == "M":
                # Los datos mensuales vienen fechados a fin de mes: se toma desde el mes de 'desde'.
                inicio = desde.replace(day=1)
            puntos = await cliente().serie(id_variable, inicio, hasta)
            resultados.append(calcular_variacion(variable, puntos))
    except BCRAError as e:
        raise ToolError(str(e)) from e
    return {
        "periodo": {"desde": desde.isoformat(), "hasta": hasta.isoformat()},
        "variaciones": resultados,
        "fuente": FUENTE,
    }


# ---------------------------------------------------------------- resources


@mcp.resource(
    "bcra://variables/principales",
    name="variables_principales",
    title="Variables principales del BCRA",
    mime_type="application/json",
)
async def variables_principales() -> str:
    """Las series más consultadas del BCRA, con su número, unidad y último dato."""
    variables = [v for v in await cliente().variables() if v.categoria == "Principales Variables"]
    return json.dumps([_resumen(v) for v in variables], ensure_ascii=False, indent=2)


@mcp.resource(
    "bcra://variables/{id_variable}",
    name="variable",
    title="Ficha de una variable del BCRA",
    mime_type="application/json",
)
async def ficha_variable(id_variable: str) -> str:
    """Datos de una variable: descripción, unidad, periodicidad y rango de fechas disponible."""
    return json.dumps(_resumen(await cliente().variable(int(id_variable))), ensure_ascii=False, indent=2)


@mcp.resource("bcra://monedas", name="monedas", title="Monedas con cotización", mime_type="application/json")
async def monedas() -> str:
    """Códigos y nombres de las monedas que cotiza el BCRA."""
    return json.dumps(
        [{"codigo": m.codigo, "denominacion": m.denominacion} for m in await cliente().monedas()],
        ensure_ascii=False,
        indent=2,
    )


@mcp.resource("bcra://glosario", name="glosario", title="Glosario de indicadores", mime_type="text/markdown")
def glosario() -> str:
    """Qué significa cada indicador y cómo se interpreta."""
    return pkg_resources.files("bcra_mcp").joinpath("glosario.md").read_text(encoding="utf-8")


# ---------------------------------------------------------------- prompts


@mcp.prompt(title="Resumen económico del mes")
def resumen_mensual(
    mes: Annotated[str, Field(description="Mes en formato AAAA-MM, por ejemplo 2026-10.")],
) -> str:
    """Arma un resumen económico de un mes con datos oficiales del BCRA."""
    return (
        f"Armá un resumen económico de {mes} con datos del BCRA.\n"
        "1. Con comparar_variaciones, calculá en ese mes la variación del tipo de cambio mayorista (5), "
        "la inflación mensual (27) y las reservas internacionales (1).\n"
        "2. Con serie_variable, fijate cómo terminó la tasa BADLAR (7).\n"
        "3. Contalo en un párrafo corto y simple: ¿el dólar subió más o menos que los precios? "
        "¿Las reservas subieron o bajaron?\n"
        "Citá al BCRA como fuente y no inventes ningún dato que no venga de las herramientas."
    )


@mcp.prompt(title="Dólar contra inflación")
def dolar_vs_inflacion(
    desde: Annotated[str, Field(description="Fecha inicial en formato AAAA-MM-DD.")],
    hasta: Annotated[str, Field(description="Fecha final en formato AAAA-MM-DD.")],
) -> str:
    """Compara cuánto subió el dólar oficial contra la inflación en un período."""
    return (
        f"Compará cuánto subió el dólar mayorista oficial (variable 5) contra la inflación acumulada "
        f"(variable 27) entre {desde} y {hasta}, usando comparar_variaciones.\n"
        "Decime cuál subió más y por cuánta diferencia, y explicá en una frase qué significa eso "
        "(si el dólar quedó más caro o más barato en términos reales). Citá al BCRA como fuente."
    )


# ---------------------------------------------------------------- arranque


def main() -> None:
    parser = argparse.ArgumentParser(description="Servidor MCP con datos económicos del BCRA.")
    parser.add_argument("--transport", choices=["stdio", "http"], default="stdio")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    if args.transport == "http":
        mcp.run("streamable-http", host=args.host, port=args.port, stateless_http=True, json_response=True)
    else:
        mcp.run()


if __name__ == "__main__":
    main()

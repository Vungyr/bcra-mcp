# bcra-mcp

[![CI](https://github.com/Vungyr/bcra-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/Vungyr/bcra-mcp/actions/workflows/ci.yml)

Servidor MCP para consultar los datos del Banco Central de la República Argentina desde Claude o cualquier otro cliente MCP. Incluye dólar oficial, inflación, reservas, tasas y el resto de las más de 4000 series que publica el BCRA.

Por ejemplo, ante la pregunta "¿el dólar oficial subió más o menos que la inflación este año?", Claude usa este servidor para encontrar las series, obtener los datos y hacer el cálculo. Las APIs del BCRA son públicas y no requieren registro ni token.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/flujo-dark.svg">
  <img src="docs/flujo-light.svg" alt="Recorrido de una consulta entre el usuario, Claude, Claude Code, bcra-mcp y la API del BCRA">
</picture>

## Qué incluye

Cuatro tools, que el modelo decide cuándo usar.

| Tool | Qué hace |
|---|---|
| `buscar_variables` | Busca series por texto ("inflación", "reservas", "badlar") y devuelve su número |
| `serie_variable` | Devuelve los valores de una serie entre dos fechas |
| `cotizacion_moneda` | Cotización oficial de una moneda en una fecha. Si es fin de semana o feriado, usa el último día hábil y lo indica |
| `comparar_variaciones` | Calcula cuánto cambió cada serie en un período |

También expone cuatro resources (`bcra://variables/principales`, `bcra://variables/{id}`, `bcra://monedas` y `bcra://glosario`) y dos prompts, `resumen_mensual` y `dolar_vs_inflacion`.

## Cómo se comparan las series

No todas las series se comparan de la misma forma, y tratarlas igual da resultados incorrectos.

La inflación mensual se acumula de forma compuesta. Tres meses de 2 % dan 6,12 %, no 6 %. El dólar, las reservas y los índices se comparan en porcentaje entre el primer y el último dato. Las tasas se comparan en puntos porcentuales, porque una tasa que pasa de 30 % a 33 % sube 3 puntos, no 10 %. A los flujos diarios no se les calcula variación.

`comparar_variaciones` identifica el tipo de serie según lo que informa el BCRA, elige el método e indica en la respuesta cuál usó.

## Instalación

Requiere [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/Vungyr/bcra-mcp.git
cd bcra-mcp
uv sync
```

Para agregarlo a Claude Code

```bash
claude mcp add --scope user bcra -- uv --directory /ruta/a/bcra-mcp run bcra-mcp
```

En Windows, este comando debe ejecutarse desde `cmd`. PowerShell interpreta el `--` y el comando falla con `unknown option '--directory'`.

Para Claude Desktop, agregar lo siguiente en `claude_desktop_config.json`

```json
{
  "mcpServers": {
    "bcra": {
      "command": "uv",
      "args": ["--directory", "/ruta/a/bcra-mcp", "run", "bcra-mcp"]
    }
  }
}
```

Para usarlo por HTTP

```bash
uv run bcra-mcp --transport http --port 8000
```

El servidor queda disponible en `http://127.0.0.1:8000/mcp`, con Streamable HTTP y sin estado, según la versión 2026-07-28 del protocolo.

## Cómo usarlo

No hace falta llamar a las tools a mano. Se le pregunta a Claude en lenguaje natural y Claude decide qué tools usar y en qué orden. Ante "¿cuánto subió el dólar oficial en los últimos tres meses?":

1. `buscar_variables` encuentra el número de la serie del dólar.
2. `comparar_variaciones` trae los datos del período y calcula la variación con el método que corresponde.
3. Claude responde con el resultado, el método usado y la fuente.

Para comprobar que el servidor está conectado en Claude Code, el comando `/mcp` debe mostrar `bcra` como conectado.

## Desarrollo

```bash
uv run pytest            # los tests simulan la API, no consultan al BCRA
uv run ruff check .
npx @modelcontextprotocol/inspector uv run bcra-mcp   # para probarlo manualmente
```

## Decisiones de diseño

Usa el SDK oficial de MCP para Python, versión 2.

La API del BCRA limita la cantidad de pedidos por IP, por eso el catálogo de variables se guarda en memoria durante 6 horas y los datos durante 15 minutos.

Cuando el modelo hace un pedido inválido, como una fecha invertida o una serie inexistente, la tool devuelve un error que explica qué corregir, para que el modelo lo resuelva en el siguiente intento.

Las series largas se limitan a los últimos 500 datos para no saturar el contexto del modelo, y cada respuesta indica la fuente de los datos.

## Fuente de los datos

Los datos provienen de las APIs públicas del Banco Central de la República Argentina, Estadísticas monetarias v4.0 y Estadísticas cambiarias v1.0. Este proyecto no tiene relación con el BCRA.

## Licencia

MIT

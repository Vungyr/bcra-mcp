# bcra-mcp

Servidor MCP para consultar los datos del Banco Central desde Claude o cualquier otro cliente MCP. Dólar oficial, inflación, reservas, tasas y el resto de las más de 4000 series que publica el BCRA.

Le preguntás algo como "¿el dólar oficial subió más o menos que la inflación este año?" y Claude usa este servidor para encontrar las series, traer los datos y hacer la cuenta. Las APIs del BCRA son públicas, no hace falta registrarse ni sacar un token.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/flujo-dark.svg">
  <img src="docs/flujo-light.svg" alt="Recorrido de una pregunta, desde Claude hasta la API del BCRA y de vuelta">
</picture>

## Qué trae

Cuatro tools, que son las que el modelo decide cuándo usar.

| Tool | Qué hace |
|---|---|
| `buscar_variables` | Busca series por texto ("inflación", "reservas", "badlar") y devuelve su número |
| `serie_variable` | Trae los valores de una serie entre dos fechas |
| `cotizacion_moneda` | Cotización oficial de una moneda en un día. Si cae fin de semana o feriado, usa el último día hábil y lo avisa |
| `comparar_variaciones` | Cuánto cambió cada serie en un período |

También expone algunos resources (`bcra://variables/principales`, `bcra://variables/{id}`, `bcra://monedas` y `bcra://glosario`) y dos prompts armados, `resumen_mensual` y `dolar_vs_inflacion`.

## Por qué no alcanza con restar

Las series no se comparan todas igual, y si las tratás igual los números dan mal.

La inflación mensual se compone. Tres meses de 2 % no son 6 %, son 6,12 %. El dólar, las reservas y los índices se comparan en porcentaje entre el primer dato y el último. Las tasas van en puntos, porque si una tasa pasa de 30 % a 33 % subió 3 puntos, no 10 %. Y a los flujos diarios directamente no se les calcula variación.

`comparar_variaciones` mira qué tipo de serie es según lo que informa el BCRA, elige el método y en la respuesta dice cuál usó.

## Instalación

Necesitás [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/Vungyr/bcra-mcp.git
cd bcra-mcp
uv sync
```

Para sumarlo a Claude Code

```bash
claude mcp add --scope user bcra -- uv --directory /ruta/a/bcra-mcp run bcra-mcp
```

En Windows corrélo desde `cmd`. PowerShell se come el `--` y el comando falla con `unknown option '--directory'`.

Para Claude Desktop agregalo en `claude_desktop_config.json`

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

Si lo querés por HTTP

```bash
uv run bcra-mcp --transport http --port 8000
```

Queda escuchando en `http://127.0.0.1:8000/mcp`, con Streamable HTTP y sin estado, como pide la versión 2026-07-28 del protocolo.

## Desarrollo

```bash
uv run pytest            # los tests simulan la API, no le pegan al BCRA
uv run ruff check .
npx @modelcontextprotocol/inspector uv run bcra-mcp   # para probarlo a mano
```

## Algunas decisiones

Usa el SDK oficial de MCP para Python en su versión 2.

La API del BCRA limita los pedidos por IP, así que guardo el catálogo de variables 6 horas y los datos 15 minutos en memoria.

Cuando el modelo pide algo mal (una fecha invertida, una serie que no existe) la tool devuelve un error con un mensaje que le dice qué corregir, para que lo arregle solo en el siguiente intento.

Las series largas se cortan en los últimos 500 datos para no llenarle el contexto al modelo, y cada respuesta dice de dónde salen los números.

## De dónde salen los datos

De las APIs públicas del Banco Central de la República Argentina, Estadísticas monetarias v4.0 y Estadísticas cambiarias v1.0. Este proyecto no tiene relación con el BCRA.

## Licencia

MIT

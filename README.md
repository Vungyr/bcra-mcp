# bcra-mcp

Servidor [MCP](https://modelcontextprotocol.io) que le da a cualquier aplicación de IA (Claude, Claude Code, Cursor o tu propio agente) acceso a los datos económicos oficiales del **Banco Central de la República Argentina**: tipo de cambio, cotizaciones de monedas, inflación, tasas, reservas y más de 4.000 series.

Usa las APIs públicas del BCRA, que no piden registro ni token.

> Preguntale a Claude "¿el dólar oficial subió más o menos que la inflación en 2026?" y va a usar estas herramientas para responder con datos del BCRA.

## Qué ofrece

**Tools** (las decide el modelo)

| Tool | Para qué sirve |
|---|---|
| `buscar_variables` | Encuentra series por texto ("inflación", "reservas", "badlar") y devuelve su número |
| `serie_variable` | Valores de una serie entre dos fechas |
| `cotizacion_moneda` | Cotización oficial de una moneda en una fecha, con aviso si fue fin de semana o feriado |
| `comparar_variaciones` | Cuánto varió cada serie en un período, con el método correcto para cada tipo |

**Resources** (los elige el usuario o la app)

- `bcra://variables/principales`, las series más consultadas
- `bcra://variables/{id}`, la ficha de una variable
- `bcra://monedas`, las monedas con cotización
- `bcra://glosario`, qué significa cada indicador

**Prompts** (plantillas que elige el usuario)

- `resumen_mensual`, un resumen económico del mes
- `dolar_vs_inflacion`, el dólar oficial contra la inflación en un período

## El detalle que importa: cómo se compara cada serie

No todas las series se comparan igual, y hacerlo mal da números equivocados:

- **Inflación mensual**, se acumula de forma compuesta. Tres meses de 2 % dan 6,12 %, no 6 %.
- **Saldos, tipos de cambio e índices**, variación porcentual entre el primer y el último dato.
- **Tasas y variaciones interanuales**, diferencia en puntos porcentuales. Una tasa que pasa de 30 % a 33 % sube 3 puntos, no 10 %.
- **Flujos diarios**, no se les calcula variación porque no tiene sentido.

`comparar_variaciones` elige el método según el tipo de serie que informa el BCRA, y lo explica en la respuesta.

## Instalación

Requiere [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/Vungyr/bcra-mcp.git
cd bcra-mcp
uv sync
```

### Con Claude Code

```bash
claude mcp add --scope user bcra -- uv --directory /ruta/a/bcra-mcp run bcra-mcp
```

En Windows corrélo desde `cmd`. PowerShell se come el `--` y el comando falla con `unknown option '--directory'`.

### Con Claude Desktop

En `claude_desktop_config.json`:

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

### Por HTTP

```bash
uv run bcra-mcp --transport http --port 8000
```

Queda escuchando en `http://127.0.0.1:8000/mcp` con Streamable HTTP, sin estado, como define la versión 2026-07-28 del protocolo.

## Desarrollo

```bash
uv run pytest            # tests, con respuestas simuladas de la API
uv run ruff check .      # lint
npx @modelcontextprotocol/inspector uv run bcra-mcp   # probar a mano con el MCP Inspector
```

## Decisiones técnicas

- **SDK oficial de MCP para Python, versión 2**, que implementa la especificación 2026-07-28 (protocolo sin estado).
- **Caché en memoria con vencimiento.** La API del BCRA limita el tráfico por IP. El catálogo se guarda 6 horas y los datos 15 minutos.
- **Errores pensados para el modelo.** Si falta un dato o una fecha viene mal, la tool devuelve un error de ejecución con un mensaje claro, para que el modelo se corrija solo, en lugar de un error del protocolo.
- **Respuestas acotadas.** Una serie larga devuelve como máximo 500 datos, para no llenar el contexto del modelo.
- **Fuente citada en cada respuesta.**

## Fuente de los datos

Todos los datos son del Banco Central de la República Argentina, a través de sus APIs públicas de Estadísticas monetarias v4.0 y Estadísticas cambiarias v1.0. Este proyecto no está afiliado al BCRA.

## Licencia

MIT

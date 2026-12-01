"""Cliente asíncrono para las APIs públicas del BCRA.

Cubre dos APIs que no piden registro ni token:

- Estadísticas monetarias v4.0, con unas 4.000 series (reservas, tipo de cambio,
  tasas, inflación, agregados monetarios).
- Estadísticas cambiarias v1.0, con las cotizaciones de cada moneda por fecha.

La API limita el tráfico por IP, así que el catálogo y las respuestas se guardan
en una caché en memoria con vencimiento.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

import httpx

BASE_URL = "https://api.bcra.gob.ar"
MONETARIAS = "/estadisticas/v4.0/Monetarias"
CAMBIARIAS = "/estadisticascambiarias/v1.0"
PAGINA = 3000  # máximo de registros que devuelve la API monetaria por pedido
PAGINA_CAMBIARIAS = 1000  # la API cambiaria acepta limit entre 10 y 1000


class BCRAError(Exception):
    """Error al consultar la API del BCRA, con un mensaje pensado para el usuario."""


@dataclass(frozen=True)
class Variable:
    id: int
    descripcion: str
    categoria: str
    tipo_serie: str
    periodicidad: str
    unidad: str
    primera_fecha: date | None
    ultima_fecha: date | None
    ultimo_valor: float | None

    @classmethod
    def desde_api(cls, d: dict[str, Any]) -> Variable:
        return cls(
            id=int(d["idVariable"]),
            descripcion=str(d.get("descripcion", "")).strip().rstrip("."),
            categoria=str(d.get("categoria", "")),
            tipo_serie=str(d.get("tipoSerie", "")),
            periodicidad=str(d.get("periodicidad", "")),
            unidad=str(d.get("unidadExpresion", "")),
            primera_fecha=_fecha(d.get("primerFechaInformada")),
            ultima_fecha=_fecha(d.get("ultFechaInformada")),
            ultimo_valor=_float(d.get("ultValorInformado")),
        )


@dataclass(frozen=True)
class Punto:
    fecha: date
    valor: float


@dataclass(frozen=True)
class Moneda:
    codigo: str
    denominacion: str


def _fecha(valor: Any) -> date | None:
    if not valor:
        return None
    return date.fromisoformat(str(valor)[:10])


def _float(valor: Any) -> float | None:
    return None if valor is None else float(valor)


class _Cache:
    """Caché mínima en memoria con vencimiento por entrada."""

    def __init__(self) -> None:
        self._datos: dict[str, tuple[float, Any]] = {}

    def get(self, clave: str) -> Any | None:
        item = self._datos.get(clave)
        if item is None:
            return None
        vence, valor = item
        if time.monotonic() > vence:
            del self._datos[clave]
            return None
        return valor

    def set(self, clave: str, valor: Any, ttl: float) -> None:
        self._datos[clave] = (time.monotonic() + ttl, valor)


class BCRAClient:
    def __init__(
        self,
        http: httpx.AsyncClient | None = None,
        *,
        ttl_catalogo: float = 6 * 3600,
        ttl_datos: float = 15 * 60,
    ) -> None:
        self._http = http or httpx.AsyncClient(
            base_url=BASE_URL,
            timeout=httpx.Timeout(20.0),
            headers={"Accept": "application/json", "User-Agent": "bcra-mcp"},
        )
        self._cache = _Cache()
        self._ttl_catalogo = ttl_catalogo
        self._ttl_datos = ttl_datos

    async def aclose(self) -> None:
        await self._http.aclose()

    async def _get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        try:
            resp = await self._http.get(path, params=params)
        except httpx.TimeoutException as e:
            raise BCRAError("La API del BCRA tardó demasiado en responder. Probá de nuevo en un rato.") from e
        except httpx.HTTPError as e:
            raise BCRAError(f"No se pudo conectar con la API del BCRA ({e.__class__.__name__}).") from e

        if resp.status_code == 429:
            raise BCRAError("La API del BCRA limitó los pedidos por exceso de tráfico. Esperá un minuto y reintentá.")
        try:
            cuerpo = resp.json()
        except ValueError as e:
            raise BCRAError(f"La API del BCRA devolvió una respuesta inválida (HTTP {resp.status_code}).") from e
        if resp.status_code != 200 or cuerpo.get("status") not in (None, 200):
            mensajes = cuerpo.get("errorMessages") or [f"HTTP {resp.status_code}"]
            raise BCRAError("La API del BCRA respondió con un error: " + "; ".join(map(str, mensajes)))
        return cuerpo

    # ---------- estadísticas monetarias ----------

    async def variables(self) -> list[Variable]:
        """Catálogo completo de series, recorriendo todas las páginas."""
        if (cache := self._cache.get("variables")) is not None:
            return cache
        resultado: list[Variable] = []
        offset = 0
        while True:
            cuerpo = await self._get(MONETARIAS, {"limit": PAGINA, "offset": offset})
            pagina = cuerpo.get("results") or []
            resultado.extend(Variable.desde_api(d) for d in pagina)
            if len(pagina) < PAGINA:
                break
            offset += PAGINA
        self._cache.set("variables", resultado, self._ttl_catalogo)
        return resultado

    async def variable(self, id_variable: int) -> Variable:
        for v in await self.variables():
            if v.id == id_variable:
                return v
        raise BCRAError(f"No existe la variable {id_variable}. Usá buscar_variables para encontrar el número correcto.")

    async def serie(self, id_variable: int, desde: date, hasta: date) -> list[Punto]:
        """Valores de una serie entre dos fechas, ordenados de la más vieja a la más nueva."""
        if desde > hasta:
            raise BCRAError("La fecha 'desde' tiene que ser anterior o igual a 'hasta'.")
        clave = f"serie:{id_variable}:{desde}:{hasta}"
        if (cache := self._cache.get(clave)) is not None:
            return cache
        puntos: list[Punto] = []
        offset = 0
        while True:
            cuerpo = await self._get(
                f"{MONETARIAS}/{id_variable}",
                {"desde": desde.isoformat(), "hasta": hasta.isoformat(), "limit": PAGINA, "offset": offset},
            )
            resultados = cuerpo.get("results") or []
            detalle = resultados[0].get("detalle", []) if resultados else []
            puntos.extend(Punto(_fecha(p["fecha"]), float(p["valor"])) for p in detalle if p.get("valor") is not None)
            if len(detalle) < PAGINA:
                break
            offset += PAGINA
        puntos.sort(key=lambda p: p.fecha)
        self._cache.set(clave, puntos, self._ttl_datos)
        return puntos

    # ---------- estadísticas cambiarias ----------

    async def monedas(self) -> list[Moneda]:
        if (cache := self._cache.get("monedas")) is not None:
            return cache
        cuerpo = await self._get(f"{CAMBIARIAS}/Maestros/Divisas")
        resultado = [Moneda(d["codigo"], d["denominacion"].strip()) for d in cuerpo.get("results") or []]
        self._cache.set("monedas", resultado, self._ttl_catalogo)
        return resultado

    async def cotizaciones(self, moneda: str, desde: date, hasta: date) -> list[Punto]:
        """Cotizaciones de una moneda entre dos fechas, de la más vieja a la más nueva."""
        moneda = moneda.strip().upper()
        clave = f"cot:{moneda}:{desde}:{hasta}"
        if (cache := self._cache.get(clave)) is not None:
            return cache
        puntos = []
        offset = 0
        while True:
            cuerpo = await self._get(
                f"{CAMBIARIAS}/Cotizaciones/{moneda}",
                {
                    "fechadesde": desde.isoformat(),
                    "fechahasta": hasta.isoformat(),
                    "limit": PAGINA_CAMBIARIAS,
                    "offset": offset,
                },
            )
            dias = cuerpo.get("results") or []
            for dia in dias:
                for d in dia.get("detalle") or []:
                    if d.get("tipoCotizacion") is not None:
                        puntos.append(Punto(_fecha(dia["fecha"]), float(d["tipoCotizacion"])))
            if len(dias) < PAGINA_CAMBIARIAS:
                break
            offset += PAGINA_CAMBIARIAS
        puntos.sort(key=lambda p: p.fecha)
        self._cache.set(clave, puntos, self._ttl_datos)
        return puntos

    async def cotizacion_en(self, moneda: str, fecha: date) -> Punto:
        """Cotización vigente en una fecha.

        Los fines de semana y feriados no hay cotización, así que busca hacia atrás
        hasta 10 días y devuelve la última publicada.
        """
        puntos = await self.cotizaciones(moneda, fecha - timedelta(days=10), fecha)
        if not puntos:
            codigos = {m.codigo for m in await self.monedas()}
            if moneda.strip().upper() not in codigos:
                raise BCRAError(
                    f"El BCRA no publica cotizaciones para '{moneda}'. Revisá el código en el resource bcra://monedas."
                )
            raise BCRAError(f"No hay cotizaciones de {moneda.upper()} en los 10 días anteriores a {fecha}.")
        return puntos[-1]

# Glosario de indicadores del BCRA

Explicaciones cortas de los indicadores más consultados. Los números de variable
son los de la API de Estadísticas monetarias v4.0 del BCRA.

## Tipo de cambio

- **Tipo de cambio mayorista de referencia (variable 5).** Es el precio del dólar
  en el mercado entre bancos y grandes empresas. Lo calcula el BCRA cada día hábil
  y es la referencia oficial para contratos y estadísticas.
- **Tipo de cambio minorista (variable 4).** Es el promedio del precio de venta
  del dólar al público en las entidades financieras.
- **Cotizaciones por moneda.** La API de Estadísticas cambiarias publica la
  cotización oficial de cada moneda en pesos, por día hábil. Los fines de semana y
  feriados no hay cotización nueva.

## Precios

- **Inflación mensual (variable 27).** Variación del índice de precios al
  consumidor respecto del mes anterior, en porcentaje. Para sumar varios meses hay
  que acumularla de forma compuesta: tres meses de 2 % dan 6,12 %, no 6 %.
- **Inflación interanual (variable 28).** Variación de precios contra el mismo mes
  del año anterior. Ya es un acumulado de 12 meses, así que no se suma.

## Tasas de interés

- **Tasa BADLAR de bancos privados (variable 7).** Tasa que pagan los bancos
  privados por depósitos a plazo fijo de más de un millón de pesos. Se expresa como
  tasa nominal anual y se usa como referencia para muchos préstamos.
- **Diferencia en puntos.** Cuando una serie ya está en porcentaje, como una tasa,
  se compara la diferencia en puntos porcentuales. Pasar de 30 % a 33 % es una suba
  de 3 puntos, no de 10 %.

## Reservas

- **Reservas internacionales (variable 1).** Activos en moneda extranjera y oro que
  tiene el BCRA, en millones de dólares. Sirven para intervenir en el mercado de
  cambios y pagar deuda externa.

## Cómo leer los datos

- **Periodicidad.** D es diaria (días hábiles) y M es mensual.
- **Fuente.** Todos los datos son del Banco Central de la República Argentina
  (BCRA), consultados en su API pública.

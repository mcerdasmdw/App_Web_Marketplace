# Reporte de modelado - Entrega 4

Fecha: 2026-12-02.  Base de datos: `olist.duckdb`.
Esquema leido: `limpio`.  Esquema creado: `estrella` (una tabla de hechos y sus dimensiones).
Nombres de tablas y columnas en espanol, minuscula y sin tildes.

## Tablas del esquema estrella

| Tabla | Filas | Grano |
|-------|-------:|-----|
| estrella.dim_cliente | 99,441 | una fila por id_cliente |
| estrella.dim_producto | 32,951 | una fila por id_producto |
| estrella.dim_vendedor | 3,095 | una fila por id_vendedor |
| estrella.dim_fecha | 774 | una fila por cada dia de 2016-09-04 a 2018-10-17 |
| estrella.dim_pedido | 99,441 | una fila por id_pedido (todos los pedidos) |
| estrella.hechos_ventas | 112,650 | una fila por producto dentro de un pedido |

## Comparacion limpio.items vs estrellas.hechos_ventas

| Concepto | limpio.items | estrellas.hechos_ventas | Igual? |
|----------|-------------:|------------------------:|--------|
| Filas | 112,650 | 112,650 | SI |
| Suma de precio | 13,591,643.70 | 13,591,643.70 | SI |

## Filas huérfanas (hechos_ventas sin su dimensión)

| Dimension | Huérfanos |
|-----------|----------:|
| dim_cliente | 0 |
| dim_producto | 0 |
| dim_vendedor | 0 |
| dim_fecha | 0 |
| dim_pedido | 0 |

Unir hechos_ventas con todas las dimensiones produce 112,650 filas (== 112,650), por lo que ninguna union multiplica la tabla de hechos.

## Conclusión

El esquema estrella está creado. hechos_ventas conserva exactamente las filas y la suma de precio de limpio.items, y no hay filas huérfanas en ninguna dimensión.

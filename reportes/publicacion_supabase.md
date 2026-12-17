# Publicación del modelo estrella en Supabase

Fecha de publicación: 2026-12-09 19:05:51

Esquema publicado: `estrella` (6 tablas). No se creó nada en el esquema `public`.

## Tabla comparativa

| Tabla | Filas en DuckDB | Filas en Supabase | Coincide |
|---|---:|---:|:---:|
| dim_cliente | 99,441 | 99,441 | SÍ |
| dim_producto | 32,951 | 32,951 | SÍ |
| dim_vendedor | 3,095 | 3,095 | SÍ |
| dim_fecha | 774 | 774 | SÍ |
| dim_pedido | 99,441 | 99,441 | SÍ |
| hechos_ventas | 112,650 | 112,650 | SÍ |

## Suma de precio en hechos_ventas

| Origen | Suma de precio |
|---|---:|
| DuckDB | 13,591,643.70 |
| Supabase | 13,591,643.70 |
| Coincide | SÍ |

## Criterio de aceptación

Todas las tablas y la suma de precio coinciden entre DuckDB y Supabase.

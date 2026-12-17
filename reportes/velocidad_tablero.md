# Velocidad del Tablero analítico Olist

Fecha de medición: 2026-12-16

Pruebas realizadas sobre el tablero local (`http://localhost:5000`):

1. Página principal sin filtros: `GET /api/filtros` y `GET /api/datos`.
2. Página principal con año 2018 y estado SP: `GET /api/datos?anio=2018&estado=SP`.

Los tiempos de cada consulta son los registrados en la consola del servidor
(`[consulta] ...`). El tiempo de página es el registrado por la ruta
(`[pagina] ...`).

## Antes

Se midió con las consultas originales sobre `estrella.hechos_ventas` y una
conexión por petición.

### Sin filtros

| Consulta | Tiempo (ms) |
|---|---:|
| `obtener_anios` | 364,5 |
| `obtener_estados` | 1.025,1 |
| **Página `GET /api/filtros`** | **1.926,0** |
| `indicadores_base` | 2.762,0 |
| `indicadores_calificacion` | 753,3 |
| `indicadores_entrega` | 420,1 |
| `ventas_por_mes` | 760,3 |
| `categorias` | 391,6 |
| `estados` | 751,7 |
| `pagos_total` | 375,3 |
| `pagos` | 439,0 |
| `entrega_por_mes` | 507,9 |
| `satisfaccion_distribucion` | 394,7 |
| `satisfaccion_promedios` | 396,7 |
| `vendedores` | 650,2 |
| **Página `GET /api/datos`** | **9.183,2** |

Cifras verificadas sin filtros: Ventas R$ 13.591.643,70, Pedidos 98.666,
Ticket promedio R$ 137,75.

### Año 2018 y estado SP

| Consulta | Tiempo (ms) |
|---|---:|
| `indicadores_base` | 431,3 |
| `indicadores_calificacion` | 671,6 |
| `indicadores_entrega` | 410,4 |
| `ventas_por_mes` | 350,2 |
| `categorias` | 419,6 |
| `estados` | 316,4 |
| `pagos_total` | 309,2 |
| `pagos` | 426,5 |
| `entrega_por_mes` | 459,1 |
| `satisfaccion_distribucion` | 407,2 |
| `satisfaccion_promedios` | 407,2 |
| `vendedores` | 437,7 |
| **Página `GET /api/datos`** | **5.594,6** |

## Cambios aplicados

- Una sola conexión a Supabase por petición, con `sslmode=require`, cerrada al
  terminar; todas las consultas de la página usan esa misma conexión.
- Nuevo script `pipeline/06_resumenes_supabase.py`, ejecutado con `uv run`,
  que crea y deja indexadas las tablas resumen en el esquema `estrella`:

| Tabla resumen | Filas |
|---|---:|
| `resumen_ventas_mes_estado` | 559 |
| `resumen_entrega_mes_estado` | 556 |
| `resumen_satisfaccion_anio_estado` | 558 |
| `resumen_pagos_anio_estado` | 247 |
| `resumen_categorias_anio_estado` | 2.556 |
| `resumen_vendedores_anio_estado` | 22.125 |
| `resumen_clientes` | 106 |

- Las consultas del tablero leen de esas tablas resumen. Los conteos distintos
  de pedidos y de clientes se conservan exactos: los resúmenes por año, mes,
  estado y dimensión se construyen contando pedidos/clientes distintos por
  grupo, y `resumen_clientes` guarda además las combinaciones de año y estado
  (incluidos "Todos") calculadas directamente sobre las ventas.
- Se unificaron consultas por pregunta para reducir viajes a la base:
  indicadores pasa de 3 consultas a 1; pagos de 2 a 1; satisfacción de 2 a 1.
- Caché en memoria por 10 minutos para cada combinación de filtros de
  `/api/datos` y para las listas de `/api/filtros`.

## Después

Se midió con el servidor reiniciado y la caché vacía, para que la primera
visita de cada prueba consulte la base de datos.

### Sin filtros

| Consulta | Antes (ms) | Después (ms) |
|---|---:|---:|
| `obtener_anios` | 364,5 | 196,2 |
| `obtener_estados` | 1.025,1 | 97,9 |
| **Página `GET /api/filtros`** | **1.926,0** | **864,2** |
| Indicadores (antes 3 consultas; después 1 unificada) | 3.935,4 | 196,5 |
| `ventas_por_mes` | 760,3 | 88,1 |
| `categorias` | 391,6 | 89,7 |
| `estados` | 751,7 | 88,5 |
| Pagos (antes 2 consultas; después 1 unificada) | 814,3 | 88,6 |
| `entrega_por_mes` | 507,9 | 87,0 |
| Satisfacción (antes 2 consultas; después 1 unificada) | 791,4 | 90,0 |
| `vendedores` | 650,2 | 197,7 |
| **Página `GET /api/datos`** | **9.183,2** | **1.449,9** |

Segunda visita con los mismos filtros (caché): **0,0 ms** registrados por la
página y 0,001 s de tiempo HTTP total. Sin consultas a Supabase.

### Año 2018 y estado SP

| Consulta | Antes (ms) | Después (ms) |
|---|---:|---:|
| Indicadores (antes 3 consultas; después 1 unificada) | 1.513,3 | 183,9 |
| `ventas_por_mes` | 350,2 | 89,3 |
| `categorias` | 419,6 | 92,2 |
| `estados` | 316,4 | 89,5 |
| Pagos (antes 2 consultas; después 1 unificada) | 735,7 | 90,2 |
| `entrega_por_mes` | 459,1 | 89,2 |
| Satisfacción (antes 2 consultas; después 1 unificada) | 814,4 | 90,5 |
| `vendedores` | 437,7 | 99,8 |
| **Página `GET /api/datos`** | **5.594,6** | **1.364,3** |

Segunda visita con los mismos filtros (caché): **0,0 ms** registrados por la
página y 0,001 s de tiempo HTTP total. Sin consultas a Supabase.

## Comprobación de cifras

La respuesta JSON completa de `/api/datos`, `/api/filtros`, sin filtros y con
año 2018 y estado SP, se comparó contra la respuesta anterior a los cambios y
resultó idéntica en todas las llaves y valores.

| Prueba | Ventas | Pedidos | Ticket promedio |
|---|---:|---:|---:|
| Sin filtros | R$ 13.591.643,70 | 98.666 | R$ 137,75 |
| Solo año 2018 | R$ 7.386.050,80 | 53.775 | R$ 137,35 |
| Año 2018 y estado SP | R$ 2.975.757,23 | 23.741 | R$ 125,34 |

# Reporte de validacion

Fecha: 2026-12-02.  Base de datos: `olist.duckdb`.
Esquemas leidos: `crudo` y `limpio`. Ninguna tabla fue modificada.
Tiempo de ejecucion: 0.09 segundos.

| # | Regla | Veredicto | Cifra |
|---|-------|-----------|-------|
| 1 | limpio.pedidos tiene las mismas filas que crudo.pedidos y id_pedido no se repite | APROBADA :white_check_mark: | limpio.pedidos=99,441 == crudo.pedidos=99,441; id_pedido repetidos=0 |
| 2 | limpio.items tiene las mismas filas que crudo.items | APROBADA :white_check_mark: | limpio.items=112,650 == crudo.items=112,650 |
| 3 | Suma de precio y suma de flete en limpio.items iguales a crudo.items | APROBADA :white_check_mark: | precio: limpio=13,591,643.70 vs crudo=13,591,643.70 | flete: limpio=2,256,599.44 vs crudo=2,256,599.44 |
| 4 | Suma de total_pagado en limpio.pagos igual a suma de payment_value en crudo.pagos | APROBADA :white_check_mark: | total_pagado limpio.pagos=16,008,872.12 == payment_value crudo.pagos=16,008,872.12 |
| 5 | En limpio.resenas y en limpio.pagos, id_pedido no se repite | APROBADA :white_check_mark: | resenas id_pedido repetidos=0; pagos id_pedido repetidos=0 |
| 6 | Todas las calificaciones entre 1 y 5, y no hay precios ni fletes negativos | APROBADA :white_check_mark: | calificaciones fuera de [1,5]=0; precios negativos=0; fletes negativos=0 |
| 7 | Ningun pedido tiene fecha_entrega anterior a fecha_compra | APROBADA :white_check_mark: | pedidos con fecha_entrega < fecha_compra=0 |
| 8 | Todo item encuentra su pedido en limpio.pedidos, su producto en limpio.productos y su vendedor en limpio.vendedores | APROBADA :white_check_mark: | items sin pedido=0; sin producto=0; sin vendedor=0 |

## Regla 1: limpio.pedidos tiene las mismas filas que crudo.pedidos y id_pedido no se repite

**Veredicto:** APROBADA

**Cifra / detalle:** Filas limpio=99,441, filas crudo=99,441, repetidos=0.

## Regla 2: limpio.items tiene las mismas filas que crudo.items

**Veredicto:** APROBADA

**Cifra / detalle:** Filas limpio=112,650, filas crudo=112,650.

## Regla 3: Suma de precio y suma de flete en limpio.items iguales a crudo.items

**Veredicto:** APROBADA

**Cifra / detalle:** limpio.items: precio=13,591,643.70, flete=2,256,599.44; crudo.items: price=13,591,643.70, freight_value=2,256,599.44.

## Regla 4: Suma de total_pagado en limpio.pagos igual a suma de payment_value en crudo.pagos

**Veredicto:** APROBADA

**Cifra / detalle:** limpio.pagos: total_pagado=16,008,872.12; crudo.pagos: payment_value=16,008,872.12.

## Regla 5: En limpio.resenas y en limpio.pagos, id_pedido no se repite

**Veredicto:** APROBADA

**Cifra / detalle:** limpio.resenas repetidos=0, limpio.pagos repetidos=0.

## Regla 6: Todas las calificaciones entre 1 y 5, y no hay precios ni fletes negativos

**Veredicto:** APROBADA

**Cifra / detalle:** calificaciones invalidas=0, precios<0=0, fletes<0=0.

## Regla 7: Ningun pedido tiene fecha_entrega anterior a fecha_compra

**Veredicto:** APROBADA

**Cifra / detalle:** pedidos con entrega antes de compra=0.

## Regla 8: Todo item encuentra su pedido en limpio.pedidos, su producto en limpio.productos y su vendedor en limpio.vendedores

**Veredicto:** APROBADA

**Cifra / detalle:** items huérfanos -> pedido=0, producto=0, vendedor=0.

## Sumas de las reglas 3 y 4

| Concepto | limpio | crudo |
|----------|--------|-------|
| Suma de precio (items) | 13,591,643.70 | 13,591,643.70 |
| Suma de flete (items) | 2,256,599.44 | 2,256,599.44 |
| Suma de total_pagado / payment_value (pagos) | 16,008,872.12 | 16,008,872.12 |

## Conclusión

Todas las reglas de negocio estan APROBADAS. El esquema limpio puede usarse como fuente del modelado (entrega 4).

Nota: este reporte solo valida; no corrige ni modifica datos.
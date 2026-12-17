# Bitácora de limpieza

Cada decisión anotada con: tabla, columna, qué se hizo, por qué y cuántas filas afectó.
El esquema crudo nunca se modificó. No se borraron filas de pedidos ni de items.

| # | Tabla | Columna | Qué se hizo | Por qué | Filas afectadas |
|---|-------|---------|-------------|---------|-----------------|
| 1 | pedidos | fecha_inconsistente | Agregada columna booleana fecha_inconsistente | Marca pedidos donde despacho < compra o entrega < despacho | 189 |
| 2 | items | order_item_id -> id_item | Renombrado y convertido a entero | Estandarizar nombre y tipo | 112,650 |
| 3 | pagos | order_id + payment_sequential -> id_pedido | Agrupado a una fila por pedido con total_pagado, n_pagos y tipo_pago_principal | Unificar pagos por pedido | 99,440 |
| 4 | resenas | review_id + review_answer_timestamp -> id_pedido | Una fila por pedido, reseña con fecha_respuesta más reciente | Deduplicar reseñas por pedido | 98,673 |
| 5 | clientes | customer_city / customer_state | Ciudad a minúscula sin espacios; estado a mayúscula | Estandarizar texto | 99,441 |
| 6 | vendedores | seller_city | Ciudad a minúscula; si trae /, coma o \, conserva texto anterior | Estandarizar ciudades mal escritas | 3,095 |
| 7 | productos | product_category_name -> categoria / categoria_ingles | Sin categoría queda 'sin_categoria'; categoria_ingles de traduccion (o nombre original) | Estandarizar categorías y traducir | 32,951 |
| 8 | traduccion | product_category_name -> categoria | Renombrado columnas a español | Estandarizar nombres | 71 |

## Resumen de filas del esquema limpio

| Tabla | Filas |
|-------|-------:|
| limpio.pedidos | 99,441 |
| limpio.items | 112,650 |
| limpio.pagos | 99,440 |
| limpio.resenas | 98,673 |
| limpio.clientes | 99,441 |
| limpio.vendedores | 3,095 |
| limpio.productos | 32,951 |
| limpio.traduccion | 71 |

# AGENTS.md

## What this repo is

A data-only project: the root holds this file plus `Insumos/`, which contains
eight raw CSV exports from the Brazilian Olist e-commerce dataset (orders from
2016-09-04 to 2018-10-17). There is no code, build, test, or git repository yet.

- Treat the CSVs as immutable source data. Put scripts and outputs outside
  `Insumos/` (e.g. `scripts/`, `output/`) rather than editing files in place.
- All data paths below are relative to `Insumos/`.

## Files and row counts (data rows, excluding header)

| File | Rows | Grain / key |
|---|---:|---|
| `olist_orders_dataset.csv` | 99,441 | 1 row per order (`order_id`) |
| `olist_customers_dataset.csv` | 99,441 | 1 row per customer record (`customer_id`) |
| `olist_order_items_dataset.csv` | 112,650 | 1 row per item (`order_id` + `order_item_id`) |
| `olist_order_payments_dataset.csv` | 103,886 | 1 row per payment (`order_id` + `payment_sequential`) |
| `olist_order_reviews_dataset.csv` | 99,224 | reviews; **not** 1 row per order |
| `olist_products_dataset.csv` | 32,951 | 1 row per product (`product_id`) |
| `olist_sellers_dataset.csv` | 3,095 | 1 row per seller (`seller_id`) |
| `product_category_name_translation.csv` | 71 | Portuguese -> English category names |

## Joins

- `orders.customer_id` -> `customers.customer_id` is 1:1 per order.
  `customers.customer_unique_id` is the person-level key for repeat-buyer analysis.
- `order_items`, `payments`, and `reviews` join to `orders` on `order_id`.
- `order_items.product_id` -> `products.product_id`; `order_items.seller_id` -> `sellers.seller_id`.
- Translate categories by joining `products.product_category_name` to
  `product_category_name_translation.product_category_name`. Products use 73
  non-empty categories but the translation file has 71; `pc_gamer` and
  `portateis_cozinha_e_preparadores_de_alimentos` have no English name.
- Geo joins use `*_zip_code_prefix` (5-digit prefix), not full postcodes.

## Data gotchas

- Coverage is not uniform: 775 orders have no item row, 1 has no payment row, and
  768 have no review row. Use the right join/anti-join depending on the question.
- `order_status` is mostly `delivered` (96,478), but also includes `shipped`,
  `canceled`, `unavailable`, `invoiced`, `processing`, `created`, `approved`.
  Filter explicitly when analyzing completed sales.
- Reviews are not unique per order or per `review_id`: 789 `review_id` values and
  547 `order_id` values appear more than once (99,224 rows, 98,410 distinct
  `review_id`, 98,673 distinct `order_id`). Deduplicate/aggregate deliberately.
- Missing product metadata: 610 products have no `product_category_name` or
  name/description/photo fields; 2 products lack weight/dimension values.
- Timestamps are naive strings (`YYYY-MM-DD HH:MM:SS`); estimated delivery dates
  are at `00:00:00`. Do not assume timezone information exists.
- `order_items` totals are not directly `payments` totals: compare
  `sum(price + freight_value)` with `sum(payment_value)` only after aggregating
  each to order level.
- Source column names contain upstream typos: `product_name_lenght` and
  `product_description_lenght`. Match them exactly; do not "fix" the spelling.
- `price`, `freight_value`, `payment_value`, and the `*_zip_code_prefix` columns
  are read as strings by the `csv` module. Cast explicitly before arithmetic.

## Tooling notes

- Read every CSV with `encoding="utf-8-sig"`. `product_category_name_translation.csv`
  has a UTF-8 BOM; it and `olist_order_reviews_dataset.csv` use CRLF, the rest LF.
- `olist_order_reviews_dataset.csv` has embedded newlines inside quoted comment
  fields (3,852 such rows), so `wc -l` reports 104,720 lines instead of 99,224
  rows. Use the `csv` module, not line-based counting or `splitlines`.
- Python 3 (3.14) is available but `pandas` is **not** installed in the system
  interpreter. Use the standard-library `csv` module unless a project env is added.
- Quick inspection:
  `python3 -c "import csv; ..."` or `wc -l *.csv` (remember `wc` counts the header).

## Reglas de trabajo

- Los datos de entrada están en la carpeta `Insumos` y nunca se modifican.
- Los scripts van en la carpeta `pipeline` y los informes en la carpeta `reportes`.
- Las librerías se instalan solo con `uv add` y los scripts se ejecutan con `uv run`.
- Nunca se usa `pip`.

# Proyecto: pipeline de datos Olist
Objetivo: convertir los 8 archivos CSV de la carpeta Insumos (marketplace brasileño Olist) en un modelo estrella confiable para un tablero.
Reglas generales:
- La base de datos es un solo archivo DuckDB llamado olist.duckdb, con tres esquemas: crudo, limpio y estrella.
- El esquema crudo nunca se modifica después de cargarlo.
- Cada etapa es un script de Python en la carpeta pipeline: 01_perfilar.py, 02_limpiar.py, 03_validar.py y 04_modelar.py. Cada script se puede volver a ejecutar sin fallar (usa CREATE OR REPLACE).
- Los informes se guardan en la carpeta reportes, en formato Markdown y en español.
- Los nombres de tablas y columnas de los esquemas limpio y estrella van en español, en minúscula y sin tildes.
- Nunca se borran filas sin dejarlo escrito en reportes/bitacora.md.
- Ejecute usted mismo los scripts con uv run y muestre el resultado en el chat. El usuario no usa la terminal.
- Las librerías se instalan solo con uv add. Nunca se usa pip.

# Aplicación del pipeline
Una aplicación web local en Python con Flask y arquitectura MVC para operar el pipeline con botones. No lleva agentes de IA adentro: solo ejecuta los scripts de la carpeta pipeline y muestra resultados.
Estructura dentro de la carpeta app: models (lógica), controllers (rutas de Flask), views/templates (páginas HTML), static (estilos) y main.py (inicia en http://localhost:5000).
Pantalla principal:
1. Cuatro botones en orden: "1. Perfilar", "2. Limpiar", "3. Validar" y "4. Modelar". Cada uno ejecuta su script de la carpeta pipeline.
2. Un botón "Ejecutar pipeline completo" que corre las cuatro etapas en orden y se detiene si una falla.
3. Al lado de cada botón: estado (sin ejecutar, correcto o con error), hora de la última ejecución y duración.
4. El botón "4. Modelar" queda deshabilitado mientras reportes/reporte_validacion.md no exista o contenga alguna regla FALLIDA.
5. Un panel "Estado de la base de datos" con las filas de cada tabla de los esquemas crudo, limpio y estrella, y dos cifras grandes: filas de hechos_ventas y suma de precio.
6. Tres pestañas para leer los informes: Inventario, Bitácora y Reporte de validación.
Reglas de la aplicación:
- Cada script se ejecuta como un proceso aparte, con el mismo Python del proyecto.
- La aplicación consulta olist.duckdb en modo solo lectura y cierra la conexión después de cada consulta.
- Flask se instala con uv add. La aplicación se inicia con el archivo iniciar_app.bat, que usa uv run y abre el navegador.

# Secretos y conexión a Supabase
- La cadena de conexión a la base de datos de Supabase está en el archivo .env, en la variable DATABASE_URL. Se lee con python-dotenv.
- Nunca escriba la cadena ni la contraseña dentro del código, de los reportes ni del chat. Nunca muestre el contenido de .env.
- El archivo .env, el archivo olist.duckdb y la carpeta Insumos nunca se suben a GitHub.
- Toda conexión a Supabase usa sslmode=require, se abre para la consulta y se cierra al terminar.

# Tablero analítico Olist

Un tablero web profesional en Python con Flask y arquitectura MVC que responde 7 preguntas de negocio sobre el marketplace Olist. No lleva agentes de IA adentro. Lee siempre del esquema estrella de Supabase (PostgreSQL) usando DATABASE_URL, tanto en local como publicado en Vercel. No lee olist.duckdb.

Las 7 preguntas de negocio:

1. ¿Cuánto vendemos y cómo evolucionan las ventas mes a mes?

2. ¿Qué categorías concentran las ventas? (Pareto)

3. ¿En qué estados de Brasil están nuestros clientes?

4. ¿Cómo pagan los clientes?

5. ¿Entregamos a tiempo?

6. ¿Qué tan satisfechos quedan los clientes y cuánto pesa una entrega tardía?

7. ¿Quiénes son los vendedores que más venden?

Definiciones de negocio (obligatorias):

- Ventas = suma de precio de estrella.hechos_ventas. El flete se muestra aparte.

- Pedidos = cantidad de id_pedido distintos en hechos_ventas.

- Ticket promedio = ventas dividido entre pedidos.

- Clientes = cantidad de id_cliente_unico distintos.

- Las preguntas 4, 5 y 6 se calculan por pedido, no por producto: primero se obtiene la lista de pedidos distintos de hechos_ventas (con los filtros aplicados) y luego se une con dim_pedido. Nunca se cuenta un pedido dos veces.

- Entrega tardía y días de entrega se calculan solo sobre pedidos que tienen dias_entrega.

- Moneda: reales brasileiros (R$). Números con punto para miles y coma para decimales.

Filtros del tablero: año de la compra (Todos, 2016, 2017, 2018) y estado del cliente (Todos y cada estado). Todos los indicadores y gráficos responden a los filtros.

Estructura (todo dentro de la carpeta tablero, para publicarla sola en Vercel):

tablero/app/__init__.py            crea la aplicación Flask (función create_app)

tablero/app/models/db.py           conexión a Supabase

tablero/app/models/consultas.py    una función por pregunta de negocio

tablero/app/controllers/           rutas de Flask

tablero/app/views/templates/       páginas HTML

tablero/app/static/css y js        estilos y gráficos

tablero/api/index.py               punto de entrada para Vercel

tablero/vercel.json                configuración de Vercel

tablero/requirements.txt           librerías para Vercel

tablero/iniciar_local.py           inicia el tablero en http://localhost:5000

Reglas del tablero:

- Solo consultas de lectura (SELECT) con parámetros. Nunca se arma SQL pegando texto del usuario.

- Una conexión por petición, con sslmode=require, que se cierra al terminar. Sin sentencias preparadas.

- Las librerías se instalan con uv add. En tablero/requirements.txt van solo las que el tablero necesita en Vercel: flask, psycopg2-binary y python-dotenv. Nunca duckdb ni pandas.

- En local el tablero se inicia con uv run. Nunca se usa pip.

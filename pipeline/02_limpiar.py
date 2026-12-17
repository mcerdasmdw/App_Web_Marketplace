"""02_limpiar.py - Crea el esquema limpio a partir del esquema crudo.

Lee ÚNICAMENTE del esquema crudo (nunca lo modifica). Aplica exactamente las
7 decisiones de limpieza indicadas por el usuario. No borra filas de pedidos
ni de items. Usa CREATE OR REPLACE para poder volver a ejecutarlo sin fallar.

Escribe reportes/bitacora.md con cada decisión: tabla, columna, qué se hizo,
por qué y cuántas filas afectó.
"""

from pathlib import Path

import duckdb

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DB_PATH = PROJECT_ROOT / "olist.duckdb"
REPORTES = PROJECT_ROOT / "reportes"
REPORTES.mkdir(exist_ok=True)

ENTREGAS = []


def anotar(tabla, columna, que, por_que, filas):
    ENTREGAS.append((tabla, columna, que, por_que, filas))


def main() -> None:
    con = duckdb.connect(str(DB_PATH))
    try:
        con.execute("CREATE SCHEMA IF NOT EXISTS limpio")

        # ---------- limpio.pedidos ----------
        con.execute("""
            CREATE OR REPLACE TABLE limpio.pedidos AS
            SELECT
                order_id AS id_pedido,
                customer_id AS id_cliente,
                CAST(order_purchase_timestamp AS TIMESTAMP) AS fecha_compra,
                CAST(order_approved_at AS TIMESTAMP) AS fecha_aprobacion,
                CAST(order_delivered_carrier_date AS TIMESTAMP) AS fecha_despacho,
                CAST(order_delivered_customer_date AS TIMESTAMP) AS fecha_entrega,
                CAST(order_estimated_delivery_date AS TIMESTAMP) AS fecha_estimada,
                order_status AS estado,
                (CAST(order_delivered_carrier_date AS TIMESTAMP) < CAST(order_purchase_timestamp AS TIMESTAMP)
                 OR CAST(order_delivered_customer_date AS TIMESTAMP) < CAST(order_delivered_carrier_date AS TIMESTAMP))
                AS fecha_inconsistente
            FROM crudo.pedidos
        """)
        n_pedidos = con.execute("SELECT COUNT(*) FROM limpio.pedidos").fetchone()[0]
        n_incons = con.execute("SELECT COUNT(*) FROM limpio.pedidos WHERE fecha_inconsistente").fetchone()[0]
        print(f"limpio.pedidos: {n_pedidos:,} filas (sin borrar), {n_incons:,} con fecha_inconsistente=true")
        anotar("pedidos", "fecha_inconsistente",
               "Agregada columna booleana fecha_inconsistente",
               "Marca pedidos donde despacho < compra o entrega < despacho",
               n_incons)

        # ---------- limpio.items ----------
        con.execute("""
            CREATE OR REPLACE TABLE limpio.items AS
            SELECT
                order_id AS id_pedido,
                CAST(order_item_id AS INTEGER) AS id_item,
                product_id AS id_producto,
                seller_id AS id_vendedor,
                CAST(price AS DECIMAL(12,2)) AS precio,
                CAST(freight_value AS DECIMAL(12,2)) AS flete
            FROM crudo.items
        """)
        n_items = con.execute("SELECT COUNT(*) FROM limpio.items").fetchone()[0]
        print(f"limpio.items: {n_items:,} filas (sin borrar)")
        anotar("items", "order_item_id -> id_item",
               "Renombrado y convertido a entero",
               "Estandarizar nombre y tipo",
               n_items)

        # ---------- limpio.pagos (una fila por pedido) ----------
        con.execute("""
            CREATE OR REPLACE TABLE limpio.pagos AS
            SELECT
                order_id AS id_pedido,
                CAST(SUM(CAST(payment_value AS DECIMAL(12,2))) AS DECIMAL(12,2)) AS total_pagado,
                CAST(COUNT(*) AS INTEGER) AS n_pagos,
                MAX_BY(payment_type, CAST(payment_value AS DECIMAL(12,2))) AS tipo_pago_principal
            FROM crudo.pagos
            GROUP BY order_id
        """)
        n_pagos = con.execute("SELECT COUNT(*) FROM limpio.pagos").fetchone()[0]
        print(f"limpio.pagos: {n_pagos:,} filas (una por pedido con pago)")
        anotar("pagos", "order_id + payment_sequential -> id_pedido",
               "Agrupado a una fila por pedido con total_pagado, n_pagos y tipo_pago_principal",
               "Unificar pagos por pedido",
               n_pagos)

        # ---------- limpio.resenas (una fila por pedido, respuesta más reciente) ----------
        con.execute("""
            CREATE OR REPLACE TABLE limpio.resenas AS
            SELECT id_pedido, calificacion, fecha_respuesta
            FROM (
                SELECT
                    order_id AS id_pedido,
                    CAST(review_score AS INTEGER) AS calificacion,
                    CAST(review_answer_timestamp AS TIMESTAMP) AS fecha_respuesta,
                    ROW_NUMBER() OVER (PARTITION BY order_id
                                       ORDER BY CAST(review_answer_timestamp AS TIMESTAMP) DESC NULLS LAST) AS rn
                FROM crudo.resenas
            )
            WHERE rn = 1
        """)
        n_resenas = con.execute("SELECT COUNT(*) FROM limpio.resenas").fetchone()[0]
        print(f"limpio.resenas: {n_resenas:,} filas (una por pedido con reseña)")
        anotar("resenas", "review_id + review_answer_timestamp -> id_pedido",
               "Una fila por pedido, reseña con fecha_respuesta más reciente",
               "Deduplicar reseñas por pedido",
               n_resenas)

        # ---------- limpio.clientes ----------
        con.execute("""
            CREATE OR REPLACE TABLE limpio.clientes AS
            SELECT
                customer_id AS id_cliente,
                customer_unique_id AS id_cliente_unico,
                customer_zip_code_prefix AS codigo_postal,
                LOWER(TRIM(customer_city)) AS ciudad,
                UPPER(customer_state) AS estado
            FROM crudo.clientes
        """)
        n_clientes = con.execute("SELECT COUNT(*) FROM limpio.clientes").fetchone()[0]
        n_clientes_unicos = con.execute("SELECT COUNT(DISTINCT id_cliente_unico) FROM limpio.clientes").fetchone()[0]
        print(f"limpio.clientes: {n_clientes:,} filas, {n_clientes_unicos:,} id_cliente_unico distintos")
        anotar("clientes", "customer_city / customer_state",
               "Ciudad a minúscula sin espacios; estado a mayúscula",
               "Estandarizar texto",
               n_clientes)

        # ---------- limpio.vendedores ----------
        con.execute("""
            CREATE OR REPLACE TABLE limpio.vendedores AS
            SELECT
                seller_id AS id_vendedor,
                seller_zip_code_prefix AS codigo_postal,
                LOWER(TRIM(
                    CASE
                        WHEN seller_city LIKE '%/%' THEN SPLIT_PART(seller_city, '/', 1)
                        WHEN seller_city LIKE '%,%' THEN SPLIT_PART(seller_city, ',', 1)
                        WHEN seller_city LIKE '%\\%'
                             THEN SPLIT_PART(seller_city, '\\', 1)
                        ELSE seller_city
                    END
                )) AS ciudad,
                UPPER(seller_state) AS estado
            FROM crudo.vendedores
        """)
        n_vendedores = con.execute("SELECT COUNT(*) FROM limpio.vendedores").fetchone()[0]
        print(f"limpio.vendedores: {n_vendedores:,} filas")
        anotar("vendedores", "seller_city",
               "Ciudad a minúscula; si trae /, coma o \, conserva texto anterior",
               "Estandarizar ciudades mal escritas",
               n_vendedores)

        # ---------- limpio.productos ----------
        con.execute("""
            CREATE OR REPLACE TABLE limpio.productos AS
            SELECT
                p.product_id AS id_producto,
                COALESCE(NULLIF(TRIM(p.product_category_name), ''), 'sin_categoria') AS categoria,
                COALESCE(t.product_category_name_english, COALESCE(NULLIF(TRIM(p.product_category_name), ''), 'sin_categoria')) AS categoria_ingles,
                p.product_name_lenght AS largo_nombre,
                p.product_description_lenght AS largo_descripcion,
                p.product_photos_qty AS cantidad_fotos,
                CAST(p.product_weight_g AS DECIMAL(12,2)) AS peso_g,
                CAST(p.product_length_cm AS DECIMAL(12,2)) AS largo_cm,
                CAST(p.product_height_cm AS DECIMAL(12,2)) AS alto_cm,
                CAST(p.product_width_cm AS DECIMAL(12,2)) AS ancho_cm
            FROM crudo.productos p
            LEFT JOIN crudo.traduccion t
              ON p.product_category_name = t.product_category_name
        """)
        n_productos = con.execute("SELECT COUNT(*) FROM limpio.productos").fetchone()[0]
        n_sin_cat = con.execute("SELECT COUNT(*) FROM limpio.productos WHERE categoria = 'sin_categoria'").fetchone()[0]
        n_cat_sin_trad = con.execute("""
            SELECT COUNT(DISTINCT p.product_category_name)
            FROM crudo.productos p
            LEFT JOIN crudo.traduccion t ON p.product_category_name = t.product_category_name
            WHERE p.product_category_name IS NOT NULL AND TRIM(p.product_category_name) <> ''
              AND t.product_category_name_english IS NULL
        """).fetchone()[0]
        print(f"limpio.productos: {n_productos:,} filas, {n_sin_cat:,} sin categoría, {n_cat_sin_trad:,} categorías sin traducción")
        anotar("productos", "product_category_name -> categoria / categoria_ingles",
               "Sin categoría queda 'sin_categoria'; categoria_ingles de traduccion (o nombre original)",
               "Estandarizar categorías y traducir",
               n_productos)

        # ---------- limpio.traduccion ----------
        con.execute("""
            CREATE OR REPLACE TABLE limpio.traduccion AS
            SELECT
                product_category_name AS categoria,
                product_category_name_english AS categoria_ingles
            FROM crudo.traduccion
        """)
        n_trad = con.execute("SELECT COUNT(*) FROM limpio.traduccion").fetchone()[0]
        print(f"limpio.traduccion: {n_trad:,} filas")
        anotar("traduccion", "product_category_name -> categoria",
               "Renombrado columnas a español",
               "Estandarizar nombres",
               n_trad)

        # ---------- Bitácora ----------
        lineas = [
            "# Bitácora de limpieza",
            "",
            "Cada decisión anotada con: tabla, columna, qué se hizo, por qué y cuántas filas afectó.",
            "El esquema crudo nunca se modificó. No se borraron filas de pedidos ni de items.",
            "",
            "| # | Tabla | Columna | Qué se hizo | Por qué | Filas afectadas |",
            "|---|-------|---------|-------------|---------|-----------------|",
        ]
        for i, (tabla, columna, que, por_que, filas) in enumerate(ENTREGAS, 1):
            lineas.append(f"| {i} | {tabla} | {columna} | {que} | {por_que} | {filas:,} |")
        lineas.append("")
        lineas.append("## Resumen de filas del esquema limpio")
        lineas.append("")
        lineas.append("| Tabla | Filas |")
        lineas.append("|-------|-------:|")
        for t in ["pedidos", "items", "pagos", "resenas", "clientes", "vendedores", "productos", "traduccion"]:
            n = con.execute(f"SELECT COUNT(*) FROM limpio.{t}").fetchone()[0]
            lineas.append(f"| limpio.{t} | {n:,} |")
        lineas.append("")

        (REPORTES / "bitacora.md").write_text("\n".join(lineas), encoding="utf-8")
        print(f"\nBitácora escrita: {REPORTES / 'bitacora.md'}")
    finally:
        con.close()


if __name__ == "__main__":
    main()

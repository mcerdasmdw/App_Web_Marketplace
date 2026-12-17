"""01_perfilar.py - Carga los 8 CSV de Insumos al esquema crudo de olist.duckdb.

Todas las columnas se cargan como texto (VARCHAR), tal como llegan los archivos.
Crea (o reemplaza) olist.duckdb con los esquemas crudo, limpio y estrella.
El esquema crudo se llena; limpio y estrella quedan creados pero vacíos.
Se puede volver a ejecutar sin fallar (usa CREATE OR REPLACE).

Usa el lector nativo de DuckDB (read_csv_auto) porque maneja:
- encoding UTF-8 con BOM (product_category_name_translation.csv)
- saltos de línea embebidos en campos entre comillas (resenas)
- CRLF y LF mezclados
"""

from pathlib import Path

import duckdb

PROJECT_ROOT = Path(__file__).resolve().parents[1]
INSUMOS = PROJECT_ROOT / "Insumos"
DB_PATH = PROJECT_ROOT / "olist.duckdb"

# Nombre de archivo -> nombre de tabla en el esquema crudo
TABLAS = {
    "olist_orders_dataset.csv": "pedidos",
    "olist_order_items_dataset.csv": "items",
    "olist_order_payments_dataset.csv": "pagos",
    "olist_order_reviews_dataset.csv": "resenas",
    "olist_customers_dataset.csv": "clientes",
    "olist_products_dataset.csv": "productos",
    "olist_sellers_dataset.csv": "vendedores",
    "product_category_name_translation.csv": "traduccion",
}

ESQUEMAS = ["crudo", "limpio", "estrella"]


def main() -> None:
    if DB_PATH.exists():
        DB_PATH.unlink()

    con = duckdb.connect(str(DB_PATH))
    try:
        for esquema in ESQUEMAS:
            con.execute(f"CREATE SCHEMA IF NOT EXISTS {esquema}")

        for archivo, tabla in TABLAS.items():
            ruta = str(INSUMOS / archivo)
            con.execute(f"DROP TABLE IF EXISTS crudo.{tabla}")
            con.execute(
                f"""
                CREATE TABLE crudo.{tabla} AS
                SELECT * FROM read_csv_auto(
                    '{ruta}',
                    header=true,
                    all_varchar=true,
                    ignore_errors=true
                )
                """
            )
            n = con.execute(f"SELECT COUNT(*) FROM crudo.{tabla}").fetchone()[0]
            cols = con.execute(
                f"""
                SELECT COUNT(*) FROM information_schema.columns
                WHERE table_schema='crudo' AND table_name='{tabla}'
                """
            ).fetchone()[0]
            print(f"crudo.{tabla}: {n:,} filas, {cols} columnas  <- {archivo}")

        print(f"\nBase de datos lista: {DB_PATH}")
    finally:
        con.close()


if __name__ == "__main__":
    main()

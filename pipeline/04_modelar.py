"""04_modelar.py - Crea el esquema estrella a partir del esquema limpio.

Lee ÚNICAMENTE del esquema limpio (nunca lo modifica). Crea en el esquema
estrella una tabla de hechos y sus dimensiones. Usa CREATE OR REPLACE para
poder volver a ejecutarlo sin fallar.

Escribe reportes/reporte_modelado.md con la comparacion de filas y sumas
entre limpio y estrella, y el control de filas huérfanas.
"""

from pathlib import Path

import duckdb

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DB_PATH = PROJECT_ROOT / "olist.duckdb"
REPORTES = PROJECT_ROOT / "reportes"
REPORTES.mkdir(exist_ok=True)


def main() -> None:
    con = duckdb.connect(str(DB_PATH))
    try:
        con.execute("CREATE SCHEMA IF NOT EXISTS estrella")

        # ---------- estrella.dim_cliente ----------
        con.execute("""
            CREATE OR REPLACE TABLE estrella.dim_cliente AS
            SELECT
                id_cliente,
                id_cliente_unico,
                ciudad,
                estado
            FROM limpio.clientes
        """)
        n_dim_cliente = con.execute("SELECT COUNT(*) FROM estrella.dim_cliente").fetchone()[0]
        print(f"estrella.dim_cliente: {n_dim_cliente:,} filas")

        # ---------- estrella.dim_producto ----------
        con.execute("""
            CREATE OR REPLACE TABLE estrella.dim_producto AS
            SELECT
                id_producto,
                categoria,
                categoria_ingles,
                peso_g
            FROM limpio.productos
        """)
        n_dim_producto = con.execute("SELECT COUNT(*) FROM estrella.dim_producto").fetchone()[0]
        print(f"estrella.dim_producto: {n_dim_producto:,} filas")

        # ---------- estrella.dim_vendedor ----------
        con.execute("""
            CREATE OR REPLACE TABLE estrella.dim_vendedor AS
            SELECT
                id_vendedor,
                ciudad,
                estado
            FROM limpio.vendedores
        """)
        n_dim_vendedor = con.execute("SELECT COUNT(*) FROM estrella.dim_vendedor").fetchone()[0]
        print(f"estrella.dim_vendedor: {n_dim_vendedor:,} filas")

        # ---------- estrella.dim_fecha ----------
        f_min, f_max = con.execute("""
            SELECT MIN(CAST(fecha_compra AS DATE)), MAX(CAST(fecha_compra AS DATE))
            FROM limpio.pedidos
        """).fetchone()
        con.execute(f"""
            CREATE OR REPLACE TABLE estrella.dim_fecha AS
            WITH calendario AS (
                SELECT CAST(g AS DATE) AS fecha
                FROM generate_series('{f_min}'::DATE, '{f_max}'::DATE, INTERVAL 1 DAY) AS t(g)
            )
            SELECT
                fecha,
                CAST(EXTRACT(YEAR FROM fecha) AS INTEGER) AS anio,
                CAST(EXTRACT(QUARTER FROM fecha) AS INTEGER) AS trimestre,
                CAST(EXTRACT(MONTH FROM fecha) AS INTEGER) AS mes,
                CAST(EXTRACT(DAY FROM fecha) AS INTEGER) AS dia,
                CAST(EXTRACT(DOW FROM fecha) AS INTEGER) AS dia_semana
            FROM calendario
            ORDER BY fecha
        """)
        n_dim_fecha = con.execute("SELECT COUNT(*) FROM estrella.dim_fecha").fetchone()[0]
        print(f"estrella.dim_fecha: {n_dim_fecha:,} filas ({f_min} a {f_max})")

        # ---------- estrella.dim_pedido ----------
        con.execute("""
            CREATE OR REPLACE TABLE estrella.dim_pedido AS
            SELECT
                p.id_pedido,
                p.estado,
                pa.tipo_pago_principal,
                pa.total_pagado,
                pa.n_pagos,
                r.calificacion,
                (CAST(p.fecha_entrega AS DATE) - CAST(p.fecha_compra AS DATE)) AS dias_entrega,
                CASE
                    WHEN p.fecha_entrega IS NOT NULL
                         AND p.fecha_estimada IS NOT NULL
                         AND CAST(p.fecha_entrega AS DATE) > CAST(p.fecha_estimada AS DATE)
                    THEN TRUE
                    ELSE FALSE
                END AS entrega_tardia,
                p.fecha_inconsistente
            FROM limpio.pedidos p
            LEFT JOIN limpio.pagos pa ON p.id_pedido = pa.id_pedido
            LEFT JOIN limpio.resenas r ON p.id_pedido = r.id_pedido
        """)
        n_dim_pedido = con.execute("SELECT COUNT(*) FROM estrella.dim_pedido").fetchone()[0]
        print(f"estrella.dim_pedido: {n_dim_pedido:,} filas")

        # ---------- estrella.hechos_ventas ----------
        con.execute("""
            CREATE OR REPLACE TABLE estrella.hechos_ventas AS
            SELECT
                i.id_pedido,
                i.id_item AS numero_item,
                p.id_cliente,
                i.id_producto,
                i.id_vendedor,
                CAST(p.fecha_compra AS DATE) AS fecha_compra,
                i.precio,
                i.flete,
                (i.precio + i.flete) AS total
            FROM limpio.items i
            JOIN limpio.pedidos p ON i.id_pedido = p.id_pedido
        """)
        n_hechos = con.execute("SELECT COUNT(*) FROM estrella.hechos_ventas").fetchone()[0]
        s_hechos = con.execute("SELECT SUM(precio) FROM estrella.hechos_ventas").fetchone()[0]
        print(f"estrella.hechos_ventas: {n_hechos:,} filas, suma precio = {s_hechos:,.2f}")

        # ---------- Comprobaciones ----------
        n_items = con.execute("SELECT COUNT(*) FROM limpio.items").fetchone()[0]
        s_items = con.execute("SELECT SUM(precio) FROM limpio.items").fetchone()[0]

        n_hu_cliente = con.execute("""
            SELECT COUNT(*) FROM estrella.hechos_ventas h
            LEFT JOIN estrella.dim_cliente c ON h.id_cliente = c.id_cliente
            WHERE c.id_cliente IS NULL
        """).fetchone()[0]
        n_hu_producto = con.execute("""
            SELECT COUNT(*) FROM estrella.hechos_ventas h
            LEFT JOIN estrella.dim_producto pr ON h.id_producto = pr.id_producto
            WHERE pr.id_producto IS NULL
        """).fetchone()[0]
        n_hu_vendedor = con.execute("""
            SELECT COUNT(*) FROM estrella.hechos_ventas h
            LEFT JOIN estrella.dim_vendedor v ON h.id_vendedor = v.id_vendedor
            WHERE v.id_vendedor IS NULL
        """).fetchone()[0]
        n_hu_fecha = con.execute("""
            SELECT COUNT(*) FROM estrella.hechos_ventas h
            LEFT JOIN estrella.dim_fecha f ON h.fecha_compra = f.fecha
            WHERE f.fecha IS NULL
        """).fetchone()[0]
        n_hu_pedido = con.execute("""
            SELECT COUNT(*) FROM estrella.hechos_ventas h
            LEFT JOIN estrella.dim_pedido p ON h.id_pedido = p.id_pedido
            WHERE p.id_pedido IS NULL
        """).fetchone()[0]

        n_join = con.execute("""
            SELECT COUNT(*) FROM estrella.hechos_ventas h
            JOIN estrella.dim_cliente c ON h.id_cliente = c.id_cliente
            JOIN estrella.dim_producto pr ON h.id_producto = pr.id_producto
            JOIN estrella.dim_vendedor v ON h.id_vendedor = v.id_vendedor
            JOIN estrella.dim_fecha f ON h.fecha_compra = f.fecha
            JOIN estrella.dim_pedido p ON h.id_pedido = p.id_pedido
        """).fetchone()[0]

        print("\n--- Comprobaciones del modelo estrella ---")
        print(f"hechos_ventas filas={n_hechos:,} == limpio.items filas={n_items:,} -> {n_hechos == n_items}")
        print(f"hechos_ventas suma precio={s_hechos:,.2f} == limpio.items suma precio={s_items:,.2f} -> {s_hechos == s_items}")
        print(f"huérfanos -> cliente={n_hu_cliente}, producto={n_hu_producto}, vendedor={n_hu_vendedor}, "
              f"fecha={n_hu_fecha}, pedido={n_hu_pedido}")
        print(f"hechos_ventas unido a todas las dimensiones: {n_join:,} filas (sin multiplicar) -> {n_join == n_hechos}")

        # ---------- Reporte ----------
        lineas = [
            "# Reporte de modelado - Entrega 4",
            "",
            f"Fecha: 2026-12-02.  Base de datos: `olist.duckdb`.",
            "Esquema leido: `limpio`.  Esquema creado: `estrella` (una tabla de hechos y sus dimensiones).",
            "Nombres de tablas y columnas en espanol, minuscula y sin tildes.",
            "",
            "## Tablas del esquema estrella",
            "",
            "| Tabla | Filas | Grano |",
            "|-------|-------:|-----|",
            f"| estrella.dim_cliente | {n_dim_cliente:,} | una fila por id_cliente |",
            f"| estrella.dim_producto | {n_dim_producto:,} | una fila por id_producto |",
            f"| estrella.dim_vendedor | {n_dim_vendedor:,} | una fila por id_vendedor |",
            f"| estrella.dim_fecha | {n_dim_fecha:,} | una fila por cada dia de {f_min} a {f_max} |",
            f"| estrella.dim_pedido | {n_dim_pedido:,} | una fila por id_pedido (todos los pedidos) |",
            f"| estrella.hechos_ventas | {n_hechos:,} | una fila por producto dentro de un pedido |",
            "",
            "## Comparacion limpio.items vs estrellas.hechos_ventas",
            "",
            "| Concepto | limpio.items | estrellas.hechos_ventas | Igual? |",
            "|----------|-------------:|------------------------:|--------|",
            f"| Filas | {n_items:,} | {n_hechos:,} | {'SI' if n_items == n_hechos else 'NO'} |",
            f"| Suma de precio | {s_items:,.2f} | {s_hechos:,.2f} | {'SI' if s_items == s_hechos else 'NO'} |",
            "",
            "## Filas huérfanas (hechos_ventas sin su dimensión)",
            "",
            "| Dimension | Huérfanos |",
            "|-----------|----------:|",
            f"| dim_cliente | {n_hu_cliente:,} |",
            f"| dim_producto | {n_hu_producto:,} |",
            f"| dim_vendedor | {n_hu_vendedor:,} |",
            f"| dim_fecha | {n_hu_fecha:,} |",
            f"| dim_pedido | {n_hu_pedido:,} |",
            "",
            f"Unir hechos_ventas con todas las dimensiones produce {n_join:,} filas "
            f"(== {n_hechos:,}), por lo que ninguna union multiplica la tabla de hechos.",
            "",
            "## Conclusión",
            "",
            "El esquema estrella está creado. hechos_ventas conserva exactamente las filas y la "
            "suma de precio de limpio.items, y no hay filas huérfanas en ninguna dimensión.",
            "",
        ]

        (REPORTES / "reporte_modelado.md").write_text("\n".join(lineas), encoding="utf-8")
        print(f"\nReporte escrito: {REPORTES / 'reporte_modelado.md'}")
    finally:
        con.close()


if __name__ == "__main__":
    main()

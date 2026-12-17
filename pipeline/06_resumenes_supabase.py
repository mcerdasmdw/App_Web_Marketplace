"""Crea las tablas resumen del esquema estrella en Supabase (PostgreSQL).

Etapa 6 del pipeline. Se puede volver a ejecutar sin fallar: cada tabla
resumen se elimina y se vuelve a crear con sus índices.

Las tablas resumen agrupan los hechos por los filtros del tablero (año y
estado del cliente) y por las dimensiones que usa cada pregunta de negocio.
Siempre se construyen desde los datos originales del esquema estrella y
conservan los conteos distintos de pedidos y clientes cuando corresponde.

No imprime nunca la cadena de conexión ni la contraseña.
"""

from __future__ import annotations

import os
import sys

import psycopg2
from psycopg2 import sql
from psycopg2.extensions import parse_dsn

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV_PATH = os.path.join(BASE_DIR, ".env")
ESQUEMA = "estrella"

# Cada tabla resumen: nombre, SQL de creación y columnas para sus índices.
RESUMENES = [
    {
        "nombre": "resumen_ventas_mes_estado",
        "sql": """
            SELECT
                EXTRACT(YEAR FROM hv.fecha_compra)::int AS anio,
                TO_CHAR(hv.fecha_compra, 'YYYY-MM') AS mes,
                dc.estado AS estado,
                SUM(hv.precio) AS ventas,
                SUM(hv.flete) AS flete,
                COUNT(DISTINCT hv.id_pedido)::bigint AS pedidos
            FROM estrella.hechos_ventas hv
            JOIN estrella.dim_cliente dc ON dc.id_cliente = hv.id_cliente
            GROUP BY 1, 2, 3
        """,
        "indices": [("anio_estado_mes", "anio, estado, mes")],
    },
    {
        "nombre": "resumen_entrega_mes_estado",
        "sql": """
            SELECT
                EXTRACT(YEAR FROM p.fecha_compra)::int AS anio,
                TO_CHAR(p.fecha_compra, 'YYYY-MM') AS mes,
                p.estado AS estado,
                SUM(dp.dias_entrega)::bigint AS dias_suma,
                COUNT(*)::bigint AS pedidos_con_dias,
                COUNT(*) FILTER (WHERE dp.entrega_tardia)::bigint AS pedidos_tardios
            FROM (
                SELECT DISTINCT hv.id_pedido, hv.fecha_compra, dc.estado
                FROM estrella.hechos_ventas hv
                JOIN estrella.dim_cliente dc ON dc.id_cliente = hv.id_cliente
            ) p
            JOIN estrella.dim_pedido dp ON dp.id_pedido = p.id_pedido
            WHERE dp.dias_entrega IS NOT NULL
            GROUP BY 1, 2, 3
        """,
        "indices": [("anio_estado_mes", "anio, estado, mes")],
    },
    {
        "nombre": "resumen_satisfaccion_anio_estado",
        "sql": """
            SELECT
                EXTRACT(YEAR FROM p.fecha_compra)::int AS anio,
                p.estado AS estado,
                dp.calificacion AS calificacion,
                dp.entrega_tardia AS entrega_tardia,
                COUNT(*)::bigint AS pedidos
            FROM (
                SELECT DISTINCT hv.id_pedido, hv.fecha_compra, dc.estado
                FROM estrella.hechos_ventas hv
                JOIN estrella.dim_cliente dc ON dc.id_cliente = hv.id_cliente
            ) p
            JOIN estrella.dim_pedido dp ON dp.id_pedido = p.id_pedido
            WHERE dp.calificacion IS NOT NULL
            GROUP BY 1, 2, 3, 4
        """,
        "indices": [("anio_estado", "anio, estado")],
    },
    {
        "nombre": "resumen_pagos_anio_estado",
        "sql": """
            SELECT
                EXTRACT(YEAR FROM p.fecha_compra)::int AS anio,
                p.estado AS estado,
                dp.tipo_pago_principal AS tipo,
                COUNT(*)::bigint AS pedidos
            FROM (
                SELECT DISTINCT hv.id_pedido, hv.fecha_compra, dc.estado
                FROM estrella.hechos_ventas hv
                JOIN estrella.dim_cliente dc ON dc.id_cliente = hv.id_cliente
            ) p
            JOIN estrella.dim_pedido dp ON dp.id_pedido = p.id_pedido
            WHERE dp.tipo_pago_principal IS NOT NULL
            GROUP BY 1, 2, 3
        """,
        "indices": [("anio_estado", "anio, estado")],
    },
    {
        "nombre": "resumen_categorias_anio_estado",
        "sql": """
            SELECT
                EXTRACT(YEAR FROM hv.fecha_compra)::int AS anio,
                dc.estado AS estado,
                dp.categoria AS categoria,
                SUM(hv.precio) AS ventas
            FROM estrella.hechos_ventas hv
            JOIN estrella.dim_cliente dc ON dc.id_cliente = hv.id_cliente
            JOIN estrella.dim_producto dp ON dp.id_producto = hv.id_producto
            WHERE dp.categoria IS NOT NULL
            GROUP BY 1, 2, 3
        """,
        "indices": [("anio_estado_categoria", "anio, estado, categoria")],
    },
    {
        "nombre": "resumen_vendedores_anio_estado",
        "sql": """
            SELECT
                EXTRACT(YEAR FROM hv.fecha_compra)::int AS anio,
                dc.estado AS estado,
                hv.id_vendedor AS id_vendedor,
                SUM(hv.precio) AS ventas,
                COUNT(DISTINCT hv.id_pedido)::bigint AS pedidos
            FROM estrella.hechos_ventas hv
            JOIN estrella.dim_cliente dc ON dc.id_cliente = hv.id_cliente
            GROUP BY 1, 2, 3
        """,
        "indices": [("anio_estado_vendedor", "anio, estado, id_vendedor")],
    },
    {
        "nombre": "resumen_clientes",
        "sql": """
            WITH base AS (
                SELECT DISTINCT
                    EXTRACT(YEAR FROM hv.fecha_compra)::int AS anio,
                    dc.estado::text AS estado,
                    dc.id_cliente_unico::text AS id_cliente_unico
                FROM estrella.hechos_ventas hv
                JOIN estrella.dim_cliente dc ON dc.id_cliente = hv.id_cliente
            )
            SELECT
                NULL::int AS anio,
                NULL::text AS estado,
                COUNT(DISTINCT id_cliente_unico)::bigint AS clientes
            FROM base
            UNION ALL
            SELECT anio, NULL, COUNT(DISTINCT id_cliente_unico)::bigint
            FROM base
            GROUP BY anio
            UNION ALL
            SELECT NULL, estado, COUNT(DISTINCT id_cliente_unico)::bigint
            FROM base
            GROUP BY estado
            UNION ALL
            SELECT anio, estado, COUNT(DISTINCT id_cliente_unico)::bigint
            FROM base
            GROUP BY anio, estado
        """,
        "indices": [("anio_estado", "anio, estado")],
    },
]


def leer_database_url() -> str:
    """Lee DATABASE_URL del .env sin mostrar jamás su contenido."""
    try:
        from dotenv import load_dotenv
    except ImportError:
        print("ERROR: falta python-dotenv. Instálelo con: uv add python-dotenv")
        sys.exit(1)

    if not os.path.exists(ENV_PATH):
        print("ERROR: no existe el archivo .env en la raíz del proyecto.")
        sys.exit(1)

    load_dotenv(ENV_PATH)
    url = (os.environ.get("DATABASE_URL") or "").strip()
    if not url:
        print("ERROR: la variable DATABASE_URL no existe o está vacía en .env.")
        sys.exit(1)

    try:
        params = parse_dsn(url)
    except psycopg2.ProgrammingError:
        print("ERROR: DATABASE_URL no tiene un formato de cadena de conexión válido.")
        sys.exit(1)

    if params.get("sslmode") != "require":
        separador = "&" if "?" in url else "?"
        url = f"{url}{separador}sslmode=require"
    return url


def ocultar_secretos(texto: str, url: str) -> str:
    """Elimina de un mensaje cualquier fragmento sensible de la conexión."""
    seguro = str(texto)
    try:
        clave = parse_dsn(url).get("password")
    except Exception:
        clave = None
    if clave:
        seguro = seguro.replace(clave, "***")
    seguro = seguro.replace(url, "***")
    return seguro


def crear_resumen(cur, nombre: str, consulta: str):
    """Recrea una tabla resumen y devuelve su cantidad de filas."""
    cur.execute(
        sql.SQL("DROP TABLE IF EXISTS {}.{} CASCADE").format(
            sql.Identifier(ESQUEMA), sql.Identifier(nombre)
        )
    )
    cur.execute(
        sql.SQL("CREATE TABLE {}.{} AS {}").format(
            sql.Identifier(ESQUEMA), sql.Identifier(nombre), sql.SQL(consulta)
        )
    )
    cur.execute(
        sql.SQL("SELECT count(*) FROM {}.{}").format(
            sql.Identifier(ESQUEMA), sql.Identifier(nombre)
        )
    )
    return cur.fetchone()[0]


def crear_indices(cur, nombre: str, indices):
    for sufijo, columnas in indices:
        nombre_indice = f"ix_{nombre}_{sufijo}"
        cur.execute(
            sql.SQL("CREATE INDEX {} ON {}.{} ({})").format(
                sql.Identifier(nombre_indice),
                sql.Identifier(ESQUEMA),
                sql.Identifier(nombre),
                sql.SQL(columnas),
            )
        )


def main() -> int:
    print("=" * 68)
    print("Etapa 6: crear tablas resumen en Supabase")
    print("=" * 68)

    url = leer_database_url()
    print("DATABASE_URL leída desde .env (valor no mostrado).")

    con_pg = None
    try:
        print("Conectando a Supabase (sslmode=require)...")
        con_pg = psycopg2.connect(url)
        con_pg.autocommit = False
        cur = con_pg.cursor()

        print("\nTablas resumen en el esquema estrella:")
        resultados = []
        for item in RESUMENES:
            nombre = item["nombre"]
            print(f"\n  {nombre}:")
            filas = crear_resumen(cur, nombre, item["sql"])
            crear_indices(cur, nombre, item["indices"])
            con_pg.commit()
            resultados.append((nombre, filas))
            print(f"    creada con {filas:,} filas e índices:")
            for sufijo, columnas in item["indices"]:
                print(f"      ix_{nombre}_{sufijo} ({columnas})")

        print("\n| Tabla resumen | Filas |")
        print("|---|---:|")
        for nombre, filas in resultados:
            print(f"| {nombre} | {filas:,} |")
        print("\nTablas resumen creadas correctamente.")
        return 0

    except psycopg2.Error as exc:
        if con_pg is not None:
            con_pg.rollback()
        print("\nERROR de conexión o de PostgreSQL.")
        print(ocultar_secretos(exc, url))
        return 1
    except Exception as exc:
        if con_pg is not None:
            con_pg.rollback()
        print("\nERROR durante la creación de las tablas resumen.")
        print(ocultar_secretos(f"{type(exc).__name__}: {exc}", url))
        return 1
    finally:
        if con_pg is not None:
            con_pg.close()


if __name__ == "__main__":
    sys.exit(main())

"""Publica el esquema estrella de olist.duckdb en Supabase (PostgreSQL).

Etapa 5 del pipeline. Se puede volver a ejecutar sin fallar: cada tabla del
esquema estrella se borra y se vuelve a crear antes de cargar los datos.

No imprime nunca la cadena de conexión ni la contraseña.
"""

from __future__ import annotations

import math
import os
import sys
from datetime import date, datetime
from decimal import Decimal

import duckdb
import psycopg2
from psycopg2 import sql
from psycopg2.extensions import parse_dsn
from psycopg2.extras import execute_values

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DUCKDB_PATH = os.path.join(BASE_DIR, "olist.duckdb")
ENV_PATH = os.path.join(BASE_DIR, ".env")
REPORTE_PATH = os.path.join(BASE_DIR, "reportes", "publicacion_supabase.md")

ESQUEMA_ORIGEN = "estrella"
ESQUEMA_DESTINO = "estrella"
LOTE = 5000

# Orden de carga: dimensiones primero, hechos al final.
TABLAS = [
    "dim_cliente",
    "dim_producto",
    "dim_vendedor",
    "dim_fecha",
    "dim_pedido",
    "hechos_ventas",
]

# Columnas que la regla del proyecto exige como NUMERIC(12,2).
DECIMALES_12_2 = {"precio", "flete", "total", "total_pagado"}


def leer_database_url() -> str:
    """Lee DATABASE_URL del .env sin mostrar jamás su contenido."""
    try:
        from dotenv import load_dotenv
    except ImportError:
        print("ERROR: falta python-dotenv. Instálelo con: uv add python-dotenv")
        sys.exit(1)

    if not os.path.exists(ENV_PATH):
        print("ERROR: no existe el archivo .env en la raíz del proyecto.")
        print("Cree .env con la variable DATABASE_URL y vuelva a ejecutar.")
        sys.exit(1)

    load_dotenv(ENV_PATH)
    url = (os.environ.get("DATABASE_URL") or "").strip()

    if not url:
        print("ERROR: la variable DATABASE_URL no existe o está vacía en .env.")
        print("Escriba la cadena de conexión de Supabase en DATABASE_URL.")
        sys.exit(1)

    if "PEGUE_AQUI" in url.upper():
        print("ERROR: DATABASE_URL todavía contiene el texto PEGUE_AQUI_SU_CADENA.")
        print("Reemplace ese valor por la cadena de conexión real de Supabase.")
        sys.exit(1)

    # sslmode=require obligatorio, sin tocar la cadena original mostrada.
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


def tipo_postgres(tipo_duckdb: str, columna: str) -> str:
    """Traduce un tipo de DuckDB a su equivalente en PostgreSQL."""
    t = tipo_duckdb.upper().strip()

    if columna in DECIMALES_12_2 and (t.startswith("DECIMAL") or t.startswith("NUMERIC")):
        return "NUMERIC(12,2)"

    if t.startswith("DECIMAL") or t.startswith("NUMERIC"):
        # Conserva precisión y escala declaradas (p. ej. DECIMAL(12,2)).
        dentro = t[t.find("(") + 1 : t.find(")")]
        return f"NUMERIC({dentro})" if dentro else "NUMERIC"

    if t.startswith("VARCHAR") or t in {"TEXT", "STRING", "CHAR", "BPCHAR"}:
        return "TEXT"
    if t.startswith("TIMESTAMP"):
        return "TIMESTAMP"
    if t == "DATE":
        return "DATE"
    if t == "BOOLEAN" or t == "BOOL":
        return "BOOLEAN"
    if t in {"TINYINT", "SMALLINT", "INTEGER", "INT", "INT4", "INT2"}:
        return "INTEGER"
    if t in {"BIGINT", "INT8", "HUGEINT", "UBIGINT"}:
        return "BIGINT"
    if t == "DOUBLE" or t == "DOUBLE PRECISION":
        return "DOUBLE PRECISION"
    if t == "REAL" or t == "FLOAT":
        return "REAL"
    if t in {"BLOB", "BYTEA"}:
        return "BYTEA"

    raise ValueError(f"Tipo de DuckDB no soportado: {tipo_duckdb} (columna {columna})")


def limpiar_valor(valor):
    """Convierte NaN/NaT y valores vacíos de pandas en NULL (None)."""
    if valor is None:
        return None
    if isinstance(valor, float):
        return None if math.isnan(valor) else valor
    # pandas.NaT (y cualquier NaT) no es igual a sí mismo.
    try:
        if valor != valor:
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(valor, str) and valor.strip() == "":
        return None
    return valor


def describir_tabla(con_duck, tabla: str):
    filas = con_duck.execute(
        f"DESCRIBE {ESQUEMA_ORIGEN}.{tabla}"
    ).fetchall()
    return [(f[0], f[1]) for f in filas]


def nombre_pk(tabla: str, columnas) -> str:
    return f"pk_{tabla}"


def crear_tabla(cur, tabla: str, columnas):
    definiciones = sql.SQL(", ").join(
        sql.SQL("{} {}").format(sql.Identifier(nombre), sql.SQL(tipo_postgres(tipo, nombre)))
        for nombre, tipo in columnas
    )
    cur.execute(
        sql.SQL("DROP TABLE IF EXISTS {}.{} CASCADE").format(
            sql.Identifier(ESQUEMA_DESTINO), sql.Identifier(tabla)
        )
    )
    cur.execute(
        sql.SQL("CREATE TABLE {}.{} ({})").format(
            sql.Identifier(ESQUEMA_DESTINO),
            sql.Identifier(tabla),
            definiciones,
        )
    )


def cargar_tabla(cur, con_duck, tabla: str, columnas):
    total = con_duck.execute(
        f"SELECT count(*) FROM {ESQUEMA_ORIGEN}.{tabla}"
    ).fetchone()[0]

    nombres = [c[0] for c in columnas]
    consulta = (
        f"SELECT {', '.join('\"' + n + '\"' for n in nombres)} "
        f"FROM {ESQUEMA_ORIGEN}.{tabla}"
    )
    consulta_insert = sql.SQL("INSERT INTO {}.{} ({}) VALUES %s").format(
        sql.Identifier(ESQUEMA_DESTINO),
        sql.Identifier(tabla),
        sql.SQL(", ").join(sql.Identifier(n) for n in nombres),
    )

    cursor_duck = con_duck.execute(consulta)
    insertados = 0
    siguiente_aviso = 0
    print(f"  {tabla}: 0 / {total:,} filas")

    while True:
        lote = cursor_duck.fetchmany(LOTE)
        if not lote:
            break
        filas = [tuple(limpiar_valor(v) for v in fila) for fila in lote]
        execute_values(cur, consulta_insert.as_string(cur), filas, page_size=LOTE)
        insertados += len(filas)

        if insertados >= siguiente_aviso or insertados == total:
            porcentaje = (insertados / total * 100) if total else 100.0
            print(f"  {tabla}: {insertados:,} / {total:,} filas ({porcentaje:.1f}%)")
            siguiente_aviso = insertados + max(LOTE * 4, 1)

    if insertados != total:
        raise RuntimeError(
            f"{tabla}: DuckDB tiene {total:,} filas pero se insertaron {insertados:,}"
        )
    return total


def crear_pk_e_indices(cur):
    llaves = {
        "dim_cliente": ["id_cliente"],
        "dim_producto": ["id_producto"],
        "dim_vendedor": ["id_vendedor"],
        "dim_fecha": ["fecha"],
        "dim_pedido": ["id_pedido"],
    }

    print("Creando llaves primarias de las dimensiones...")
    for tabla, columnas in llaves.items():
        cur.execute(
            sql.SQL("ALTER TABLE {}.{} ADD CONSTRAINT {} PRIMARY KEY ({})").format(
                sql.Identifier(ESQUEMA_DESTINO),
                sql.Identifier(tabla),
                sql.Identifier(nombre_pk(tabla, columnas)),
                sql.SQL(", ").join(sql.Identifier(c) for c in columnas),
            )
        )
        print(f"  {tabla}: PRIMARY KEY ({', '.join(columnas)})")

    print("Creando índices de hechos_ventas...")
    indices = ["fecha_compra", "id_pedido", "id_cliente", "id_producto", "id_vendedor"]
    for columna in indices:
        nombre = f"ix_hechos_ventas_{columna}"
        cur.execute(
            sql.SQL("CREATE INDEX {} ON {}.{} ({})").format(
                sql.Identifier(nombre),
                sql.Identifier(ESQUEMA_DESTINO),
                sql.Identifier("hechos_ventas"),
                sql.Identifier(columna),
            )
        )
        print(f"  {nombre} ({columna})")


def contar_postgres(cur, tabla: str) -> int:
    cur.execute(
        sql.SQL("SELECT count(*) FROM {}.{}").format(
            sql.Identifier(ESQUEMA_DESTINO), sql.Identifier(tabla)
        )
    )
    return cur.fetchone()[0]


def sumar_precio_postgres(cur) -> Decimal:
    cur.execute(
        sql.SQL("SELECT COALESCE(sum(precio), 0) FROM {}.{}").format(
            sql.Identifier(ESQUEMA_DESTINO), sql.Identifier("hechos_ventas")
        )
    )
    return Decimal(cur.fetchone()[0]).quantize(Decimal("0.01"))


def comparar(con_duck, cur):
    """Compara filas por tabla y la suma de precio de hechos_ventas."""
    print("\nComparación DuckDB vs Supabase:")
    resultados = []
    todo_ok = True

    for tabla in TABLAS:
        en_duck = con_duck.execute(
            f"SELECT count(*) FROM {ESQUEMA_ORIGEN}.{tabla}"
        ).fetchone()[0]
        en_supabase = contar_postgres(cur, tabla)
        coincide = en_duck == en_supabase
        todo_ok = todo_ok and coincide
        resultados.append((tabla, en_duck, en_supabase, coincide))
        print(
            f"  {tabla}: DuckDB {en_duck:,} | Supabase {en_supabase:,} | "
            f"{'SÍ' if coincide else 'NO'}"
        )

    suma_duck = Decimal(
        con_duck.execute(
            f"SELECT sum(precio) FROM {ESQUEMA_ORIGEN}.hechos_ventas"
        ).fetchone()[0]
    ).quantize(Decimal("0.01"))
    suma_supabase = sumar_precio_postgres(cur)
    suma_igual = suma_duck == suma_supabase
    todo_ok = todo_ok and suma_igual

    print(f"  suma precio: DuckDB {suma_duck:,.2f} | Supabase {suma_supabase:,.2f} | "
          f"{'SÍ' if suma_igual else 'NO'}")

    return resultados, suma_duck, suma_supabase, suma_igual, todo_ok


def escribir_reporte(resultados, suma_duck, suma_supabase, suma_igual):
    ahora = datetime.now()
    lineas = [
        "# Publicación del modelo estrella en Supabase",
        "",
        f"Fecha de publicación: {ahora.strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "Esquema publicado: `estrella` (6 tablas). No se creó nada en el esquema `public`.",
        "",
        "## Tabla comparativa",
        "",
        "| Tabla | Filas en DuckDB | Filas en Supabase | Coincide |",
        "|---|---:|---:|:---:|",
    ]
    for tabla, en_duck, en_supabase, coincide in resultados:
        lineas.append(
            f"| {tabla} | {en_duck:,} | {en_supabase:,} | {'SÍ' if coincide else 'NO'} |"
        )

    lineas += [
        "",
        "## Suma de precio en hechos_ventas",
        "",
        "| Origen | Suma de precio |",
        "|---|---:|",
        f"| DuckDB | {suma_duck:,.2f} |",
        f"| Supabase | {suma_supabase:,.2f} |",
        f"| Coincide | {'SÍ' if suma_igual else 'NO'} |",
        "",
        "## Criterio de aceptación",
        "",
        "Todas las tablas y la suma de precio coinciden entre DuckDB y Supabase."
        if suma_igual
        else "Hay diferencias entre DuckDB y Supabase; la publicación se detuvo con error.",
        "",
    ]

    os.makedirs(os.path.dirname(REPORTE_PATH), exist_ok=True)
    with open(REPORTE_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(lineas))


def imprimir_tabla(resultados, suma_duck, suma_supabase, suma_igual):
    print("\n| Tabla | Filas en DuckDB | Filas en Supabase | Coincide |")
    print("|---|---:|---:|:---:|")
    for tabla, en_duck, en_supabase, coincide in resultados:
        print(f"| {tabla} | {en_duck:,} | {en_supabase:,} | "
              f"{'SÍ' if coincide else 'NO'} |")
    print(f"\nSuma de precio: DuckDB {suma_duck:,.2f} | Supabase {suma_supabase:,.2f} | "
          f"{'SÍ' if suma_igual else 'NO'}")


def main() -> int:
    print("=" * 68)
    print("Etapa 5: publicar el modelo estrella en Supabase")
    print("=" * 68)

    url = leer_database_url()
    print("DATABASE_URL leída desde .env (valor no mostrado).")

    if not os.path.exists(DUCKDB_PATH):
        print(f"ERROR: no existe {DUCKDB_PATH}. Ejecute antes 04_modelar.py.")
        return 1

    con_duck = None
    con_pg = None
    try:
        print(f"Abriendo {os.path.basename(DUCKDB_PATH)} en modo solo lectura...")
        con_duck = duckdb.connect(DUCKDB_PATH, read_only=True)

        esquemas = {
            r[0]
            for r in con_duck.execute(
                "SELECT schema_name FROM information_schema.schemata"
            ).fetchall()
        }
        if ESQUEMA_ORIGEN not in esquemas:
            print(f"ERROR: no existe el esquema {ESQUEMA_ORIGEN} en DuckDB.")
            print("Ejecute antes 04_modelar.py.")
            return 1

        print("Conectando a Supabase (sslmode=require)...")
        con_pg = psycopg2.connect(url)
        con_pg.autocommit = False
        cur = con_pg.cursor()

        print("Verificando esquema estrella en Supabase...")
        cur.execute(
            sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(
                sql.Identifier(ESQUEMA_DESTINO)
            )
        )
        con_pg.commit()
        print(f"  esquema {ESQUEMA_DESTINO} listo.")

        for tabla in TABLAS:
            print(f"\nTabla {tabla}:")
            columnas = describir_tabla(con_duck, tabla)
            crear_tabla(cur, tabla, columnas)
            tipos = ", ".join(f"{n} {tipo_postgres(t, n)}" for n, t in columnas)
            print(f"  recreada: {tipos}")
            cargar_tabla(cur, con_duck, tabla, columnas)
            con_pg.commit()
            print(f"  {tabla}: carga confirmada.")

        print()
        crear_pk_e_indices(cur)
        con_pg.commit()

        resultados, suma_duck, suma_supabase, suma_igual, todo_ok = comparar(
            con_duck, cur
        )
        escribir_reporte(resultados, suma_duck, suma_supabase, suma_igual)
        imprimir_tabla(resultados, suma_duck, suma_supabase, suma_igual)

        if not todo_ok:
            print("\nERROR: las cifras de DuckDB y Supabase no coinciden.")
            print(f"Detalle en {os.path.relpath(REPORTE_PATH, BASE_DIR)}")
            return 1

        print(f"\nReporte escrito en {os.path.relpath(REPORTE_PATH, BASE_DIR)}")
        print("Publicación en Supabase terminada correctamente.")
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
        print("\nERROR durante la publicación.")
        print(ocultar_secretos(f"{type(exc).__name__}: {exc}", url))
        return 1
    finally:
        if con_duck is not None:
            con_duck.close()
        if con_pg is not None:
            con_pg.close()


if __name__ == "__main__":
    sys.exit(main())

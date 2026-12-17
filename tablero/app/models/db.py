"""Conexión a Supabase (PostgreSQL, esquema estrella) del Tablero analítico Olist.

Responsabilidad: abrir una conexion por peticion usando DATABASE_URL leida con
python-dotenv desde .env (en la raiz del proyecto si existe; en Vercel la
variable viene del entorno), con sslmode=require, y cerrarla al terminar. Solo
consultas SELECT con parametros. Nunca se construye SQL pegando texto del
usuario. Nunca se muestra la cadena de conexion ni la contraseña.
"""
import os
from dotenv import load_dotenv
import psycopg2


def get_connection():
    """Abre una conexion a Supabase (esquema estrella) con sslmode=require.

    Lee DATABASE_URL con python-dotenv. En local busca .env en la raiz del
    proyecto; en Vercel la variable ya esta en el entorno y load_dotenv no la
    sobresale. Devuelve la conexion abierta; quien la llama debe cerrarla.
    """
    load_dotenv()
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL no esta configurada")
    if "sslmode=" not in database_url:
        separador = "&" if "?" in database_url else "?"
        database_url = f"{database_url}{separador}sslmode=require"
    conn = psycopg2.connect(database_url)
    return conn


def ejecutar_en_conexion(conn, sql, parametros=None):
    """Ejecuta un SELECT parametrizado sobre una conexion abierta y devuelve
    filas como diccionarios con valores serializables a JSON (sin abrir ni
    cerrar la conexion, para que una peticion use una sola conexion)."""
    with conn.cursor() as cur:
        cur.execute(sql, parametros or ())
        columnas = [desc[0] for desc in cur.description]
        filas = []
        for fila in cur.fetchall():
            registro = {}
            for nombre, valor in zip(columnas, fila):
                registro[nombre] = _a_valor_json(valor)
            filas.append(registro)
    return filas


def _a_valor_json(valor):
    """Convierte un valor de PostgreSQL a un tipo serializable por json."""
    from decimal import Decimal
    from datetime import date, datetime, time

    if valor is None:
        return None
    if isinstance(valor, Decimal):
        return float(valor)
    if isinstance(valor, (date, datetime, time)):
        return valor.isoformat()
    return valor

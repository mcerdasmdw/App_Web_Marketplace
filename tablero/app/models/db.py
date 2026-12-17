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
from psycopg2.extensions import parse_dsn


def leer_database_url():
    """Devuelve DATABASE_URL normalizada (sin espacios ni comillas externas y
    con sslmode=require) o lanza RuntimeError si no esta configurada."""
    load_dotenv()
    database_url = (os.getenv("DATABASE_URL") or "").strip()
    if len(database_url) >= 2 and database_url[0] == database_url[-1] and database_url[0] in "\"'":
        database_url = database_url[1:-1].strip()
    if not database_url:
        raise RuntimeError(
            "DATABASE_URL no esta configurada en las variables de entorno."
        )
    if "sslmode=" not in database_url:
        separador = "&" if "?" in database_url else "?"
        database_url = f"{database_url}{separador}sslmode=require"
    try:
        parse_dsn(database_url)
    except psycopg2.ProgrammingError as exc:
        raise RuntimeError(
            "DATABASE_URL no tiene un formato de cadena de conexion valido."
        ) from exc
    return database_url


def get_connection():
    """Abre una conexion a Supabase (esquema estrella) con sslmode=require.

    Lee DATABASE_URL con python-dotenv. En local busca .env en la raiz del
    proyecto; en Vercel la variable ya esta en el entorno y load_dotenv no la
    sobresale. Devuelve la conexion abierta; quien la llama debe cerrarla.
    """
    database_url = leer_database_url()
    conn = psycopg2.connect(database_url)
    return conn


def mensaje_seguro(exc):
    """Describe una excepcion sin exponer la cadena de conexion ni la clave."""
    texto = f"{type(exc).__name__}: {exc}"
    try:
        database_url = (os.getenv("DATABASE_URL") or "").strip()
        if database_url:
            texto = texto.replace(database_url, "***")
            params = parse_dsn(database_url)
            clave = params.get("password")
            if clave:
                texto = texto.replace(clave, "***")
            clave_codificada = params.get("password")
            if clave_codificada:
                try:
                    from urllib.parse import quote

                    texto = texto.replace(quote(clave_codificada, safe=""), "***")
                except Exception:
                    pass
    except Exception:
        pass
    return texto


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

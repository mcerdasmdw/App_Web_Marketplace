"""Rutas de Flask del Tablero analítico Olist.

Responsabilidad: definir el blueprint con las 4 rutas:
GET /, GET /api/filtros, GET /api/datos, GET /salud. Cada ruta consulta los
modelos y devuelve JSON (o renderiza la plantilla para GET /). No contiene
HTML ni logica SQL.
"""
import threading
import time

from flask import Blueprint, jsonify, render_template, request

from app.models import db
from app.models import consultas

bp = Blueprint("tablero", __name__)

_CACHE_DURACION_SEGUNDOS = 600
_cache = {}
_cache_lock = threading.Lock()


def _leer_cache(clave):
    """Devuelve el valor vigente de la cache en memoria o None si expiro."""
    ahora = time.monotonic()
    with _cache_lock:
        entrada = _cache.get(clave)
        if entrada is None:
            return None
        expira, valor = entrada
        if expira <= ahora:
            _cache.pop(clave, None)
            return None
        return valor


def _guardar_cache(clave, valor):
    """Guarda un resultado en memoria durante 10 minutos."""
    with _cache_lock:
        _cache[clave] = (time.monotonic() + _CACHE_DURACION_SEGUNDOS, valor)


def _sanitizar_filtros(anio, estado):
    """Devuelve (anio, estado) ya sanitizados: anio es int o None (None = Todos)
    y estado es texto o None (None = Todos). Nunca se interpola texto del
    usuario en el SQL; se usan como parametros."""
    anio_limpio = None
    if anio is not None and anio != "Todos":
        try:
            anio_limpio = int(anio)
        except (TypeError, ValueError):
            anio_limpio = None
    estado_limpio = None if (estado is None or estado == "Todos") else estado
    return anio_limpio, estado_limpio


@bp.route("/")
def index():
    """Entrega la pagina unica del tablero."""
    return render_template("index.html")


@bp.route("/api/filtros")
def filtros():
    """Valores disponibles para los filtros (anios y estados)."""
    inicio_pagina = time.perf_counter()
    clave = ("filtros",)
    try:
        en_cache = _leer_cache(clave)
        if en_cache is not None:
            ms = (time.perf_counter() - inicio_pagina) * 1000
            print(f"[cache] GET /api/filtros: acierto", flush=True)
            print(f"[pagina] GET /api/filtros: {ms:.1f} ms (cache)", flush=True)
            return jsonify(en_cache)
        conn = db.get_connection()
        try:
            anios = consultas.obtener_anios(conn)
            estados = consultas.obtener_estados(conn)
        finally:
            conn.close()
        payload = {"anios": ["Todos"] + anios, "estados": ["Todos"] + estados}
        _guardar_cache(clave, payload)
        ms = (time.perf_counter() - inicio_pagina) * 1000
        print(f"[pagina] GET /api/filtros: {ms:.1f} ms", flush=True)
        return jsonify(payload)
    except Exception as exc:
        print(
            f"[error] GET /api/filtros: {db.mensaje_seguro(exc)}",
            flush=True,
        )
        return jsonify({"error": "No se pudieron obtener los filtros de la base de datos."}), 500


@bp.route("/api/datos")
def datos():
    """Todo lo que el tablero necesita en un solo JSON: indicadores y las 7
    preguntas de negocio, aplicando los filtros opcionales anio y estado."""
    anio_raw = request.args.get("anio")
    estado_raw = request.args.get("estado")
    anio, estado = _sanitizar_filtros(anio_raw, estado_raw)
    inicio_pagina = time.perf_counter()
    clave = ("datos", anio, estado)

    try:
        en_cache = _leer_cache(clave)
        if en_cache is not None:
            ms = (time.perf_counter() - inicio_pagina) * 1000
            print(f"[cache] GET /api/datos anio={anio} estado={estado}: acierto", flush=True)
            print(
                f"[pagina] GET /api/datos anio={anio} estado={estado}: "
                f"{ms:.1f} ms (cache)",
                flush=True,
            )
            return jsonify(en_cache)
        conn = db.get_connection()
        try:
            payload = {
                "filtros_aplicados": {"anio": anio, "estado": estado},
                "indicadores": consultas.indicadores(conn, anio, estado),
                "ventas_por_mes": consultas.ventas_por_mes(conn, anio, estado),
                "categorias": consultas.categorias(conn, anio, estado),
                "estados": consultas.estados(conn, anio, estado),
                "pagos": consultas.pagos(conn, anio, estado),
                "entrega_por_mes": consultas.entrega_por_mes(conn, anio, estado),
                "satisfaccion": consultas.satisfaccion(conn, anio, estado),
                "vendedores": consultas.vendedores(conn, anio, estado),
            }
        finally:
            conn.close()
        _guardar_cache(clave, payload)
        ms = (time.perf_counter() - inicio_pagina) * 1000
        print(f"[pagina] GET /api/datos anio={anio} estado={estado}: {ms:.1f} ms", flush=True)
        return jsonify(payload)
    except Exception as exc:
        print(
            f"[error] GET /api/datos anio={anio} estado={estado}: "
            f"{db.mensaje_seguro(exc)}",
            flush=True,
        )
        return jsonify({"error": "Error al consultar la base de datos de Supabase."}), 500


@bp.route("/salud")
def salud():
    """Responde si la conexion a Supabase funciona. Nunca muestra la cadena de
    conexion ni la contraseña."""
    try:
        conn = db.get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
                cur.fetchone()
        finally:
            conn.close()
        return jsonify({"saludable": True, "mensaje": "Conexion a Supabase correcta."})
    except Exception as exc:
        detalle = db.mensaje_seguro(exc)
        print(f"[error] GET /salud: {detalle}", flush=True)
        return (
            jsonify(
                {
                    "saludable": False,
                    "mensaje": "No se pudo conectar a la base de datos.",
                    "detalle": detalle,
                }
            ),
            500,
        )

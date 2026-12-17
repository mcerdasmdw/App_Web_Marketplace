"""Consultas de negocio del Tablero analítico Olist.

Responsabilidad: una funcion por cada una de las 7 preguntas de negocio sobre
el esquema estrella de Supabase. Cada funcion recibe una conexion abierta ya
posicionada y los parametros ya sanitizados (anio entero o None, estado texto
o None; None significa el filtro "Todos") y devuelve listas/diccionarios listos
para serializar a JSON. Solo consultas SELECT con parametros (%s).

Las consultas leen de las tablas resumen del esquema estrella creadas por
pipeline/06_resumenes_supabase.py, que conservan los conteos distintos de
pedidos y clientes para los filtros del tablero.

Reglas obligatorias (AGENTS.md):
- Ventas = SUM(precio) de hechos_ventas; el flete se muestra aparte.
- Pedidos = COUNT(DISTINCT id_pedido) de hechos_ventas.
- Las preguntas 4, 5 y 6 se calculan por pedido: primero se obtiene la lista
  de id_pedido distintos de hechos_ventas (con los filtros aplicados) y luego
  se une con dim_pedido. Nunca se cuenta un pedido dos veces.
- Entrega tardia y dias de entrega solo sobre pedidos con dias_entrega.
"""
import time as tiempo
from decimal import Decimal
from datetime import date, datetime, time


def _where_resumen(alias, anio, estado):
    """Devuelve (clausula WHERE, parametros) para una tabla resumen con
    columnas anio y estado. None significa el filtro "Todos"."""
    condiciones = []
    parametros = []
    if anio is not None:
        condiciones.append(f"{alias}.anio = %s")
        parametros.append(int(anio))
    if estado is not None:
        condiciones.append(f"{alias}.estado = %s")
        parametros.append(estado)
    where = ("WHERE " + " AND ".join(condiciones)) if condiciones else ""
    return where, parametros


def _registrar_tiempo(etiqueta, inicio):
    """Escribe en la consola el tiempo de una consulta en milisegundos."""
    ms = (tiempo.perf_counter() - inicio) * 1000
    print(f"[consulta] {etiqueta}: {ms:.1f} ms", flush=True)


def _una_fila(conn, sql, parametros=None, etiqueta="consulta"):
    inicio = tiempo.perf_counter()
    with conn.cursor() as cur:
        cur.execute(sql, parametros or ())
        columnas = [desc[0] for desc in cur.description]
        fila = cur.fetchone()
    _registrar_tiempo(etiqueta, inicio)
    if fila is None:
        return {}
    return {nombre: _a_valor_json(valor) for nombre, valor in zip(columnas, fila)}


def _filas(conn, sql, parametros=None, etiqueta="consulta"):
    inicio = tiempo.perf_counter()
    with conn.cursor() as cur:
        cur.execute(sql, parametros or ())
        columnas = [desc[0] for desc in cur.description]
        filas = []
        for fila in cur.fetchall():
            filas.append(
                {nombre: _a_valor_json(valor) for nombre, valor in zip(columnas, fila)}
            )
    _registrar_tiempo(etiqueta, inicio)
    return filas


def _a_valor_json(valor):
    if valor is None:
        return None
    if isinstance(valor, Decimal):
        return float(valor)
    if isinstance(valor, (date, datetime, time)):
        return valor.isoformat()
    return valor


def _numero(valor, decimales=2):
    if valor is None:
        return 0
    return round(float(valor), decimales)


# ---------------------------------------------------------------------------
# Filtros disponibles
# ---------------------------------------------------------------------------

def obtener_anios(conn):
    """Anios disponibles para la compra, ordenados (sin el valor "Todos")."""
    sql = """
        SELECT DISTINCT anio
        FROM estrella.resumen_ventas_mes_estado
        WHERE anio IS NOT NULL
        ORDER BY anio
    """
    return [fila["anio"] for fila in _filas(conn, sql, etiqueta="obtener_anios")]


def obtener_estados(conn):
    """Estados de cliente disponibles, ordenados alfabeticamente (sin "Todos")."""
    sql = """
        SELECT DISTINCT estado
        FROM estrella.resumen_clientes
        WHERE estado IS NOT NULL
        ORDER BY estado
    """
    return [fila["estado"] for fila in _filas(conn, sql, etiqueta="obtener_estados")]


# ---------------------------------------------------------------------------
# Indicadores globales
# ---------------------------------------------------------------------------

def indicadores(conn, anio, estado):
    """Indicadores globales del tablero (ventas, flete, pedidos, ticket,
    clientes, calificacion promedio y porcentaje de entrega tardia)."""
    where_v, params_v = _where_resumen("r", anio, estado)
    where_s, params_s = _where_resumen("rs", anio, estado)
    where_e, params_e = _where_resumen("re", anio, estado)

    sql = f"""
        SELECT
            v.ventas AS ventas,
            v.flete AS flete,
            v.pedidos AS pedidos,
            c.clientes AS clientes,
            s.calificacion_promedio AS calificacion_promedio,
            e.pedidos_con_dias AS pedidos_con_dias,
            e.pedidos_tardios AS pedidos_tardios
        FROM (
            SELECT
                COALESCE(SUM(r.ventas), 0)::numeric AS ventas,
                COALESCE(SUM(r.flete), 0)::numeric AS flete,
                COALESCE(SUM(r.pedidos), 0)::bigint AS pedidos
            FROM estrella.resumen_ventas_mes_estado r
            {where_v}
        ) v
        CROSS JOIN (
            SELECT COALESCE(MAX(rc.clientes), 0)::bigint AS clientes
            FROM estrella.resumen_clientes rc
            WHERE rc.anio IS NOT DISTINCT FROM %s
              AND rc.estado IS NOT DISTINCT FROM %s
        ) c
        CROSS JOIN (
            SELECT
                SUM(rs.calificacion::numeric * rs.pedidos)
                    / NULLIF(SUM(rs.pedidos), 0) AS calificacion_promedio
            FROM estrella.resumen_satisfaccion_anio_estado rs
            {where_s}
        ) s
        CROSS JOIN (
            SELECT
                COALESCE(SUM(re.pedidos_con_dias), 0)::bigint AS pedidos_con_dias,
                COALESCE(SUM(re.pedidos_tardios), 0)::bigint AS pedidos_tardios
            FROM estrella.resumen_entrega_mes_estado re
            {where_e}
        ) e
    """
    parametros = (
        params_v + [anio, estado] + params_s + params_e
    )
    fila = _una_fila(conn, sql, parametros, etiqueta="indicadores")
    ventas = _numero(fila.get("ventas"))
    flete = _numero(fila.get("flete"))
    pedidos = int(fila.get("pedidos") or 0)
    clientes = int(fila.get("clientes") or 0)
    ticket = round(ventas / pedidos, 2) if pedidos else 0
    calificacion_promedio = _numero(fila.get("calificacion_promedio"))
    con_dias = int(fila.get("pedidos_con_dias") or 0)
    tardios = int(fila.get("pedidos_tardios") or 0)
    porcentaje_tardia = round(tardios / con_dias * 100, 2) if con_dias else 0

    return {
        "ventas": ventas,
        "flete": flete,
        "pedidos": pedidos,
        "ticket_promedio": ticket,
        "clientes": clientes,
        "calificacion_promedio": calificacion_promedio,
        "porcentaje_entrega_tardia": porcentaje_tardia,
    }


# ---------------------------------------------------------------------------
# Pregunta 1: ventas mes a mes
# ---------------------------------------------------------------------------

def ventas_por_mes(conn, anio, estado):
    """Evolucion de las ventas mes a mes (agrupacion por ano-mes de fecha_compra)."""
    where, params = _where_resumen("r", anio, estado)
    sql = f"""
        SELECT
            r.mes AS mes,
            SUM(r.ventas) AS ventas,
            SUM(r.pedidos)::bigint AS pedidos
        FROM estrella.resumen_ventas_mes_estado r
        {where}
        GROUP BY r.mes
        ORDER BY r.mes
    """
    filas = _filas(conn, sql, params, etiqueta="ventas_por_mes")
    return [
        {
            "mes": f["mes"],
            "ventas": _numero(f.get("ventas")),
            "pedidos": int(f.get("pedidos") or 0),
        }
        for f in filas
    ]


# ---------------------------------------------------------------------------
# Pregunta 2: concentracion de ventas por categoria (Pareto, top 10)
# ---------------------------------------------------------------------------

def categorias(conn, anio, estado):
    """Top 10 categorias por ventas con porcentaje acumulado (Pareto)."""
    where, params = _where_resumen("r", anio, estado)
    sql = f"""
        SELECT
            r.categoria AS categoria,
            SUM(r.ventas) AS ventas
        FROM estrella.resumen_categorias_anio_estado r
        {where}
        GROUP BY r.categoria
        ORDER BY ventas DESC
    """
    todas = _filas(conn, sql, params, etiqueta="categorias")
    total = sum(f.get("ventas") or 0 for f in todas)
    acumulado = 0
    resultado = []
    for f in todas[:10]:
        acumulado += f.get("ventas") or 0
        porcentaje_acumulado = round(acumulado / total * 100, 2) if total else 0
        resultado.append(
            {
                "categoria": f.get("categoria"),
                "ventas": _numero(f.get("ventas")),
                "porcentaje_acumulado": porcentaje_acumulado,
            }
        )
    return resultado


# ---------------------------------------------------------------------------
# Pregunta 3: estados de Brasil con clientes (top 10)
# ---------------------------------------------------------------------------

def estados(conn, anio, estado):
    """Top 10 estados de cliente por ventas, con cantidad de clientes."""
    where_v, params_v = _where_resumen("r", anio, estado)
    if where_v:
        where_v += " AND r.estado IS NOT NULL"
    else:
        where_v = "WHERE r.estado IS NOT NULL"
    sql = f"""
        SELECT
            v.estado AS estado,
            c.clientes AS clientes,
            v.ventas AS ventas
        FROM (
            SELECT
                r.estado AS estado,
                SUM(r.ventas) AS ventas
            FROM estrella.resumen_ventas_mes_estado r
            {where_v}
            GROUP BY r.estado
        ) v
        JOIN (
            SELECT rc.estado AS estado, rc.clientes AS clientes
            FROM estrella.resumen_clientes rc
            WHERE rc.anio IS NOT DISTINCT FROM %s
              AND rc.estado IS NOT NULL
              AND (%s IS NULL OR rc.estado = %s)
        ) c ON c.estado = v.estado
        ORDER BY v.ventas DESC
        LIMIT 10
    """
    parametros = params_v + [anio, estado, estado]
    filas = _filas(conn, sql, parametros, etiqueta="estados")
    return [
        {
            "estado": f.get("estado"),
            "clientes": int(f.get("clientes") or 0),
            "ventas": _numero(f.get("ventas")),
        }
        for f in filas
    ]


# ---------------------------------------------------------------------------
# Pregunta 4: como pagan los clientes (por pedido, sin duplicar)
# ---------------------------------------------------------------------------

def pagos(conn, anio, estado):
    """Porcentaje de pedidos por tipo de pago (calculado por pedido)."""
    where_p, params_p = _where_resumen("r", anio, estado)
    where_v, params_v = _where_resumen("v", anio, estado)
    sql = f"""
        SELECT
            p.tipo AS tipo,
            p.pedidos_tipo AS pedidos_tipo,
            t.total_pedidos AS total_pedidos
        FROM (
            SELECT
                r.tipo AS tipo,
                SUM(r.pedidos)::bigint AS pedidos_tipo
            FROM estrella.resumen_pagos_anio_estado r
            {where_p}
            GROUP BY r.tipo
        ) p
        CROSS JOIN (
            SELECT COALESCE(SUM(v.pedidos), 0)::bigint AS total_pedidos
            FROM estrella.resumen_ventas_mes_estado v
            {where_v}
        ) t
        ORDER BY p.pedidos_tipo DESC
    """
    filas = _filas(conn, sql, params_p + params_v, etiqueta="pagos")
    resultado = []
    for f in filas:
        total_pedidos = int(f.get("total_pedidos") or 0)
        pedidos_tipo = int(f.get("pedidos_tipo") or 0)
        resultado.append(
            {
                "tipo": f.get("tipo"),
                "porcentaje_pedidos": round(
                    pedidos_tipo / total_pedidos * 100, 2
                )
                if total_pedidos
                else 0,
            }
        )
    return resultado


# ---------------------------------------------------------------------------
# Pregunta 5: entregas a tiempo (por pedido, solo con dias_entrega)
# ---------------------------------------------------------------------------

def entrega_por_mes(conn, anio, estado):
    """Dias promedio de entrega y porcentaje de entregas tardias por mes."""
    where, params = _where_resumen("r", anio, estado)
    sql = f"""
        SELECT
            r.mes AS mes,
            SUM(r.dias_suma)::numeric
                / NULLIF(SUM(r.pedidos_con_dias), 0) AS dias_promedio,
            SUM(r.pedidos_con_dias)::bigint AS pedidos_con_dias,
            SUM(r.pedidos_tardios)::bigint AS pedidos_tardios
        FROM estrella.resumen_entrega_mes_estado r
        {where}
        GROUP BY r.mes
        ORDER BY r.mes
    """
    filas = _filas(conn, sql, params, etiqueta="entrega_por_mes")
    return [
        {
            "mes": f.get("mes"),
            "dias_promedio": _numero(f.get("dias_promedio")),
            "porcentaje_tardio": round(
                int(f.get("pedidos_tardios") or 0)
                / int(f.get("pedidos_con_dias") or 1)
                * 100,
                2,
            )
            if int(f.get("pedidos_con_dias") or 0)
            else 0,
        }
        for f in filas
    ]


# ---------------------------------------------------------------------------
# Pregunta 6: satisfaccion y peso de la entrega tardia
# ---------------------------------------------------------------------------

def satisfaccion(conn, anio, estado):
    """Distribucion de calificaciones (1-5) y promedio segun entrega a tiempo
    vs tardia, calculado por pedido."""
    where, params = _where_resumen("r", anio, estado)
    sql = f"""
        WITH base AS (
            SELECT
                r.calificacion AS calificacion,
                r.entrega_tardia AS entrega_tardia,
                SUM(r.pedidos)::bigint AS pedidos
            FROM estrella.resumen_satisfaccion_anio_estado r
            {where}
            GROUP BY r.calificacion, r.entrega_tardia
        )
        SELECT
            calificacion,
            pedidos,
            SUM(
                CASE WHEN entrega_tardia IS FALSE
                     THEN calificacion::numeric * pedidos ELSE 0 END
            ) OVER ()
                / NULLIF(
                    SUM(
                        CASE WHEN entrega_tardia IS FALSE THEN pedidos ELSE 0 END
                    ) OVER (),
                    0
                ) AS promedio_a_tiempo,
            SUM(
                CASE WHEN entrega_tardia IS TRUE
                     THEN calificacion::numeric * pedidos ELSE 0 END
            ) OVER ()
                / NULLIF(
                    SUM(
                        CASE WHEN entrega_tardia IS TRUE THEN pedidos ELSE 0 END
                    ) OVER (),
                    0
                ) AS promedio_tardia
        FROM base
        ORDER BY calificacion, entrega_tardia
    """
    filas = _filas(conn, sql, params, etiqueta="satisfaccion")
    distribucion = {}
    promedio_a_tiempo = None
    promedio_tardia = None
    for f in filas:
        calificacion = str(f.get("calificacion"))
        distribucion[calificacion] = (
            distribucion.get(calificacion, 0) + int(f.get("pedidos") or 0)
        )
        if promedio_a_tiempo is None:
            promedio_a_tiempo = f.get("promedio_a_tiempo")
        if promedio_tardia is None:
            promedio_tardia = f.get("promedio_tardia")
    return {
        "distribucion": distribucion,
        "promedio_a_tiempo": _numero(promedio_a_tiempo),
        "promedio_tardia": _numero(promedio_tardia),
    }


# ---------------------------------------------------------------------------
# Pregunta 7: vendedores que mas venden (top 10)
# ---------------------------------------------------------------------------

def vendedores(conn, anio, estado):
    """Top 10 vendedores por ventas, con ciudad, estado y pedidos."""
    where, params = _where_resumen("r", anio, estado)
    sql = f"""
        SELECT
            dv.id_vendedor AS id_vendedor,
            dv.ciudad AS ciudad,
            dv.estado AS estado,
            SUM(r.ventas) AS ventas,
            SUM(r.pedidos)::bigint AS pedidos
        FROM estrella.resumen_vendedores_anio_estado r
        JOIN estrella.dim_vendedor dv ON dv.id_vendedor = r.id_vendedor
        {where}
        GROUP BY dv.id_vendedor, dv.ciudad, dv.estado
        ORDER BY ventas DESC
        LIMIT 10
    """
    filas = _filas(conn, sql, params, etiqueta="vendedores")
    return [
        {
            "id_vendedor": f.get("id_vendedor"),
            "ciudad": f.get("ciudad"),
            "estado": f.get("estado"),
            "ventas": _numero(f.get("ventas")),
            "pedidos": int(f.get("pedidos") or 0),
        }
        for f in filas
    ]

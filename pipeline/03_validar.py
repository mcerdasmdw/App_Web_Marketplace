"""03_validar.py - Valida 8 reglas de negocio sobre el esquema limpio.

Lee de crudo y limpio (nunca modifica ninguna tabla). Para cada regla determina
si termina APROBADA o FALLIDA, con la cifra que lo demuestra. Si una regla
falla, indica cuantas filas la incumplen y muestra 5 ejemplos. Escribe
reportes/reporte_validacion.md. Se puede volver a ejecutar sin fallar.
"""

from pathlib import Path
import time

import duckdb

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DB_PATH = PROJECT_ROOT / "olist.duckdb"
REPORTES = PROJECT_ROOT / "reportes"
REPORTES.mkdir(exist_ok=True)

RESULTADOS = []  # (numero, nombre, veredicto, cifra, detalle, ejemplos_md)


def mismo_numero(a, b) -> bool:
    return a == b


def mismo_decimal(a, b) -> bool:
    from decimal import Decimal

    try:
        return Decimal(str(a)) == Decimal(str(b))
    except Exception:
        return str(a) == str(b)


def ejecutar(con, sql):
    return con.execute(sql).fetchall()


def ejemplos(con, sql, limite=5):
    filas = ejecutar(con, sql)
    cols = [d[0] for d in con.description]
    lineas = []
    for f in filas[:limite]:
        valores = ", ".join(f"{c}={v!r}" for c, v in zip(cols, f))
        lineas.append(f"    - {valores}")
    return "\n".join(lineas) if lineas else "(ninguna)"


def regla(con, numero, nombre, condicion_ok, cifra, detalle, sql_ejemplos=""):
    veredicto = "APROBADA" if condicion_ok else "FALLIDA"
    ej = ""
    if not condicion_ok and sql_ejemplos:
        ej = "\nEjemplos (hasta 5):\n" + ejemplos(con, sql_ejemplos)
    RESULTADOS.append(
        (numero, nombre, veredicto, cifra, detalle + ej, sql_ejemplos)
    )
    return veredicto


def main() -> None:
    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        t0 = time.perf_counter()

        # ---------- Regla 1 ----------
        n_limpio_pedidos = con.execute("SELECT COUNT(*) FROM limpio.pedidos").fetchone()[0]
        n_crudo_pedidos = con.execute("SELECT COUNT(*) FROM crudo.pedidos").fetchone()[0]
        n_pedidos_rep = con.execute("""
            SELECT COUNT(*) FROM (
                SELECT id_pedido FROM limpio.pedidos
                GROUP BY id_pedido HAVING COUNT(*) > 1
            )
        """).fetchone()[0]
        ok1 = n_limpio_pedidos == n_crudo_pedidos and n_pedidos_rep == 0
        cifra1 = (f"limpio.pedidos={n_limpio_pedidos:,} == crudo.pedidos={n_crudo_pedidos:,}; "
                  f"id_pedido repetidos={n_pedidos_rep}")
        regla(con, 1, "limpio.pedidos tiene las mismas filas que crudo.pedidos y id_pedido no se repite",
              ok1, cifra1,
              f"Filas limpio={n_limpio_pedidos:,}, filas crudo={n_crudo_pedidos:,}, repetidos={n_pedidos_rep}.",
              """SELECT id_pedido, COUNT(*) AS n_repeticiones
                 FROM limpio.pedidos
                 GROUP BY id_pedido
                 HAVING COUNT(*) > 1
                 LIMIT 5""")

        # ---------- Regla 2 ----------
        n_limpio_items = con.execute("SELECT COUNT(*) FROM limpio.items").fetchone()[0]
        n_crudo_items = con.execute("SELECT COUNT(*) FROM crudo.items").fetchone()[0]
        ok2 = n_limpio_items == n_crudo_items
        cifra2 = f"limpio.items={n_limpio_items:,} == crudo.items={n_crudo_items:,}"
        regla(con, 2, "limpio.items tiene las mismas filas que crudo.items",
              ok2, cifra2,
              f"Filas limpio={n_limpio_items:,}, filas crudo={n_crudo_items:,}.")

        # ---------- Regla 3 ----------
        s_precio_l, s_flete_l = con.execute("""
            SELECT SUM(precio), SUM(flete) FROM limpio.items
        """).fetchone()
        s_precio_c, s_flete_c = con.execute("""
            SELECT SUM(CAST(price AS DECIMAL(12,2))), SUM(CAST(freight_value AS DECIMAL(12,2)))
            FROM crudo.items
        """).fetchone()
        ok3 = mismo_decimal(s_precio_l, s_precio_c) and mismo_decimal(s_flete_l, s_flete_c)
        cifra3 = (f"precio: limpio={s_precio_l:,} vs crudo={s_precio_c:,} | "
                  f"flete: limpio={s_flete_l:,} vs crudo={s_flete_c:,}")
        regla(con, 3, "Suma de precio y suma de flete en limpio.items iguales a crudo.items",
              ok3, cifra3,
              f"limpio.items: precio={s_precio_l:,.2f}, flete={s_flete_l:,.2f}; "
              f"crudo.items: price={s_precio_c:,.2f}, freight_value={s_flete_c:,.2f}.")

        # ---------- Regla 4 ----------
        s_total_l = con.execute("SELECT SUM(total_pagado) FROM limpio.pagos").fetchone()[0]
        s_pago_c = con.execute("SELECT SUM(CAST(payment_value AS DECIMAL(12,2))) FROM crudo.pagos").fetchone()[0]
        ok4 = mismo_decimal(s_total_l, s_pago_c)
        cifra4 = f"total_pagado limpio.pagos={s_total_l:,} == payment_value crudo.pagos={s_pago_c:,}"
        regla(con, 4, "Suma de total_pagado en limpio.pagos igual a suma de payment_value en crudo.pagos",
              ok4, cifra4,
              f"limpio.pagos: total_pagado={s_total_l:,.2f}; crudo.pagos: payment_value={s_pago_c:,.2f}.")

        # ---------- Regla 5 ----------
        n_rep_resenas = con.execute("""
            SELECT COUNT(*) FROM (
                SELECT id_pedido FROM limpio.resenas
                GROUP BY id_pedido HAVING COUNT(*) > 1
            )
        """).fetchone()[0]
        n_rep_pagos = con.execute("""
            SELECT COUNT(*) FROM (
                SELECT id_pedido FROM limpio.pagos
                GROUP BY id_pedido HAVING COUNT(*) > 1
            )
        """).fetchone()[0]
        ok5 = n_rep_resenas == 0 and n_rep_pagos == 0
        cifra5 = f"resenas id_pedido repetidos={n_rep_resenas}; pagos id_pedido repetidos={n_rep_pagos}"
        regla(con, 5, "En limpio.resenas y en limpio.pagos, id_pedido no se repite",
              ok5, cifra5,
              f"limpio.resenas repetidos={n_rep_resenas}, limpio.pagos repetidos={n_rep_pagos}.",
              """SELECT id_pedido, COUNT(*) AS n FROM limpio.resenas
                 GROUP BY id_pedido HAVING COUNT(*) > 1 LIMIT 5;
                 SELECT id_pedido, COUNT(*) AS n FROM limpio.pagos
                 GROUP BY id_pedido HAVING COUNT(*) > 1 LIMIT 5""")

        # ---------- Regla 6 ----------
        n_cal_mal = con.execute("""
            SELECT COUNT(*) FROM limpio.resenas
            WHERE calificacion < 1 OR calificacion > 5
        """).fetchone()[0]
        n_precio_neg = con.execute("SELECT COUNT(*) FROM limpio.items WHERE precio < 0").fetchone()[0]
        n_flete_neg = con.execute("SELECT COUNT(*) FROM limpio.items WHERE flete < 0").fetchone()[0]
        ok6 = n_cal_mal == 0 and n_precio_neg == 0 and n_flete_neg == 0
        cifra6 = (f"calificaciones fuera de [1,5]={n_cal_mal}; "
                  f"precios negativos={n_precio_neg}; fletes negativos={n_flete_neg}")
        regla(con, 6, "Todas las calificaciones entre 1 y 5, y no hay precios ni fletes negativos",
              ok6, cifra6,
              f"calificaciones invalidas={n_cal_mal}, precios<0={n_precio_neg}, fletes<0={n_flete_neg}.",
              """SELECT id_pedido, calificacion FROM limpio.resenas
                 WHERE calificacion < 1 OR calificacion > 5 LIMIT 5;
                 SELECT id_pedido, id_item, precio FROM limpio.items WHERE precio < 0 LIMIT 5;
                 SELECT id_pedido, id_item, flete FROM limpio.items WHERE flete < 0 LIMIT 5""")

        # ---------- Regla 7 ----------
        n_entrega_antes = con.execute("""
            SELECT COUNT(*) FROM limpio.pedidos
            WHERE fecha_entrega IS NOT NULL AND fecha_compra IS NOT NULL
              AND fecha_entrega < fecha_compra
        """).fetchone()[0]
        ok7 = n_entrega_antes == 0
        cifra7 = f"pedidos con fecha_entrega < fecha_compra={n_entrega_antes}"
        regla(con, 7, "Ningun pedido tiene fecha_entrega anterior a fecha_compra",
              ok7, cifra7,
              f"pedidos con entrega antes de compra={n_entrega_antes}.",
              """SELECT id_pedido, fecha_compra, fecha_entrega FROM limpio.pedidos
                 WHERE fecha_entrega IS NOT NULL AND fecha_compra IS NOT NULL
                   AND fecha_entrega < fecha_compra
                 LIMIT 5""")

        # ---------- Regla 8 ----------
        n_sin_pedido = con.execute("""
            SELECT COUNT(*) FROM limpio.items i
            LEFT JOIN limpio.pedidos p ON i.id_pedido = p.id_pedido
            WHERE p.id_pedido IS NULL
        """).fetchone()[0]
        n_sin_producto = con.execute("""
            SELECT COUNT(*) FROM limpio.items i
            LEFT JOIN limpio.productos pr ON i.id_producto = pr.id_producto
            WHERE pr.id_producto IS NULL
        """).fetchone()[0]
        n_sin_vendedor = con.execute("""
            SELECT COUNT(*) FROM limpio.items i
            LEFT JOIN limpio.vendedores v ON i.id_vendedor = v.id_vendedor
            WHERE v.id_vendedor IS NULL
        """).fetchone()[0]
        ok8 = n_sin_pedido == 0 and n_sin_producto == 0 and n_sin_vendedor == 0
        cifra8 = (f"items sin pedido={n_sin_pedido}; sin producto={n_sin_producto}; "
                  f"sin vendedor={n_sin_vendedor}")
        regla(con, 8, "Todo item encuentra su pedido en limpio.pedidos, su producto en limpio.productos y su vendedor en limpio.vendedores",
              ok8, cifra8,
              f"items huérfanos -> pedido={n_sin_pedido}, producto={n_sin_producto}, vendedor={n_sin_vendedor}.",
              """SELECT i.id_pedido, i.id_item, i.id_producto, i.id_vendedor
                 FROM limpio.items i
                 LEFT JOIN limpio.pedidos p ON i.id_pedido = p.id_pedido
                 WHERE p.id_pedido IS NULL LIMIT 5;
                 SELECT i.id_pedido, i.id_item, i.id_producto FROM limpio.items i
                 LEFT JOIN limpio.productos pr ON i.id_producto = pr.id_producto
                 WHERE pr.id_producto IS NULL LIMIT 5;
                 SELECT i.id_pedido, i.id_item, i.id_vendedor FROM limpio.items i
                 LEFT JOIN limpio.vendedores v ON i.id_vendedor = v.id_vendedor
                 WHERE v.id_vendedor IS NULL LIMIT 5""")

        duracion = time.perf_counter() - t0

        # ---------- Reporte ----------
        lineas = [
            "# Reporte de validacion",
            "",
            f"Fecha: 2026-12-02.  Base de datos: `olist.duckdb`.",
            "Esquemas leidos: `crudo` y `limpio`. Ninguna tabla fue modificada.",
            f"Tiempo de ejecucion: {duracion:.2f} segundos.",
            "",
            "| # | Regla | Veredicto | Cifra |",
            "|---|-------|-----------|-------|",
        ]
        for numero, nombre, veredicto, cifra, _detalle, _ej in RESULTADOS:
            v_emoji = ":white_check_mark:" if veredicto == "APROBADA" else ":x:"
            lineas.append(f"| {numero} | {nombre} | {veredicto} {v_emoji} | {cifra} |")
        lineas.append("")

        # Detalle por regla
        for numero, nombre, veredicto, _cifra, detalle, _sql in RESULTADOS:
            lineas.append(f"## Regla {numero}: {nombre}")
            lineas.append("")
            lineas.append(f"**Veredicto:** {veredicto}")
            lineas.append("")
            lineas.append(f"**Cifra / detalle:** {detalle.split(chr(10))[0]}")
            lineas.append("")

        # Sumas de las reglas 3 y 4
        lineas.append("## Sumas de las reglas 3 y 4")
        lineas.append("")
        lineas.append("| Concepto | limpio | crudo |")
        lineas.append("|----------|--------|-------|")
        lineas.append(f"| Suma de precio (items) | {s_precio_l:,.2f} | {s_precio_c:,.2f} |")
        lineas.append(f"| Suma de flete (items) | {s_flete_l:,.2f} | {s_flete_c:,.2f} |")
        lineas.append(f"| Suma de total_pagado / payment_value (pagos) | {s_total_l:,.2f} | {s_pago_c:,.2f} |")
        lineas.append("")

        todas_ok = all(r[2] == "APROBADA" for r in RESULTADOS)
        lineas.append("## Conclusión")
        lineas.append("")
        if todas_ok:
            lineas.append("Todas las reglas de negocio estan APROBADAS. El esquema limpio puede usarse como fuente del modelado (entrega 4).")
        else:
            lineas.append("Algunas reglas quedaron FALLIDAS. Revisar los detalles y ejemplos anteriores antes de continuar.")
        lineas.append("")
        lineas.append("Nota: este reporte solo valida; no corrige ni modifica datos.")

        (REPORTES / "reporte_validacion.md").write_text("\n".join(lineas), encoding="utf-8")
        print(f"\nReporte escrito: {REPORTES / 'reporte_validacion.md'}")
        print(f"\n{'#':>2} | {'Veredicto':<10} | Regla")
        print("-" * 80)
        for numero, nombre, veredicto, cifra, _detalle, _sql in RESULTADOS:
            print(f"{numero:>2} | {veredicto:<10} | {cifra}")
        print(f"\nResultado global: {'TODAS APROBADAS' if todas_ok else 'ALGUNAS FALLIDAS'}")

    finally:
        con.close()


if __name__ == "__main__":
    main()

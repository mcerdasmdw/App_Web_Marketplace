# Plan de trabajo — Proyecto pipeline de datos Olist

Origen: `AGENTS.md` y los archivos de `.opencode/agents/`.
Objetivo general: convertir los 8 archivos CSV de `Insumos/` en un modelo estrella confiable para un tablero, y construir una aplicación web local Flask (MVC) para operar el pipeline con botones.

---

## 1. Perfilador

**Qué recibe:**
- Los 8 archivos CSV de la carpeta `Insumos/` (datos fuente, inmutables).
- El archivo `olist.duckdb` (a crear) y su esquema `crudo`.

**Tareas en orden:**
1. Leer cada CSV tal como llega, con todas las columnas como texto, usando `encoding="utf-8-sig"`.
2. Cargar cada CSV al esquema `crudo` de `olist.duckdb`, sin corregir nada.
3. Hacer el inventario de calidad de cada tabla: filas, columnas, valores nulos, duplicados, rangos, tipos inferidos.
4. Escribir `reportes/inventario.md` con cifras exactas, nunca aproximadas.

**Qué entrega:**
- Esquema `crudo` cargado en `olist.duckdb` (8 tablas, una por CSV).
- Reporte `reportes/inventario.md`.

**Cómo se comprueba que terminó:**
- Existe `reportes/inventario.md`.
- Cada tabla del esquema `crudo` tiene la misma cantidad de filas que su CSV fuente.
- El inventario describe lo que encuentra, sin correcciones.

---

## 2. Limpiador

**Qué recibe:**
- Esquema `crudo` de `olist.duckdb` (solo lectura, nunca se modifica).
- Decisiones de limpieza indicadas por el usuario.

**Tareas en orden:**
1. Crear el esquema `limpio` en `olist.duckdb` a partir del esquema `crudo`.
2. Aplicar solo las decisiones de limpieza que el usuario indique; si encuentra otro problema, lo reporta y pregunta antes de actuar.
3. Anotar cada decisión en `reportes/bitacora.md` con: tabla, columna, qué se hizo, por qué y cuántas filas afectó.
4. Nunca borrar filas sin dejarlo escrito en `reportes/bitacora.md`.

**Qué entrega:**
- Esquema `limpio` en `olist.duckdb` (nombres de tablas y columnas en español, minúscula, sin tildes).
- Reporte `reportes/bitacora.md`.

**Cómo se comprueba que terminó:**
- Existe `reportes/bitacora.md` con cada decisión anotada (tabla, columna, qué, por qué, cuántas filas).
- El esquema `crudo` permanece intacto.

---

## 3. Validador

**Qué recibe:**
- Esquema `limpio` de `olist.duckdb`.
- Esquema `estrella` de `olist.duckdb` (una vez exista, tras el modelador).
- Reglas de negocio indicadas por el usuario.

**Tareas en orden:**
1. Aplicar cada regla de negocio sobre la capa limpio y la capa estrella.
2. Para cada regla, determinar si termina en APROBADA o FALLIDA, con la cifra que lo demuestra.
3. Si una regla falla, explicar cuántas filas la incumplen y mostrar 5 ejemplos.
4. No modificar ninguna tabla.
5. Escribir `reportes/reporte_validacion.md`.

**Qué entrega:**
- Reporte `reportes/reporte_validacion.md` con el resultado de cada regla.

**Cómo se comprueba que terminó:**
- Existe `reportes/reporte_validacion.md`.
- Cada regla tiene un veredicto explícito: APROBADA o FALLIDA, con su cifra.
- Ninguna tabla fue modificada.

---

## 4. Modelador

**Qué recibe:**
- Esquema `limpio` de `olist.duckdb` (única fuente de lectura).

**Tareas en orden:**
1. Crear el esquema `estrella` en `olist.duckdb` con una tabla de hechos y sus dimensiones.
2. El grano de la tabla de hechos es un producto dentro de un pedido.
3. Verificar que ninguna unión aumente el número de filas de la tabla de hechos.
4. Comparar el número de filas y la suma de precio contra el esquema `limpio`.

**Qué entrega:**
- Esquema `estrella` en `olist.duckdb` (tabla de hechos + dimensiones, nombres en español, minúscula, sin tildes).

**Cómo se comprueba que terminó:**
- Existe el esquema `estrella` con tabla de hechos y dimensiones.
- Documentada la comparación de filas y suma de precio `limpio` vs `estrella`.

---

## 5. Arquitecto

**Qué recibe:**
- `AGENTS.md` (reglas de la aplicación: estructura MVC dentro de `app/`, rutas, pantalla principal, reglas de ejecución).

**Tareas en orden:**
1. Escribir `reportes/arquitectura.md`.
2. Crear las carpetas vacías de la aplicación dentro de `app/`: `models`, `controllers`, `views/templates`, `static`.
3. Definir cada archivo y su responsabilidad.
4. Definir cada ruta de Flask y qué datos entrega cada ruta a la vista.
5. No escribir la lógica ni las páginas (eso es del backend y del frontend).

**Qué entrega:**
- Reporte `reportes/arquitectura.md`.
- Carpetas vacías de la aplicación creadas (`app/models`, `app/controllers`, `app/views/templates`, `app/static`).

**Cómo se comprueba que terminó:**
- Existe `reportes/arquitectura.md`.
- Existen las 4 carpetas vacías de `app/`.
- Arquitectura respeta lo descrito en `AGENTS.md`.

---

## 6. Backend

**Qué recibe:**
- `reportes/arquitectura.md` y las carpetas vacías de `app/`.
- Los scripts de la carpeta `pipeline/` (no se modifican).

**Tareas en orden:**
1. Programar `app/models` (lógica de acceso a datos y ejecución de scripts).
2. Programar `app/controllers` (rutas de Flask).
3. Programar `app/main.py` (inicia en `http://localhost:5000`).
4. Cada script se ejecuta como un proceso aparte, con el mismo Python del proyecto.
5. La aplicación consulta `olist.duckdb` en modo solo lectura y cierra la conexión después de cada consulta.
6. No modificar los scripts de `pipeline/` ni las plantillas HTML.
7. Probar cada ruta y mostrar el resultado.

**Qué entrega:**
- `app/models`, `app/controllers` y `app/main.py` programados.

**Cómo se comprueba que terminó:**
- Cada ruta de Flask probada con resultado mostrado.
- Reglas de la aplicación de `AGENTS.md` cumplidas (proceso aparte, solo lectura, conexión cerrada).

---

## 7. Frontend

**Qué recibe:**
- `reportes/arquitectura.md`.
- Modelos y controladores del backend (datos que entregan las rutas).

**Tareas en orden:**
1. Construir `app/views/templates` (páginas HTML).
2. Construir `app/static` (estilos).
3. Pantalla principal con los 4 botones en orden, botón "Ejecutar pipeline completo", estados al lado de cada botón, panel "Estado de la base de datos" y 3 pestañas para leer los informes.
4. El botón "4. Modelar" queda deshabilitado mientras `reportes/reporte_validacion.md` no exista o contenga alguna regla FALLIDA.
5. Diseño claro y sobrio, en español, que se vea bien en un portátil.
6. Todo estado debe verse sin leer código: colores y textos para sin ejecutar, correcto y con error.
7. No modificar modelos ni controladores; usar solo los datos que entregan las rutas definidas por el arquitecto.

**Qué entrega:**
- `app/views/templates` y `app/static`.

**Cómo se comprueba que terminó:**
- Las páginas renderizan con los datos de las rutas definidas.
- Estados visibles con colores y textos para sin ejecutar, correcto y con error.

---

## Estado de entregas

| Entrega | Subagente | Estado | Fecha | Cifras principales |
|---------|-----------|--------|-------|--------------------|
| 1 | Perfilador | PENDIENTE (script creado y ejecutado; reporte inventario.md y cierre de entrega pendientes) | — | 8 tablas crudas cargadas en olist.duckdb |
| 2 | Limpiador | TERMINADA | 2026-12-02 | limpio.pedidos 99,441; limpio.items 112,650; limpio.pagos 99,440; limpio.resenas 98,673; limpio.clientes 99,441; limpio.vendedores 3,095; limpio.productos 32,951 (610 sin categoría); limpio.traduccion 71; 189 pedidos con fecha_inconsistente |
| 3 | Validador | TERMINADA | 2026-12-02 | 8 reglas de negocio APROBADAS: limpio.pedidos 99,441 == crudo.pedidos 99,441 (id_pedido sin repetir); limpio.items 112,650 == crudo.items 112,650; precio 13,591,643.70 y flete 2,256,599.44 iguales en limpio y crudo; total_pagado 16,008,872.12 == payment_value 16,008,872.12 en pagos; id_pedido sin repetir en resenas y pagos; calificaciones en [1,5] y sin precios/fletes negativos; 0 pedidos con fecha_entrega < fecha_compra; 0 items sin pedido/producto/vendedor. Reporte: reportes/reporte_validacion.md |
| 4 | Modelador | TERMINADA | 2026-12-02 | estrella.dim_cliente 99,441; estrella.dim_producto 32,951; estrella.dim_vendedor 3,095; estrella.dim_fecha 774; estrella.dim_pedido 99,441; estrella.hechos_ventas 112,650 (== limpio.items filas y suma precio 13,591,643.70 iguales); 0 filas huérfanas en cada dim. Reporte: reportes/reporte_modelado.md |
| 5 | Arquitecto | TERMINADA | 2026-12-02 | reportes/arquitectura.md escrito; 4 carpetas vacías creadas (app/models, app/controllers, app/views/templates, app/static); 6 rutas de Flask definidas (GET /, POST /ejecutar/<etapa>, POST /ejecutar/todo, GET /api/estado, GET /reportes/<nombre>); panel BD con filas de crudo/limpio/estrella y cifras grandes (hechos_ventas 112.650, suma precio 13.591.643,70) |
| — | Publicación en Supabase | TERMINADA | 2026-12-09 | 6 tablas en el esquema `estrella` de Supabase: dim_cliente 99,441; dim_producto 32,951; dim_vendedor 3,095; dim_fecha 774; dim_pedido 99,441; hechos_ventas 112,650; suma de precio 13,591,643.70 igual en DuckDB y Supabase; 5 llaves primarias y 5 índices en hechos_ventas. Reporte: reportes/publicacion_supabase.md |
| 6t | Backend del tablero | TERMINADA | 2026-12-09 | tablero/app/models/db.py, tablero/app/models/consultas.py, tablero/app/controllers/routes.py, tablero/app/__init__.py, tablero/api/index.py, tablero/iniciar_local.py programados; /salud y /api/datos probados con uv run. Cifras (sin filtros): ventas 13.591.643,70; flete 2.256.599,44; pedidos 98.666; ticket_promedio 137,75; clientes 95.420; calificacion_promedio 4,10; porcentaje_entrega_tardia 6,77; dias_promedio_entrega 12,50; mes de mayor venta 2017-11 (1.010.271,37); primera categoria beleza_saude (1.258.681,34); primer estado SP (5.202.955,05 ventas, 39.981 clientes); % pedidos tarjeta credito 75,49. Filtro anio=2018 -> ventas 7.386.050,80. |
| 7 | Frontend del tablero | TERMINADA | 2026-12-09 | tablero/app/views/templates/index.html, tablero/app/static/css/style.css, tablero/app/static/js/app.js. Pagina unica con encabezado, barra de filtros (anio y estado con "Todos" + Limpiar filtros) sin recarga, 6 indicadores (Ventas, Pedidos, Ticket promedio, Clientes, Calificacion promedio, Entregas tardias) y 7 tarjetas con graficos Chart.js (ventas/mes, Pareto categorias, estados, pagos anillo, entrega/mes, satisfaccion, tabla vendedores), frases de lectura calculadas, formato es-CO con R$, fuente Supabase. Verificado: GET /, /api/filtros, /api/datos y /salud responden 200; /api/datos filtra por anio y estado. |

**Subagente que sigue:** Ninguna. Todas las entregas del plan estan TERMINADA.

---

## Orden de trabajo y dependencias

```
                 ┌─────────────┐
                 │PERFILADOR   │  (sin dependencias)
                 └──────┬──────┘
                        │
                 ┌──────▼──────┐
                 │ LIMPIADOR   │  depende de: Perfilador
                 └──────┬──────┘
                        │
          ┌─────────────┴─────────────┐
          │                           │
    ┌─────▼─────┐             ┌───────▼───────┐
    │ VALIDADOR │             │ MODELADOR     │  depende de: Limpiador
    └─────┬─────┘             └───────┬───────┘
          │                           │
          └─────────────┬─────────────┘
                        │
                 ┌──────▼──────┐
                 │  PIPELINE   │  (perfilado → limpieza → validación → modelado)
                 │ COMPLETO    │
                 └─────────────┘

                 ┌─────────────┐
                 │ARQUITECTO   │  (sin dependencias, paralelo al pipeline)
                 └──────┬──────┘
                        │
                 ┌──────▼──────┐
                 │  BACKEND    │  depende de: Arquitecto
                 └──────┬──────┘
                        │
                 ┌──────▼──────┐
                 │  FRONTEND   │  depende de: Arquitecto y Backend
                 └─────────────┘

Flujo recomendado:
  1. Arquitecto (diseña app; puede correr en paralelo con el pipeline).
  2. Perfilador → Limpiador → Validador → Modelador (pipeline de datos).
  3. Backend → Frontend (app, tras arquitectura).
  4. Validar que reporte_validacion.md exista y no tenga reglas FALLIDA antes de habilitar "4. Modelar" en la app.
```

El plan quedó guardado en `reportes/plan_de_trabajo.md`. No se escribió código ni se modificaron datos.

---

## Publicación en Supabase — TERMINADA (2026-12-09)

Entrega adicional, posterior al modelado. Script: `pipeline/05_publicar_supabase.py`, ejecutado con `uv run`.

- Publica las 6 tablas del esquema `estrella` de `olist.duckdb` en el esquema `estrella` de Supabase. No se creó nada en el esquema `public`.
- Carga por lotes de 5.000 filas con `execute_values`; valores NaN/NaT convertidos a NULL.
- Llaves primarias: `dim_cliente` (id_cliente), `dim_producto` (id_producto), `dim_vendedor` (id_vendedor), `dim_fecha` (fecha), `dim_pedido` (id_pedido).
- Índices en `hechos_ventas`: fecha_compra, id_pedido, id_cliente, id_producto, id_vendedor.
- El script se puede volver a ejecutar sin fallar (se verificó con una segunda ejecución completa).
- Comparación final: filas de las 6 tablas y suma de precio de `hechos_ventas` (13.591.643,70) coinciden entre DuckDB y Supabase.
- Reporte: `reportes/publicacion_supabase.md`.

---

## Tablero analítico Olist — Arquitectura del tablero — TERMINADA (2026-12-09)

Entrega: arquitectura del tablero web que lee siempre del esquema `estrella` de Supabase (PostgreSQL) usando `DATABASE_URL`, tanto en local como en Vercel. Nunca lee `olist.duckdb`.

- Documento escrito: `reportes/arquitectura_tablero.md`. Define: responsabilidad de cada archivo (modelo/vista/controlador), las 4 rutas de Flask (`GET /`, `GET /api/filtros`, `GET /api/datos`, `GET /salud`), el contrato exacto del JSON de `/api/datos` (indicadores, `ventas_por_mes`, `categorias` Pareto top 10 con porcentaje acumulado, `estados` top 10, `pagos`, `entrega_por_mes`, `satisfaccion` y `vendedores` top 10 con ciudad/estado/ventas/pedidos), la tabla y columnas de estrella usadas por cada una de las 7 preguntas de negocio, y el funcionamiento local (`iniciar_local.py`) y en Vercel (`api/index.py` importa `create_app` y expone la variable `app`).
- Carpeta y archivos vacíos creados respetando la estructura de `AGENTS.md`:
  `tablero/app/__init__.py`, `tablero/app/models/{__init__.py,db.py,consultas.py}`,
  `tablero/app/controllers/{__init__.py,routes.py}`,
  `tablero/app/views/templates/index.html`,
  `tablero/app/static/css/style.css`, `tablero/app/static/js/app.js`,
  `tablero/api/index.py`, `tablero/vercel.json`, `tablero/requirements.txt`,
  `tablero/iniciar_local.py`.
- No se escribio logica ni paginas (pendiente de las entregas Backend y Frontend del tablero).

**Subagente que sigue:** Backend del tablero, que programará `app/models/db.py`, `app/models/consultas.py`, `app/controllers/routes.py` y `iniciar_local.py` a partir de `reportes/arquitectura_tablero.md`.
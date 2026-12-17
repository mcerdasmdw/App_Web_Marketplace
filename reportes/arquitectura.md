# Arquitectura de la aplicación Flask (Entrega 5 de 7)

Proyecto: pipeline de datos Olist.
Fuente de requisitos: `AGENTS.md` (sección "Aplicación del pipeline") y `reportes/plan_de_trabajo.md`.
Esta entrega solo diseña y deja preparada la estructura. No se escribe lógica ni páginas (eso corresponde a las entregas 6 Backend y 7 Frontend).

---

## 1. Arbol de carpetas y archivos de `app/`

```
app/
├── main.py                                  # Punto de entrada: crea la app Flask y la ejecuta en http://localhost:5000
├── models/                                  # Logica de acceso a datos y ejecucion de scripts
│   ├── __init__.py                          # Paquete de modelos
│   ├── database.py                          # Acceso de solo lectura a olist.duckdb (cierra la conexion tras cada consulta)
│   └── pipeline.py                          # Ejecuta los scripts de pipeline/ como procesos aparte (subprocess)
├── controllers/                             # Rutas de Flask
│   ├── __init__.py                          # Paquete de controladores
│   └── routes.py                            # Definicion de rutas y datos que entregan a la vista
├── views/                                   # Presentacion
│   └── templates/                           # Plantillas HTML
│       ├── base.html                        # Plantilla base (barra de navegacion, contenedor, flashes)
│       └── index.html                       # Pantalla principal: botones, estados, panel BD, 3 pestanas de informes
└── static/                                  # Recursos estaticos
    └── style.css                            # Estilos: colores de estados (sin ejecutar / correcto / error), diseno sobrio en espanol
```

---

## 2. Responsabilidad de cada archivo

| Archivo | Responsabilidad |
|---|---|
| `app/main.py` | Instancia la aplicación Flask, registra el blueprint de `controllers/routes.py`, configura la carpeta de plantillas y estáticos, y arranca el servidor en `http://localhost:5000`. No contiene lógica de negocio. |
| `app/models/__init__.py` | Marca `models` como paquete de Python. |
| `app/models/database.py` | Abre `olist.duckdb` en modo solo lectura (`read_only=True`), ejecuta consultas, y **cierra la conexión después de cada consulta**. Provee: conteo de filas por tabla y esquema (crudo, limpio, estrella), y las dos cifras grandes (filas de `estrella.hechos_ventas` y suma de `precio`). |
| `app/models/pipeline.py` | Ejecuta cada script de `pipeline/` (`01_perfilar.py`, `02_limpiar.py`, `03_validar.py`, `04_modelar.py`) como un **proceso aparte** con el mismo Python del proyecto (`uv run`). Captura código de salida, salida estándar, instante de última ejecución y duración en segundos. No modifica los scripts. |
| `app/controllers/__init__.py` | Marca `controllers` como paquete de Python. |
| `app/controllers/routes.py` | Define el blueprint de Flask con todas las rutas. Cada ruta consulta los modelos y pasa los datos a `render_template`. No contiene HTML. |
| `app/views/templates/base.html` | Esqueleto común de la aplicación: barra de navegación superior, zona de mensajes/flash y bloque `{%% block content %%}` que rellenan las páginas hijas. |
| `app/views/templates/index.html` | Pantalla principal única. Contiene: los 4 botones en orden, el botón "Ejecutar pipeline completo", el estado al lado de cada botón (texto + color), el panel "Estado de la base de datos" con las filas de cada tabla y las dos cifras grandes, y las 3 pestañas para leer informes (Inventario, Bitácora, Reporte de validación). |
| `app/static/style.css` | Hojas de estilo: colores y textos para los tres estados (sin ejecutar, correcto, con error), disposición de botones, panel de base de datos y pestañas. Diseño claro, sobrio, en español, optimizado para portátil. |

---

## 3. Rutas de Flask

Todas las rutas responden en el origen `http://localhost:5000`. Las rutas de ejecución devuelven redirección a `/` (o JSON si lo define el backend) tras lanzar el proceso; las consultas de lectura devuelven los datos listos para la vista.

| Ruta | Método | Descripción | Datos que entrega a la vista |
|---|---|---|---|
| `GET /` | GET | Pantalla principal (única página de la aplicación). | - `etapas`: lista de 4 entradas `{nombre, etiqueta_boton, estado, ultima_ejecucion, duracion_seg}` donde `estado` ∈ {`sin_ejecutar`, `correcto`, `error`}.<br>- `modelo_habilitado`: booleano. `False` si `reportes/reporte_validacion.md` no existe o contiene alguna regla FALLIDA (botón "4. Modelar" deshabilitado).<br>- `razon_modelo_deshabilitado`: texto explicativo cuando `modelo_habilitado` es `False`.<br>- `pipeline_completo`: booleano (disponible siempre).<br>- `estado_bd`: `{tablas: [{esquema, tabla, filas}], filas_hechos_ventas, suma_precio}`.<br>- `reportes_disponibles`: `{inventario, bitacora, validacion}` con indica si existe cada reporte (para las pestañas). |
| `POST /ejecutar/<etapa>` | POST | Ejecuta una etapa suelta del pipeline (`etapa` ∈ {`perfilar`, `limpiar`, `validar`, `modelar`}) como proceso aparte (`uv run pipeline/0X_...py`). Se detiene y registra error si el código de salida no es 0. | Redirección a `/` con: `{etapa, estado, codigo_salida, ultima_ejecucion, duracion_seg, salida_resumen}`. El estado se refleja al lado del botón correspondiente. |
| `POST /ejecutar/todo` | POST | Ejecuta las cuatro etapas en orden (perfilar → limpiar → validar → modelar) y **se detiene si una falla**. | Redirección a `/` con: `{resultados: [{etapa, estado, codigo_salida, duracion_seg}], etapa_fallida (o null), duracion_total_seg}`. |
| `GET /api/estado` | GET | Consulta ligera (JSON) para refrescar estados y panel de base de datos sin recargar la página. | JSON: `{etapas: [...], modelo_habilitado: bool, estado_bd: {...}}`. |
| `GET /reportes/<nombre>` | GET | Lee el contenido de un reporte de `reportes/` para mostrarlo en una pestaña (`nombre` ∈ {`inventario`, `bitacora`, `validacion`}). | `{nombre, contenido_markdown, existe: bool}`. Si no existe, `contenido_markdown` es un aviso en español y `existe: false`. |

### Reglas de negocio de la aplicación (reflejadas en la arquitectura)

- Cada script de `pipeline/` se ejec como proceso aparte, con el mismo Python del proyecto (`uv run`). Nunca se importa ni se ejecuta dentro del proceso de Flask.
- `olist.duckdb` se consulta **en modo solo lectura** y la conexión se cierra después de cada consulta.
- El botón "4. Modelar" está **deshabilitado** mientras `reportes/reporte_validacion.md` no exista o contenga alguna regla con veredicto `FALLIDA`.
- El panel "Estado de la base de datos" muestra las filas de cada tabla de los esquemas `crudo`, `limpio` y `estrella`, más dos cifras grandes: filas de `estrella.hechos_ventas` y suma de `precio` de `estrella.hechos_ventas`.
- Tres pestañas para leer informes: Inventario (`reportes/inventario.md`), Bitácora (`reportes/bitacora.md`) y Reporte de validación (`reportes/reporte_validacion.md`).
- Los estados de los botones se muestran sin leer código: colores y textos para `sin ejecutar`, `correcto` y `con error`.

---

## 4. Esquemas y tablas de `olist.duckdb` consultados por la aplicación

| Esquema | Tablas (filas según entregas previas) |
|---|---|
| `crudo` | olist_orders_dataset, olist_customers_dataset, olist_order_items_dataset, olist_order_payments_dataset, olist_order_reviews_dataset, olist_products_dataset, olist_sellers_dataset, product_category_name_translation |
| `limpio` | pedidos (99.441), items (112.650), pagos (99.440), resenas (98.673), clientes (99.441), vendedores (3.095), productos (32.951), traduccion (71) |
| `estrella` | dim_cliente (99.441), dim_producto (32.951), dim_vendedor (3.095), dim_fecha (774), dim_pedido (99.441), hechos_ventas (112.650) |

Las cifras grandes del panel: **filas de `estrella.hechos_ventas` = 112.650** y **suma de `precio` = 13.591.643,70** (según `reportes/reporte_modelado.md`).

---

## 5. Criterio de aceptación de esta entrega

- Existe `reportes/arquitectura.md`.
- Existen las 4 carpetas vacías de `app/`: `app/models`, `app/controllers`, `app/views/templates`, `app/static`.
- La arquitectura respeta lo descrito en `AGENTS.md` (MVC, carpetas, rutas, reglas de ejecución y panel de base de datos).
- No se escribió lógica ni páginas (pendiente de las entregas 6 Backend y 7 Frontend).

**Subagente que sigue:** Backend (Entrega 6 de 7), que programará `app/models`, `app/controllers` y `app/main.py` a partir de este documento.

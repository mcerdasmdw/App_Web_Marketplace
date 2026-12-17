# Proyecto Marketplace Olist

Pipeline de datos y tablero analítico en Python sobre el dataset público de comercio electrónico brasileño **Olist**.

El proyecto convierte los 8 archivos CSV originales de `Insumos/` en un **modelo estrella** confiable dentro de `olist.duckdb`, publica el esquema `estrella` en **Supabase (PostgreSQL)** y lo expone mediante un **tablero web Flask con arquitectura MVC**, listo para ejecutarse en local y desplegarse en **Vercel**.

---

## Índice

- [Visión general](#visión-general)
- [Arquitectura del repositorio](#arquitectura-del-repositorio)
- [Requisitos](#requisitos)
- [Datos de entrada](#datos-de-entrada)
- [Pipeline de datos](#pipeline-de-datos)
- [Modelo estrella](#modelo-estrella)
- [Tablero analítico](#tablero-analítico)
- [Preguntas de negocio y definiciones](#preguntas-de-negocio-y-definiciones)
- [Ejecución local](#ejecución-local)
- [Configuración de Supabase](#configuración-de-supabase)
- [Despliegue en Vercel](#despliegue-en-vercel)
- [Reportes generados](#reportes-generados)
- [Seguridad y archivos excluidos](#seguridad-y-archivos-excluidos)
- [Convenciones de desarrollo](#convenciones-de-desarrollo)

---

## Visión general

El flujo completo es:

```text
Insumos/*.csv
      │
      ▼
01_perfilar.py  ──►  crudo      (8 tablas, datos sin modificar)
      │
      ▼
02_limpiar.py   ──►  limpio     (tablas y columnas estandarizadas en español)
      │
      ▼
03_validar.py   ──►  reporte_validacion.md  (8 reglas de negocio)
      │
      ▼
04_modelar.py   ──►  estrella   (6 tablas: hechos + dimensiones)
      │
      ├──► 05_publicar_supabase.py ──► Supabase: esquema estrella completo
      └──► 06_resumenes_supabase.py ──► Supabase: 7 tablas resumen para el tablero
                                                │
                                                ▼
                                       Tablero Flask (local / Vercel)
```

Resultados principales del modelo actual:

| Indicador | Valor |
|---|---:|
| Pedidos (`crudo.pedidos`) | 99.441 |
| Ítems de pedido (`estrella.hechos_ventas`) | 112.650 |
| Ventas (`SUM(precio)`) | R$ 13.591.643,70 |
| Flete (`SUM(flete)`) | R$ 2.256.599,44 |
| Clientes únicos (`dim_cliente`) | 99.441 registros de cliente |
| Productos (`dim_producto`) | 32.951 |
| Vendedores (`dim_vendedor`) | 3.095 |
| Fechas (`dim_fecha`) | 774 días (2016-09-04 a 2018-10-17) |

---

## Arquitectura del repositorio

```text
Proyecto_Market_Place/
├── Insumos/                         # CSVs originales (no se sube a GitHub)
├── pipeline/                        # Etapas del pipeline de datos
│   ├── 01_perfilar.py               # Carga de CSV a crudo
│   ├── 02_limpiar.py                # Creación del esquema limpio + bitácora
│   ├── 03_validar.py                # Validación de reglas de negocio
│   ├── 04_modelar.py                # Construcción del esquema estrella
│   ├── 05_publicar_supabase.py      # Publicación del modelo estrella en Supabase
│   └── 06_resumenes_supabase.py     # Tablas resumen para el tablero en Supabase
├── reportes/                        # Informes en Markdown
│   ├── arquitectura.md
│   ├── arquitectura_tablero.md
│   ├── bitacora.md
│   ├── plan_de_trabajo.md
│   ├── publicacion_supabase.md
│   ├── reporte_modelado.md
│   ├── reporte_validacion.md
│   └── velocidad_tablero.md
├── tablero/                         # Aplicación Flask del tablero analítico
│   ├── api/
│   │   └── index.py                 # Punto de entrada WSGI para Vercel
│   ├── app/
│   │   ├── __init__.py              # Fábrica create_app()
│   │   ├── controllers/
│   │   │   └── routes.py            # Rutas Flask
│   │   ├── models/
│   │   │   ├── db.py                # Conexión de solo lectura a Supabase
│   │   │   └── consultas.py         # Consultas de las 7 preguntas de negocio
│   │   ├── views/templates/
│   │   │   └── index.html           # Página única del tablero
│   │   └── static/
│   │       ├── css/style.css
│   │       └── js/app.js            # Gráficos Chart.js y filtros
│   ├── iniciar_local.py             # Ejecuta el tablero en localhost:5000
│   └── requirements.txt             # Dependencias para Vercel
├── iniciar_tablero.bat              # Inicio rápido del tablero en Windows
├── pyproject.toml                   # Proyecto y dependencias gestionadas con uv
├── uv.lock                          # Versiones bloqueadas de dependencias
├── .env                             # DATABASE_URL de Supabase (no se sube)
├── olist.duckdb                     # Base DuckDB local (no se sube)
└── README.md
```

> La carpeta `Insumos/`, el archivo `.env` y `olist.duckdb` están excluidos por `.gitignore` y nunca deben publicarse en GitHub.

---

## Requisitos

- **Python 3.14** (definido en `.python-version`).
- **[uv](https://docs.astral.sh/uv/)** para gestionar dependencias y ejecutar los scripts. Las librerías se instalan únicamente con `uv add`; nunca se usa `pip`.
- **DuckDB para Python** (`duckdb`), incluido en `pyproject.toml`.
- **Flask**, **psycopg2-binary** y **python-dotenv**, incluidos en `pyproject.toml` y en `tablero/requirements.txt`.
- Una base de datos **Supabase (PostgreSQL)** con el esquema `estrella` y sus tablas resumen para ejecutar el tablero.
- Cuenta de **Vercel** para el despliegue del tablero.

Instalación de dependencias del proyecto, si se parte de cero:

```bash
uv sync
```

---

## Datos de entrada

Los 8 archivos CSV originales deben colocarse en `Insumos/` (carpeta local, no versionada):

| Archivo | Filas | Contenido |
|---|---:|---|
| `olist_orders_dataset.csv` | 99.441 | Pedidos |
| `olist_customers_dataset.csv` | 99.441 | Clientes |
| `olist_order_items_dataset.csv` | 112.650 | Ítems por pedido |
| `olist_order_payments_dataset.csv` | 103.886 | Pagos por pedido |
| `olist_order_reviews_dataset.csv` | 99.224 | Reseñas (pueden repetirse por pedido) |
| `olist_products_dataset.csv` | 32.951 | Productos |
| `olist_sellers_dataset.csv` | 3.095 | Vendedores |
| `product_category_name_translation.csv` | 71 | Traducción de categorías |

Consideraciones de los datos originales:

- Se leen como texto, conservando UTF-8 con BOM, CRLF/LF mezclados y saltos de línea dentro de campos entre comillas.
- Los nombres `product_name_lenght` y `product_description_lenght` contienen la ortografía original y se respetan tal cual.
- Hay 775 pedidos sin ítems, 1 sin pago y 768 sin reseña.
- Las reseñas y pagos no son únicos por pedido; se deduplican en la capa `limpio`.
- Los datos de `Insumos/` son inmutables: nunca se editan ni se sobrescriben.

---

## Pipeline de datos

Todos los scripts se ejecutan con `uv run` desde la raíz del proyecto. Cada etapa es idempotente en la medida prevista y puede volver a ejecutarse.

### 1. Perfilar

```bash
uv run pipeline/01_perfilar.py
```

- Recrea `olist.duckdb` con los esquemas `crudo`, `limpio` y `estrella`.
- Carga los 8 CSV en las tablas del esquema `crudo` (`pedidos`, `items`, `pagos`, `resenas`, `clientes`, `productos`, `vendedores`, `traduccion`), conservando los datos sin modificar.
- Imprime en consola el número de filas y columnas cargadas por tabla.
- **Atención:** al volver a ejecutarlo se elimina y reconstruye `olist.duckdb`, por lo que las etapas 2 a 4 deben ejecutarse después.

### 2. Limpiar

```bash
uv run pipeline/02_limpiar.py
```

- Lee únicamente el esquema `crudo` y crea el esquema `limpio` con nombres en español, minúsculas y sin tildes.
- Estandariza fechas, precios, flete, categorías y ciudades.
- Agrupa pagos y reseñas a una fila por pedido.
- Agrega la columna `fecha_inconsistente` en `limpio.pedidos`.
- Escribe `reportes/bitacora.md` con cada decisión de limpieza.
- No borra filas de pedidos ni de ítems.

### 3. Validar

```bash
uv run pipeline/03_validar.py
```

- Lee `crudo` y `limpio` en modo solo lectura y no modifica tablas.
- Comprueba 8 reglas de negocio: integridad de filas, sumas de precio y flete, total pagado, unicidad por pedido, rangos de calificación, ausencia de precios/fletes negativos, fechas coherentes y claves foráneas de ítems.
- Escribe `reportes/reporte_validacion.md` con veredicto `APROBADA` o `FALLIDA` por regla, ejemplos de incumplimiento si existe alguno.

### 4. Modelar

```bash
uv run pipeline/04_modelar.py
```

- Lee únicamente el esquema `limpio` y crea el esquema `estrella`.
- Construye la tabla de hechos y cinco dimensiones.
- Verifica que las uniones no multipliquen filas y que no haya filas huérfanas.
- Escribe `reportes/reporte_modelado.md`.

### 5. Publicar en Supabase

```bash
uv run pipeline/05_publicar_supabase.py
```

- Lee `DATABASE_URL` desde `.env` con `python-dotenv`.
- Publica en el esquema `estrella` de PostgreSQL las 6 tablas del modelo estrella, recreándolas si ya existen.
- Fuerza `sslmode=require` en la conexión.
- No imprime nunca la cadena de conexión ni la contraseña.
- Escribe `reportes/publicacion_supabase.md` con la comparación de filas y suma de precios frente a DuckDB.

### 6. Crear resúmenes en Supabase

```bash
uv run pipeline/06_resumenes_supabase.py
```

- Crea o reemplaza en el esquema `estrella` las tablas resumen que usa el tablero para responder rápido con filtros de año y estado.
- Conserva los conteos distintos de pedidos y clientes.
- Deja índices en las tablas resumen.

Tablas resumen creadas:

| Tabla resumen | Contenido |
|---|---|
| `resumen_ventas_mes_estado` | Ventas, flete y pedidos por año, mes y estado |
| `resumen_entrega_mes_estado` | Días de entrega y pedidos tardíos por año, mes y estado |
| `resumen_satisfaccion_anio_estado` | Distribución de calificaciones por año, estado y entrega tardía |
| `resumen_pagos_anio_estado` | Pedidos por tipo de pago, año y estado |
| `resumen_categorias_anio_estado` | Ventas por categoría, año y estado |
| `resumen_vendedores_anio_estado` | Ventas y pedidos por vendedor, año y estado |
| `resumen_clientes` | Clientes distintos por combinación de año y estado |

---

## Modelo estrella

Esquema `estrella` en `olist.duckdb` y en Supabase:

| Tabla | Filas | Grano |
|---|---:|---|
| `dim_cliente` | 99.441 | Una fila por `id_cliente` |
| `dim_producto` | 32.951 | Una fila por `id_producto` |
| `dim_vendedor` | 3.095 | Una fila por `id_vendedor` |
| `dim_fecha` | 774 | Una fila por día entre 2016-09-04 y 2018-10-17 |
| `dim_pedido` | 99.441 | Una fila por `id_pedido` |
| `hechos_ventas` | 112.650 | Una fila por producto dentro de un pedido |

La tabla `hechos_ventas` conserva exactamente las filas y la suma de `precio` de `limpio.items`, y no tiene filas huérfanas al unirse con sus dimensiones.

---

## Tablero analítico

Aplicación web Flask con arquitectura MVC ubicada en `tablero/`. El tablero **lee siempre del esquema `estrella` de Supabase** mediante `DATABASE_URL` con `sslmode=require`; no lee `olist.duckdb` ni contiene agentes de IA.

### Estructura MVC

- **Modelos** (`tablero/app/models/`): conexión a Supabase y consultas de las 7 preguntas de negocio.
- **Controladores** (`tablero/app/controllers/routes.py`): rutas Flask con validación de filtros y caché en memoria de 10 minutos.
- **Vistas** (`tablero/app/views/templates/index.html` y `tablero/app/static/`): página única, filtros, indicadores y gráficos con Chart.js.

### Rutas

| Método y ruta | Descripción |
|---|---|
| `GET /` | Página principal del tablero |
| `GET /api/filtros` | Devuelve años y estados disponibles (`Todos` + valores) |
| `GET /api/datos` | Devuelve indicadores y respuestas a las 7 preguntas. Parámetros opcionales: `anio` y `estado` |
| `GET /salud` | Verifica la conexión a Supabase sin exponer credenciales |

Ejemplos:

```bash
curl http://localhost:5000/salud
curl http://localhost:5000/api/filtros
curl "http://localhost:5000/api/datos?anio=2018&estado=SP"
```

### Filtros del tablero

- **Año de la compra:** `Todos`, `2016`, `2017`, `2018`.
- **Estado del cliente:** `Todos` y cada estado disponible.

Todos los indicadores y gráficos responden a los filtros seleccionados.

### Cifras de referencia sin filtros

| Indicador | Valor |
|---|---:|
| Ventas | R$ 13.591.643,70 |
| Flete | R$ 2.256.599,44 |
| Pedidos | 98.666 |
| Ticket promedio | R$ 137,75 |
| Clientes | 95.420 |
| Calificación promedio | 4,10 |
| Entregas tardías | 6,77 % |

> Las cifras de ventas se muestran en reales brasileños (R$), con punto para miles y coma para decimales. El flete se muestra aparte.

---

## Preguntas de negocio y definiciones

El tablero responde estas 7 preguntas:

1. ¿Cuánto vendemos y cómo evolucionan las ventas mes a mes?
2. ¿Qué categorías concentran las ventas? (Pareto)
3. ¿En qué estados de Brasil están nuestros clientes?
4. ¿Cómo pagan los clientes?
5. ¿Entregamos a tiempo?
6. ¿Qué tan satisfechos quedan los clientes y cuánto pesa una entrega tardía?
7. ¿Quiénes son los vendedores que más venden?

Definiciones obligatorias:

- **Ventas:** suma de `precio` de `estrella.hechos_ventas`. El flete se muestra aparte.
- **Pedidos:** cantidad de `id_pedido` distintos en `hechos_ventas`.
- **Ticket promedio:** ventas divididas entre pedidos.
- **Clientes:** cantidad de `id_cliente_unico` distintos.
- **Preguntas 4, 5 y 6:** se calculan por pedido, nunca por producto. Primero se obtiene la lista de pedidos distintos de `hechos_ventas` con los filtros aplicados y luego se une con `dim_pedido`, evitando contar un pedido dos veces.
- **Entrega tardía y días de entrega:** se calculan solo sobre pedidos que tienen `dias_entrega`.
- **Moneda:** reales brasileños (R$), con formato es-CO (punto para miles y coma para decimales).

El contrato completo del JSON de `/api/datos` está documentado en `reportes/arquitectura_tablero.md`.

---

## Ejecución local

### 1. Preparar el entorno

```bash
uv sync
```

### 2. Crear el `.env`

Crear en la raíz del proyecto un archivo `.env` con la variable:

```text
DATABASE_URL=<cadena de conexión de Supabase con sslmode=require>
```

El archivo `.env` es local y no se sube al repositorio. La aplicación y los scripts agregan `sslmode=require` si no está presente.

### 3. Generar la base local y publicar en Supabase

```bash
uv run pipeline/01_perfilar.py
uv run pipeline/02_limpiar.py
uv run pipeline/03_validar.py
uv run pipeline/04_modelar.py
uv run pipeline/05_publicar_supabase.py
uv run pipeline/06_resumenes_supabase.py
```

### 4. Iniciar el tablero

```bash
uv run tablero/iniciar_local.py
```

Luego abrir:

```text
http://localhost:5000
```

En Windows también se puede usar el archivo `iniciar_tablero.bat`, que ejecuta el tablero con `uv run` y abre el navegador.

---

## Configuración de Supabase

1. Crear un proyecto en Supabase y obtener la cadena de conexión de PostgreSQL.
2. Colocar la cadena en `DATABASE_URL` dentro de `.env` para trabajo local.
3. Ejecutar `pipeline/05_publicar_supabase.py` para publicar el esquema `estrella`.
4. Ejecutar `pipeline/06_resumenes_supabase.py` para crear las tablas resumen e índices que usa el tablero.
5. Para Vercel, configurar `DATABASE_URL` como variable de entorno del proyecto.

Reglas de conexión:

- Todas las conexiones usan `sslmode=require`.
- Se abre una conexión por petición y se cierra al terminar.
- Solo se ejecutan consultas `SELECT` con parámetros; nunca se concatena texto del usuario en el SQL.
- La cadena de conexión y la contraseña nunca se muestran en consola, reportes ni repositorio.

---

## Despliegue en Vercel

El tablero está preparado para desplegarse como proyecto independiente usando la carpeta `tablero/` como **Root Directory**.

Archivos clave:

- `tablero/api/index.py`: expone la aplicación WSGI Flask en la variable `app` (Vercel la detecta automáticamente con el preset Flask).
- `tablero/requirements.txt`: incluye solo `flask`, `psycopg2-binary` y `python-dotenv` (nunca `duckdb` ni `pandas`).

Pasos generales:

1. Importar el repositorio en Vercel.
2. Configurar **Root Directory** en `tablero`.
3. Configurar la variable de entorno `DATABASE_URL` en Vercel para el entorno **Production** (con `sslmode=require`).
4. Desplegar.
5. Para diagnosticar la conexión, abrir `https://<dominio>/salud`: responde `saludable: true` si hay conexión o un `detalle` seguro (sin contraseña) si falla.

El tablero desplegado lee directamente de Supabase, por lo que no necesita `olist.duckdb`, `Insumos/` ni `.env` dentro del repositorio.

---

## Reportes generados

| Reporte | Origen | Contenido |
|---|---|---|
| `reportes/bitacora.md` | `02_limpiar.py` | Decisiones de limpieza y filas afectadas |
| `reportes/reporte_validacion.md` | `03_validar.py` | Resultado de las 8 reglas de negocio |
| `reportes/reporte_modelado.md` | `04_modelar.py` | Tablas del modelo estrella y comprobaciones |
| `reportes/publicacion_supabase.md` | `05_publicar_supabase.py` | Comparación DuckDB vs Supabase |
| `reportes/velocidad_tablero.md` | Medición manual | Tiempos antes y después de optimizar el tablero |
| `reportes/arquitectura_tablero.md` | Diseño | Contrato JSON, rutas, tablas y reglas del tablero |
| `reportes/arquitectura.md` | Diseño | Arquitectura MVC de la aplicación local de pipeline |
| `reportes/plan_de_trabajo.md` | Planificación | Plan y estado de entregas del proyecto |

> `01_perfilar.py` imprime el inventario de tablas cargadas en consola; no genera automáticamente un archivo `reportes/inventario.md` en esta versión.

---

## Seguridad y archivos excluidos

Estos archivos y carpetas están en `.gitignore` y **no deben subirse a GitHub**:

- `.env` (contiene `DATABASE_URL`)
- `olist.duckdb` (base de datos local)
- `Insumos/` (datos fuente locales)
- `.venv/` y archivos generados de Python

Buenas prácticas:

- Nunca escribir la cadena de conexión ni contraseña en el código, reportes, capturas o chat.
- No modificar los archivos de `Insumos/`.
- No usar `pip`; instalar dependencias solo con `uv add`.
- Ejecutar todos los scripts con `uv run`.

---

## Convenciones de desarrollo

- Los scripts del pipeline están en `pipeline/` y los informes en `reportes/`.
- La base local es un único archivo `olist.duckdb` con tres esquemas: `crudo`, `limpio` y `estrella`.
- El esquema `crudo` nunca se modifica después de cargarlo.
- Los nombres de tablas y columnas de `limpio` y `estrella` van en español, minúscula y sin tildes.
- Los scripts usan `CREATE OR REPLACE` cuando corresponde para poder reejecutarse.
- Nunca se borran filas sin dejarlo documentado en `reportes/bitacora.md`.
- El tablero sigue MVC y solo contiene lógica de presentación, controladores y consultas de lectura.

---

## Rama principal

El código se publica en la rama `main` del repositorio:

```text
https://github.com/mcerdasmdw/App_Web_Marketplace
```

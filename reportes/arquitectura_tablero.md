# Arquitectura del Tablero analítico Olist (proyecto pipeline de datos Olist)

Proyecto: conversión de los 8 CSV de `Insumos/` en modelo estrella y tablero analítico.
Fuente de requisitos: `AGENTS.md` (sección "Tablero analítico Olist") y `reportes/plan_de_trabajo.md`.
Estado de los datos: el esquema `estrella` ya está publicado en Supabase (6 tablas, filas y suma de precio coinciden con `olist.duckdb`, reporte `reportes/publicacion_supabase.md`).

Esta entrega solo diseña y deja preparada la estructura del tablero. **No se escribe lógica ni páginas HTML** (eso corresponde a las entregas Backend y Frontend del tablero).

---

## 1. Árbol de carpetas y archivos de `tablero/`

```
tablero/
├── app/
│   ├── __init__.py                  # create_app(): crea y configura la aplicación Flask
│   ├── models/
│   │   ├── __init__.py              # Paquete de modelos
│   │   ├── db.py                    # Conexión a Supabase (PostgreSQL): una conexión por petición, sslmode=require, se cierra al terminar
│   │   └── consultas.py             # Una función por pregunta de negocio (7 consultas SELECT con parámetros)
│   ├── controllers/
│   │   ├── __init__.py              # Paquete de controladores
│   │   └── routes.py                # Rutas de Flask: GET /, GET /api/filtros, GET /api/datos, GET /salud
│   ├── views/
│   │   └── templates/
│   │       └── index.html           # Página única del tablero (filtros, indicadores y 7 gráficos)
│   └── static/
│       ├── css/
│       │   └── style.css            # Estilos del tablero (español, sobrio, portátil)
│       └── js/
│           └── app.js               # Gráficos y llamadas a /api/filtros y /api/datos
├── api/
│   └── index.py                     # Punto de entrada de Vercel: importa create_app y expone la variable `app`
├── vercel.json                      # Configuración de despliegue en Vercel
├── requirements.txt                 # flask, psycopg2-binary, python-dotenv (nunca duckdb ni pandas)
└── iniciar_local.py                 # Inicia el tablero en http://localhost:5000 (uv run)
```

> Nota: el archivo `.env` con `DATABASE_URL` no se crea aquí ni se sube a GitHub. Se lee con `python-dotenv` en `models/db.py`.

---

## 2. Responsabilidad de cada archivo

| Archivo | Tipo | Responsabilidad |
|---|---|---|
| `tablero/iniciar_local.py` | Punto de entrada local | Importa `create_app` desde `app`, crea la aplicación y la ejecuta en `http://localhost:5000`. Usa el mismo Python del proyecto (`uv run`). Nunca `pip`. |
| `tablero/app/__init__.py` | Modelo/Fábrica | Define `create_app()`: instancia Flask, registra el blueprint de `controllers/routes.py`, configura carpetas de templates y estáticos, y devuelve la app. No contiene lógica de negocio. |
| `tablero/app/models/__init__.py` | Modelo | Marca `models` como paquete de Python. |
| `tablero/app/models/db.py` | Modelo | Abre una conexión a Supabase (PostgreSQL, esquema `estrella`) usando `DATABASE_URL` leída con `python-dotenv` desde `.env`. Usa `sslmode=require`. Abre **una conexión por petición** y la cierra al terminar. No usa sentencias preparadas. Nunca construye SQL pegando texto del usuario. |
| `tablero/app/models/consultas.py` | Modelo | Contiene una función por cada una de las 7 preguntas de negocio. Cada función recibe los parámetros ya sanitizados (`anio`, `estado`) y devuelve listas/diccionarios listos para serializar a JSON. Solo consultas `SELECT` con parámetros (`%s`). |
| `tablero/app/controllers/__init__.py` | Controlador | Marca `controllers` como paquete de Python. |
| `tablero/app/controllers/routes.py` | Controlador | Define el blueprint de Flask con las 4 rutas. Cada ruta consulta los modelos y devuelve JSON (o renderiza la plantilla para `GET /`). No contiene HTML ni lógica de consulta SQL. |
| `tablero/app/views/templates/index.html` | Vista | Página única del tablero. Contiene: selectores de filtros (año y estado), panel de indicadores grandes y los 7 gráficos que consumen `GET /api/datos` y `GET /api/filtros`. No contiene lógica de negocio. |
| `tablero/app/static/css/style.css` | Vista | Hojas de estilo: diseño claro, sobrio, en español, optimizado para portátil. |
| `tablero/app/static/js/app.js` | Vista | Llamadas `fetch` a `/api/filtros` y `/api/datos`, renderizado de gráficos (indicadores, ventas por mes, Pareto de categorías, estados, pagos, entrega, satisfacción, vendedores) y aplicación de filtros. |
| `tablero/api/index.py` | Despliegue (Vercel) | Importa `create_app` desde `app` y expone la variable de nivel módulo `app = create_app()` para que Vercel la sirva como aplicación WSGI. |
| `tablero/vercel.json` | Despliegue (Vercel) | Configura Vercel para enrutar peticiones a `api/index.py`. |
| `tablero/requirements.txt` | Dependencias | `flask`, `psycopg2-binary` y `python-dotenv` solamente. Nunca `duckdb` ni `pandas`. |

---

## 3. Rutas de Flask

Todas las rutas responden en el origen de la aplicación (local: `http://localhost:5000`; Vercel: dominio publicado). Solo lectura.

| Ruta | Método | Descripción | Respuesta |
|---|---|---|---|
| `GET /` | GET | Entrega la página del tablero (única página). | HTML renderizado de `app/views/templates/index.html`. |
| `GET /api/filtros` | GET | Entrega los valores disponibles para los filtros del tablero. | JSON `{ "anios": ["Todos", 2016, 2017, 2018], "estados": ["Todos", "SP", "MG", ...] }`. `anios` y `estados` se consultan del esquema `estrella` de Supabase. |
| `GET /api/datos` | GET | Recibe parámetros opcionales `anio` y `estado`, y entrega en un **solo JSON** todo lo que el tablero necesita: los indicadores globales y las respuestas a las 7 preguntas de negocio. | JSON conforme al contrato de la sección 4. Filtros aplicados con parámetros (nunca concatenados en el SQL). |
| `GET /salud` | GET | Responde si la conexión a Supabase funciona. | JSON `{ "saludable": true/false, "mensaje": "..." }`. **Nunca muestra la cadena de conexión ni la contraseña.** |

### Reglas de negocio de conexión y consultas (reflejadas en la arquitectura)

- Solo consultas de lectura (`SELECT`) con parámetros. Nunca se arma SQL pegando texto del usuario.
- Una conexión por petición, con `sslmode=require`, que se cierra al terminar. Sin sentencias preparadas.
- En local se ejecuta con `uv run` (`iniciar_local.py`). Nunca `pip`.
- Los datos siempre leen del esquema `estrella` de Supabase (PostgreURL `DATABASE_URL`), tanto en local como en Vercel. Nunca lee `olist.duckdb`.

---

## 4. Contrato exacto del JSON de `GET /api/datos`

Parámetros de consulta opcionales: `anio` (entero, ej. `2017`) y `estado` (sigla de estado, ej. `SP`). Cuando se omite un filtro, su valor es `"Todos"` y no se aplica restricción.

Respuesta JSON (nivel raíz):

```json
{
  "filtros_aplicados": { "anio": 2017, "estado": "SP" },
  "indicadores": {
    "ventas": 13591643.70,
    "flete": 2256599.44,
    "pedidos": 99441,
    "ticket_promedio": 136.68,
    "clientes": 99441,
    "calificacion_promedio": 4.12,
    "porcentaje_entrega_tardia": 12.5
  },
  "ventas_por_mes": [
    { "mes": "2017-03", "ventas": 1234567.89, "pedidos": 9001 }
  ],
  "categorias": [
    { "categoria": "beleza_saude", "ventas": 1500000.00, "porcentaje_acumulado": 11.0 }
  ],
  "estados": [
    { "estado": "SP", "clientes": 42000, "ventas": 5200000.00 }
  ],
  "pagos": [
    { "tipo": "credit_card", "porcentaje_pedidos": 45.2 }
  ],
  "entrega_por_mes": [
    { "mes": "2017-03", "dias_promedio": 12.4, "porcentaje_tardio": 15.0 }
  ],
  "satisfaccion": {
    "distribucion": { "1": 1200, "2": 3000, "3": 8000, "4": 25000, "5": 60000 },
    "promedio_a_tiempo": 4.3,
    "promedio_tardia": 3.1
  },
  "vendedores": [
    { "id_vendedor": "abc123...", "ciudad": "Sao Paulo", "estado": "SP", "ventas": 210000.00, "pedidos": 1500 }
  ]
}
```

Detalle de llaves, tipo de dato y ejemplo:

| Sección | Llave | Tipo | Ejemplo | Descripción |
|---|---|---|---|---|
| raíz | `filtros_aplicados.anio` | entero o `null` | `2017` | Año del filtro aplicado; `null` si es "Todos". |
| raíz | `filtros_aplicados.estado` | texto o `null` | `"SP"` | Sigla del estado del filtro aplicado; `null` si es "Todos". |
| indicadores | `ventas` | número (float) | `13591643.70` | Suma de `precio` de `hechos_ventas`. Moneda R$. |
| indicadores | `flete` | número (float) | `2256599.44` | Suma de flete, mostrada aparte de las ventas. |
| indicadores | `pedidos` | entero | `99441` | Cantidad de `id_pedido` distintos en `hechos_ventas`. |
| indicadores | `ticket_promedio` | número (float) | `136.68` | `ventas / pedidos`. |
| indicadores | `clientes` | entero | `99441` | Cantidad de `id_cliente_unico` distintos. |
| indicadores | `calificacion_promedio` | número (float) | `4.12` | Promedio de calificación (1-5). |
| indicadores | `porcentaje_entrega_tardia` | número (float, 0-100) | `12.5` | Porcentaje de pedidos con entrega tardía. |
| `ventas_por_mes[]` | `mes` | texto | `"2017-03"` | Año-mes de la compra. |
| `ventas_por_mes[]` | `ventas` | número (float) | `1234567.89` | Ventas del mes. |
| `ventas_por_mes[]` | `pedidos` | entero | `9001` | Pedidos del mes. |
| `categorias[]` | `categoria` | texto | `"beleza_saude"` | Nombre de categoría (10 primeras por ventas). |
| `categorias[]` | `ventas` | número (float) | `1500000.00` | Ventas acumuladas de la categoría. |
| `categorias[]` | `porcentaje_acumulado` | número (float, 0-100) | `11.0` | Porcentaje acumulado en el Pareto. |
| `estados[]` | `estado` | texto | `"SP"` | Sigla del estado del cliente (10 primeros). |
| `estados[]` | `clientes` | entero | `42000` | Clientes en el estado. |
| `estados[]` | `ventas` | número (float) | `5200000.00` | Ventas en el estado. |
| `pagos[]` | `tipo` | texto | `"credit_card"` | Tipo de pago. |
| `pagos[]` | `porcentaje_pedidos` | número (float, 0-100) | `45.2` | Porcentaje de pedidos con ese tipo de pago. |
| `entrega_por_mes[]` | `mes` | texto | `"2017-03"` | Año-mes. |
| `entrega_por_mes[]` | `dias_promedio` | número (float) | `12.4` | Días promedio de entrega (solo pedidos con `dias_entrega`). |
| `entrega_por_mes[]` | `porcentaje_tardio` | número (float, 0-100) | `15.0` | Porcentaje de entregas tardías del mes. |
| `satisfaccion.distribucion` | `"1"`..`"5"` | entero | `1200` | Cantidad de pedidos con cada calificación. |
| `satisfaccion` | `promedio_a_tiempo` | número (float) | `4.3` | Promedio de calificación en entregas a tiempo. |
| `satisfaccion` | `promedio_tardia` | número (float) | `3.1` | Promedio de calificación en entregas tardías. |
| `vendedores[]` | `id_vendedor` | texto | `"abc123..."` | Identificador del vendedor. |
| `vendedores[]` | `ciudad` | texto | `"Sao Paulo"` | Ciudad del vendedor. |
| `vendedores[]` | `estado` | texto | `"SP"` | Estado del vendedor. |
| `vendedores[]` | `ventas` | número (float) | `210000.00` | Ventas del vendedor. |
| `vendedores[]` | `pedidos` | entero | `1500` | Pedidos del vendedor. |

**Notas de formato:** los indicadores y cifras se entregan como números puros en el JSON; el formateo con punto para miles y coma para decimales (R$) es responsabilidad de la vista (`static/js/app.js`). `categorias` y `vendedores` se limitan a los 10 primeros ordenados por ventas descendente.

---

## 5. Tabla y columnas del esquema estrella usadas por cada pregunta

Todas las lecturas son sobre el esquema `estrella` de Supabase. Los nombres de columnas siguen la convención del modelo: español, minúscula, sin tildes. El grano de `hechos_ventas` es un producto dentro de un pedido (112.650 filas).

| Pregunta de negocio | Tablas y columnas usadas | Cálculo clave |
|---|---|---|
| 1. ¿Cuánto vendemos y cómo evolucionan las ventas mes a mes? | `hechos_ventas(precio, flete, fecha_compra)` | `ventas = SUM(precio)`; `flete = SUM(flete)` aparte; agrupación por mes de `fecha_compra`. |
| 2. ¿Qué categorías concentran las ventas? (Pareto) | `hechos_ventas(id_producto, precio)` JOIN `dim_producto(id_producto, categoria)` | `SUM(precio)` por `categoria`; top 10; porcentaje acumulado. |
| 3. ¿En qué estados de Brasil están nuestros clientes? | `hechos_ventas(id_cliente, precio)` JOIN `dim_cliente(id_cliente, estado, id_cliente_unico)` | Ventas y clientes por `dim_cliente.estado`; top 10. |
| 4. ¿Cómo pagan los clientes? | `DISTINCT id_pedido FROM hechos_ventas` JOIN `dim_pedido(id_pedido, tipo_pago)` | Conteo de pedidos distintos por `tipo_pago`; porcentaje sobre el total de pedidos. Nunca contar un pedido dos veces. |
| 5. ¿Entregamos a tiempo? | `DISTINCT id_pedido FROM hechos_ventas` JOIN `dim_pedido(id_pedido, dias_entrega, entrega_tardia)` | Solo pedidos con `dias_entrega IS NOT NULL`; `días promedio = AVG(dias_entrega)`; `% tardío` sobre ese conjunto. |
| 6. ¿Qué tan satisfechos... y cuánto pesa una entrega tardía? | `DISTINCT id_pedido FROM hechos_ventas` JOIN `dim_pedido(id_pedido, calificacion, entrega_tardia)` | Distribución de `calificacion` (1-5); `promedio_a_tiempo` vs `promedio_tardia` según `entrega_tardia`. |
| 7. ¿Quiénes son los vendedores que más venden? | `hechos_ventas(id_vendedor, id_pedido, precio)` JOIN `dim_vendedor(id_vendedor, ciudad, estado)` | `SUM(precio)` y `COUNT(DISTINCT id_pedido)` por vendedor; top 10 con `ciudad` y `estado`. |

### Filtros aplicados a todas las preguntas

- **Año de la compra:** filtro sobre `hechos_ventas.fecha_compra` (año ∈ {2016, 2017, 2018} o "Todos"). Se pasa como parámetro.
- **Estado del cliente:** filtro sobre `dim_cliente.estado` (sigla o "Todos"). Se pasa como parámetro.

### Reglas obligatorias de cálculo (preguntas 4, 5 y 6)

- Primero se obtiene la lista de `id_pedido` distintos de `hechos_ventas` (con los filtros de año y estado aplicados).
- Luego se une esa lista con `dim_pedido` para calcular tipo de pago, días de entrega, entrega tardía y calificación.
- Nunca se cuenta un pedido dos veces.
- `dias_entrega` y `entrega_tardia` solo se calculan sobre pedidos que tienen `dias_entrega`.

---

## 6. Cómo funciona en local y en Vercel

### Local (`iniciar_local.py`)

1. Ejecutar `uv run tablero/iniciar_local.py` (mismo Python del proyecto, nunca `pip`).
2. `iniciar_local.py` importa `create_app` desde `tablero.app` y ejecuta la app Flask en `http://localhost:5000`.
3. `create_app()` registra el blueprint de `controllers/routes.py` con las 4 rutas.
4. Cada petición a `/api/datos`, `/api/filtros` o `/salud` abre una conexión a Supabase (`DATABASE_URL` desde `.env`, `sslmode=require`), ejecuta el `SELECT` parametrizado, cierra la conexión y devuelve JSON.
5. La vista (`index.html` + `static/js/app.js`) consume los JSON y renderiza filtros, indicadores y los 7 gráficos.

### Vercel (`api/index.py` + `vercel.json`)

1. `api/index.py` importa `create_app` desde `app` y expone la variable de módulo `app = create_app()` (WSGI) para que Vercel la sirva.
2. `vercel.json` enruta las peticiones HTTP a `api/index.py`.
3. En Vercel la app lee `DATABASE_URL` de las variables de entorno de Vercel (equivalente al `.env` local), con `sslmode=require`, una conexión por petición, cerrada al terminar.
4. Las 4 rutas (`GET /`, `GET /api/filtros`, `GET /api/datos`, `GET /salud`) funcionan idénticas que en local.

---

## 7. Criterio de aceptación de esta entrega

- Existe `reportes/arquitectura_tablero.md`.
- Existen las carpetas y archivos vacíos de `tablero/` respetando la estructura de `AGENTS.md` (`app/__init__.py`, `app/models/db.py`, `app/models/consultas.py`, `app/controllers/routes.py`, `app/views/templates/`, `app/static/css/`, `app/static/js/`, `api/index.py`, `vercel.json`, `requirements.txt`, `iniciar_local.py`).
- El documento define: responsabilidad de cada archivo (modelo/vista/controlador), las 4 rutas de Flask, el contrato exacto del JSON de `/api/datos`, la tabla y columnas de estrella usadas por cada una de las 7 preguntas, y el funcionamiento local y en Vercel.
- No se escribió lógica ni páginas (pendiente de las entregas Backend y Frontend del tablero).

**Subagente que sigue:** Backend del tablero, que programará `app/models/db.py`, `app/models/consultas.py`, `app/controllers/routes.py` y `iniciar_local.py` a partir de este documento.

# Retail Intelligence Platform

## Descripción

Retail Intelligence Platform es un proyecto profesional de portfolio que simula una solución utilizada por equipos comerciales y de datos para monitorear productos, retailers y evolución de precios. Implementa un flujo completo en Python: generación de datos ficticios, ETL, controles de calidad, ingestión incremental, almacenamiento histórico, trazabilidad operativa, exportación a Excel y visualización ejecutiva.

El proyecto se ejecuta principalmente en **modo demo**, sin credenciales ni servicios externos. Incluye además un collector opcional para Best Buy Products API, implementado y validado exclusivamente mediante respuestas HTTP simuladas. No se realizaron cargas reales porque el repositorio no incluye una API key del proveedor.

## Problema de negocio

Los equipos de retail suelen recibir información de productos y precios desde fuentes heterogéneas, con identificadores inconsistentes, duplicados, errores de calidad y observaciones tomadas en fechas diferentes. Sin un proceso centralizado resulta difícil responder preguntas como:

- ¿Cuál es el precio actual de cada producto?
- ¿Cómo evolucionó el precio durante los últimos meses?
- ¿Qué retailer presenta el menor o mayor precio?
- ¿Qué registros fueron rechazados y por qué?
- ¿Cuándo se ejecutó por última vez el pipeline?
- ¿Una ejecución agregó datos nuevos o sólo encontró duplicados?

## Solución

La plataforma normaliza las observaciones a un contrato canónico, valida campos y precios, conserva el histórico sin sobrescribir datos anteriores y registra cada ejecución. Streamlit presenta una vista ejecutiva y permite explorar productos, comparar retailers ficticios, revisar calidad y descargar la vista filtrada a Excel.

Todo el entorno puede reconstruirse desde scripts. La base SQLite, los logs y los datasets generados son artefactos locales y no deben versionarse.

## Funcionalidades principales

- Dataset sintético reproducible con marcas, retailers y productos ficticios.
- ETL modular con limpieza, normalización, validación y deduplicación.
- Validación de precios finitos, positivos y con máximos configurables por moneda.
- Normalización de marcas que preserva acrónimos como HP, LG, JBL y ASUS.
- SQLite mediante SQLAlchemy, con configuración preparada para MySQL.
- Histórico diario de precios.
- Ingestión incremental e idempotente.
- Métricas de precio actual, anterior, mínimo, máximo, promedio y variación.
- Rankings históricos de subas, bajas, volatilidad y productos sin cambios.
- Dashboard Streamlit con filtros globales y siete secciones.
- Comparador de precios entre retailers ficticios.
- Exportación filtrada a Excel.
- Calidad de datos y motivos de rechazo.
- Registro persistente de ejecuciones en `pipeline_runs`.
- Logging JSON estructurado, rotativo y con redacción de secretos.
- Collector opcional de Best Buy con paginación, rate limiting y reintentos.
- Suite de pruebas unitarias, de integración y de interfaz.

## Arquitectura

```mermaid
flowchart LR
    Demo["Generador demo"] --> Collector["Collector / Extractor"]
    External["Best Buy API opcional"] -. "sin ejecución real" .-> Collector
    Collector --> Normalize["Normalización"]
    Normalize --> Validate["Validación"]
    Validate --> Ingest["Ingestión incremental"]
    Ingest --> DB[("SQLite / MySQL")]
    Ingest --> Runs["Run tracking"]
    Ingest --> Logs["JSON logs"]
    DB --> Repo["Consultas y métricas"]
    Repo --> Dashboard["Streamlit"]
    Repo --> Excel["Excel"]
```

```text
app.py                              Composición de la interfaz
scripts/                            Entradas operativas y generación demo
src/retail_intelligence/
  collectors/                      Contrato y collector opcional Best Buy
  etl/                             Extracción, transformación y carga
  analytics.py                     Filtros, KPIs y comparación
  config.py                        Configuración por entorno
  database.py                      Creación del motor SQLAlchemy
  export.py                        Exportación Excel
  history.py                       Histórico, variaciones y rankings
  incremental.py                   Ingestión idempotente
  logging_config.py                Logs JSON y sanitización
  migrations.py                    Migraciones seguras e idempotentes
  models.py                        Modelos relacionales
  normalization.py                 Reglas comunes y por fuente
  orchestration.py                 Pipeline supervisado
  repositories.py                  Consultas de lectura
  run_tracking.py                  Ciclo de vida de ejecuciones
tests/                              Pruebas automatizadas
docs/screenshots/                   Guía de capturas manuales
```

La lógica de negocio permanece fuera de `app.py`, lo que permite probar filtros, métricas, collectors e ingestión sin iniciar Streamlit.

## Stack tecnológico

| Componente | Tecnología |
|---|---|
| Lenguaje | Python 3.12+ |
| Dashboard | Streamlit |
| Procesamiento | Pandas |
| ORM | SQLAlchemy 2 |
| Base predeterminada | SQLite |
| Base opcional | MySQL con PyMySQL |
| HTTP | Requests |
| Visualización | Plotly |
| Excel | OpenPyXL |
| Configuración | python-dotenv |
| Pruebas | Pytest y Streamlit AppTest |

## Modelo de datos

La tabla `product_prices` almacena una observación por producto, retailer, fuente y fecha.

| Campo | Descripción |
|---|---|
| `product` | Nombre comercial |
| `brand` | Marca normalizada |
| `category` | Categoría normalizada |
| `model` | Modelo comercial |
| `retailer` | Comercio o vendedor |
| `price` | Precio validado |
| `currency` | Moneda explícita |
| `observed_at` | Día de observación |
| `loaded_at` | Fecha y hora de carga |
| `source` | Fuente canónica |
| `external_product_id` | Identidad estable dentro de la fuente |
| `url` | URL del producto |
| `stock` | Disponibilidad normalizada, opcional |
| `image_url` | URL de imagen, opcional |

La identidad única es:

```text
source + external_product_id + retailer + observed_at
```

```mermaid
erDiagram
    PRODUCT_PRICE {
        int id PK
        string external_product_id
        string source
        string product
        string brand
        string category
        string model
        string retailer
        decimal price
        string currency
        date observed_at
        datetime loaded_at
        string url
        string stock
        string image_url
    }

    PIPELINE_RUN {
        string run_id PK
        datetime started_at
        datetime finished_at
        string status
        string source
        int requests_made
        int pages_processed
        int received
        int normalized
        int inserted
        int duplicates_skipped
        int rejected
        string error_message
    }

    PIPELINE_RUN ||--o{ PRODUCT_PRICE : "carga lógica"
```

La relación del diagrama representa trazabilidad lógica; las observaciones no guardan una clave foránea a una ejecución concreta.

## Flujo ETL

```mermaid
flowchart TD
    Start["Inicio de ejecución"] --> Track["Crear pipeline_run"]
    Track --> Extract["Generar o recopilar datos"]
    Extract --> Normalize["Normalizar contrato"]
    Normalize --> Validate{"¿Registro válido?"}
    Validate -- "No" --> Reject["Contabilizar rechazo"]
    Validate -- "Sí" --> Deduplicate["Deduplicar lote"]
    Deduplicate --> Insert["Insertar sólo observaciones nuevas"]
    Reject --> Finish["Cerrar pipeline_run"]
    Insert --> Finish
    Finish --> Log["Escribir evento JSON"]
```

El ETL controla esquema, campos obligatorios, fechas, URLs, moneda y precios. Los registros inválidos no se insertan y quedan representados en las métricas de calidad.

## Ingestión incremental e idempotencia

La carga no recrea la base ni elimina observaciones anteriores. La restricción única impide insertar dos veces la misma identidad para la misma fecha.

- Primera ejecución: agrega observaciones nuevas.
- Repetición del mismo lote: informa duplicados y agrega cero filas.
- Ejecución de una fecha posterior: incorpora nuevas observaciones al histórico.

SQLite utiliza `ON CONFLICT DO NOTHING`; MySQL utiliza inserciones ignorando conflictos.

## Histórico de precios

El generador histórico produce variaciones deterministas y realistas durante un período configurable. El dashboard calcula precio actual, anterior, variación absoluta y porcentual, extremos históricos, promedio, último cambio y cantidad de cambios.

Los rankings permiten identificar mayores subas, bajas, volatilidad, productos sin cambios y variación promedio por retailer.

## Calidad de datos

Los controles principales son:

- Campos canónicos obligatorios.
- Precios numéricos, finitos y mayores que cero.
- Máximo configurable por moneda.
- Monedas incluidas en `SUPPORTED_CURRENCIES`.
- Fecha válida.
- URL HTTP o HTTPS.
- Identidad externa estable.
- Deduplicación dentro del lote.

El dataset demo incluye duplicados, marcas y categorías desnormalizadas y precios inválidos de forma intencional para demostrar estos controles.

## Automatización y trazabilidad

`scripts/run_pipeline.py` es el punto de entrada supervisado. Cada ejecución registra:

- Identificador `run_id`.
- Inicio, finalización y duración.
- Estado: `running`, `success`, `partial_success` o `failed`.
- Fuente y versión del proceso.
- Solicitudes, páginas, recibidos y normalizados.
- Nuevos, duplicados y rechazados.
- Error seguro cuando corresponde.

El proceso también cierra ejecuciones antiguas que hayan quedado en estado `running` por una interrupción.

## Logging estructurado

Los eventos se escriben localmente en `logs/pipeline.jsonl`, un archivo excluido de Git y con rotación por tamaño.

La sanitización cubre:

- Contraseñas y tokens.
- `apiKey`, `apikey`, `api_key` y variantes de mayúsculas.
- Headers de autorización.
- Credenciales dentro de URLs y query strings.
- Contexto estructurado y tracebacks.

Los logs técnicos pueden contener rutas locales aunque no contengan secretos; por ese motivo nunca deben publicarse.

## Dashboard

La aplicación contiene:

1. Resumen ejecutivo.
2. Análisis de productos.
3. Comparador.
4. Calidad de datos.
5. Exportación.
6. Histórico de precios.
7. Ejecuciones.

Los filtros abarcan marca, categoría, retailer, fuente, moneda, rango de precios y búsqueda. Sólo se permite una moneda activa para evitar promedios o comparaciones incompatibles sin conversión cambiaria.

## Integración opcional con Best Buy

El repositorio conserva un `BestBuyCollector` preparado para la API oficial del proveedor. La integración es **opcional**, está deshabilitada por defecto y no es necesaria para evaluar el proyecto.

Fue validada con mocks y respuestas HTTP simuladas para cubrir:

- Respuesta válida y mapeo canónico.
- Paginación y límite de páginas.
- Rate limiting de cinco solicitudes por segundo.
- Timeout y errores de red.
- HTTP 400, 401, 403, 429 y 5xx.
- Reintentos selectivos.
- JSON inválido.
- Productos sin SKU, marca o precio.
- Idempotencia y tracking del orquestador.
- Sanitización de API keys.

**No se ejecutaron consultas ni cargas reales.** Una ejecución real requiere que la persona usuaria obtenga su propia API key del proveedor, configure categorías válidas y habilite explícitamente el collector. La clave nunca debe agregarse al repositorio.

## Instalación

Los ejemplos siguientes usan Windows PowerShell. Ejecutá los comandos desde la raíz del proyecto.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Si `py -3.12` no está disponible, utilizá una instalación equivalente de Python 3.12 o posterior:

```powershell
python -m venv .venv
```

## Configuración

El modo demo funciona sin `.env`. Para personalizar valores locales:

```powershell
Copy-Item .env.example .env
```

Variables principales:

| Variable | Predeterminado | Uso |
|---|---|---|
| `DATABASE_URL` | `sqlite:///database/retail.db` | Conexión SQLAlchemy |
| `DEMO_CURRENCY` | `USD` | Moneda de datos demo |
| `SUPPORTED_CURRENCIES` | `USD,ARS,EUR` | Monedas válidas |
| `PRICE_MAX_BY_CURRENCY` | Valores demo | Máximos por moneda |
| `LOG_DIRECTORY` | `logs` | Directorio de logs |
| `PIPELINE_MAX_RETRIES` | `2` | Reintentos operativos |
| `BESTBUY_ENABLED` | `false` | Habilitación explícita del collector |
| `BESTBUY_API_KEY` | vacío | Credencial local del proveedor |
| `BESTBUY_CATEGORIES` | vacío | IDs de categorías separados por coma |

`.env` está excluido de Git. `.env.example` contiene únicamente valores públicos, vacíos o ficticios.

## Ejecución en modo demo

Este es el flujo principal y reproduce la aplicación sin descargar una base preconstruida:

```powershell
# 1. Generar el catálogo sintético reproducible
.\.venv\Scripts\python.exe scripts\generate_dataset.py --rows 600 --seed 42

# 2. Crear o actualizar el esquema local
.\.venv\Scripts\python.exe scripts\migrate_database.py

# 3. Ejecutar la ETL inicial y producir el reporte de calidad
.\.venv\Scripts\python.exe scripts\run_etl.py

# 4. Generar y cargar 90 días de histórico demo
.\.venv\Scripts\python.exe scripts\generate_history.py --days 90 --end 2026-07-14 --seed 42
.\.venv\Scripts\python.exe scripts\run_incremental.py --source demo_history

# 5. Ejecutar el pipeline supervisado sobre la última fecha
.\.venv\Scripts\python.exe scripts\run_pipeline.py --collector demo --start 2026-07-14 --end 2026-07-14 --seed 42

# 6. Consultar el resumen de la base
.\.venv\Scripts\python.exe scripts\query_history.py

# 7. Iniciar el dashboard
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Streamlit mostrará una URL local, normalmente `http://localhost:8501`.

La fecha fija del ejemplo facilita resultados reproducibles. Para una ejecución operativa diaria se pueden omitir `--start` y `--end`.

## Ejecución de tests

La prueba funcional del dashboard requiere haber ejecutado previamente el flujo demo.

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m compileall -q src scripts app.py
```

Pytest no realiza llamadas reales a Best Buy ni requiere credenciales.

## Capturas

Las capturas deben generarse manualmente desde el modo demo. La lista, los nombres y las precauciones están en [docs/screenshots/README.md](docs/screenshots/README.md).

No se incluyen capturas falsas o generadas automáticamente.

## Limitaciones

- La integración Best Buy no fue validada con una API key real.
- Los datos reales de Best Buy no están incluidos.
- Best Buy representa un único retailer y no demuestra por sí solo comparación competitiva real.
- El modo demo utiliza productos, retailers, URLs y precios ficticios.
- No existe conversión de moneda; el dashboard restringe los análisis a una moneda activa.
- `observed_at` tiene granularidad diaria; `loaded_at` conserva fecha y hora de carga.
- MySQL está contemplado por configuración, pero la validación principal se realiza con SQLite.
- No incluye scraping, Docker, CI/CD, alertas, pronósticos ni despliegue cloud.

## Próximas mejoras

- Validar el esquema contra una instancia MySQL de desarrollo.
- Incorporar una segunda fuente autorizada para comparación real, manteniéndola opcional.
- Mejorar accesibilidad y pruebas visuales del dashboard.
- Publicar capturas manuales y una breve demostración en video.

## Autor

Julián Arosteguichar

LinkedIn: https://www.linkedin.com/in/julianarosteguichar/
GitHub: https://github.com/julianarosteguichar-cell


## Licencia

Distribuido bajo la licencia MIT. Consultá [LICENSE](LICENSE).

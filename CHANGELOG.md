# Changelog

Los cambios relevantes del proyecto se documentan en este archivo. El formato sigue Keep a Changelog y el versionado utiliza SemVer.

## [1.0.0] - 2026-07-15

### Added

- Dataset demo reproducible de electrónica y pipeline ETL modular.
- Persistencia SQLite mediante SQLAlchemy, preparada para MySQL.
- Histórico de precios e ingestión incremental idempotente.
- Dashboard Streamlit con análisis ejecutivo, comparador, calidad, exportación y trazabilidad.
- Exportación filtrada a Excel.
- Orquestador con `pipeline_runs`, reintentos y logging JSON rotativo.
- Contrato canónico con moneda e identidad externa.
- Collector opcional para Best Buy Products API.
- Pruebas del collector con respuestas HTTP simuladas; no se realizaron cargas reales.
- Migración segura del modelo histórico y protección ampliada de secretos.
- Documentación de instalación reproducible y archivos profesionales de publicación.

### Security

- API keys y credenciales excluidas del repositorio.
- Sanitización de secretos en estructuras, URLs, query strings y tracebacks.
- Bases, respaldos, logs y archivos `.env` excluidos de Git.

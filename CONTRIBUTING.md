# Contribuir a Retail Intelligence Platform

Gracias por tu interés. Este repositorio es un proyecto de portfolio, pero acepta mejoras pequeñas, verificables y alineadas con su arquitectura.

## Preparación

1. Creá una rama desde `main`.
2. Creá un entorno virtual con Python 3.12 o posterior.
3. Instalá `requirements.txt`.
4. Copiá `.env.example` como `.env` sólo si necesitás configuración local.
5. Ejecutá el flujo demo documentado en `README.md`.

## Criterios para cambios

- Mantené la lógica de negocio fuera de `app.py`.
- No incluyas bases locales, logs, exportaciones, datasets generados ni secretos.
- No realices llamadas HTTP reales desde Pytest.
- Simulá servicios externos mediante fixtures o mocks.
- Conservá la compatibilidad con el modo demo sin credenciales.
- Agregá o actualizá tests cuando cambie un contrato observable.
- Evitá nombres o datos confidenciales en fixtures y ejemplos.

## Validación

Antes de proponer un cambio:

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m compileall -q src scripts app.py
```

Describí el objetivo, los archivos afectados, las pruebas ejecutadas y cualquier limitación conocida.

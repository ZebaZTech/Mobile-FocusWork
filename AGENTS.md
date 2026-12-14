# FocusWork Móvil - Guía para agentes

## Arquitectura

Aplicación de escritorio y móvil construida con Flet 1.1.4 (Python). No tiene
base de datos propia: consume la API v1 de Laravel desplegada en producción
mediante `requests`. El punto de entrada es `main.py`, que arranca la app con
`ft.run(main, assets_dir=...)`.

- `config.py`: URL base de la API (`API_BASE_URL`, sobrescribible con la
  variable de entorno `FOCUSWORK_API_URL`), timeout y constantes de UI.
- `models.py`: dataclasses (`Usuario`, `Tarea`, `Categoria`, `Resumen`,
  `SesionEnfoque`, `Departamento`, `Ciudad`) con constructores `from_dict`.
- `services/api_client.py`: cliente HTTP síncrono `ApiClient` con token Bearer
  y excepciones (`ApiError`, `UnauthorizedError`, `ForbiddenError`,
  `ValidationError`, `NotFoundError`, `ConnectionFailedError`, `ServerError`,
  `TooManyRequestsError`).
- `services/session.py`: persistencia del token y del tema con
  `ft.SharedPreferences` (clave `focuswork_token`).
- `services/auth_service.py`, `tareas_service.py`, `categorias_service.py`,
  `sesiones_service.py`, `resumen_service.py`, `colombia_service.py`: acceso a
  la API. `estadisticas.py` realiza cálculos locales.
- `ui/screens/`, `ui/components.py`, `ui/forms.py`, `ui/charts.py`: interfaz.
- `validators.py`: validaciones locales de formularios.

Los servicios son síncronos; se invocan desde la UI con `asyncio.to_thread`.

## Cómo ejecutar

Desde la carpeta `focuswork_movil`:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python main.py
```

Requisitos: Python 3.14 (Flet exige >=3.10) y las dependencias de
`requirements.txt` (`flet==1.1.4`, `flet-charts==1.1.4`, `requests==2.34.2`).
La URL de la API se puede sobrescribir con `FOCUSWORK_API_URL`.

## Reglas del proyecto

- Commits en español, pequeños y descriptivos.
- Sin emojis en código, README, comentarios ni textos.
- Nunca versionar .env, tokens ni credenciales.
- Los servicios son síncronos y se llaman con `asyncio.to_thread`.
- En Flet 1.1.4, `show_drawer`, `close_drawer`, `SharedPreferences` y
  `Window.center` requieren `await`; `show_dialog`, `pop_dialog`, `update`,
  `add`, `clean` y `run_task` son síncronos.
- Antes de cada cambio grande, proponer un plan y esperar confirmación.

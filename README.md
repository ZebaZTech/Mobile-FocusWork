# FocusWork Móvil

## Descripción

Aplicación móvil de Focus Work construida con Flet 1.1.4. No tiene base de
datos propia: consume la API v1 desplegada en producción mediante `requests` y
guarda el token de sesión en el almacenamiento local de Flet.

## Requisitos

- Python 3.14
- pip, incluido con Python
- Windows PowerShell para los comandos de instalación

## Instalación en Windows (PowerShell)

Ejecuta los comandos desde la carpeta `focuswork_movil`:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Si PowerShell bloquea la activación del entorno, habilita la política solo para
la sesión actual:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

El archivo `requirements.txt` fija `flet==1.1.4`, `flet-charts==1.1.4` y
`requests==2.34.2`.

## Configuración

La URL base está solo en `config.py`, en la constante `API_BASE_URL`. El valor
por defecto es `https://focuswork.website/api/v1` y se puede sobrescribir con
la variable de entorno `FOCUSWORK_API_URL`.

Ejemplo en PowerShell para apuntar a un servidor local:

```powershell
$env:FOCUSWORK_API_URL = "http://127.0.0.1:8000/api/v1"
python main.py
```

`FOCUSWORK_SEGUNDOS_POR_MINUTO` es una ayuda de pruebas: cambia cuántos segundos
representan un minuto del temporizador de enfoque. Su valor por defecto es 60 y
se fuerza a un mínimo de 1. Por ejemplo, para que un minuto dure un segundo:

```powershell
$env:FOCUSWORK_SEGUNDOS_POR_MINUTO = "1"
python main.py
```

El tiempo de espera de las peticiones HTTP está fijado en `config.py` mediante
`TIMEOUT` con valor 10.

## Ejecución

El punto de entrada real es `main.py`. El archivo define la función `main` y la
inicia con `ft.run(main, assets_dir=...)`, por lo que se ejecuta con:

```powershell
python main.py
```

Debes estar ubicado en la carpeta `focuswork_movil` para que se resuelvan los
imports y la carpeta de recursos.

## Estructura

Una línea por archivo existente en el repositorio:

```
focuswork_movil/
  .gitignore
  config.py
  main.py
  models.py
  validators.py
  requirements.txt
  assets/Watch.icon.ico
  services/__init__.py
  services/api_client.py
  services/auth_service.py
  services/categorias_service.py
  services/colombia_service.py
  services/estadisticas.py
  services/resumen_service.py
  services/sesiones_service.py
  services/session.py
  services/tareas_service.py
  ui/__init__.py
  ui/charts.py
  ui/components.py
  ui/forms.py
  ui/screens/__init__.py
  ui/screens/categorias_screen.py
  ui/screens/colombia_screen.py
  ui/screens/dashboard_screen.py
  ui/screens/enfoque_screen.py
  ui/screens/historial_screen.py
  ui/screens/login_screen.py
  ui/screens/tareas_screen.py
```

## Funcionalidades por módulo

### Login

Formulario de correo y contraseña con validación local. Envía `POST /login`
con `device_name` igual a `flet-movil`, guarda el token en las preferencias de
Flet y valida la sesión al iniciar con `GET /me`. El cierre de sesión llama a
`POST /logout` y elimina el token local. El tema claro u oscuro se conserva en
preferencias.

### Tareas

Listado paginado con filtros por estado y categoría. Permite crear, editar,
eliminar y marcar tareas como completadas. El formulario valida título, notas,
categoría, estado y ciclos estimados entre 1 y 20. Cada tarjeta muestra estado,
categoría y ciclos completados sobre estimados.

### Categorías (solo administrador)

La opción de navegación y los botones de acción solo aparecen cuando el usuario
tiene rol `admin`. Lista las categorías con nombre, color y número de tareas.
Permite crear, editar y eliminar. El nombre se valida sin caracteres especiales
y el color debe tener formato `#RRGGBB`.

### Historial

Tabla paginada de tareas con búsqueda por título o notas, filtros por estado,
categoría y rango de fechas, y ordenamiento por título, estado o fecha de
creación. Permite editar y eliminar tareas desde la tabla.

### Dashboard con gráficos

Muestra tarjetas de resumen (sesiones de hoy, minutos de la semana y tareas por
estado), un gráfico de barras con los minutos de los últimos 7 días, un gráfico
de torta con tareas por categoría, un gráfico de línea con la tendencia de
enfoque de las últimas 6 semanas y una lista de tareas recientes. Los gráficos
se construyen con `flet-charts`.

### Enfoque con regla de negocio

Ofrece duraciones de 15, 25 y 50 minutos, con 25 como valor por defecto. El
temporizador se puede iniciar, pausar, reanudar y detener. Al detener una sesión
se calculan los minutos transcurridos; si son menos de 1 minuto, la sesión se
descarta con un aviso y no se envía a la API. Las sesiones completadas se envían
con `completed` en verdadero y las parciales con `completed` en falso. Cuando
una sesión completada está asociada a una tarea que estaba pendiente, la
pantalla vuelve a consultar la tarea y avisa si el servidor la pasó a
`en_progreso`. Si falla el guardado por conexión o servidor, la sesión queda
pendiente y se puede reintentar.

### Colombia

Lista departamentos y, al seleccionar uno, carga su detalle (descripción,
población, superficie y prefijo telefónico) y sus ciudades de forma paginada.

## Manejo de errores

- 401: se limpia el token, se elimina de las preferencias y se vuelve al login
  con el mensaje de sesión expirada.
- 403: se muestra un aviso de que no hay permiso para la acción.
- 422: se muestran los errores por campo en los formularios de login, tareas y
  categorías; en enfoque se muestra el primer mensaje de validación.
- 429: se informa que hay demasiadas solicitudes y se pide esperar antes de
  reintentar.
- Sin conexión: se detectan errores de conexión o tiempo de espera, se muestra
  un aviso de conexión y se ofrece reintentar. El dashboard maneja el error por
  sección para no bloquear el resto de la vista.
- 404 y 500: se notifica que el recurso no existe o que el servidor no está
  disponible.

## Notas

- `flet-charts` es obligatorio para los gráficos del dashboard y se importa como
  `flet_charts`. Sin esa dependencia instalada, las pantallas de gráficos no
  funcionan.
- Para el icono de ventana, `main.py` busca primero `icon.ico` en `assets/`,
  luego `icon.png` y finalmente `assets/Watch.icon.ico`. El archivo
  `assets/icon.ico` no está en el repositorio; el icono disponible es
  `assets/Watch.icon.ico`, que se usa como respaldo.
- La aplicación no incluye base de datos ni archivos de entorno con secretos.

## Aviso

Este repositorio no contiene tokens, contraseñas ni credenciales. El token de
acceso se obtiene en tiempo de ejecución al iniciar sesión y se guarda solo en
el almacenamiento local del cliente.

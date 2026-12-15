import os

import flet as ft

API_BASE_URL = os.getenv("FOCUSWORK_API_URL", "https://focuswork-fxl1.onrender.com/api/v1")
TIMEOUT = 10

APP_NAME = "FocusWork"
WINDOW_WIDTH = 390
WINDOW_HEIGHT = 844

COLOR_EXITO = "#2E7D32"
COLOR_ERROR = "#C62828"
COLOR_ALERTA = "#EF6C00"
SEED_COLOR = "#0F766E"
PALETA_GRAFICOS = [
    "#0F766E",
    "#1565C0",
    "#7B1FA2",
    "#EF6C00",
    "#2E7D32",
    "#C62828",
    "#546E7A",
]

DURACIONES_ENFOQUE = (15, 25, 50)
DURACION_ENFOQUE_DEFECTO = 25
MINUTOS_MINIMOS_SESION = 1
SEGUNDOS_POR_MINUTO = max(
    1, int(os.getenv("FOCUSWORK_SEGUNDOS_POR_MINUTO", "60"))
)

ESTADOS_TAREA = {
    "pendiente": {
        "texto": "Pendiente",
        "color": "#546E7A",
        "icono": ft.Icons.PENDING,
    },
    "en_progreso": {
        "texto": "En progreso",
        "color": "#1565C0",
        "icono": ft.Icons.PLAY_CIRCLE,
    },
    "hecha": {
        "texto": "Hecha",
        "color": COLOR_EXITO,
        "icono": ft.Icons.CHECK_CIRCLE,
    },
}

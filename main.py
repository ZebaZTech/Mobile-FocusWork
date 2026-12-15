import asyncio
import inspect
import logging
import os
from typing import Any, Dict, List, Optional

import flet as ft

import config
from models import Usuario
from services import auth_service, session
from services.api_client import (
    ApiError,
    ConnectionFailedError,
    ForbiddenError,
    ServerError,
    UnauthorizedError,
)
from ui.components import AppNavigationDrawer
from ui.screens.categorias_screen import CategoriasScreen
from ui.screens.colombia_screen import ColombiaScreen
from ui.screens.dashboard_screen import DashboardScreen
from ui.screens.enfoque_screen import EnfoqueScreen
from ui.screens.historial_screen import HistorialScreen
from ui.screens.login_screen import LoginScreen
from ui.screens.tareas_screen import TareasScreen

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

OPCIONES_NAVEGACION: List[Dict[str, Any]] = [
    {
        "clave": "dashboard",
        "etiqueta": "Dashboard",
        "icono": ft.Icons.DASHBOARD,
        "roles": ["admin", "usuario"],
    },
    {
        "clave": "tareas",
        "etiqueta": "Tareas",
        "icono": ft.Icons.TASK_ALT,
        "roles": ["admin", "usuario"],
    },
    {
        "clave": "historial",
        "etiqueta": "Historial",
        "icono": ft.Icons.HISTORY,
        "roles": ["admin", "usuario"],
    },
    {
        "clave": "enfoque",
        "etiqueta": "Enfoque",
        "icono": ft.Icons.TIMER,
        "roles": ["admin", "usuario"],
    },
    {
        "clave": "categorias",
        "etiqueta": "Categorías",
        "icono": ft.Icons.CATEGORY,
        "roles": ["admin"],
    },
    {
        "clave": "colombia",
        "etiqueta": "Información de Colombia",
        "icono": ft.Icons.PUBLIC,
        "roles": ["admin", "usuario"],
    },
]

TITULOS = {opcion["clave"]: opcion["etiqueta"] for opcion in OPCIONES_NAVEGACION}


def _carpeta_assets() -> str:
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")


def _icono_ventana() -> Optional[str]:
    base = _carpeta_assets()
    for nombre in ("icon.ico", "icon.png", "Watch.icon.ico"):
        if os.path.exists(os.path.join(base, nombre)):
            return nombre
    return None


async def configurar_ventana(page: ft.Page) -> None:
    if not page.platform or not page.platform.is_desktop():
        return

    page.window.width = config.WINDOW_WIDTH
    page.window.height = config.WINDOW_HEIGHT
    page.window.min_width = config.WINDOW_WIDTH
    page.window.min_height = config.WINDOW_HEIGHT

    icono = _icono_ventana()
    if icono:
        page.window.icon = icono

    page.update()
    await page.window.center()


async def main(page: ft.Page) -> None:
    page.title = config.APP_NAME
    page.theme = ft.Theme(color_scheme_seed=config.SEED_COLOR)
    page.dark_theme = ft.Theme(color_scheme_seed=config.SEED_COLOR)
    await configurar_ventana(page)

    tema_guardado = await session.leer_tema()
    page.theme_mode = (
        ft.ThemeMode.DARK if tema_guardado == "dark" else ft.ThemeMode.LIGHT
    )

    usuario_actual: Optional[Usuario] = None
    appbar: Optional[ft.AppBar] = None
    drawer: Optional[AppNavigationDrawer] = None
    contenido: Optional[ft.Container] = None
    tema_boton: Optional[ft.IconButton] = None
    pantalla_actual: Optional[Any] = None
    sesion_expirada = False

    def construir_pantalla(clave: str) -> ft.Control:
        nonlocal pantalla_actual
        if clave == "tareas":
            pantalla = TareasScreen(
                page,
                usuario=usuario_actual or Usuario(),
                on_error=manejar_error,
            )
        elif clave == "historial":
            pantalla = HistorialScreen(
                page,
                usuario=usuario_actual or Usuario(),
                on_error=manejar_error,
            )
        elif clave == "enfoque":
            pantalla = EnfoqueScreen(
                page,
                usuario=usuario_actual or Usuario(),
                on_error=manejar_error,
            )
        elif clave == "categorias":
            pantalla = CategoriasScreen(
                page,
                usuario=usuario_actual or Usuario(),
                on_error=manejar_error,
            )
        elif clave == "colombia":
            pantalla = ColombiaScreen(page, on_error=manejar_error)
        else:
            pantalla = DashboardScreen(
                page,
                usuario=usuario_actual or Usuario(),
                on_error=manejar_error,
            )
        pantalla_actual = pantalla
        return pantalla.build()

    async def disponer_pantalla_actual() -> None:
        nonlocal pantalla_actual
        pantalla = pantalla_actual
        pantalla_actual = None
        if pantalla is None:
            return
        dispose = getattr(pantalla, "dispose", None)
        if dispose is None:
            return
        try:
            resultado = dispose()
            if inspect.isawaitable(resultado):
                await resultado
        except Exception:
            logger.exception("No se pudo disponer la pantalla actual")

    async def navegar(clave: str) -> None:
        if contenido is None or appbar is None:
            return
        clave = clave if clave in TITULOS else "dashboard"
        await disponer_pantalla_actual()
        contenido.content = construir_pantalla(clave)
        appbar.title = ft.Text(TITULOS[clave], weight=ft.FontWeight.BOLD)
        page.update()
        await page.close_drawer()

    async def abrir_drawer(e: Optional[ft.Event] = None) -> None:
        await page.show_drawer()

    async def alternar_tema(e: Optional[ft.Event] = None) -> None:
        nonlocal tema_boton
        modo = (
            ft.ThemeMode.LIGHT
            if page.theme_mode == ft.ThemeMode.DARK
            else ft.ThemeMode.DARK
        )
        page.theme_mode = modo
        if tema_boton is not None:
            tema_boton.icon = (
                ft.Icons.LIGHT_MODE
                if modo == ft.ThemeMode.DARK
                else ft.Icons.DARK_MODE
            )
        page.update()
        await session.guardar_tema(
            "dark" if modo == ft.ThemeMode.DARK else "light"
        )

    async def manejar_error(exc: Exception) -> None:
        nonlocal sesion_expirada
        if isinstance(exc, UnauthorizedError):
            if sesion_expirada:
                return
            sesion_expirada = True
            try:
                auth_service.set_token(None)
                await session.borrar_token()
                await mostrar_login(
                    "Tu sesión expiró. Inicia sesión de nuevo."
                )
            finally:
                sesion_expirada = False
        elif isinstance(exc, ForbiddenError):
            page.show_dialog(ft.SnackBar(content=ft.Text(exc.message)))
        elif isinstance(exc, (ConnectionFailedError, ServerError)):
            return
        elif isinstance(exc, ApiError):
            page.show_dialog(ft.SnackBar(content=ft.Text(exc.message)))
        else:
            logger.exception(
                "Error inesperado no controlado",
                exc_info=(type(exc), exc, exc.__traceback__),
            )
            page.show_dialog(
                ft.SnackBar(
                    content=ft.Text("Ocurrió un error inesperado."),
                    bgcolor=config.COLOR_ERROR,
                )
            )

    async def mostrar_login(mensaje: Optional[str] = None) -> None:
        nonlocal usuario_actual, appbar, drawer, contenido, tema_boton
        await disponer_pantalla_actual()
        usuario_actual = None
        appbar = None
        drawer = None
        contenido = None
        tema_boton = None
        page.appbar = None
        page.drawer = None
        page.clean()
        page.add(
            LoginScreen(
                page,
                on_login_success=iniciar_sesion,
                mensaje_inicial=mensaje,
            ).build()
        )
        page.update()

    async def mostrar_armazon() -> None:
        nonlocal appbar, drawer, contenido, tema_boton
        await disponer_pantalla_actual()
        icono_tema = (
            ft.Icons.LIGHT_MODE
            if page.theme_mode == ft.ThemeMode.DARK
            else ft.Icons.DARK_MODE
        )
        tema_boton = ft.IconButton(
            icon=icono_tema,
            tooltip="Cambiar tema",
            on_click=alternar_tema,
        )
        appbar = ft.AppBar(
            leading=ft.IconButton(
                icon=ft.Icons.MENU,
                tooltip="Menú",
                on_click=abrir_drawer,
            ),
            title=ft.Text(
                TITULOS["dashboard"],
                weight=ft.FontWeight.BOLD,
            ),
            actions=[tema_boton],
        )
        drawer = AppNavigationDrawer(
            usuario=usuario_actual,
            opciones=OPCIONES_NAVEGACION,
            al_navegar=navegar,
            al_cerrar_sesion=cerrar_sesion,
        )
        contenido = ft.Container(expand=True, padding=16)
        page.appbar = appbar
        page.drawer = drawer
        page.clean()
        contenido.content = construir_pantalla("dashboard")
        page.add(contenido)
        page.update()

    async def iniciar_sesion(token: str, usuario: Usuario) -> None:
        nonlocal usuario_actual
        auth_service.set_token(token)
        await session.guardar_token(token)
        usuario_actual = usuario
        await mostrar_armazon()

    async def cerrar_sesion() -> None:
        try:
            await asyncio.to_thread(auth_service.logout)
        except ApiError:
            pass
        finally:
            auth_service.set_token(None)
            await session.borrar_token()
        await mostrar_login("Sesión cerrada correctamente.")

    async def iniciar() -> None:
        nonlocal usuario_actual
        token = await session.leer_token()
        if token:
            auth_service.set_token(token)
            try:
                usuario = await asyncio.to_thread(auth_service.me)
            except UnauthorizedError:
                auth_service.set_token(None)
                await session.borrar_token()
            except ConnectionFailedError:
                await mostrar_login(
                    "No se pudo verificar la sesión. Revisa tu conexión e inicia sesión de nuevo."
                )
                return
            except ApiError as exc:
                await mostrar_login(exc.message)
                return
            else:
                usuario_actual = usuario
                await mostrar_armazon()
                return
        await mostrar_login()

    await iniciar()


if __name__ == "__main__":
    ft.run(main, assets_dir=_carpeta_assets())

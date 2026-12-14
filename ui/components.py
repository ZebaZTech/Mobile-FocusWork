import asyncio
import inspect
from dataclasses import field
from typing import Any, Callable, Dict, List, Optional

import flet as ft

import config
from models import Usuario


async def confirmar(
    page: ft.Page,
    titulo: str,
    mensaje: str,
    texto_confirmar: str = "Confirmar",
) -> bool:
    resultado: asyncio.Future[bool] = asyncio.get_running_loop().create_future()

    def resolver(valor: bool) -> None:
        if not resultado.done():
            resultado.set_result(valor)

    def responder(valor: bool) -> Callable[[Optional[ft.Event]], None]:
        def manejar(e: Optional[ft.Event] = None) -> None:
            resolver(valor)
            page.pop_dialog()

        return manejar

    dialogo = ft.AlertDialog(
        modal=True,
        title=ft.Text(titulo),
        content=ft.Text(mensaje),
        actions=[
            ft.TextButton(content="Cancelar", on_click=responder(False)),
            ft.FilledButton(content=texto_confirmar, on_click=responder(True)),
        ],
        on_dismiss=lambda e=None: resolver(False),
    )
    page.show_dialog(dialogo)
    try:
        return await resultado
    finally:
        if dialogo.open:
            page.pop_dialog()


@ft.control
class LoadingIndicator(ft.Row):
    texto: Optional[str] = None
    tamano: int = 20

    def build(self) -> None:
        self.alignment = ft.MainAxisAlignment.CENTER
        controles: List[ft.Control] = [
            ft.ProgressRing(width=self.tamano, height=self.tamano)
        ]
        if self.texto:
            controles.append(ft.Text(self.texto))
        self.controls = controles


@ft.control
class ErrorBanner(ft.Container):
    mensaje: str = ""
    tipo: str = "error"
    al_reintentar: Optional[Callable[[], Any]] = field(
        default=None, metadata={"skip": True}
    )

    def build(self) -> None:
        color = config.COLOR_ALERTA if self.tipo == "alerta" else config.COLOR_ERROR
        self.padding = 12
        self.border_radius = 8
        self.bgcolor = ft.Colors.with_opacity(0.12, color)

        controles: List[ft.Control] = [
            ft.Icon(ft.Icons.ERROR_OUTLINE, color=color),
            ft.Text(self.mensaje, color=color, expand=True),
        ]
        if self.al_reintentar is not None:
            controles.append(
                ft.OutlinedButton(
                    content="Reintentar",
                    icon=ft.Icons.REFRESH,
                    on_click=self._reintentar,
                )
            )

        self.content = ft.Row(
            controls=controles,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )

    async def _reintentar(self, e: Optional[ft.Event] = None) -> None:
        if self.al_reintentar is None:
            return
        resultado = self.al_reintentar()
        if inspect.isawaitable(resultado):
            await resultado


@ft.control
class StatusBadge(ft.Container):
    estado: str = "pendiente"

    def build(self) -> None:
        datos = config.ESTADOS_TAREA.get(
            self.estado, config.ESTADOS_TAREA["pendiente"]
        )
        color = datos["color"]
        color_texto = (
            ft.Colors.ON_SURFACE_VARIANT
            if self.estado == "pendiente"
            else color
        )
        self.padding = ft.Padding.symmetric(horizontal=10, vertical=4)
        self.border_radius = 12
        self.bgcolor = ft.Colors.with_opacity(0.12, color)
        self.content = ft.Row(
            controls=[
                ft.Icon(datos["icono"], size=16, color=color_texto),
                ft.Text(datos["texto"], size=12, color=color_texto),
            ],
            spacing=6,
            tight=True,
        )


@ft.control
class AppNavigationDrawer(ft.NavigationDrawer):
    usuario: Optional[Usuario] = field(default=None, metadata={"skip": True})
    opciones: List[Dict[str, Any]] = field(
        default_factory=list, metadata={"skip": True}
    )
    al_navegar: Optional[Callable[[str], Any]] = field(
        default=None, metadata={"skip": True}
    )
    al_cerrar_sesion: Optional[Callable[[], Any]] = field(
        default=None, metadata={"skip": True}
    )

    def build(self) -> None:
        visibles = self._visibles()
        destinos = [
            ft.NavigationDrawerDestination(
                label=opcion["etiqueta"],
                icon=opcion["icono"],
            )
            for opcion in visibles
        ]

        self.controls = [
            self._cabecera(),
            ft.Divider(),
            *destinos,
            ft.Divider(),
            ft.ListTile(
                leading=ft.Icon(ft.Icons.LOGOUT),
                title=ft.Text("Cerrar sesión"),
                on_click=self._cerrar_sesion,
            ),
        ]
        self.on_change = self._cambiar
        self.selected_index = 0

    def _visibles(self) -> List[Dict[str, Any]]:
        rol = self.usuario.role if self.usuario else None
        return [
            opcion
            for opcion in self.opciones
            if rol in opcion.get("roles", [])
        ]

    def _cabecera(self) -> ft.Control:
        nombre = (self.usuario.name if self.usuario else "") or "Usuario"
        es_admin = bool(self.usuario and self.usuario.role == "admin")
        rol = "Administrador" if es_admin else "Usuario"
        return ft.Container(
            padding=16,
            content=ft.Column(
                controls=[
                    ft.Text(nombre, weight=ft.FontWeight.BOLD),
                    ft.Text(rol, size=12, color=ft.Colors.GREY_700),
                ],
                spacing=2,
            ),
        )

    async def _cambiar(self, e: ft.Event[ft.NavigationDrawer]) -> None:
        visibles = self._visibles()
        indice = e.control.selected_index
        if not (0 <= indice < len(visibles)) or self.al_navegar is None:
            return
        resultado = self.al_navegar(visibles[indice]["clave"])
        if inspect.isawaitable(resultado):
            await resultado

    async def _cerrar_sesion(self, e: Optional[ft.Event] = None) -> None:
        if self.al_cerrar_sesion is None:
            return
        resultado = self.al_cerrar_sesion()
        if inspect.isawaitable(resultado):
            await resultado

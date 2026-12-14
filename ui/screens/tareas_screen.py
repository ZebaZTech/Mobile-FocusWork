import asyncio
from typing import Any, Awaitable, Callable, Dict, List, Optional

import flet as ft

import config
import validators
from models import Categoria, Tarea, Usuario
from services import categorias_service, tareas_service
from services.api_client import (
    ConnectionFailedError,
    NotFoundError,
    ServerError,
)
from ui.components import ErrorBanner, LoadingIndicator, StatusBadge, confirmar
from ui.forms import TareaFormDialog


class TareasScreen:
    def __init__(
        self,
        page: ft.Page,
        usuario: Usuario,
        on_error: Callable[[Exception], Awaitable[None]],
    ) -> None:
        self.page = page
        self.usuario = usuario
        self.on_error = on_error
        self.tareas: List[Tarea] = []
        self.categorias: List[Categoria] = []
        self.meta: Dict[str, int] = {
            "current_page": 1,
            "last_page": 1,
            "total": 0,
            "per_page": 50,
        }
        self._cargando = True
        self._error: Optional[str] = None
        self._tipo_error = "error"
        self._enviando = False
        self._categorias_cargadas = False
        self._filtro_estado = ""
        self._filtro_categoria = ""
        self._botones_accion: List[ft.IconButton] = []
        self._boton_nueva: Optional[ft.FilledButton] = None
        self._texto_total: Optional[ft.Text] = None
        self._filtro_estado_control: Optional[ft.Dropdown] = None
        self._filtro_categoria_control: Optional[ft.Dropdown] = None
        self._contenedor = ft.Container(expand=True)

    def build(self) -> ft.Control:
        self._boton_nueva = ft.FilledButton(
            content="Nueva tarea",
            icon=ft.Icons.ADD,
            on_click=self._nueva,
        )
        self._texto_total = ft.Text("", size=12, color=ft.Colors.GREY_700)
        encabezado = ft.Row(
            controls=[
                ft.Column(
                    controls=[
                        ft.Text(
                            "Tareas",
                            size=20,
                            weight=ft.FontWeight.BOLD,
                        ),
                        self._texto_total,
                    ],
                    spacing=2,
                    expand=True,
                ),
                self._boton_nueva,
            ],
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )
        self._filtro_estado_control = ft.Dropdown(
            label="Estado",
            value="",
            options=self._opciones_estado(),
            on_select=self._cambiar_filtro,
            expand=True,
        )
        self._filtro_categoria_control = ft.Dropdown(
            label="Categoría",
            value="",
            options=self._opciones_categoria(),
            on_select=self._cambiar_filtro,
            expand=True,
        )
        filtros = ft.Row(
            controls=[self._filtro_estado_control, self._filtro_categoria_control],
            spacing=8,
        )
        self._render()
        self.page.run_task(self._cargar)
        return ft.Column(
            controls=[encabezado, filtros, self._contenedor],
            expand=True,
            spacing=12,
        )

    def _opciones_estado(self) -> List[ft.DropdownOption]:
        opciones = [ft.DropdownOption(key="", text="Todos")]
        for clave, datos in config.ESTADOS_TAREA.items():
            opciones.append(ft.DropdownOption(key=clave, text=datos["texto"]))
        return opciones

    def _opciones_categoria(self) -> List[ft.DropdownOption]:
        opciones = [ft.DropdownOption(key="", text="Todas")]
        for categoria in self.categorias:
            if categoria.id is None:
                continue
            opciones.append(
                ft.DropdownOption(
                    key=str(categoria.id),
                    text=categoria.name or "Sin nombre",
                )
            )
        return opciones

    def _actualizar_opciones_categoria(self) -> None:
        if self._filtro_categoria_control is not None:
            self._filtro_categoria_control.options = self._opciones_categoria()

    def _filtros(self) -> Dict[str, Any]:
        filtros: Dict[str, Any] = {}
        if self._filtro_estado:
            filtros["estado"] = self._filtro_estado
        if self._filtro_categoria:
            filtros["categoria_id"] = int(self._filtro_categoria)
        return filtros

    def _render(self) -> None:
        if self._cargando:
            self._contenedor.content = LoadingIndicator(texto="Cargando tareas")
        elif self._error:
            self._contenedor.content = ErrorBanner(
                mensaje=self._error,
                tipo=self._tipo_error,
                al_reintentar=self._cargar,
            )
        else:
            self._contenedor.content = self._construir_lista()
        total = int(self.meta.get("total") or 0)
        if self._texto_total is not None:
            self._texto_total.value = "1 tarea" if total == 1 else f"{total} tareas"
        self._actualizar_botones()

    def _construir_lista(self) -> ft.Control:
        self._botones_accion = []
        if not self.tareas:
            return ft.Container(
                expand=True,
                alignment=ft.Alignment.CENTER,
                content=ft.Text("No hay tareas registradas."),
            )
        tarjetas: List[ft.Control] = []
        for tarea in self.tareas:
            tarjetas.append(self._tarjeta(tarea))
        return ft.ListView(controls=tarjetas, spacing=8, expand=True)

    def _tarjeta(self, tarea: Tarea) -> ft.Control:
        acciones: List[ft.Control] = []
        editar = ft.IconButton(
            icon=ft.Icons.EDIT_OUTLINED,
            tooltip="Editar",
            data=tarea,
            on_click=self._editar,
            disabled=self._enviando,
        )
        acciones.append(editar)
        self._botones_accion.append(editar)
        if tarea.status != "hecha":
            completar = ft.IconButton(
                icon=ft.Icons.CHECK_CIRCLE,
                tooltip="Completar",
                data=tarea,
                on_click=self._completar,
                disabled=self._enviando,
            )
            acciones.append(completar)
            self._botones_accion.append(completar)
        eliminar = ft.IconButton(
            icon=ft.Icons.DELETE_OUTLINE,
            tooltip="Eliminar",
            data=tarea,
            on_click=self._eliminar,
            disabled=self._enviando,
        )
        acciones.append(eliminar)
        self._botones_accion.append(eliminar)

        categoria = tarea.category
        nombre_categoria = (
            categoria.name if categoria and categoria.name else "Sin categoría"
        )
        color_categoria = self._color_categoria(categoria)
        completados = int(tarea.completed_cycles or 0)
        estimados = int(tarea.estimated_cycles or 0)
        return ft.Container(
            padding=12,
            border_radius=8,
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
            content=ft.Column(
                controls=[
                    ft.Row(
                        controls=[
                            ft.Text(
                                tarea.title or "Sin título",
                                weight=ft.FontWeight.BOLD,
                                expand=True,
                            ),
                            StatusBadge(estado=tarea.status),
                        ],
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    ft.Row(
                        controls=[
                            ft.Container(
                                width=12,
                                height=12,
                                border_radius=6,
                                bgcolor=color_categoria,
                            ),
                            ft.Text(nombre_categoria, size=12),
                        ],
                        spacing=6,
                    ),
                    ft.Text(
                        f"{completados} de {estimados} ciclos",
                        size=12,
                        color=ft.Colors.GREY_700,
                    ),
                    ft.Row(
                        controls=acciones,
                        alignment=ft.MainAxisAlignment.END,
                    ),
                ],
                spacing=6,
            ),
        )

    def _color_categoria(self, categoria: Optional[Categoria]) -> str:
        if categoria is None:
            return ft.Colors.GREY_300
        color = (categoria.color or "").strip()
        if color and validators.color_hex(color) is None:
            return color
        return ft.Colors.GREY_300

    def _actualizar_botones(self) -> None:
        bloqueado = self._enviando or self._cargando
        if self._boton_nueva is not None:
            self._boton_nueva.disabled = bloqueado
        if self._filtro_estado_control is not None:
            self._filtro_estado_control.disabled = bloqueado
        if self._filtro_categoria_control is not None:
            self._filtro_categoria_control.disabled = bloqueado
        for boton in self._botones_accion:
            boton.disabled = bloqueado

    async def _cargar(self) -> None:
        self._cargando = True
        self._error = None
        self._render()
        self.page.update()
        try:
            if not self._categorias_cargadas:
                self.categorias = await asyncio.to_thread(categorias_service.listar)
                self._categorias_cargadas = True
                self._actualizar_opciones_categoria()
            self.tareas, self.meta = await asyncio.to_thread(
                tareas_service.listar, self._filtros(), 1, 50
            )
        except ConnectionFailedError:
            self._tipo_error = "alerta"
            self._error = (
                "No se pudo conectar con el servidor. Revisa tu conexión e "
                "inténtalo de nuevo."
            )
        except ServerError:
            self._tipo_error = "error"
            self._error = "El servidor no está disponible. Inténtalo de nuevo."
        except Exception as exc:
            await self.on_error(exc)
        finally:
            self._cargando = False
            self._render()
            self.page.update()

    async def _cambiar_filtro(self, e: Optional[ft.Event] = None) -> None:
        if self._enviando or self._cargando:
            return
        if self._filtro_estado_control is not None:
            self._filtro_estado = self._filtro_estado_control.value or ""
        if self._filtro_categoria_control is not None:
            self._filtro_categoria = self._filtro_categoria_control.value or ""
        await self._cargar()

    def _nueva(self, e: Optional[ft.Event] = None) -> None:
        if self._enviando or self._cargando:
            return
        TareaFormDialog(
            self.page,
            self.categorias,
            tarea=None,
            on_error=self.on_error,
            al_exito=self._cargar,
        ).abrir()

    async def _editar(self, e: ft.Event[ft.IconButton]) -> None:
        if self._enviando or self._cargando:
            return
        tarea = e.control.data
        if isinstance(tarea, Tarea):
            TareaFormDialog(
                self.page,
                self.categorias,
                tarea=tarea,
                on_error=self.on_error,
                al_exito=self._cargar,
            ).abrir()

    async def _eliminar(self, e: ft.Event[ft.IconButton]) -> None:
        if self._enviando or self._cargando:
            return
        tarea = e.control.data
        if not isinstance(tarea, Tarea) or tarea.id is None:
            return
        if not await confirmar(
            self.page,
            "Eliminar tarea",
            f"¿Eliminar la tarea {tarea.title or 'seleccionada'}?",
            "Eliminar",
        ):
            return
        self._enviando = True
        self._actualizar_botones()
        self.page.update()
        try:
            await asyncio.to_thread(tareas_service.eliminar, tarea.id)
        except NotFoundError:
            self._mostrar_error("La tarea ya no existe.")
            await self._cargar()
        except (ConnectionFailedError, ServerError):
            self._mostrar_error(
                "No se pudo conectar con el servidor. Inténtalo de nuevo."
            )
        except Exception as exc:
            await self.on_error(exc)
        else:
            self._mostrar_exito("Tarea eliminada.")
            await self._cargar()
        finally:
            self._enviando = False
            self._actualizar_botones()
            self.page.update()

    async def _completar(self, e: ft.Event[ft.IconButton]) -> None:
        if self._enviando or self._cargando:
            return
        tarea = e.control.data
        if not isinstance(tarea, Tarea) or tarea.id is None:
            return
        if not await confirmar(
            self.page,
            "Completar tarea",
            f"¿Marcar como hecha la tarea {tarea.title or 'seleccionada'}?",
            "Completar",
        ):
            return
        self._enviando = True
        self._actualizar_botones()
        self.page.update()
        try:
            await asyncio.to_thread(tareas_service.completar, tarea.id)
        except NotFoundError:
            self._mostrar_error("La tarea ya no existe.")
            await self._cargar()
        except (ConnectionFailedError, ServerError):
            self._mostrar_error(
                "No se pudo conectar con el servidor. Inténtalo de nuevo."
            )
        except Exception as exc:
            await self.on_error(exc)
        else:
            self._mostrar_exito("Tarea completada.")
            await self._cargar()
        finally:
            self._enviando = False
            self._actualizar_botones()
            self.page.update()

    def _mostrar_exito(self, mensaje: str) -> None:
        self.page.show_dialog(
            ft.SnackBar(
                content=ft.Text(mensaje),
                bgcolor=config.COLOR_EXITO,
            )
        )

    def _mostrar_error(self, mensaje: str) -> None:
        self.page.show_dialog(
            ft.SnackBar(
                content=ft.Text(mensaje),
                bgcolor=config.COLOR_ERROR,
            )
        )

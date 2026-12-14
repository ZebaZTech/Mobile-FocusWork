import asyncio
from typing import Any, Awaitable, Callable, Dict, List, Optional

import flet as ft

import config
import validators
from models import Categoria, Usuario
from services import categorias_service
from services.api_client import (
    ConnectionFailedError,
    ServerError,
    ValidationError,
)
from ui.components import ErrorBanner, LoadingIndicator, confirmar


class CategoriasScreen:
    def __init__(
        self,
        page: ft.Page,
        usuario: Usuario,
        on_error: Callable[[Exception], Awaitable[None]],
    ) -> None:
        self.page = page
        self.usuario = usuario
        self.on_error = on_error
        self.es_admin = bool(usuario and usuario.role == "admin")
        self.categorias: List[Categoria] = []
        self._cargando = True
        self._error: Optional[str] = None
        self._tipo_error = "error"
        self._enviando = False
        self._botones_accion: List[ft.IconButton] = []
        self._boton_nueva: Optional[ft.FilledButton] = None
        self._contenedor = ft.Container(expand=True)
        self._dialogo_formulario: Optional[ft.AlertDialog] = None
        self._boton_guardar: Optional[ft.FilledButton] = None
        self._boton_cancelar: Optional[ft.TextButton] = None
        self._campo_nombre: Optional[ft.TextField] = None
        self._campo_color: Optional[ft.TextField] = None
        self._vista_previa: Optional[ft.Container] = None
        self._error_formulario: Optional[ft.Text] = None
        self._categoria_edicion: Optional[Categoria] = None

    def build(self) -> ft.Control:
        self._boton_nueva = ft.FilledButton(
            content="Nueva categoría",
            icon=ft.Icons.ADD,
            on_click=self._abrir_formulario_nuevo,
            visible=self.es_admin,
        )
        encabezado = ft.Row(
            controls=[
                ft.Text(
                    "Categorías",
                    size=20,
                    weight=ft.FontWeight.BOLD,
                    expand=True,
                ),
                self._boton_nueva,
            ],
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )
        self._render()
        self.page.run_task(self._cargar)
        return ft.Column(
            controls=[encabezado, self._contenedor],
            expand=True,
            spacing=12,
        )

    def _render(self) -> None:
        if self._cargando:
            self._contenedor.content = LoadingIndicator(
                texto="Cargando categorías"
            )
        elif self._error:
            self._contenedor.content = ErrorBanner(
                mensaje=self._error,
                tipo=self._tipo_error,
                al_reintentar=self._cargar,
            )
        else:
            self._contenedor.content = self._construir_lista()
        if self._boton_nueva is not None:
            self._boton_nueva.disabled = self._enviando

    def _construir_lista(self) -> ft.Control:
        self._botones_accion = []
        if not self.categorias:
            return ft.Container(
                expand=True,
                alignment=ft.Alignment.CENTER,
                content=ft.Text("No hay categorías registradas."),
            )

        filas: List[ft.Control] = []
        for categoria in self.categorias:
            acciones: List[ft.Control] = []
            if self.es_admin:
                editar = ft.IconButton(
                    icon=ft.Icons.EDIT_OUTLINED,
                    tooltip="Editar",
                    data=categoria,
                    on_click=self._editar,
                    disabled=self._enviando,
                )
                eliminar = ft.IconButton(
                    icon=ft.Icons.DELETE_OUTLINE,
                    tooltip="Eliminar",
                    data=categoria,
                    on_click=self._eliminar,
                    disabled=self._enviando,
                )
                self._botones_accion.extend([editar, eliminar])
                acciones.extend([editar, eliminar])

            tareas = int(categoria.tasks_count or 0)
            texto_tareas = "1 tarea" if tareas == 1 else f"{tareas} tareas"
            filas.append(
                ft.Container(
                    padding=12,
                    border_radius=8,
                    bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                    content=ft.Row(
                        controls=[
                            ft.Container(
                                width=32,
                                height=32,
                                border_radius=16,
                                bgcolor=self._color_categoria(categoria),
                            ),
                            ft.Column(
                                controls=[
                                    ft.Text(
                                        categoria.name or "Sin nombre",
                                        weight=ft.FontWeight.BOLD,
                                    ),
                                    ft.Text(
                                        texto_tareas,
                                        size=12,
                                        color=ft.Colors.GREY_700,
                                    ),
                                ],
                                spacing=2,
                                expand=True,
                            ),
                            *acciones,
                        ],
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                )
            )
        return ft.ListView(controls=filas, spacing=8, expand=True)

    def _color_categoria(self, categoria: Categoria) -> str:
        color = (categoria.color or "").strip()
        if color and validators.color_hex(color) is None:
            return color
        return ft.Colors.GREY_300

    async def _cargar(self) -> None:
        self._cargando = True
        self._error = None
        self._render()
        self.page.update()
        try:
            self.categorias = await asyncio.to_thread(categorias_service.listar)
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

    def _abrir_formulario_nuevo(self, e: Optional[ft.Event] = None) -> None:
        self._abrir_formulario(None)

    def _abrir_formulario(self, categoria: Optional[Categoria]) -> None:
        self._categoria_edicion = categoria
        self._campo_nombre = ft.TextField(
            label="Nombre",
            value=categoria.name if categoria else "",
            max_length=255,
            autofocus=True,
        )
        self._campo_color = ft.TextField(
            label="Color",
            value=(categoria.color or "") if categoria else "",
            hint_text="#RRGGBB",
            on_change=self._actualizar_vista_previa,
        )
        self._vista_previa = ft.Container(
            width=32,
            height=32,
            border_radius=16,
            bgcolor=(
                self._color_categoria(categoria)
                if categoria
                else ft.Colors.GREY_300
            ),
        )
        self._error_formulario = ft.Text(
            value="",
            color=config.COLOR_ERROR,
            visible=False,
        )
        self._boton_guardar = ft.FilledButton(
            content="Guardar",
            on_click=self._guardar_formulario,
            disabled=self._enviando,
        )
        self._boton_cancelar = ft.TextButton(
            content="Cancelar",
            on_click=self._cerrar_formulario,
            disabled=self._enviando,
        )
        dialogo = ft.AlertDialog(
            modal=True,
            title=ft.Text(
                "Editar categoría" if categoria else "Nueva categoría"
            ),
            content=ft.Column(
                controls=[
                    self._campo_nombre,
                    self._campo_color,
                    ft.Row(
                        controls=[
                            self._vista_previa,
                            ft.Text("Vista previa del color"),
                        ],
                        spacing=8,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    self._error_formulario,
                ],
                spacing=12,
                tight=True,
                width=360,
            ),
            actions=[
                self._boton_cancelar,
                self._boton_guardar,
            ],
        )
        dialogo.on_dismiss = lambda e=None: self._limpiar_formulario(dialogo)
        self._dialogo_formulario = dialogo
        self.page.show_dialog(dialogo)

    def _cerrar_formulario(self, e: Optional[ft.Event] = None) -> None:
        self.page.pop_dialog()

    def _limpiar_formulario(self, dialogo: ft.AlertDialog) -> None:
        if self._dialogo_formulario is not dialogo:
            return
        self._dialogo_formulario = None
        self._boton_guardar = None
        self._boton_cancelar = None
        self._campo_nombre = None
        self._campo_color = None
        self._vista_previa = None
        self._error_formulario = None
        self._categoria_edicion = None

    def _actualizar_vista_previa(self, e: Optional[ft.Event] = None) -> None:
        if self._campo_color is None or self._vista_previa is None:
            return
        color = (self._campo_color.value or "").strip()
        if color and validators.color_hex(color) is None:
            self._vista_previa.bgcolor = color
        else:
            self._vista_previa.bgcolor = ft.Colors.GREY_300
        self.page.update()

    def _texto_error(self, valor: Any) -> Optional[str]:
        if isinstance(valor, list) and valor:
            return str(valor[0])
        if isinstance(valor, str) and valor:
            return valor
        return None

    def _aplicar_errores(self, errors: Dict[str, Any]) -> None:
        if self._campo_nombre is not None:
            self._campo_nombre.error = self._texto_error(errors.get("name"))
        if self._campo_color is not None:
            self._campo_color.error = self._texto_error(errors.get("color"))
        otros = [
            texto
            for campo, valor in errors.items()
            if campo not in ("name", "color")
            for texto in [self._texto_error(valor)]
            if texto
        ]
        if self._error_formulario is not None:
            self._error_formulario.value = otros[0] if otros else ""
            self._error_formulario.visible = bool(otros)
        self.page.update()

    def _mostrar_error_formulario(self, mensaje: str) -> None:
        if self._error_formulario is not None:
            self._error_formulario.value = mensaje
            self._error_formulario.visible = True
            self.page.update()

    def _validar_nombre(self, valor: str) -> Optional[str]:
        return (
            validators.required(valor)
            or validators.min_length(valor, 1)
            or validators.max_length(valor, 255)
            or validators.sin_caracteres_especiales(valor)
        )

    def _actualizar_botones(self) -> None:
        bloqueado = self._enviando
        if self._boton_nueva is not None:
            self._boton_nueva.disabled = bloqueado
        if self._boton_guardar is not None:
            self._boton_guardar.disabled = bloqueado
        if self._boton_cancelar is not None:
            self._boton_cancelar.disabled = bloqueado
        for boton in self._botones_accion:
            boton.disabled = bloqueado

    async def _guardar_formulario(self, e: Optional[ft.Event] = None) -> None:
        if (
            self._enviando
            or self._campo_nombre is None
            or self._campo_color is None
        ):
            return
        self._enviando = True
        self._actualizar_botones()
        self.page.update()
        try:
            nombre = (self._campo_nombre.value or "").strip()
            color = (self._campo_color.value or "").strip()
            self._campo_nombre.error = self._validar_nombre(nombre)
            self._campo_color.error = validators.color_hex(color)
            if self._campo_nombre.error or self._campo_color.error:
                self.page.update()
                return

            datos = {"name": nombre, "color": color or None}
            editando = self._categoria_edicion
            if editando:
                mensaje = f"¿Guardar los cambios de la categoría {nombre}?"
                texto_confirmar = "Guardar"
            else:
                mensaje = f"¿Crear la categoría {nombre}?"
                texto_confirmar = "Crear"
            if not await confirmar(
                self.page, "Confirmar", mensaje, texto_confirmar
            ):
                return

            mensaje_exito = ""
            try:
                if editando and editando.id is not None:
                    await asyncio.to_thread(
                        categorias_service.actualizar, editando.id, datos
                    )
                    mensaje_exito = "Categoría actualizada."
                else:
                    await asyncio.to_thread(categorias_service.crear, datos)
                    mensaje_exito = "Categoría creada."
            except ValidationError as exc:
                self._aplicar_errores(exc.errors)
                return
            except (ConnectionFailedError, ServerError):
                self._mostrar_error_formulario(
                    "No se pudo conectar con el servidor. Inténtalo de nuevo."
                )
                return
            except Exception as exc:
                await self.on_error(exc)
                return
            else:
                if self._dialogo_formulario is not None:
                    self.page.pop_dialog()
                self._mostrar_exito(mensaje_exito)
                await self._cargar()
        finally:
            self._enviando = False
            self._actualizar_botones()
            self.page.update()

    async def _editar(self, e: ft.Event[ft.IconButton]) -> None:
        if self._enviando:
            return
        categoria = e.control.data
        if isinstance(categoria, Categoria):
            self._abrir_formulario(categoria)

    async def _eliminar(self, e: ft.Event[ft.IconButton]) -> None:
        if self._enviando:
            return
        categoria = e.control.data
        if not isinstance(categoria, Categoria) or categoria.id is None:
            return
        nombre = categoria.name or "esta categoría"
        confirmado = await confirmar(
            self.page,
            "Eliminar categoría",
            (
                f"¿Eliminar la categoría {nombre}? Las tareas de esa categoría "
                "se conservarán sin categoría."
            ),
            "Eliminar",
        )
        if not confirmado:
            return

        self._enviando = True
        self._actualizar_botones()
        self.page.update()
        try:
            await asyncio.to_thread(categorias_service.eliminar, categoria.id)
        except (ConnectionFailedError, ServerError):
            self.page.show_dialog(
                ft.SnackBar(
                    content=ft.Text(
                        "No se pudo conectar con el servidor. Inténtalo de nuevo."
                    ),
                    bgcolor=config.COLOR_ERROR,
                )
            )
        except Exception as exc:
            await self.on_error(exc)
        else:
            self._mostrar_exito("Categoría eliminada.")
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

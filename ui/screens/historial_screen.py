import asyncio
from datetime import date, datetime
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


class HistorialScreen:
    POR_PAGINA = 10
    COLUMNAS_ORDEN = {0: "title", 2: "status", 4: "created_at"}
    INDICES_ORDEN = {valor: clave for clave, valor in COLUMNAS_ORDEN.items()}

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
            "per_page": self.POR_PAGINA,
        }
        self.pagina = 1
        self._q = ""
        self._estado = ""
        self._categoria_id = ""
        self._desde: Optional[date] = None
        self._hasta: Optional[date] = None
        self._orden = "created_at"
        self._direccion = "desc"
        self._cargando = True
        self._error: Optional[str] = None
        self._tipo_error = "error"
        self._enviando = False
        self._categorias_cargadas = False
        self._botones_accion: List[ft.IconButton] = []
        self._q_control: Optional[ft.TextField] = None
        self._estado_control: Optional[ft.Dropdown] = None
        self._categoria_control: Optional[ft.Dropdown] = None
        self._desde_control: Optional[ft.TextField] = None
        self._hasta_control: Optional[ft.TextField] = None
        self._error_fechas: Optional[ft.Text] = None
        self._boton_buscar: Optional[ft.IconButton] = None
        self._boton_limpiar: Optional[ft.OutlinedButton] = None
        self._boton_anterior: Optional[ft.TextButton] = None
        self._boton_siguiente: Optional[ft.TextButton] = None
        self._pagina_texto: Optional[ft.Text] = None
        self._contenedor = ft.Container(expand=True)
        self._picker_desde = ft.DatePicker(
            first_date=date(2000, 1, 1),
            last_date=date(2100, 12, 31),
            on_change=self._cambio_desde,
        )
        self._picker_hasta = ft.DatePicker(
            first_date=date(2000, 1, 1),
            last_date=date(2100, 12, 31),
            on_change=self._cambio_hasta,
        )

    def build(self) -> ft.Control:
        self._q_control = ft.TextField(
            label="Buscar",
            hint_text="Título o notas",
            expand=True,
            max_length=255,
            on_submit=self._buscar,
        )
        self._estado_control = ft.Dropdown(
            label="Estado",
            value="",
            options=self._opciones_estado(),
            on_select=self._cambiar_filtro,
            expand=True,
        )
        self._categoria_control = ft.Dropdown(
            label="Categoría",
            value="",
            options=self._opciones_categoria(),
            on_select=self._cambiar_filtro,
            expand=True,
        )
        self._desde_control = ft.TextField(
            label="Desde",
            hint_text="dd/mm/aaaa",
            read_only=True,
            on_click=self._abrir_desde,
            suffix_icon=ft.Icons.CALENDAR_MONTH,
            expand=True,
        )
        self._hasta_control = ft.TextField(
            label="Hasta",
            hint_text="dd/mm/aaaa",
            read_only=True,
            on_click=self._abrir_hasta,
            suffix_icon=ft.Icons.CALENDAR_MONTH,
            expand=True,
        )
        self._error_fechas = ft.Text(
            value="",
            color=config.COLOR_ERROR,
            visible=False,
        )
        self._boton_buscar = ft.IconButton(
            icon=ft.Icons.SEARCH,
            tooltip="Buscar",
            on_click=self._buscar,
        )
        self._boton_limpiar = ft.OutlinedButton(
            content="Limpiar filtros",
            icon=ft.Icons.CLEAR,
            on_click=self._limpiar,
        )
        self._boton_anterior = ft.TextButton(
            content="Anterior",
            on_click=self._anterior,
        )
        self._boton_siguiente = ft.TextButton(
            content="Siguiente",
            on_click=self._siguiente,
        )
        self._pagina_texto = ft.Text("")

        filtros = ft.Column(
            controls=[
                ft.Row(
                    controls=[
                        self._q_control,
                        self._boton_buscar,
                    ],
                    spacing=8,
                ),
                ft.Row(
                    controls=[self._estado_control, self._categoria_control],
                    spacing=8,
                ),
                ft.Row(
                    controls=[self._desde_control, self._hasta_control],
                    spacing=8,
                ),
                ft.Row(
                    controls=[
                        self._error_fechas,
                        self._boton_limpiar,
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                ),
            ],
            spacing=8,
        )
        self._render()
        self.page.run_task(self._cargar)
        return ft.Column(
            controls=[filtros, self._contenedor],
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
        if self._categoria_control is not None:
            self._categoria_control.options = self._opciones_categoria()

    def _filtros(self) -> Dict[str, Any]:
        filtros: Dict[str, Any] = {
            "orden": self._orden,
            "direccion": self._direccion,
        }
        if self._q:
            filtros["q"] = self._q
        if self._estado:
            filtros["estado"] = self._estado
        if self._categoria_id:
            filtros["categoria_id"] = int(self._categoria_id)
        if self._desde is not None:
            filtros["desde"] = self._desde.isoformat()
        if self._hasta is not None:
            filtros["hasta"] = self._hasta.isoformat()
        return filtros

    def _render(self) -> None:
        if self._cargando:
            self._contenedor.content = LoadingIndicator(texto="Cargando historial")
        elif self._error:
            self._contenedor.content = ErrorBanner(
                mensaje=self._error,
                tipo=self._tipo_error,
                al_reintentar=self._cargar,
            )
        else:
            tabla = ft.Row(
                controls=[self._construir_tabla()],
                scroll=ft.ScrollMode.AUTO,
                expand=True,
            )
            paginacion = ft.Row(
                controls=[
                    self._boton_anterior,
                    self._pagina_texto,
                    self._boton_siguiente,
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            )
            self._contenedor.content = ft.Column(
                controls=[tabla, paginacion],
                expand=True,
                spacing=8,
            )
        self._actualizar_paginacion()
        self._actualizar_botones()

    def _construir_tabla(self) -> ft.DataTable:
        self._botones_accion = []
        filas = [self._fila(tarea) for tarea in self.tareas]
        columnas = [
            ft.DataColumn(
                label=ft.Text("Título"),
                on_sort=self._ordenar,
            ),
            ft.DataColumn(label=ft.Text("Categoría")),
            ft.DataColumn(
                label=ft.Text("Estado"),
                on_sort=self._ordenar,
            ),
            ft.DataColumn(label=ft.Text("Ciclos")),
            ft.DataColumn(
                label=ft.Text("Fecha de creación"),
                on_sort=self._ordenar,
            ),
            ft.DataColumn(label=ft.Text("Acciones")),
        ]
        return ft.DataTable(
            columns=columnas,
            rows=filas,
            sort_column_index=self.INDICES_ORDEN.get(self._orden),
            sort_ascending=self._direccion == "asc",
            column_spacing=20,
        )

    def _fila(self, tarea: Tarea) -> ft.DataRow:
        editar = ft.IconButton(
            icon=ft.Icons.EDIT_OUTLINED,
            tooltip="Editar",
            data=tarea,
            on_click=self._editar,
            disabled=self._enviando,
        )
        eliminar = ft.IconButton(
            icon=ft.Icons.DELETE_OUTLINE,
            tooltip="Eliminar",
            data=tarea,
            on_click=self._eliminar,
            disabled=self._enviando,
        )
        self._botones_accion.extend([editar, eliminar])
        categoria = tarea.category
        nombre_categoria = (
            categoria.name if categoria and categoria.name else "Sin categoría"
        )
        completados = int(tarea.completed_cycles or 0)
        estimados = int(tarea.estimated_cycles or 0)
        return ft.DataRow(
            cells=[
                ft.DataCell(ft.Text(tarea.title or "Sin título")),
                ft.DataCell(
                    ft.Row(
                        controls=[
                            ft.Container(
                                width=12,
                                height=12,
                                border_radius=6,
                                bgcolor=self._color_categoria(categoria),
                            ),
                            ft.Text(nombre_categoria),
                        ],
                        spacing=6,
                    )
                ),
                ft.DataCell(StatusBadge(estado=tarea.status)),
                ft.DataCell(ft.Text(f"{completados} de {estimados}")),
                ft.DataCell(ft.Text(self._fecha_mostrada(tarea.created_at))),
                ft.DataCell(ft.Row(controls=[editar, eliminar], tight=True)),
            ]
        )

    def _color_categoria(self, categoria: Optional[Categoria]) -> str:
        if categoria is None:
            return ft.Colors.GREY_300
        color = (categoria.color or "").strip()
        if color and validators.color_hex(color) is None:
            return color
        return ft.Colors.GREY_300

    def _fecha_mostrada(self, valor: Any) -> str:
        fecha = self._normalizar_fecha(valor)
        if fecha is None:
            return ""
        return f"{fecha.day:02d}/{fecha.month:02d}/{fecha.year:04d}"

    def _normalizar_fecha(self, valor: Any) -> Optional[date]:
        if isinstance(valor, datetime):
            return valor.date()
        if isinstance(valor, date):
            return valor
        if isinstance(valor, str):
            text = valor.strip()
            if not text:
                return None
            try:
                return date.fromisoformat(text[:10])
            except ValueError:
                return None
        return None

    def _fecha_evento(self, e: Optional[ft.Event]) -> Optional[date]:
        valor = getattr(e, "data", None)
        control = getattr(e, "control", None)
        if control is not None and getattr(control, "value", None) is not None:
            valor = control.value
        return self._normalizar_fecha(valor)

    def _actualizar_paginacion(self) -> None:
        ultima = max(1, int(self.meta.get("last_page") or 1))
        total = int(self.meta.get("total") or 0)
        if self._pagina_texto is not None:
            self._pagina_texto.value = (
                f"Página {self.pagina} de {ultima} ({total} registros)"
            )
        bloqueado = self._enviando or self._cargando
        if self._boton_anterior is not None:
            self._boton_anterior.disabled = bloqueado or self.pagina <= 1
        if self._boton_siguiente is not None:
            self._boton_siguiente.disabled = bloqueado or self.pagina >= ultima

    def _actualizar_botones(self) -> None:
        bloqueado = self._enviando or self._cargando
        for control in (
            self._q_control,
            self._estado_control,
            self._categoria_control,
            self._desde_control,
            self._hasta_control,
            self._boton_buscar,
            self._boton_limpiar,
        ):
            if control is not None:
                control.disabled = bloqueado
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
                tareas_service.listar,
                self._filtros(),
                self.pagina,
                self.POR_PAGINA,
            )
            ultima = max(1, int(self.meta.get("last_page") or 1))
            if self.pagina > ultima:
                self.pagina = ultima
                self.tareas, self.meta = await asyncio.to_thread(
                    tareas_service.listar,
                    self._filtros(),
                    self.pagina,
                    self.POR_PAGINA,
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

    async def _recargar_filtros(self) -> None:
        error = validators.rango_fechas(self._desde, self._hasta)
        if self._error_fechas is not None:
            self._error_fechas.value = error or ""
            self._error_fechas.visible = bool(error)
        self.page.update()
        if error:
            return
        self.pagina = 1
        await self._cargar()

    async def _buscar(self, e: Optional[ft.Event] = None) -> None:
        if self._enviando or self._cargando:
            return
        if self._q_control is not None:
            self._q = (self._q_control.value or "").strip()
        await self._recargar_filtros()

    async def _cambiar_filtro(self, e: Optional[ft.Event] = None) -> None:
        if self._enviando or self._cargando:
            return
        if self._estado_control is not None:
            self._estado = self._estado_control.value or ""
        if self._categoria_control is not None:
            self._categoria_id = self._categoria_control.value or ""
        await self._recargar_filtros()

    def _abrir_desde(self, e: Optional[ft.Event] = None) -> None:
        if self._desde is not None:
            self._picker_desde.value = self._desde
        self.page.show_dialog(self._picker_desde)

    def _abrir_hasta(self, e: Optional[ft.Event] = None) -> None:
        if self._hasta is not None:
            self._picker_hasta.value = self._hasta
        self.page.show_dialog(self._picker_hasta)

    async def _cambio_desde(self, e: Optional[ft.Event] = None) -> None:
        if self._enviando or self._cargando:
            return
        fecha = self._fecha_evento(e)
        if fecha is None:
            return
        self._desde = fecha
        if self._desde_control is not None:
            self._desde_control.value = self._fecha_mostrada(fecha)
        await self._recargar_filtros()

    async def _cambio_hasta(self, e: Optional[ft.Event] = None) -> None:
        if self._enviando or self._cargando:
            return
        fecha = self._fecha_evento(e)
        if fecha is None:
            return
        self._hasta = fecha
        if self._hasta_control is not None:
            self._hasta_control.value = self._fecha_mostrada(fecha)
        await self._recargar_filtros()

    async def _limpiar(self, e: Optional[ft.Event] = None) -> None:
        if self._enviando or self._cargando:
            return
        self._q = ""
        self._estado = ""
        self._categoria_id = ""
        self._desde = None
        self._hasta = None
        self._orden = "created_at"
        self._direccion = "desc"
        self.pagina = 1
        if self._q_control is not None:
            self._q_control.value = ""
        if self._estado_control is not None:
            self._estado_control.value = ""
        if self._categoria_control is not None:
            self._categoria_control.value = ""
        if self._desde_control is not None:
            self._desde_control.value = ""
        if self._hasta_control is not None:
            self._hasta_control.value = ""
        if self._error_fechas is not None:
            self._error_fechas.value = ""
            self._error_fechas.visible = False
        self._picker_desde.value = None
        self._picker_hasta.value = None
        await self._cargar()

    async def _anterior(self, e: Optional[ft.Event] = None) -> None:
        if self._enviando or self._cargando or self.pagina <= 1:
            return
        self.pagina -= 1
        await self._cargar()

    async def _siguiente(self, e: Optional[ft.Event] = None) -> None:
        ultima = max(1, int(self.meta.get("last_page") or 1))
        if self._enviando or self._cargando or self.pagina >= ultima:
            return
        self.pagina += 1
        await self._cargar()

    async def _ordenar(self, e: Any) -> None:
        if self._enviando or self._cargando:
            return
        campo = self.COLUMNAS_ORDEN.get(getattr(e, "column_index", -1))
        if campo is None:
            return
        self._orden = campo
        self._direccion = "asc" if getattr(e, "ascending", False) else "desc"
        self.pagina = 1
        await self._cargar()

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
        self._actualizar_paginacion()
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
            self._actualizar_paginacion()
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

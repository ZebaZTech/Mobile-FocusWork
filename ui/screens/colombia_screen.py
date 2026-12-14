import asyncio
from typing import Awaitable, Callable, Dict, List, Optional, Tuple

import flet as ft

import config
from models import Ciudad, Departamento
from services import colombia_service
from services.api_client import (
    ConnectionFailedError,
    NotFoundError,
    ServerError,
)
from ui.components import ErrorBanner, LoadingIndicator

POR_PAGINA_CIUDADES = 20
MENSAJE_SERVICIO_NO_DISPONIBLE = (
    "El servicio de información de Colombia no está disponible en este "
    "momento."
)


class ColombiaScreen:
    def __init__(
        self,
        page: ft.Page,
        on_error: Callable[[Exception], Awaitable[None]],
    ) -> None:
        self.page = page
        self.on_error = on_error
        self.departamentos: List[Departamento] = []
        self.ciudades: List[Ciudad] = []
        self._ancho = min(
            420,
            max(280, int((page.width or config.WINDOW_WIDTH) - 32)),
        )
        self._departamento_seleccionado = ""
        self._pagina_ciudades = 1
        self._ciudades_meta: Dict[str, int] = {
            "current_page": 1,
            "last_page": 1,
            "total": 0,
            "per_page": POR_PAGINA_CIUDADES,
        }
        self._departamentos_cargando = True
        self._departamentos_error: Optional[Tuple[str, str]] = None
        self._ciudades_cargando = False
        self._ciudades_error: Optional[Tuple[str, str]] = None
        self.departamento_detalle: Optional[Departamento] = None
        self._detalle_cargando = False
        self._detalle_error: Optional[Tuple[str, str]] = None
        self._detalle_solicitud = 0

        self._dropdown_departamento = ft.Dropdown(
            label="Departamento",
            value="",
            options=[],
            on_select=self._elegir_departamento,
            expand=True,
        )
        self._departamentos_aviso = ft.Container()
        self._detalle_contenedor = ft.Container()
        self._ciudades_contenedor = ft.Container()
        self._boton_anterior = ft.TextButton(
            content="Anterior",
            on_click=self._anterior,
        )
        self._boton_siguiente = ft.TextButton(
            content="Siguiente",
            on_click=self._siguiente,
        )
        self._texto_pagina = ft.Text("")

    def build(self) -> ft.Control:
        self._render_departamentos()
        self._render_detalle()
        self._render_ciudades()
        self.page.run_task(self._cargar_departamentos)

        contenido = ft.Column(
            controls=[
                self._seccion(
                    "Departamento",
                    ft.Column(
                        controls=[
                            self._departamentos_aviso,
                            self._dropdown_departamento,
                        ],
                        spacing=6,
                    ),
                ),
                self._seccion(
                    "Detalle",
                    self._detalle_contenedor,
                ),
                self._seccion(
                    "Ciudades",
                    self._ciudades_contenedor,
                ),
            ],
            spacing=12,
        )
        return ft.Column(
            controls=[ft.Container(width=self._ancho, content=contenido)],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            expand=True,
            scroll=ft.ScrollMode.AUTO,
        )

    def _seccion(self, titulo: str, contenido: ft.Control) -> ft.Control:
        return ft.Container(
            width=self._ancho,
            padding=12,
            border_radius=12,
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
            content=ft.Column(
                controls=[
                    ft.Text(
                        titulo,
                        size=14,
                        weight=ft.FontWeight.BOLD,
                        color=ft.Colors.ON_SURFACE,
                    ),
                    contenido,
                ],
                spacing=8,
            ),
        )

    def _actualizar(self) -> None:
        try:
            self.page.update()
        except Exception:
            pass

    def _render_departamentos(self) -> None:
        if self._departamentos_cargando:
            self._departamentos_aviso.content = LoadingIndicator(
                texto="Cargando departamentos"
            )
        elif self._departamentos_error is not None:
            mensaje, tipo = self._departamentos_error
            self._departamentos_aviso.content = ErrorBanner(
                mensaje=mensaje,
                tipo=tipo,
                al_reintentar=self._cargar_departamentos,
            )
        elif not self.departamentos:
            self._departamentos_aviso.content = ft.Text(
                "No hay departamentos disponibles.",
                color=ft.Colors.ON_SURFACE_VARIANT,
            )
        else:
            self._departamentos_aviso.content = None
        self._dropdown_departamento.disabled = (
            self._departamentos_cargando
            or self._departamentos_error is not None
        )

    @staticmethod
    def _formatear_entero(valor: int) -> str:
        return f"{int(valor):,}".replace(",", ".")

    @staticmethod
    def _formatear_superficie(valor: float) -> str:
        texto = f"{float(valor):,.2f}"
        entero, decimales = texto.split(".")
        entero = entero.replace(",", ".")
        if decimales == "00":
            return f"{entero} km²"
        return f"{entero},{decimales.rstrip('0')} km²"

    def _campo_detalle(self, etiqueta: str, valor: str) -> ft.Control:
        return ft.Column(
            controls=[
                ft.Text(
                    etiqueta,
                    size=11,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                ),
                ft.Text(valor, size=13, color=ft.Colors.ON_SURFACE),
            ],
            spacing=0,
        )

    def _tarjeta_detalle(self, departamento: Departamento) -> ft.Control:
        campos: List[ft.Control] = []
        if isinstance(departamento.name, str) and departamento.name.strip():
            campos.append(
                ft.Text(
                    departamento.name.strip(),
                    size=16,
                    weight=ft.FontWeight.BOLD,
                    color=ft.Colors.ON_SURFACE,
                )
            )
        if (
            isinstance(departamento.description, str)
            and departamento.description.strip()
        ):
            campos.append(
                self._campo_detalle(
                    "Descripción", departamento.description.strip()
                )
            )
        if departamento.population is not None:
            campos.append(
                self._campo_detalle(
                    "Población",
                    self._formatear_entero(departamento.population),
                )
            )
        if departamento.surface is not None:
            campos.append(
                self._campo_detalle(
                    "Superficie",
                    self._formatear_superficie(departamento.surface),
                )
            )
        if (
            isinstance(departamento.phone_prefix, str)
            and departamento.phone_prefix.strip()
        ):
            campos.append(
                self._campo_detalle(
                    "Prefijo telefónico",
                    departamento.phone_prefix.strip(),
                )
            )
        if not campos:
            campos.append(
                ft.Text(
                    "Sin información adicional.",
                    color=ft.Colors.ON_SURFACE_VARIANT,
                )
            )
        return ft.Container(
            padding=12,
            border_radius=10,
            bgcolor=ft.Colors.SURFACE_CONTAINER,
            content=ft.Column(controls=campos, spacing=8),
        )

    def _render_detalle(self) -> None:
        if not self._departamento_seleccionado:
            self._detalle_contenedor.content = ft.Text(
                "Selecciona un departamento para ver su detalle.",
                color=ft.Colors.ON_SURFACE_VARIANT,
            )
        elif self._detalle_cargando:
            self._detalle_contenedor.content = LoadingIndicator(
                texto="Cargando detalle"
            )
        elif self._detalle_error is not None:
            mensaje, tipo = self._detalle_error
            self._detalle_contenedor.content = ErrorBanner(
                mensaje=mensaje,
                tipo=tipo,
                al_reintentar=self._cargar_detalle,
            )
        elif self.departamento_detalle is None:
            self._detalle_contenedor.content = ft.Text(
                "Sin información para este departamento.",
                color=ft.Colors.ON_SURFACE_VARIANT,
            )
        else:
            self._detalle_contenedor.content = self._tarjeta_detalle(
                self.departamento_detalle
            )

    def _render_ciudades(self) -> None:
        if not self._departamento_seleccionado:
            self._ciudades_contenedor.content = ft.Text(
                "Selecciona un departamento para ver sus ciudades.",
                color=ft.Colors.ON_SURFACE_VARIANT,
            )
            self._actualizar_paginacion()
            return
        if self._ciudades_cargando:
            self._ciudades_contenedor.content = LoadingIndicator(
                texto="Cargando ciudades"
            )
        elif self._ciudades_error is not None:
            mensaje, tipo = self._ciudades_error
            self._ciudades_contenedor.content = ErrorBanner(
                mensaje=mensaje,
                tipo=tipo,
                al_reintentar=self._cargar_ciudades,
            )
        elif not self.ciudades:
            self._ciudades_contenedor.content = ft.Text(
                "No hay ciudades para este departamento.",
                color=ft.Colors.ON_SURFACE_VARIANT,
            )
        else:
            filas = [self._fila_ciudad(ciudad) for ciudad in self.ciudades]
            paginacion = ft.Row(
                controls=[
                    self._boton_anterior,
                    self._texto_pagina,
                    self._boton_siguiente,
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            )
            self._ciudades_contenedor.content = ft.Column(
                controls=[
                    ft.Column(controls=filas, spacing=6),
                    paginacion,
                ],
                spacing=8,
            )
        self._actualizar_paginacion()

    def _fila_ciudad(self, ciudad: Ciudad) -> ft.Control:
        return ft.Container(
            padding=8,
            border_radius=8,
            bgcolor=ft.Colors.SURFACE_CONTAINER,
            content=ft.Text(
                ciudad.name or "Sin nombre",
                weight=ft.FontWeight.BOLD,
            ),
        )

    def _actualizar_paginacion(self) -> None:
        ultima = max(1, int(self._ciudades_meta.get("last_page") or 1))
        self._texto_pagina.value = (
            f"Página {self._pagina_ciudades} de {ultima}"
        )
        bloqueado = self._ciudades_cargando
        self._boton_anterior.disabled = (
            bloqueado or self._pagina_ciudades <= 1
        )
        self._boton_siguiente.disabled = (
            bloqueado or self._pagina_ciudades >= ultima
        )

    def _mensaje_error(
        self, exc: Exception
    ) -> Optional[Tuple[str, str]]:
        if isinstance(exc, ConnectionFailedError):
            return (
                "No se pudo conectar con el servidor. Revisa tu conexión e "
                "inténtalo de nuevo.",
                "alerta",
            )
        if isinstance(exc, ServerError):
            if exc.status_code == 503:
                return MENSAJE_SERVICIO_NO_DISPONIBLE, "error"
            return (
                "El servidor no está disponible. Inténtalo de nuevo.",
                "error",
            )
        return None

    async def _cargar_departamentos(self) -> None:
        self._departamentos_cargando = True
        self._departamentos_error = None
        self._render_departamentos()
        self._render_ciudades()
        self._actualizar()
        try:
            self.departamentos, _ = await asyncio.to_thread(
                colombia_service.listar_departamentos, 1, 50
            )
        except Exception as exc:
            aviso = self._mensaje_error(exc)
            if aviso is None:
                self._departamentos_error = (
                    "No se pudieron cargar los departamentos.",
                    "error",
                )
                await self.on_error(exc)
            else:
                self._departamentos_error = aviso
        else:
            opciones = [ft.DropdownOption(key="", text="Selecciona")]
            for departamento in self.departamentos:
                if departamento.id is None:
                    continue
                opciones.append(
                    ft.DropdownOption(
                        key=str(departamento.id),
                        text=departamento.name or "Sin nombre",
                    )
                )
            self._dropdown_departamento.options = opciones
            self._dropdown_departamento.value = ""
            self._departamento_seleccionado = ""
            self._detalle_solicitud += 1
            self.departamento_detalle = None
            self._detalle_cargando = False
            self._detalle_error = None
            self.ciudades = []
            self._pagina_ciudades = 1
        finally:
            self._departamentos_cargando = False
            self._render_departamentos()
            self._render_detalle()
            self._render_ciudades()
            self._actualizar()

    async def _elegir_departamento(
        self, e: Optional[ft.Event] = None
    ) -> None:
        self._departamento_seleccionado = (
            self._dropdown_departamento.value or ""
        )
        self.ciudades = []
        self._pagina_ciudades = 1
        self._ciudades_error = None
        self._detalle_solicitud += 1
        self.departamento_detalle = None
        self._detalle_cargando = False
        self._detalle_error = None
        if not self._departamento_seleccionado:
            self._render_detalle()
            self._render_ciudades()
            self._actualizar()
            return
        await asyncio.gather(self._cargar_detalle(), self._cargar_ciudades())

    async def _cargar_detalle(self) -> None:
        if not self._departamento_seleccionado:
            return
        solicitud = self._detalle_solicitud
        self._detalle_cargando = True
        self._detalle_error = None
        self._render_detalle()
        self._actualizar()
        detalle: Optional[Departamento] = None
        error: Optional[Tuple[str, str]] = None
        try:
            departamento_id = int(self._departamento_seleccionado)
            detalle = await asyncio.to_thread(
                colombia_service.obtener_departamento, departamento_id
            )
        except NotFoundError:
            error = ("No se encontró el departamento.", "error")
        except Exception as exc:
            aviso = self._mensaje_error(exc)
            if aviso is None:
                error = ("No se pudo cargar el detalle.", "error")
                await self.on_error(exc)
            else:
                error = aviso
        if solicitud != self._detalle_solicitud:
            return
        if error is not None:
            self.departamento_detalle = None
            self._detalle_error = error
        else:
            self.departamento_detalle = detalle
        self._detalle_cargando = False
        self._render_detalle()
        self._actualizar()

    async def _cargar_ciudades(self) -> None:
        if not self._departamento_seleccionado:
            return
        self._ciudades_cargando = True
        self._ciudades_error = None
        self._render_ciudades()
        self._actualizar()
        try:
            departamento_id = int(self._departamento_seleccionado)
            self.ciudades, self._ciudades_meta = await asyncio.to_thread(
                colombia_service.listar_ciudades,
                departamento_id,
                self._pagina_ciudades,
                POR_PAGINA_CIUDADES,
            )
            ultima = max(
                1, int(self._ciudades_meta.get("last_page") or 1)
            )
            if self._pagina_ciudades > ultima:
                self._pagina_ciudades = ultima
                self.ciudades, self._ciudades_meta = await asyncio.to_thread(
                    colombia_service.listar_ciudades,
                    departamento_id,
                    self._pagina_ciudades,
                    POR_PAGINA_CIUDADES,
                )
        except Exception as exc:
            aviso = self._mensaje_error(exc)
            if aviso is None:
                self._ciudades_error = (
                    "No se pudieron cargar las ciudades.",
                    "error",
                )
                await self.on_error(exc)
            else:
                self._ciudades_error = aviso
        finally:
            self._ciudades_cargando = False
            self._render_ciudades()
            self._actualizar()

    async def _anterior(self, e: Optional[ft.Event] = None) -> None:
        if self._ciudades_cargando or self._pagina_ciudades <= 1:
            return
        self._pagina_ciudades -= 1
        await self._cargar_ciudades()

    async def _siguiente(self, e: Optional[ft.Event] = None) -> None:
        ultima = max(1, int(self._ciudades_meta.get("last_page") or 1))
        if self._ciudades_cargando or self._pagina_ciudades >= ultima:
            return
        self._pagina_ciudades += 1
        await self._cargar_ciudades()

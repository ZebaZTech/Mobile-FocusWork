import asyncio
import logging
from typing import Awaitable, Callable, Dict, List, Tuple

import flet as ft

import config
import validators
from models import Categoria, Resumen, SesionEnfoque, Tarea, Usuario
from services import (
    categorias_service,
    estadisticas,
    resumen_service,
    sesiones_service,
    tareas_service,
)
from services.api_client import (
    ApiError,
    ConnectionFailedError,
    ServerError,
)
from ui import charts
from ui.components import ErrorBanner, LoadingIndicator, StatusBadge

logger = logging.getLogger(__name__)

LIMITE_PAGINAS_SESIONES = 10
POR_PAGINA_SESIONES = 50
SECCIONES = ("resumen", "sesiones", "tareas", "categorias")


def _recolectar_sesiones() -> List[SesionEnfoque]:
    desde = estadisticas.rango_desde_semanas(6).isoformat()
    filtros = {"completada": True, "desde": desde}
    sesiones: List[SesionEnfoque] = []
    for pagina in range(1, LIMITE_PAGINAS_SESIONES + 1):
        lote, meta = sesiones_service.listar(
            filtros, pagina, POR_PAGINA_SESIONES
        )
        sesiones.extend(lote)
        if pagina >= int(meta.get("last_page") or 1):
            break
    return sesiones


class DashboardScreen:
    def __init__(
        self,
        page: ft.Page,
        usuario: Usuario,
        on_error: Callable[[Exception], Awaitable[None]],
    ) -> None:
        self.page = page
        self.usuario = usuario
        self.on_error = on_error
        self.resumen = Resumen()
        self.sesiones: List[SesionEnfoque] = []
        self.tareas_recientes: List[Tarea] = []
        self.categorias: List[Categoria] = []
        self.total_tareas = 0
        self._cargando = True
        self._errores: Dict[str, Tuple[str, str]] = {}
        self._boton_actualizar = None
        self._contenedor = ft.Container()
        self._ancho = min(
            420,
            max(280, int((page.width or config.WINDOW_WIDTH) - 32)),
        )

    def build(self) -> ft.Control:
        saludo = self.usuario.name or self.usuario.email or "usuario"
        self._boton_actualizar = ft.IconButton(
            icon=ft.Icons.REFRESH,
            tooltip="Actualizar",
            on_click=self._actualizar,
            disabled=True,
        )
        encabezado = ft.Row(
            controls=[
                ft.Column(
                    controls=[
                        ft.Text(
                            f"Hola, {saludo}",
                            size=18,
                            weight=ft.FontWeight.BOLD,
                            color=ft.Colors.ON_SURFACE,
                        ),
                        ft.Text(
                            "Resumen de tu actividad",
                            size=12,
                            color=ft.Colors.ON_SURFACE_VARIANT,
                        ),
                    ],
                    spacing=2,
                    expand=True,
                ),
                self._boton_actualizar,
            ],
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )
        self._render()
        self.page.run_task(self._cargar)
        return ft.Column(
            controls=[
                ft.Container(
                    width=self._ancho,
                    content=ft.Column(
                        controls=[encabezado, self._contenedor],
                        spacing=12,
                    ),
                )
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            expand=True,
            scroll=ft.ScrollMode.AUTO,
        )

    def _render(self) -> None:
        if self._cargando:
            self._contenedor.content = LoadingIndicator(texto="Cargando dashboard")
        else:
            self._contenedor.content = self._construir_contenido()
        self._actualizar_botones()

    def _actualizar_botones(self) -> None:
        if self._boton_actualizar is not None:
            self._boton_actualizar.disabled = self._cargando

    def _actualizar(self, e: ft.Event[ft.IconButton] = None) -> None:
        if self._cargando:
            return
        self._cargando = True
        self._errores = {}
        self._render()
        self.page.update()
        self.page.run_task(self._cargar)

    async def _reintentar(self) -> None:
        if self._cargando:
            return
        await self._cargar()

    async def _cargar(self) -> None:
        self._cargando = True
        self._errores = {}
        self._render()
        self.page.update()
        try:
            resultados = await asyncio.gather(
                asyncio.to_thread(resumen_service.obtener),
                asyncio.to_thread(_recolectar_sesiones),
                asyncio.to_thread(
                    tareas_service.listar,
                    {"orden": "created_at", "direccion": "desc"},
                    1,
                    5,
                ),
                asyncio.to_thread(categorias_service.listar),
                return_exceptions=True,
            )
            await self._procesar(resultados)
        except Exception as exc:
            logger.exception(
                "Error inesperado al cargar el dashboard",
                exc_info=(type(exc), exc, exc.__traceback__),
            )
            self._errores = {
                clave: ("No se pudo mostrar esta sección", "error")
                for clave in SECCIONES
            }
        finally:
            self._cargando = False
            self._render()
            self.page.update()

    async def _procesar(self, resultados: List[object]) -> None:
        resultado_resumen, resultado_sesiones, resultado_tareas, resultado_categorias = (
            resultados
        )
        self.resumen = await self._procesar_resumen(resultado_resumen)
        self.sesiones = await self._procesar_sesiones(resultado_sesiones)
        (
            self.tareas_recientes,
            self.total_tareas,
        ) = await self._procesar_tareas(resultado_tareas)
        self.categorias = await self._procesar_categorias(resultado_categorias)

    async def _procesar_resumen(self, resultado: object) -> Resumen:
        if isinstance(resultado, Exception):
            self._errores["resumen"] = await self._mensaje_error(
                resultado,
                "No se pudo conectar con el servidor. Revisa tu conexión e inténtalo de nuevo.",
                "El servidor no está disponible. Inténtalo de nuevo.",
                "No se pudo mostrar esta sección",
            )
            return Resumen()
        return resultado

    async def _procesar_sesiones(self, resultado: object) -> List[SesionEnfoque]:
        if isinstance(resultado, Exception):
            self._errores["sesiones"] = await self._mensaje_error(
                resultado,
                "No se pudo cargar la tendencia",
                "No se pudo cargar la tendencia",
                "No se pudo cargar la tendencia",
            )
            return []
        return resultado

    async def _procesar_tareas(
        self, resultado: object
    ) -> Tuple[List[Tarea], int]:
        if isinstance(resultado, Exception):
            self._errores["tareas"] = await self._mensaje_error(
                resultado,
                "No se pudieron cargar las tareas recientes.",
                "No se pudieron cargar las tareas recientes.",
                "No se pudo mostrar esta sección",
            )
            return [], 0
        tareas, meta = resultado
        return tareas, int(meta.get("total") or 0)

    async def _procesar_categorias(self, resultado: object) -> List[Categoria]:
        if isinstance(resultado, Exception):
            self._errores["categorias"] = await self._mensaje_error(
                resultado,
                "No se pudieron cargar las categorías.",
                "No se pudieron cargar las categorías.",
                "No se pudo mostrar esta sección",
            )
            return []
        return resultado

    async def _mensaje_error(
        self,
        exc: Exception,
        mensaje_conexion: str,
        mensaje_servidor: str,
        mensaje_generico: str,
    ) -> Tuple[str, str]:
        if isinstance(exc, ConnectionFailedError):
            return mensaje_conexion, "alerta"
        if isinstance(exc, ServerError):
            return mensaje_servidor, "error"
        if isinstance(exc, ApiError):
            await self.on_error(exc)
            return mensaje_generico, "error"
        logger.exception(
            "Error inesperado al cargar una sección del dashboard",
            exc_info=(type(exc), exc, exc.__traceback__),
        )
        return "No se pudo mostrar esta sección", "error"

    def _construir_contenido(self) -> ft.Control:
        return ft.Column(
            controls=[
                self._seccion(
                    "Resumen",
                    self._bloque("resumen", self._tarjetas),
                ),
                self._seccion(
                    "Enfoque por día",
                    self._bloque("resumen", self._grafico_barras),
                ),
                self._seccion(
                    "Tareas por categoría",
                    self._bloque("categorias", self._grafico_torta),
                ),
                self._seccion(
                    "Tendencia de enfoque",
                    self._bloque("sesiones", self._grafico_linea),
                ),
                self._seccion(
                    "Últimas tareas",
                    self._bloque("tareas", self._lista_recientes),
                ),
            ],
            spacing=12,
        )

    def _bloque(
        self, clave: str, constructor: Callable[[], ft.Control]
    ) -> ft.Control:
        error = self._errores.get(clave)
        if error is not None:
            mensaje, tipo = error
            return self._aviso(mensaje, tipo)
        try:
            return constructor()
        except Exception as exc:
            logger.exception(
                "Error inesperado al construir la sección %s",
                clave,
                exc_info=(type(exc), exc, exc.__traceback__),
            )
            return self._aviso("No se pudo mostrar esta sección", "error")

    def _aviso(self, mensaje: str, tipo: str) -> ft.Control:
        return ErrorBanner(
            mensaje=mensaje,
            tipo=tipo,
            al_reintentar=self._reintentar,
        )

    def _tarjetas(self) -> ft.Control:
        estados = self.resumen.tareas_por_estado
        return ft.Row(
            controls=[
                self._tarjeta(
                    ft.Icons.TODAY,
                    str(self.resumen.sesiones_completadas_hoy),
                    "Sesiones hoy",
                ),
                self._tarjeta(
                    ft.Icons.TIMER,
                    str(self.resumen.minutos_enfoque_semana),
                    "Minutos esta semana",
                ),
                self._tarjeta(
                    ft.Icons.PENDING,
                    str(estados.get("pendiente", 0)),
                    "Pendientes",
                ),
                self._tarjeta(
                    ft.Icons.PLAY_CIRCLE,
                    str(estados.get("en_progreso", 0)),
                    "En progreso",
                ),
                self._tarjeta(
                    ft.Icons.CHECK_CIRCLE,
                    str(estados.get("hecha", 0)),
                    "Hechas",
                ),
            ],
            wrap=True,
            spacing=8,
            run_spacing=8,
        )

    def _tarjeta(self, icono: str, valor: str, etiqueta: str) -> ft.Control:
        return ft.Container(
            width=160,
            padding=12,
            border_radius=10,
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
            content=ft.Row(
                controls=[
                    ft.Icon(icono, color=config.SEED_COLOR),
                    ft.Column(
                        controls=[
                            ft.Text(
                                valor,
                                size=18,
                                weight=ft.FontWeight.BOLD,
                                color=ft.Colors.ON_SURFACE,
                            ),
                            ft.Text(
                                etiqueta,
                                size=11,
                                color=ft.Colors.ON_SURFACE_VARIANT,
                            ),
                        ],
                        spacing=0,
                        expand=True,
                    ),
                ],
                spacing=10,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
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

    def _grafico_barras(self) -> ft.Control:
        valores = []
        etiquetas = []
        for item in self.resumen.minutos_ultimos_7_dias:
            fecha = estadisticas.fecha_desde_iso(item.get("fecha"))
            if fecha is None:
                continue
            valores.append(int(item.get("minutos") or 0))
            etiquetas.append(estadisticas.etiqueta_dia(fecha))
        return charts.grafico_barras(
            valores, etiquetas, ancho=self._ancho - 24
        )

    def _grafico_linea(self) -> ft.Control:
        datos = estadisticas.minutos_por_semana(self.sesiones, 6)
        return charts.grafico_linea(
            [
                (estadisticas.etiqueta_fecha_corta(dia), minutos)
                for dia, minutos in datos
            ],
            ancho=self._ancho - 24,
        )

    def _grafico_torta(self) -> ft.Control:
        porciones = []
        suma_categorias = 0
        for categoria in self.categorias:
            valor = int(categoria.tasks_count or 0)
            if valor <= 0:
                continue
            color = (
                categoria.color.strip()
                if isinstance(categoria.color, str)
                and validators.color_hex(categoria.color) is None
                else None
            )
            porciones.append(
                (
                    categoria.name
                    if isinstance(categoria.name, str) and categoria.name
                    else "Sin nombre",
                    valor,
                    color,
                )
            )
            suma_categorias += valor
        resto = max(0, self.total_tareas - suma_categorias)
        if resto > 0:
            porciones.append(("Sin categoría", resto, ft.Colors.OUTLINE))
        return charts.grafico_torta(
            porciones, ancho=self._ancho - 24
        )

    def _lista_recientes(self) -> ft.Control:
        if not self.tareas_recientes:
            return ft.Text(
                "No hay tareas recientes.",
                color=ft.Colors.ON_SURFACE_VARIANT,
            )
        filas = []
        for tarea in self.tareas_recientes:
            categoria = (
                tarea.category.name
                if tarea.category and tarea.category.name
                else "Sin categoría"
            )
            filas.append(
                ft.Container(
                    padding=8,
                    border_radius=8,
                    bgcolor=ft.Colors.SURFACE_CONTAINER,
                    content=ft.Row(
                        controls=[
                            ft.Column(
                                controls=[
                                    ft.Text(
                                        tarea.title or "Sin título",
                                        weight=ft.FontWeight.BOLD,
                                        max_lines=1,
                                        overflow=ft.TextOverflow.ELLIPSIS,
                                        expand=True,
                                    ),
                                    ft.Text(
                                        categoria,
                                        size=11,
                                        color=ft.Colors.ON_SURFACE_VARIANT,
                                    ),
                                ],
                                spacing=2,
                                expand=True,
                            ),
                            StatusBadge(estado=tarea.status),
                        ],
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                )
            )
        return ft.Column(controls=filas, spacing=6)

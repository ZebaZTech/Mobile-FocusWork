import asyncio
import math
import time
from datetime import datetime
from typing import Any, Awaitable, Callable, Dict, List, Optional, Tuple

import flet as ft

import config
from models import SesionEnfoque, Tarea, Usuario
from services import sesiones_service, tareas_service
from services.api_client import (
    ApiError,
    ConnectionFailedError,
    ForbiddenError,
    ServerError,
    ValidationError,
)
from ui.components import ErrorBanner, LoadingIndicator, confirmar

POR_PAGINA_HISTORIAL = 10


def _formato_tiempo(segundos: float) -> str:
    total = max(0, int(math.ceil(segundos)))
    return f"{total // 60:02d}:{total % 60:02d}"


def _fecha_hora_local(valor: Any) -> str:
    if not isinstance(valor, str) or not valor.strip():
        return ""
    texto = valor.strip()
    normalizado = (
        f"{texto[:-1]}+00:00" if texto.upper().endswith("Z") else texto
    )
    try:
        momento = datetime.fromisoformat(normalizado)
    except ValueError:
        return ""
    if momento.tzinfo is not None:
        momento = momento.astimezone()
    return momento.strftime("%d/%m/%Y %H:%M")


class EnfoqueScreen:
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
        self.sesiones: List[SesionEnfoque] = []
        self._ancho = min(
            420,
            max(280, int((page.width or config.WINDOW_WIDTH) - 32)),
        )

        self._tarea_seleccionada = ""
        self._duracion = int(config.DURACION_ENFOQUE_DEFECTO)
        self._total_inicial = self._duracion * config.SEGUNDOS_POR_MINUTO
        self._restante = float(self._total_inicial)
        self._fin = 0.0
        self._bucle_activo = False
        self._bucle_generacion = 0
        self._guardando = False
        self._estado = "inactivo"
        self._pendiente: Optional[Dict[str, Any]] = None
        self._error_guardado: Optional[Tuple[str, str]] = None
        self._tarea_anterior: Optional[str] = None

        self._tareas_cargando = True
        self._tareas_error: Optional[Tuple[str, str]] = None
        self._historial_cargando = True
        self._historial_error: Optional[Tuple[str, str]] = None
        self._historial_pagina = 1
        self._historial_meta: Dict[str, int] = {
            "current_page": 1,
            "last_page": 1,
            "total": 0,
            "per_page": POR_PAGINA_HISTORIAL,
        }

        self._tareas_aviso = ft.Container()
        self._dropdown_tarea = ft.Dropdown(
            label="Tarea",
            value="",
            options=[ft.DropdownOption(key="", text="Sin tarea")],
            on_select=self._cambiar_tarea,
            expand=True,
        )
        self._duracion_control = ft.SegmentedButton(
            segments=[
                ft.Segment(value=str(valor), label=ft.Text(f"{valor} min"))
                for valor in config.DURACIONES_ENFOQUE
            ],
            selected=[str(self._duracion)],
            show_selected_icon=False,
            on_change=self._cambiar_duracion,
        )
        self._anillo = ft.ProgressRing(
            value=0,
            width=170,
            height=170,
            stroke_width=8,
            color=config.SEED_COLOR,
        )
        self._texto_tiempo = ft.Text(
            _formato_tiempo(self._restante),
            size=48,
            weight=ft.FontWeight.BOLD,
            color=ft.Colors.ON_SURFACE,
        )
        self._texto_estado = ft.Text(
            "Listo para iniciar",
            size=12,
            color=ft.Colors.ON_SURFACE_VARIANT,
        )
        self._boton_iniciar = ft.FilledButton(
            content="Iniciar",
            icon=ft.Icons.PLAY_ARROW,
            on_click=self._iniciar,
        )
        self._boton_pausar = ft.OutlinedButton(
            content="Pausar",
            icon=ft.Icons.PAUSE,
            on_click=self._pausar,
            visible=False,
        )
        self._boton_reanudar = ft.FilledButton(
            content="Reanudar",
            icon=ft.Icons.PLAY_ARROW,
            on_click=self._reanudar,
            visible=False,
        )
        self._boton_detener = ft.OutlinedButton(
            content="Detener",
            icon=ft.Icons.STOP,
            on_click=self._detener,
            visible=False,
        )
        self._error_guardado_control = ft.Container()
        self._historial_contenedor = ft.Container()
        self._boton_hist_anterior = ft.TextButton(
            content="Anterior",
            on_click=self._anterior_historial,
        )
        self._boton_hist_siguiente = ft.TextButton(
            content="Siguiente",
            on_click=self._siguiente_historial,
        )
        self._texto_hist_pagina = ft.Text("")

    def build(self) -> ft.Control:
        self._render()
        self._render_tareas()
        self._render_historial()
        self.page.run_task(self._cargar_tareas)
        self.page.run_task(self._cargar_historial)

        temporizador = ft.Column(
            controls=[
                ft.Stack(
                    controls=[
                        self._anillo,
                        ft.Container(
                            width=170,
                            height=170,
                            alignment=ft.Alignment.CENTER,
                            content=self._texto_tiempo,
                        ),
                    ],
                    width=170,
                    height=170,
                    alignment=ft.Alignment.CENTER,
                ),
                self._texto_estado,
                ft.Row(
                    controls=[
                        self._boton_iniciar,
                        self._boton_pausar,
                        self._boton_reanudar,
                        self._boton_detener,
                    ],
                    alignment=ft.MainAxisAlignment.CENTER,
                    wrap=True,
                    spacing=8,
                    run_spacing=8,
                ),
            ],
            spacing=12,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        )

        contenido = ft.Column(
            controls=[
                self._seccion(
                    "Tarea",
                    ft.Column(
                        controls=[
                            self._tareas_aviso,
                            self._dropdown_tarea,
                        ],
                        spacing=6,
                    ),
                ),
                self._seccion("Duración", self._duracion_control),
                self._seccion("Temporizador", temporizador),
                self._error_guardado_control,
                self._seccion(
                    "Historial de la regla",
                    self._historial_contenedor,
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

    def _render(self) -> None:
        self._texto_tiempo.value = _formato_tiempo(self._restante)
        total = max(1, int(self._total_inicial))
        self._anillo.value = max(
            0.0, min(1.0, 1 - (self._restante / total))
        )
        textos = {
            "inactivo": "Listo para iniciar",
            "en_curso": "Sesión en curso",
            "pausado": "Sesión en pausa",
            "guardando": "Guardando sesión",
        }
        self._texto_estado.value = textos.get(self._estado, "")

        pendiente = self._pendiente is not None
        activo = self._estado in ("en_curso", "pausado")
        bloqueado = self._guardando or pendiente

        self._dropdown_tarea.disabled = (
            activo
            or bloqueado
            or self._tareas_cargando
            or self._tareas_error is not None
        )
        self._duracion_control.disabled = activo or bloqueado

        self._boton_iniciar.visible = self._estado == "inactivo" and not pendiente
        self._boton_iniciar.disabled = bloqueado
        self._boton_pausar.visible = self._estado == "en_curso"
        self._boton_pausar.disabled = bloqueado
        self._boton_reanudar.visible = self._estado == "pausado"
        self._boton_reanudar.disabled = bloqueado
        self._boton_detener.visible = activo
        self._boton_detener.disabled = bloqueado

        if self._error_guardado is None:
            self._error_guardado_control.content = None
        else:
            mensaje, tipo = self._error_guardado
            self._error_guardado_control.content = ErrorBanner(
                mensaje=mensaje,
                tipo=tipo,
                al_reintentar=self._reintentar_guardar,
            )

    def _render_tareas(self) -> None:
        if self._tareas_cargando:
            self._tareas_aviso.content = LoadingIndicator(
                texto="Cargando tareas"
            )
        elif self._tareas_error is not None:
            mensaje, tipo = self._tareas_error
            self._tareas_aviso.content = ErrorBanner(
                mensaje=mensaje,
                tipo=tipo,
                al_reintentar=self._cargar_tareas,
            )
        else:
            self._tareas_aviso.content = None

    def _actualizar_dropdown(self) -> None:
        opciones = [ft.DropdownOption(key="", text="Sin tarea")]
        for tarea in self.tareas:
            if tarea.id is None:
                continue
            opciones.append(
                ft.DropdownOption(
                    key=str(tarea.id),
                    text=tarea.title or "Sin título",
                )
            )
        self._dropdown_tarea.options = opciones
        ids = {str(tarea.id) for tarea in self.tareas if tarea.id is not None}
        if self._tarea_seleccionada in ids:
            self._dropdown_tarea.value = self._tarea_seleccionada
        else:
            self._dropdown_tarea.value = ""
            self._tarea_seleccionada = ""

    @staticmethod
    def _recolectar_tareas() -> List[Tarea]:
        tareas: List[Tarea] = []
        pagina = 1
        while pagina <= 20:
            lote, meta = tareas_service.listar(
                {"orden": "created_at", "direccion": "desc"},
                pagina,
                50,
            )
            tareas.extend(lote)
            if pagina >= int(meta.get("last_page") or 1):
                break
            pagina += 1
        return [tarea for tarea in tareas if tarea.status != "hecha"]

    async def _cargar_tareas(self) -> None:
        self._tareas_cargando = True
        self._tareas_error = None
        self._render_tareas()
        self._render()
        self._actualizar()
        try:
            tareas = await asyncio.to_thread(self._recolectar_tareas)
        except ConnectionFailedError:
            self._tareas_error = (
                "No se pudieron cargar las tareas. Revisa tu conexión e "
                "inténtalo de nuevo.",
                "alerta",
            )
        except ServerError:
            self._tareas_error = (
                "No se pudieron cargar las tareas. El servidor no está "
                "disponible.",
                "error",
            )
        except Exception as exc:
            self._tareas_error = (
                "No se pudieron cargar las tareas.",
                "error",
            )
            await self.on_error(exc)
        else:
            self.tareas = tareas
            self._actualizar_dropdown()
        finally:
            self._tareas_cargando = False
            self._render_tareas()
            self._render()
            self._actualizar()

    def _cambiar_tarea(self, e: Optional[ft.Event] = None) -> None:
        self._tarea_seleccionada = self._dropdown_tarea.value or ""

    def _cambiar_duracion(self, e: Optional[ft.Event] = None) -> None:
        if self._estado != "inactivo" or self._guardando:
            return
        seleccionados = list(self._duracion_control.selected or [])
        if not seleccionados:
            return
        try:
            duracion = int(seleccionados[0])
        except (TypeError, ValueError):
            return
        if duracion not in config.DURACIONES_ENFOQUE:
            return
        self._duracion = duracion
        self._total_inicial = duracion * config.SEGUNDOS_POR_MINUTO
        self._restante = float(self._total_inicial)
        self._render()
        self._actualizar()

    def _id_tarea(self) -> Optional[int]:
        if not self._tarea_seleccionada:
            return None
        try:
            return int(self._tarea_seleccionada)
        except (TypeError, ValueError):
            return None

    def _estado_tarea(self) -> Optional[str]:
        identificador = self._id_tarea()
        for tarea in self.tareas:
            if tarea.id == identificador:
                return tarea.status
        return None

    def _iniciar(self, e: Optional[ft.Event] = None) -> None:
        if self._estado != "inactivo" or self._guardando:
            return
        if self._pendiente is not None:
            return
        self._total_inicial = self._duracion * config.SEGUNDOS_POR_MINUTO
        if self._total_inicial <= 0:
            return
        self._restante = float(self._total_inicial)
        self._fin = time.monotonic() + self._total_inicial
        self._tarea_anterior = self._estado_tarea()
        self._estado = "en_curso"
        self._bucle_generacion += 1
        self._bucle_activo = True
        self._render()
        self._actualizar()
        self.page.run_task(self._bucle)

    def _pausar(self, e: Optional[ft.Event] = None) -> None:
        if self._estado != "en_curso" or self._guardando:
            return
        self._bucle_activo = False
        self._bucle_generacion += 1
        self._restante = max(0.0, self._fin - time.monotonic())
        self._estado = "pausado"
        self._render()
        self._actualizar()

    def _reanudar(self, e: Optional[ft.Event] = None) -> None:
        if self._estado != "pausado" or self._guardando:
            return
        self._fin = time.monotonic() + self._restante
        self._estado = "en_curso"
        self._bucle_generacion += 1
        self._bucle_activo = True
        self._render()
        self._actualizar()
        self.page.run_task(self._bucle)

    async def _bucle(self) -> None:
        generacion = self._bucle_generacion
        try:
            while self._bucle_activo and generacion == self._bucle_generacion:
                await asyncio.sleep(1)
                if (
                    not self._bucle_activo
                    or generacion != self._bucle_generacion
                ):
                    break
                self._restante = self._fin - time.monotonic()
                if self._restante <= 0:
                    self._restante = 0.0
                    self._bucle_activo = False
                    self._estado = "guardando"
                    self._render()
                    self._actualizar()
                    await self._guardar_sesion(
                        completada=True, minutos=self._duracion
                    )
                    break
                self._render()
                self._actualizar()
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            self._bucle_activo = False
            await self.on_error(exc)

    async def _detener(self, e: Optional[ft.Event] = None) -> None:
        if self._estado not in ("en_curso", "pausado") or self._guardando:
            return
        if not await confirmar(
            self.page,
            "Detener temporizador",
            "¿Detener la sesión de enfoque actual?",
            "Detener",
        ):
            return
        await self._detener_sin_confirmar()

    async def _detener_sin_confirmar(self) -> None:
        if self._estado not in ("en_curso", "pausado"):
            return
        self._bucle_activo = False
        self._bucle_generacion += 1
        if self._estado == "en_curso":
            self._restante = max(0.0, self._fin - time.monotonic())
        self._estado = "inactivo"
        transcurrido = max(0.0, self._total_inicial - self._restante)
        minutos = int(transcurrido // config.SEGUNDOS_POR_MINUTO)
        if minutos < config.MINUTOS_MINIMOS_SESION:
            self._aviso(
                "Debes completar al menos 1 minuto para guardar la sesión.",
                config.COLOR_ALERTA,
            )
            self._descartar()
            return
        self._render()
        self._actualizar()
        await self._guardar_sesion(
            completada=False, minutos=minutos
        )

    async def _guardar_sesion(
        self, completada: bool, minutos: int
    ) -> None:
        if self._guardando:
            return
        if self._tarea_anterior is None:
            self._tarea_anterior = self._estado_tarea()
        payload = {
            "task_id": self._id_tarea(),
            "minutes": int(minutos),
            "completed": bool(completada),
        }
        await self._ejecutar_guardado(payload)

    async def _ejecutar_guardado(self, payload: Dict[str, Any]) -> None:
        if self._guardando:
            return
        self._guardando = True
        self._estado = "guardando"
        self._render()
        self._actualizar()
        try:
            await asyncio.to_thread(sesiones_service.crear, payload)
        except ConnectionFailedError:
            self._falta_guardar(
                payload,
                "No se pudo guardar la sesión. Revisa tu conexión e "
                "inténtalo de nuevo.",
                "alerta",
            )
        except ServerError:
            self._falta_guardar(
                payload,
                "No se pudo guardar la sesión. El servidor no está "
                "disponible.",
                "error",
            )
        except ValidationError as exc:
            self._descartar()
            self._aviso(
                self._mensaje_validacion(exc), config.COLOR_ERROR
            )
        except ForbiddenError:
            self._descartar()
            self._aviso(
                "No tienes permiso para registrar esta sesión.",
                config.COLOR_ERROR,
            )
        except Exception as exc:
            self._descartar()
            await self.on_error(exc)
        else:
            self._pendiente = None
            self._error_guardado = None
            self._estado = "inactivo"
            self._restante = float(
                self._duracion * config.SEGUNDOS_POR_MINUTO
            )
            self._total_inicial = self._restante
            alerta = False
            if (
                payload.get("completed")
                and payload.get("task_id") is not None
                and self._tarea_anterior == "pendiente"
            ):
                try:
                    actual = await asyncio.to_thread(
                        tareas_service.obtener, int(payload["task_id"])
                    )
                except ApiError:
                    actual = None
                if actual is not None and actual.status == "en_progreso":
                    alerta = True
            if alerta:
                self._aviso(
                    "La tarea pasó a En progreso", config.COLOR_ALERTA
                )
            else:
                self._aviso("Sesión registrada.", config.COLOR_EXITO)
            self._tarea_anterior = None
            self._render()
            self._actualizar()
            await self._cargar_tareas()
            await self._cargar_historial()
        finally:
            self._guardando = False
            if self._estado == "guardando":
                self._estado = "inactivo"
            self._render()
            self._actualizar()

    def _falta_guardar(
        self, payload: Dict[str, Any], mensaje: str, tipo: str
    ) -> None:
        self._pendiente = payload
        self._error_guardado = (mensaje, tipo)
        self._estado = "inactivo"
        self._render()
        self._actualizar()

    def _descartar(self) -> None:
        self._pendiente = None
        self._error_guardado = None
        self._tarea_anterior = None
        self._estado = "inactivo"
        self._restante = float(
            self._duracion * config.SEGUNDOS_POR_MINUTO
        )
        self._total_inicial = self._restante
        self._render()
        self._actualizar()

    async def _reintentar_guardar(self) -> None:
        if self._guardando or self._pendiente is None:
            return
        await self._ejecutar_guardado(self._pendiente)

    @staticmethod
    def _mensaje_validacion(exc: ValidationError) -> str:
        for valores in (exc.errors or {}).values():
            if isinstance(valores, list) and valores:
                return str(valores[0])
            if isinstance(valores, str) and valores:
                return valores
        return "Los datos de la sesión no son válidos."

    def _aviso(self, mensaje: str, color: str) -> None:
        self.page.show_dialog(
            ft.SnackBar(
                content=ft.Text(mensaje),
                bgcolor=color,
            )
        )

    def _render_historial(self) -> None:
        if self._historial_cargando:
            self._historial_contenedor.content = LoadingIndicator(
                texto="Cargando historial"
            )
        elif self._historial_error is not None:
            mensaje, tipo = self._historial_error
            self._historial_contenedor.content = ErrorBanner(
                mensaje=mensaje,
                tipo=tipo,
                al_reintentar=self._cargar_historial,
            )
        elif not self.sesiones:
            self._historial_contenedor.content = ft.Text(
                "Aún no hay sesiones",
                color=ft.Colors.ON_SURFACE_VARIANT,
            )
        else:
            filas = [self._fila_sesion(sesion) for sesion in self.sesiones]
            paginacion = ft.Row(
                controls=[
                    self._boton_hist_anterior,
                    self._texto_hist_pagina,
                    self._boton_hist_siguiente,
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            )
            self._historial_contenedor.content = ft.Column(
                controls=[
                    ft.Column(controls=filas, spacing=6),
                    paginacion,
                ],
                spacing=8,
            )
        self._actualizar_paginacion_historial()

    def _fila_sesion(self, sesion: SesionEnfoque) -> ft.Control:
        estado = "Completada" if sesion.completed else "Incompleta"
        titulo = (
            sesion.task.title
            if sesion.task is not None and sesion.task.title
            else ""
        )
        fecha = _fecha_hora_local(sesion.started_at)
        detalle = fecha
        if titulo:
            detalle = f"{fecha} - {titulo}" if fecha else titulo
        return ft.Container(
            padding=8,
            border_radius=8,
            bgcolor=ft.Colors.SURFACE_CONTAINER,
            content=ft.Row(
                controls=[
                    ft.Column(
                        controls=[
                            ft.Text(
                                f"{int(sesion.minutes)} min - {estado}",
                                weight=ft.FontWeight.BOLD,
                            ),
                            ft.Text(
                                detalle,
                                size=11,
                                color=ft.Colors.ON_SURFACE_VARIANT,
                            ),
                        ],
                        spacing=2,
                        expand=True,
                    )
                ]
            ),
        )

    def _actualizar_paginacion_historial(self) -> None:
        ultima = max(1, int(self._historial_meta.get("last_page") or 1))
        self._texto_hist_pagina.value = (
            f"Página {self._historial_pagina} de {ultima}"
        )
        bloqueado = self._historial_cargando
        self._boton_hist_anterior.disabled = (
            bloqueado or self._historial_pagina <= 1
        )
        self._boton_hist_siguiente.disabled = (
            bloqueado or self._historial_pagina >= ultima
        )

    async def _cargar_historial(self) -> None:
        self._historial_cargando = True
        self._historial_error = None
        self._render_historial()
        self._actualizar()
        try:
            self.sesiones, self._historial_meta = await asyncio.to_thread(
                sesiones_service.listar,
                {},
                self._historial_pagina,
                POR_PAGINA_HISTORIAL,
            )
            ultima = max(
                1, int(self._historial_meta.get("last_page") or 1)
            )
            if self._historial_pagina > ultima:
                self._historial_pagina = ultima
                self.sesiones, self._historial_meta = await asyncio.to_thread(
                    sesiones_service.listar,
                    {},
                    self._historial_pagina,
                    POR_PAGINA_HISTORIAL,
                )
        except ConnectionFailedError:
            self._historial_error = (
                "No se pudo cargar el historial. Revisa tu conexión e "
                "inténtalo de nuevo.",
                "alerta",
            )
        except ServerError:
            self._historial_error = (
                "No se pudo cargar el historial. El servidor no está "
                "disponible.",
                "error",
            )
        except Exception as exc:
            self._historial_error = (
                "No se pudo cargar el historial.",
                "error",
            )
            await self.on_error(exc)
        finally:
            self._historial_cargando = False
            self._render_historial()
            self._actualizar()

    async def _anterior_historial(
        self, e: Optional[ft.Event] = None
    ) -> None:
        if self._historial_cargando or self._historial_pagina <= 1:
            return
        self._historial_pagina -= 1
        await self._cargar_historial()

    async def _siguiente_historial(
        self, e: Optional[ft.Event] = None
    ) -> None:
        ultima = max(1, int(self._historial_meta.get("last_page") or 1))
        if (
            self._historial_cargando
            or self._historial_pagina >= ultima
        ):
            return
        self._historial_pagina += 1
        await self._cargar_historial()

    async def dispose(self) -> None:
        try:
            self._bucle_activo = False
            self._bucle_generacion += 1
            if self._guardando or self._pendiente is not None:
                return
            if self._estado in ("en_curso", "pausado"):
                try:
                    confirmado = await confirmar(
                        self.page,
                        "Salir de Enfoque",
                        "El temporizador está en curso. ¿Deseas "
                        "detenerlo?",
                        "Detener",
                    )
                except Exception:
                    confirmado = False
                if confirmado:
                    try:
                        await self._detener_sin_confirmar()
                    except Exception:
                        pass
            self._estado = "inactivo"
            self._render()
        except Exception:
            pass

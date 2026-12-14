import asyncio
from typing import Any, Awaitable, Callable, Dict, List, Optional

import flet as ft

import config
import validators
from models import Categoria, Tarea
from services import tareas_service
from services.api_client import (
    ConnectionFailedError,
    NotFoundError,
    ServerError,
    ValidationError,
)
from ui.components import confirmar


class TareaFormDialog:
    def __init__(
        self,
        page: ft.Page,
        categorias: List[Categoria],
        tarea: Optional[Tarea] = None,
        on_error: Optional[Callable[[Exception], Awaitable[None]]] = None,
        al_exito: Optional[Callable[[], Awaitable[None]]] = None,
    ) -> None:
        self.page = page
        self.categorias = categorias
        self.tarea = tarea
        self.on_error = on_error
        self.al_exito = al_exito
        self._enviando = False

        self.titulo = ft.TextField(
            label="Título",
            value=tarea.title if tarea else "",
            max_length=255,
            autofocus=True,
        )
        self.notas = ft.TextField(
            label="Notas",
            value=(tarea.notes or "") if tarea else "",
        )
        self.categoria = ft.Dropdown(
            label="Categoría",
            value=self._categoria_inicial(),
            options=self._opciones_categoria(),
        )
        self.estado = ft.Dropdown(
            label="Estado",
            value=self._estado_inicial(),
            options=[
                ft.DropdownOption(key=clave, text=datos["texto"])
                for clave, datos in config.ESTADOS_TAREA.items()
            ],
        )
        self.ciclos = ft.TextField(
            label="Ciclos estimados",
            value=str(tarea.estimated_cycles if tarea else 1),
            keyboard_type=ft.KeyboardType.NUMBER,
            input_filter=ft.NumbersOnlyInputFilter(),
        )
        self.error_general = ft.Text(
            value="",
            color=config.COLOR_ERROR,
            visible=False,
        )
        self.boton_guardar = ft.FilledButton(
            content="Guardar",
            on_click=self._guardar,
        )
        self.boton_cancelar = ft.TextButton(
            content="Cancelar",
            on_click=self._cerrar,
        )
        self.dialogo = ft.AlertDialog(
            modal=True,
            title=ft.Text("Editar tarea" if tarea else "Nueva tarea"),
            content=ft.Column(
                controls=[
                    self.titulo,
                    self.notas,
                    self.categoria,
                    self.estado,
                    self.ciclos,
                    self.error_general,
                ],
                spacing=12,
                tight=True,
                width=360,
                height=420,
                scroll=ft.ScrollMode.AUTO,
            ),
            actions=[self.boton_cancelar, self.boton_guardar],
        )

    def abrir(self) -> None:
        self.page.show_dialog(self.dialogo)

    def _categoria_inicial(self) -> str:
        if self.tarea and self.tarea.category and self.tarea.category.id is not None:
            for categoria in self.categorias:
                if categoria.id == self.tarea.category.id:
                    return str(categoria.id)
        return ""

    def _estado_inicial(self) -> str:
        if self.tarea and self.tarea.status in config.ESTADOS_TAREA:
            return self.tarea.status
        return "pendiente"

    def _opciones_categoria(self) -> List[ft.DropdownOption]:
        opciones = [ft.DropdownOption(key="", text="Sin categoría")]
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

    def _cerrar(self, e: Optional[ft.Event] = None) -> None:
        self.page.pop_dialog()

    def _texto_error(self, valor: Any) -> Optional[str]:
        if isinstance(valor, list) and valor:
            return str(valor[0])
        if isinstance(valor, str) and valor:
            return valor
        return None

    def _limpiar_errores(self) -> None:
        self.titulo.error = None
        self.notas.error = None
        self.categoria.error_text = None
        self.estado.error_text = None
        self.ciclos.error = None
        self.error_general.value = ""
        self.error_general.visible = False

    def _aplicar_errores(self, errors: Dict[str, Any]) -> None:
        self.titulo.error = self._texto_error(errors.get("title"))
        self.notas.error = self._texto_error(errors.get("notes"))
        self.categoria.error_text = self._texto_error(errors.get("category_id"))
        self.estado.error_text = self._texto_error(errors.get("status"))
        self.ciclos.error = self._texto_error(errors.get("estimated_cycles"))
        conocidos = {"title", "notes", "category_id", "status", "estimated_cycles"}
        otros = [
            texto
            for campo, valor in errors.items()
            if campo not in conocidos
            for texto in [self._texto_error(valor)]
            if texto
        ]
        if otros:
            self.error_general.value = otros[0]
            self.error_general.visible = True
        self.page.update()

    def _validar(self) -> bool:
        titulo = (self.titulo.value or "").strip()
        ciclos = (self.ciclos.value or "").strip()
        estado = self.estado.value or ""
        self._limpiar_errores()
        self.titulo.error = (
            validators.required(titulo)
            or validators.min_length(titulo, 1)
            or validators.max_length(titulo, 255)
            or validators.texto_permitido(titulo)
        )
        self.ciclos.error = (
            validators.required(ciclos)
            or validators.solo_numeros(ciclos)
            or validators.rango_entero(ciclos, 1, 20)
        )
        if not estado:
            self.estado.error_text = "Este campo es obligatorio."
        elif estado not in config.ESTADOS_TAREA:
            self.estado.error_text = "Selecciona un estado válido."
        errores = (
            self.titulo.error
            or self.notas.error
            or self.ciclos.error
            or self.estado.error_text
        )
        self.page.update()
        return not errores

    def _datos(self) -> Dict[str, Any]:
        categoria = (self.categoria.value or "").strip()
        return {
            "title": (self.titulo.value or "").strip(),
            "notes": (self.notas.value or "").strip() or None,
            "category_id": int(categoria) if categoria else None,
            "status": self.estado.value or "pendiente",
            "estimated_cycles": int((self.ciclos.value or "0").strip()),
        }

    def _actualizar_botones(self) -> None:
        self.boton_guardar.disabled = self._enviando
        self.boton_cancelar.disabled = self._enviando

    def _mostrar_exito(self, mensaje: str) -> None:
        self.page.show_dialog(
            ft.SnackBar(
                content=ft.Text(mensaje),
                bgcolor=config.COLOR_EXITO,
            )
        )

    async def _recargar(self) -> None:
        if self.al_exito is not None:
            await self.al_exito()

    async def _guardar(self, e: Optional[ft.Event] = None) -> None:
        if self._enviando:
            return
        self._enviando = True
        self._actualizar_botones()
        self.page.update()
        try:
            if not self._validar():
                return
            editando = self.tarea is not None and self.tarea.id is not None
            if editando:
                pregunta = f"¿Guardar los cambios de la tarea {self.titulo.value}?"
                texto_confirmar = "Guardar"
            else:
                pregunta = f"¿Crear la tarea {self.titulo.value}?"
                texto_confirmar = "Crear"
            if not await confirmar(
                self.page, "Confirmar", pregunta, texto_confirmar
            ):
                return

            datos = self._datos()
            try:
                if editando:
                    await asyncio.to_thread(
                        tareas_service.actualizar, self.tarea.id, datos
                    )
                    mensaje = "Tarea actualizada."
                else:
                    await asyncio.to_thread(tareas_service.crear, datos)
                    mensaje = "Tarea creada."
            except ValidationError as exc:
                self._aplicar_errores(exc.errors)
                return
            except NotFoundError:
                self.page.pop_dialog()
                self.page.show_dialog(
                    ft.SnackBar(
                        content=ft.Text("La tarea ya no existe."),
                        bgcolor=config.COLOR_ERROR,
                    )
                )
                await self._recargar()
                return
            except (ConnectionFailedError, ServerError):
                self.error_general.value = (
                    "No se pudo conectar con el servidor. Inténtalo de nuevo."
                )
                self.error_general.visible = True
                self.page.update()
                return
            except Exception as exc:
                if self.on_error is not None:
                    await self.on_error(exc)
                return
            self.page.pop_dialog()
            self._mostrar_exito(mensaje)
            await self._recargar()
        finally:
            self._enviando = False
            self._actualizar_botones()
            self.page.update()

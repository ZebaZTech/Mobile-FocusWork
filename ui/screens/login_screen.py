import asyncio
from typing import Any, Awaitable, Callable, Dict, Optional

import flet as ft

import validators
from models import Usuario
from services import auth_service
from services.api_client import (
    ApiError,
    ConnectionFailedError,
    ServerError,
    UnauthorizedError,
    ValidationError,
)


class LoginScreen:
    def __init__(
        self,
        page: ft.Page,
        on_login_success: Callable[[str, Usuario], Awaitable[None]],
        mensaje_inicial: Optional[str] = None,
    ) -> None:
        self.page = page
        self.on_login_success = on_login_success
        self._cargando = False

        self.email_field = ft.TextField(
            label="Correo electrónico",
            hint_text="tu@correo.com",
            keyboard_type=ft.KeyboardType.EMAIL,
            prefix_icon=ft.Icons.EMAIL_OUTLINED,
            on_change=self._limpiar_error_email,
            autofocus=True,
        )
        self.password_field = ft.TextField(
            label="Contraseña",
            password=True,
            can_reveal_password=True,
            prefix_icon=ft.Icons.LOCK_OUTLINE,
            on_change=self._limpiar_error_password,
            on_submit=self._submit,
        )
        self.error_message = ft.Text(
            value=mensaje_inicial or "",
            color=ft.Colors.RED_400,
            visible=bool(mensaje_inicial),
        )
        self.progress = ft.ProgressRing(width=20, height=20, visible=False)
        self.login_button = ft.FilledButton(
            content="Iniciar sesión",
            on_click=self._submit,
        )
        self.retry_button = ft.OutlinedButton(
            content="Reintentar",
            icon=ft.Icons.REFRESH,
            visible=False,
            on_click=self._submit,
        )

    def build(self) -> ft.Control:
        return ft.Container(
            expand=True,
            alignment=ft.Alignment.CENTER,
            padding=24,
            content=ft.Column(
                controls=[
                    ft.Icon(ft.Icons.LOCK_OUTLINE, size=48),
                    ft.Text("FocusWork", size=28, weight=ft.FontWeight.BOLD),
                    ft.Text(
                        "Inicia sesión para continuar",
                        size=14,
                        color=ft.Colors.GREY_700,
                    ),
                    self.email_field,
                    self.password_field,
                    self.error_message,
                    ft.Row(
                        controls=[self.progress, self.login_button],
                        alignment=ft.MainAxisAlignment.CENTER,
                        spacing=12,
                    ),
                    self.retry_button,
                ],
                spacing=16,
                tight=True,
                width=360,
            ),
        )

    def _limpiar_error_email(self, e: Optional[ft.Event] = None) -> None:
        self.email_field.error = None
        self.page.update()

    def _limpiar_error_password(self, e: Optional[ft.Event] = None) -> None:
        self.password_field.error = None
        self.page.update()

    def _validar(self) -> bool:
        email_error = validators.required(self.email_field.value) or validators.email(
            self.email_field.value
        )
        password_error = validators.required(self.password_field.value)
        self.email_field.error = email_error
        self.password_field.error = password_error
        self.page.update()
        return not email_error and not password_error

    def _set_cargando(self, cargando: bool) -> None:
        self.progress.visible = cargando
        self.login_button.disabled = cargando
        self.login_button.content = "Ingresando..." if cargando else "Iniciar sesión"
        self.page.update()

    def _ocultar_mensajes(self) -> None:
        self.error_message.visible = False
        self.error_message.color = ft.Colors.RED_400
        self.retry_button.visible = False

    def _mostrar_error(self, mensaje: str, color: str, con_reintentar: bool) -> None:
        self.error_message.value = mensaje
        self.error_message.color = color
        self.error_message.visible = True
        self.retry_button.visible = con_reintentar
        self.page.update()

    @staticmethod
    def _primer_error(errors: Dict[str, Any], campo: str) -> Optional[str]:
        valores = errors.get(campo)
        if isinstance(valores, list) and valores:
            return str(valores[0])
        if isinstance(valores, str) and valores:
            return valores
        return None

    def _aplicar_errores(self, errors: Dict[str, Any]) -> None:
        self.email_field.error = self._primer_error(errors, "email")
        self.password_field.error = self._primer_error(errors, "password")
        restantes = [
            str(mensaje)
            for campo, mensajes in errors.items()
            if campo not in ("email", "password") and isinstance(mensajes, list)
            for mensaje in mensajes
        ]
        if restantes:
            self._mostrar_error(restantes[0], ft.Colors.RED_400, False)
        else:
            self.page.update()

    async def _submit(self, e: Optional[ft.Event[ft.Control]] = None) -> None:
        if self._cargando or not self._validar():
            return
        self._cargando = True
        self._ocultar_mensajes()
        self._set_cargando(True)

        try:
            token, usuario = await asyncio.to_thread(
                auth_service.login,
                (self.email_field.value or "").strip(),
                self.password_field.value or "",
            )
        except ValidationError as exc:
            self._aplicar_errores(exc.errors)
        except ConnectionFailedError:
            self._mostrar_error(
                "No se pudo conectar con el servidor. Revisa tu conexión e inténtalo de nuevo.",
                ft.Colors.ORANGE_700,
                True,
            )
        except UnauthorizedError as exc:
            self._mostrar_error(exc.message, ft.Colors.RED_400, False)
        except ApiError as exc:
            self._mostrar_error(
                exc.message,
                ft.Colors.RED_400,
                isinstance(exc, ServerError),
            )
        else:
            await self.on_login_success(token, usuario)
        finally:
            self._cargando = False
            self._set_cargando(False)

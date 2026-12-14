from typing import Optional

import flet as ft

_TOKEN_KEY = "focuswork_token"
_TEMA_KEY = "focuswork_tema"
_preferences: Optional[ft.SharedPreferences] = None


def _store() -> ft.SharedPreferences:
    global _preferences
    if _preferences is None:
        _preferences = ft.SharedPreferences()
    return _preferences


async def guardar_token(token: str) -> None:
    await _store().set(_TOKEN_KEY, token)


async def leer_token() -> Optional[str]:
    valor = await _store().get(_TOKEN_KEY)
    return valor if isinstance(valor, str) else None


async def borrar_token() -> None:
    await _store().remove(_TOKEN_KEY)


async def guardar_tema(tema: str) -> None:
    await _store().set(_TEMA_KEY, tema)


async def leer_tema() -> Optional[str]:
    valor = await _store().get(_TEMA_KEY)
    return valor if isinstance(valor, str) else None

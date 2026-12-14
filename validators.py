import re
from datetime import date, datetime
from typing import Any, Optional

_CARACTERES_VALIDOS = re.compile(r"^[A-Za-z0-9ÁÉÍÓÚÜÑáéíóúüñ\s]*$")
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_COLOR_HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")
_RECHAZADOS_TEXTO = set("<>{}[]\\|`^~$")
_SIGNOS_PERMITIDOS = set(".,;:()_-¿?¡!/")


def required(value: Any) -> Optional[str]:
    if value is None or (isinstance(value, str) and not value.strip()):
        return "Este campo es obligatorio."
    return None


def email(value: Any) -> Optional[str]:
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if not _EMAIL.fullmatch(str(value).strip()):
        return "Ingresa un correo electrónico válido."
    return None


def min_length(value: Any, length: int) -> Optional[str]:
    text = "" if value is None else str(value)
    if len(text) < length:
        return f"Debe tener al menos {length} caracteres."
    return None


def max_length(value: Any, length: int) -> Optional[str]:
    text = "" if value is None else str(value)
    if len(text) > length:
        return f"Debe tener como máximo {length} caracteres."
    return None


def solo_numeros(value: Any) -> Optional[str]:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    if not text.isdigit():
        return "Solo se permiten números."
    return None


def rango_entero(value: Any, minimo: int, maximo: int) -> Optional[str]:
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if isinstance(value, bool):
        return f"Debe ser un número entero entre {minimo} y {maximo}."
    try:
        numero = int(str(value).strip())
    except (TypeError, ValueError):
        return f"Debe ser un número entero entre {minimo} y {maximo}."
    if numero < minimo or numero > maximo:
        return f"Debe ser un número entero entre {minimo} y {maximo}."
    return None


def sin_caracteres_especiales(value: Any) -> Optional[str]:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    if not _CARACTERES_VALIDOS.fullmatch(text):
        return "No se permiten caracteres especiales."
    return None


def color_hex(value: Any) -> Optional[str]:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    if not _COLOR_HEX.fullmatch(text):
        return "Usa el formato #RRGGBB."
    return None


def texto_permitido(value: Any) -> Optional[str]:
    if value is None:
        return None
    text = str(value)
    if not text.strip():
        return None
    for caracter in text:
        if caracter in _RECHAZADOS_TEXTO:
            return "El texto contiene caracteres no permitidos."
        if ord(caracter) < 32 or ord(caracter) == 127:
            return "El texto contiene caracteres no permitidos."
        if caracter.isspace():
            continue
        if caracter.isalpha() or caracter.isdigit():
            continue
        if caracter in _SIGNOS_PERMITIDOS:
            continue
        return "El texto contiene caracteres no permitidos."
    return None


def _fecha(valor: Any) -> Optional[date]:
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


def rango_fechas(desde: Any, hasta: Any) -> Optional[str]:
    inicio = _fecha(desde)
    fin = _fecha(hasta)
    if inicio is None or fin is None:
        return None
    if inicio > fin:
        return "La fecha desde no puede ser posterior a la fecha hasta."
    return None
